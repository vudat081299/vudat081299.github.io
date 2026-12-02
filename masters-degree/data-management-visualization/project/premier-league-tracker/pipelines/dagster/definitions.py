"""Dagster entrypoint — registers Bronze, dbt Silver/Gold, DQ, and maintenance assets."""
from __future__ import annotations

from dagster import Definitions

defs = Definitions(assets=[], schedules=[], sensors=[])
