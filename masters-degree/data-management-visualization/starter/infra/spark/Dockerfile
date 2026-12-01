# Phase 2 image (profile streaming): Spark for the streaming job, Python + confluent-kafka for the replay and status.
# Build context = starter/infra/spark. Containers have no internet at run time, so every jar the job needs is baked in
# here (no --packages, no Ivy), each pinned and checked against its SHA-1 from Maven Central.
FROM spark:4.1.4-scala2.13-java21-python3-ubuntu

USER root
ARG MAVEN=https://repo1.maven.org/maven2
# Iceberg 1.12.0 for Spark 4.1 + its AWS bundle (S3FileIO, vended credentials); the Kafka source of Spark 4.1.4 and
# what it needs that the image lacks (kafka-clients and commons-pool2, versions from its pom).
RUN --mount=type=secret,id=ca,required=false \
    set -eu; if [ -f /run/secrets/ca ]; then export CURL_CA_BUNDLE=/run/secrets/ca; fi; \
    cd /opt/spark/jars; \
    while read -r sha path; do \
      f=$(basename "$path"); curl -fsSL -o "$f" "$MAVEN/$path"; echo "$sha  $f" | sha1sum -c -; \
    done <<'JARS'
9e395e373a9a99643bf413ca1f74fa0c034887b4 org/apache/iceberg/iceberg-spark-runtime-4.1_2.13/1.12.0/iceberg-spark-runtime-4.1_2.13-1.12.0.jar
64d5012217035a60924feb633636b744d318eb0a org/apache/iceberg/iceberg-aws-bundle/1.12.0/iceberg-aws-bundle-1.12.0.jar
56b124f75b26877b0a2a1cf156f9a5c1b7234486 org/apache/spark/spark-sql-kafka-0-10_2.13/4.1.4/spark-sql-kafka-0-10_2.13-4.1.4.jar
e3a0e7f197f7d6da2ecbec2f453885a5a40734e2 org/apache/spark/spark-token-provider-kafka-0-10_2.13/4.1.4/spark-token-provider-kafka-0-10_2.13-4.1.4.jar
86ca079953ed5606257ff298c24666b26da6985b org/apache/kafka/kafka-clients/3.9.1/kafka-clients-3.9.1.jar
e5c7b6c9f5a4b59be2bba213fbec70b413376fc1 org/apache/commons/commons-pool2/2.12.1/commons-pool2-2.12.1.jar
JARS

RUN --mount=type=secret,id=ca,required=false \
    if [ -f /run/secrets/ca ]; then export PIP_CERT=/run/secrets/ca; fi; \
    pip install --no-cache-dir confluent-kafka==2.16.1

# Checkpoint volume: a new named volume copies this folder, owner included, so the job (user spark) can write it.
RUN mkdir -p /opt/epl/checkpoints && chown -R spark:spark /opt/epl
ENV PYTHONPATH=/opt/starter PYTHONUNBUFFERED=1
USER spark
WORKDIR /opt/starter
