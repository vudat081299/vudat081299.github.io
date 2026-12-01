"""Spark Structured Streaming: epl.match.events.v1 -> bronze.match_events + gold.match_live, bad messages -> epl.dlq.v1.

    service `stream` of infra/docker-compose.yml (profile streaming):
    spark-submit --master local[2] --driver-memory 512m pipelines/streaming/job.py

Logged in to Polaris as svc_stream (rights on bronze.match_events and gold.match_live only), through the Iceberg REST
catalog with vended credentials: no S3 key anywhere in this container. One micro-batch every EPL_STREAM_TRIGGER:
1. every message is checked against contracts/schemas/match_event.schema.json; a broken one goes to epl.dlq.v1 with
   the reason, its topic, partition and offset;
2. the good ones are appended to bronze.match_events (provenance + Kafka coordinates + query id, batch id). The commit
   carries the snapshot property epl.stream.batch = <query id>:<batch id>; a batch replayed after a crash finds it and
   is not appended twice (exactly once into bronze, the way Flink's Iceberg sink keeps its checkpoint id);
3. the seasons in the batch are recomputed from bronze (events.match_live_sql: newest event per match_id) and MERGEd
   into gold.match_live on (season_id, team): replaying a season again does not count a match twice;
4. every EPL_STREAM_EXPIRE_EVERY batches, gold.match_live keeps its newest EPL_STREAM_KEEP_SNAPSHOTS snapshots.
   bronze.match_events is append-only lineage, never expired (as the batch bronze).
Telemetry: one JSON line per batch on stdout (`docker compose logs stream`) and the same numbers as snapshot properties
epl.stream.* of the bronze commit (records in, valid, dlq, lag). svc_stream has no table in ops, on purpose.
Offsets live in the checkpoint (volume stream_checkpoint); Kafka consumer groups are not used.
"""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql import types as T

from pipelines.streaming import events as ev

BOOTSTRAP = os.environ.get("KAFKA_BOOTSTRAP", "kafka:9092")
CHECKPOINT = Path(os.environ.get("EPL_STREAM_CHECKPOINT", "/opt/epl/checkpoints/match_events"))
TRIGGER = os.environ.get("EPL_STREAM_TRIGGER", "5 seconds")
KEEP = int(os.environ.get("EPL_STREAM_KEEP_SNAPSHOTS", "10"))
EXPIRE_EVERY = int(os.environ.get("EPL_STREAM_EXPIRE_EVERY", "20"))
PRINCIPAL = "svc_stream"
BRONZE, GOLD = "lake." + ".".join(ev.BRONZE_TABLE), "lake." + ".".join(ev.GOLD_TABLE)
SPARK_TYPES = {"string": T.StringType(), "int": T.IntegerType(), "long": T.LongType(), "date": T.DateType(),
               "timestamptz": T.TimestampType()}


def session() -> SparkSession:
    cred = json.loads((Path(os.environ.get("POLARIS_CREDENTIALS_DIR", "/run/epl")) / PRINCIPAL / "credentials.json")
                      .read_text())
    uri = os.environ.get("POLARIS_URI", "http://polaris:8181/api/catalog")
    lake = "spark.sql.catalog.lake"
    return (SparkSession.builder.appName("epl-match-events")
            .config("spark.sql.extensions", "org.apache.iceberg.spark.extensions.IcebergSparkSessionExtensions")
            .config(lake, "org.apache.iceberg.spark.SparkCatalog")
            .config(f"{lake}.type", "rest")
            .config(f"{lake}.uri", uri)
            .config(f"{lake}.warehouse", os.environ.get("POLARIS_CATALOG", "epl_lakehouse"))
            .config(f"{lake}.oauth2-server-uri", f"{uri}/v1/oauth/tokens")
            .config(f"{lake}.rest.auth.type", "oauth2")
            .config(f"{lake}.credential", f"{cred['client_id']}:{cred['client_secret']}")
            .config(f"{lake}.scope", "PRINCIPAL_ROLE:ALL")
            # Polaris answers loadTable with S3 credentials scoped to that table (STS of MinIO), endpoint included
            .config(f"{lake}.header.X-Iceberg-Access-Delegation", "vended-credentials")
            .config(f"{lake}.io-impl", "org.apache.iceberg.aws.s3.S3FileIO")
            .config(f"{lake}.client.region", "us-east-1")
            # load every table from Polaris each time: fresh metadata after our own commits, fresh credentials
            .config(f"{lake}.cache-enabled", "false")
            .config("spark.sql.session.timeZone", "UTC")
            .config("spark.sql.shuffle.partitions", "4")
            .config("spark.sql.execution.pythonUDF.arrow.enabled", "false")
            .config("spark.ui.showConsoleProgress", "false")
            # a job that runs for days: the UI keeps the last few hundred batches, not the default thousand
            .config("spark.ui.retainedJobs", "200").config("spark.ui.retainedStages", "200")
            .config("spark.sql.ui.retainedExecutions", "100").config("spark.sql.streaming.ui.retainedProgressUpdates", "100")
            .config("spark.redaction.regex", "(?i)secret|password|token|access[.]?key|credential")
            .getOrCreate())


def message_schema(contract: dict) -> T.StructType:
    """from_json schema of the message value: integers as INT, everything else as string (parsed below)."""
    def typ(rule: dict):
        t = rule.get("type", "string")
        return T.IntegerType() if "integer" in ([t] if isinstance(t, str) else t) else T.StringType()
    return T.StructType([T.StructField(k, typ(r)) for k, r in contract["properties"].items()])


def conform(df, columns):
    return df.select(*[F.col(c).cast(SPARK_TYPES[t]).alias(c) for c, t in columns])


def query_id() -> str:
    """The streaming query id: written to <checkpoint>/metadata when the query starts, kept across restarts."""
    return json.loads((CHECKPOINT / "metadata").read_text())["id"]


def end_offsets() -> dict[int, int] | None:
    try:
        from confluent_kafka import Consumer, TopicPartition
        c = Consumer({"bootstrap.servers": BOOTSTRAP, "group.id": "epl-stream-lag", "enable.auto.commit": False})
        try:
            parts = c.list_topics(ev.TOPIC, timeout=5).topics[ev.TOPIC].partitions
            return {p: c.get_watermark_offsets(TopicPartition(ev.TOPIC, p), timeout=5)[1] for p in parts}
        finally:
            c.close()
    except Exception:                       # noqa: BLE001  telemetry only: never fail a batch for it
        return None


def make_process(spark: SparkSession, contract: dict):
    check = F.udf(lambda v: ev.message_error(v, contract), T.StringType())
    schema = message_schema(contract)

    def process(df, batch_id: int) -> None:
        t0 = time.time()
        qid = query_id()
        tag = f"{qid}:{batch_id}"
        df = df.withColumn("error", check(F.col("value"))).persist()
        try:
            n_in = df.count()
            if n_in == 0:
                return
            bad = df.where("error IS NOT NULL")
            n_bad = bad.count()
            if n_bad:                       # at least once: a crash between this and the checkpoint may repeat it
                (bad.select(F.col("key"), F.to_json(F.struct(
                    F.col("error"), F.col("value").cast("string").alias("value"), F.col("topic"), F.col("partition"),
                    F.col("offset"), F.col("timestamp").alias("kafka_ts"), F.lit(qid).alias("stream_query_id"),
                    F.lit(batch_id).alias("stream_batch_id"), F.current_timestamp().alias("failed_at"))).alias("value"))
                 .write.format("kafka").option("kafka.bootstrap.servers", BOOTSTRAP).option("topic", ev.DLQ_TOPIC).save())
            good = (df.where("error IS NULL")
                    .select(F.from_json(F.col("value").cast("string"), schema).alias("m"), "topic", "partition",
                            "offset", "timestamp")
                    .select("m.*", F.col("topic").alias("_kafka_topic"), F.col("partition").alias("_kafka_partition"),
                            F.col("offset").alias("_kafka_offset"), F.col("timestamp").alias("_kafka_ts"))
                    .withColumn("_schema_version", F.col("schema_version"))
                    .withColumn("_stream_query_id", F.lit(qid))
                    .withColumn("_stream_batch_id", F.lit(batch_id))
                    .withColumn("_ingested_at", F.current_timestamp()))
            bronze = conform(good, ev.BRONZE_COLUMNS).persist()
            n_good = n_in - n_bad
            planned = ev.checkpoint_offsets(CHECKPOINT, batch_id)
            ends = end_offsets()
            behind = ev.lag(ends, planned[1]) if ends is not None and planned else None
            props = {"epl.stream.batch": tag, "epl.stream.records-in": str(n_in),
                     "epl.stream.records-valid": str(n_good), "epl.stream.records-dlq": str(n_bad),
                     "epl.stream.lag": "" if behind is None else str(behind),
                     "epl.stream.offsets": json.dumps(planned[1] if planned else {})}
            action, seasons, gold_rows = "none", [], 0
            if n_good:
                done = spark.sql(f"SELECT count(*) AS n FROM {BRONZE}.snapshots "
                                 f"WHERE summary['epl.stream.batch'] = '{tag}'").first()["n"]
                if done:
                    action = "skipped (batch already committed)"
                else:
                    w = bronze.writeTo(BRONZE)
                    for k, v in props.items():
                        w = w.option(f"snapshot-property.{k}", v)
                    w.append()
                    action = "appended"
                seasons = sorted(r[0] for r in bronze.select("season_id").distinct().collect())
                live = (spark.sql(ev.match_live_sql(BRONZE, seasons))
                        .withColumn("updated_at", F.current_timestamp())
                        .withColumn("_stream_query_id", F.lit(qid))
                        .withColumn("_stream_batch_id", F.lit(batch_id)))
                conform(live, ev.GOLD_COLUMNS).createOrReplaceTempView("match_live_batch")
                gold_rows = spark.table("match_live_batch").count()
                keys = " AND ".join(f"t.{k} = s.{k}" for k in ev.GOLD_KEY)
                spark.sql(f"MERGE INTO {GOLD} t USING match_live_batch s ON {keys} "
                          "WHEN MATCHED THEN UPDATE SET * WHEN NOT MATCHED THEN INSERT *")
            if EXPIRE_EVERY and batch_id % EXPIRE_EVERY == EXPIRE_EVERY - 1:
                now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
                spark.sql(f"CALL lake.system.expire_snapshots(table => '{GOLD}', "
                          f"older_than => TIMESTAMP '{now}', retain_last => {KEEP})").collect()
            bronze.unpersist()
            print(json.dumps({"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "job": "epl-match-events",
                              "query_id": qid, "batch_id": batch_id, "records_in": n_in, "records_valid": n_good,
                              "records_dlq": n_bad, "bronze": action, "seasons": seasons, "gold_rows_merged": gold_rows,
                              "lag": behind, "duration_ms": int((time.time() - t0) * 1000)}), flush=True)
        finally:
            df.unpersist()
    return process


def main() -> int:
    spark = session()
    spark.sparkContext.setLogLevel("WARN")
    contract = ev.load_contract()
    raw = (spark.readStream.format("kafka")
           .option("kafka.bootstrap.servers", BOOTSTRAP)
           .option("subscribe", ev.TOPIC)
           .option("startingOffsets", "earliest")
           # topic emptied (volume deleted) while the checkpoint survived: carry on from what exists
           .option("failOnDataLoss", "false")
           .option("maxOffsetsPerTrigger", "5000")
           .load())
    q = (raw.writeStream.queryName("epl_match_events")
         .foreachBatch(make_process(spark, contract))
         .option("checkpointLocation", str(CHECKPOINT))
         .trigger(processingTime=TRIGGER)
         .start())
    print(json.dumps({"job": "epl-match-events", "query_id": q.id, "topic": ev.TOPIC, "bronze": BRONZE, "gold": GOLD,
                      "checkpoint": str(CHECKPOINT), "trigger": TRIGGER}), flush=True)
    q.awaitTermination()
    return 0


if __name__ == "__main__":
    sys.exit(main())
