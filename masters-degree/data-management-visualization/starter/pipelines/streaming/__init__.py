"""Phase 2 (optional, compose profile `streaming`): replay one season into Kafka, Spark writes it to the lakehouse.

    events.py   pure functions: CSV row -> match event, the JSON contract check, the running-table SQL (stdlib only)
    replay.py   producer: one season, date by date, into epl.match.events.v1 (key = match_id)
    job.py      Spark Structured Streaming: topic -> bronze.match_events (append) + gold.match_live (MERGE), bad -> epl.dlq.v1
    status.py   topics, offsets, DLQ count and lag behind the Spark checkpoint (`make smoke-stream`)

Nothing in the batch (Phase 1) imports this package, reads its tables or needs its services.
"""
