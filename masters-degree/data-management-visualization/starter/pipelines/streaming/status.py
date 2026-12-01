"""Kafka side of `make smoke-stream`: topics exist, how many messages, what sits in the DLQ, lag behind Spark.

    docker compose -f infra/docker-compose.yml --profile streaming run --rm replay      # default command of `replay`

PASS / FAIL lines, exit 1 on any FAIL. Lag = messages in epl.match.events.v1 beyond the offsets of the newest committed
micro-batch in the Spark checkpoint (volume stream_checkpoint, read-only here); waits up to --wait seconds for it to reach 0.
The lakehouse side (svc_stream least privilege, counts, no double count) is infra/smoke_stream.py.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

from pipelines.streaming import events as ev

CHECKPOINT = Path(os.environ.get("EPL_STREAM_CHECKPOINT", "/opt/epl/checkpoints/match_events"))
results: list[bool] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {name}{'  -- ' + detail if detail else ''}", flush=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--bootstrap", default=os.environ.get("KAFKA_BOOTSTRAP", "kafka:9092"))
    ap.add_argument("--wait", type=float, default=90)
    a = ap.parse_args(argv)
    from confluent_kafka import Consumer, TopicPartition

    c = Consumer({"bootstrap.servers": a.bootstrap, "group.id": "epl-status", "enable.auto.commit": False,
                  "auto.offset.reset": "earliest"})
    try:
        meta = c.list_topics(timeout=10).topics
        ends = {}
        for topic in (ev.TOPIC, ev.DLQ_TOPIC):
            parts = sorted(meta[topic].partitions) if topic in meta and not meta[topic].error else []
            ends[topic] = {p: c.get_watermark_offsets(TopicPartition(topic, p), timeout=10) for p in parts}
            n = sum(hi - lo for lo, hi in ends[topic].values())
            check(f"kafka topic {topic}", bool(parts), f"{len(parts)} partitions, {n} messages")
        # the newest DLQ messages, to show why they were refused
        dlq = [TopicPartition(ev.DLQ_TOPIC, p, max(hi - 3, lo)) for p, (lo, hi) in ends[ev.DLQ_TOPIC].items() if hi > lo]
        if dlq:
            c.assign(dlq)
            got, t0 = [], time.time()
            while len(got) < sum(min(3, hi - lo) for lo, hi in ends[ev.DLQ_TOPIC].values()) and time.time() - t0 < 10:
                m = c.poll(1)
                if m is not None and m.error() is None:
                    got.append(json.loads(m.value()))
            for m in got:
                print(f"      dlq: offset {m.get('offset')} of partition {m.get('partition')}: {m.get('error', '')[:110]}")
        # lag behind the stream
        t0, behind, planned = time.time(), None, None
        while True:
            planned = ev.checkpoint_offsets(CHECKPOINT, committed=True)
            his = {p: hi for p, (lo, hi) in ends[ev.TOPIC].items()}
            behind = ev.lag(his, planned[1]) if planned else None
            if behind == 0 or time.time() - t0 > a.wait:
                break
            time.sleep(3)
            ends[ev.TOPIC] = {p: c.get_watermark_offsets(TopicPartition(ev.TOPIC, p), timeout=10) for p in his}
        check("stream has read every message (lag 0)", behind == 0,
              "no micro-batch in the checkpoint yet: is `stream` running?" if planned is None
              else f"newest committed micro-batch {planned[0]}, lag {behind}")
    finally:
        c.close()
    print(f"\nsmoke-stream (kafka): {sum(results)}/{len(results)} PASS")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
