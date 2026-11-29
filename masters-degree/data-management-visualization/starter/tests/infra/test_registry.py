"""The BQ registry (pipelines/analytics/__init__.py) is the only list of business questions."""
import inspect

import pytest

from pipelines.analytics import BQS
from pipelines.reporting import figures


def test_ids_and_tables_unique():
    ids = [bq.id for bq in BQS]
    outs = [n for bq in BQS for n in bq.outputs]
    assert len(set(ids)) == len(ids)
    assert len(set(outs)) == len(outs)


@pytest.mark.parametrize("bq", BQS, ids=lambda b: b.id)
def test_module_contract(bq):
    mod = bq.load()
    for name in ("Params", "run", "main"):
        assert hasattr(mod, name), f"{bq.module} has no {name}"
    required = [p for p in inspect.signature(mod.run).parameters.values() if p.default is inspect.Parameter.empty]
    assert len(required) == len(bq.inputs), f"{bq.module}.run takes {len(required)} tables, BQS gives {bq.inputs}"
    assert all(n.startswith(bq.id + "_") for n in bq.outputs), "gold tables carry the BQ id as prefix"
    assert set(bq.inputs) <= {"fact_match", "fact_team_match", "manager_events"}


@pytest.mark.parametrize("bq", [b for b in BQS if b.figures], ids=lambda b: b.id)
def test_figure_function_exists(bq):
    assert callable(getattr(bq.load(), bq.figures))


def test_run_local_and_figures_use_the_registry():
    from pipelines import run_local
    src = inspect.getsource(run_local) + inspect.getsource(figures.main)
    for bq in BQS:                       # no BQ module is named in the shared code any more
        assert bq.module.rsplit(".", 1)[1] + ".main" not in src
    assert "BQS" in inspect.getsource(run_local) and "BQS" in inspect.getsource(figures.main)
    assert not any(bq.id in inspect.getsource(figures) for bq in BQS), "figures.py only loops over BQS"


def test_dbt_gold_staging_models_belong_to_a_bq():
    """orchestration/definitions.py finds the SQL half of a BQ by name: dbt/models/gold_staging/<BQ id>_*.sql."""
    from pathlib import Path
    models = sorted(p.stem for p in (Path(__file__).resolve().parents[2] / "dbt/models/gold_staging").glob("bq*.sql"))
    assert models, "no BQ model in dbt/models/gold_staging"
    assert all(m.split("_", 1)[0] in {bq.id for bq in BQS} for m in models), models
