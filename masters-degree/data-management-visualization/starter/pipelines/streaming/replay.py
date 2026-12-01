"""Replay one season of the landed Zenodo file into Kafka, one match date at a time (no live feed exists).

    make replay SEASON=2020-21                 # = docker compose ... run --rm replay python3 -m pipelines.streaming.replay --season 2020-21
    make replay SEASON=2020-21 PACE=0 BAD=3    # no pause between dates; 3 messages that break the contract (-> epl.dlq.v1)

Reads the newest data/landing/DS-01/ingest_date=*/EPL_Match_Data_2000_2026.csv (the copy `make run` landed), or --csv.
Every match becomes one message on epl.match.events.v1, key = match_id (same match -> same partition -> in order),
value = JSON that keeps contracts/schemas/match_event.schema.json. The producer is idempotent (no duplicate from its own
retries) and waits for every date to be acknowledged before the next one. Running it twice sends the season twice:
bronze.match_events keeps both copies (append-only), gold.match_live counts each match_id once.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import uuid
from pathlib import Path

from pipelines.streaming import events as ev

LANDING = Path(os.environ.get("EPL_DATA_DIR", "data")) / "landing" / "DS-01"
FILE = "EPL_Match_Data_2000_2026.csv"


def newest_landed() -> Path:
    files = sorted(LANDING.glob(f"ingest_date=*/{FILE}"))
    if not files:
        raise SystemExit(f"no {FILE} under {LANDING}/ingest_date=*/: run `make run` (it lands the file) or pass --csv")
    return files[-1]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--season", required=True, help="YYYY-YY, e.g. 2020-21")
    ap.add_argument("--csv", type=Path, help="default: newest landed copy")
    ap.add_argument("--pace", type=float, default=float(os.environ.get("EPL_REPLAY_PACE", "0.2")),
                    help="seconds between two match dates (default 0.2: a season in ~30 s)")
    ap.add_argument("--bad", type=int, default=0, help="also send this many messages that break the contract")
    ap.add_argument("--bootstrap", default=os.environ.get("KAFKA_BOOTSTRAP", "kafka:9092"))
    ap.add_argument("--run-id", default=uuid.uuid4().hex[:12])
    a = ap.parse_args(argv)

    from confluent_kafka import Producer          # only in the stream image; events.py stays importable without it

    src = a.csv or newest_landed()
    season = ev.season_events(src, a.season, a.run_id)
    if not season:
        raise SystemExit(f"season {a.season}: no match in {src}")
    contract = ev.load_contract()
    broken = [(e["match_id"], ev.validate(e, contract)) for e in season if ev.validate(e, contract)]
    if broken:                                     # a bug in match_event, not bad data: stop before sending anything
        raise SystemExit(f"{len(broken)} built events break the contract, first: {broken[0]}")

    failed: list[str] = []

    def on_delivery(err, msg):
        if err is not None:
            failed.append(str(err))

    p = Producer({"bootstrap.servers": a.bootstrap, "enable.idempotence": True, "acks": "all",
                  "linger.ms": 20, "client.id": f"epl-replay-{a.run_id}"})
    dates = ev.by_date(season)
    t0 = time.time()
    print(f"replay {a.run_id}: season {a.season}, {len(season)} matches on {len(dates)} dates from {src} "
          f"-> {ev.TOPIC} @ {a.bootstrap}", flush=True)
    for i, (day, evs) in enumerate(dates, 1):
        for e in evs:
            e["_produced_at"] = ev.now_z()
            p.produce(ev.TOPIC, key=e["match_id"].encode(), value=json.dumps(e).encode(), on_delivery=on_delivery)
        p.flush(30)
        if failed:
            raise SystemExit(f"Kafka refused a message on {day}: {failed[0]}")
        if i == 1 or i % 25 == 0 or i == len(dates):
            print(f"  {day}: {len(evs)} matches (date {i}/{len(dates)})", flush=True)
        time.sleep(max(a.pace, 0))
    for key, value in ev.bad_messages(a.bad, a.run_id):
        p.produce(ev.TOPIC, key=key.encode(), value=value, on_delivery=on_delivery)
    p.flush(30)
    if failed:
        raise SystemExit(f"Kafka refused a message: {failed[0]}")
    print(f"replay {a.run_id}: sent {len(season)} matches + {a.bad} bad messages in {time.time() - t0:.1f} s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
