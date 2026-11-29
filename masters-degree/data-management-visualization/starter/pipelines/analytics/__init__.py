"""Silver -> gold, one module per business question. Compute functions are pure.

BQS is the registry. run_local.py, reporting/figures.py and orchestration/definitions.py loop over it, so
adding a question = one new module here (Params, run(), main(), figures()) + one line in BQS, plus its dbt model
dbt/models/gold_staging/<id>_*.sql if it has an SQL half (found by name). Nothing else changes, as long as the
question reads silver tables listed in SILVER_INPUTS; a new source is listed in orchestration/definitions.py.

A module listed here must have:
    Params        dataclass of the locked analysis plan (written to results/run_meta.json)
    run(*inputs)  pure: the silver tables named in `inputs`, in that order -> the tables named in `outputs`,
                  in that order (a dict output is stored as a one-row table)
    main(argv)    CLI: reads silver with pipelines.common.io, writes gold Parquet + results/*.csv
    figures(fact) optional: {png file name: draw(ax)} from gold tables (named in `figures`)
"""
from __future__ import annotations

import importlib
from dataclasses import dataclass
from types import ModuleType


@dataclass(frozen=True)
class BQ:
    id: str                       # bq1 ... ; key in run_meta.json "params", prefix of every output table
    label: str                    # step name in results/timings.csv and the Dagster asset description
    module: str                   # pipelines.analytics.<name>
    inputs: tuple[str, ...]       # silver tables passed to run(), in order
    outputs: tuple[str, ...]      # gold tables returned by run(), in order
    figures: str | None = None    # function in the module returning {png name: draw(ax)}; None = no figure

    def load(self) -> ModuleType:
        return importlib.import_module(self.module)


# Silver tables a BQ may take as input. A new source adds its silver table here once its assets exist
# (orchestration/definitions.py docstring lists the places); tests/infra/test_registry.py checks both.
SILVER_INPUTS: tuple[str, ...] = ("fact_match", "fact_team_match", "manager_events")

BQS: list[BQ] = [
    BQ("bq1", "BQ-1 outliers", "pipelines.analytics.outliers", ("fact_match",),
       ("bq1_outliers_a", "bq1_outliers_b", "bq1_summary"), "figures"),
    BQ("bq2", "BQ-2 ANOM", "pipelines.analytics.anom", ("fact_match",),
       ("bq2_referee_anom", "bq2_summary"), "figures"),
    BQ("bq3", "BQ-3 CUSUM", "pipelines.analytics.cusum", ("fact_team_match", "manager_events"),
       ("bq3_cusum_path", "bq3_alarms", "bq3_manager_vs_change", "bq3_summary"), "figures"),
    BQ("bq4", "BQ-4 SPRT", "pipelines.analytics.sprt", ("fact_match",),
       ("bq4_home_table", "bq4_sprt_runs", "bq4_oc_asn", "bq4_summary"), "figures"),
]
