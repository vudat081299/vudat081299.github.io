"""The BQ registry (pipelines/analytics/__init__.py) is the only list of business questions."""
import inspect

import pytest

from pathlib import Path

from pipelines.analytics import BQS, SILVER_INPUTS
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
    assert set(bq.inputs) <= set(SILVER_INPUTS), f"{bq.id} reads a table missing from SILVER_INPUTS"


def test_silver_inputs_are_built_by_an_asset():
    """A silver table a BQ may read is written by a Dagster asset: a dbt model in DBT_SILVER or a Python write."""
    src = (Path(__file__).resolve().parents[2] / "orchestration/definitions.py").read_text()
    for t in SILVER_INPUTS:
        assert f'"{t}"' in src, f"silver.{t} is in SILVER_INPUTS but no asset in orchestration/definitions.py builds it"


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
    models = sorted(p.stem for p in (Path(__file__).resolve().parents[2] / "dbt/models/gold_staging").glob("bq*.sql"))
    assert models, "no BQ model in dbt/models/gold_staging"
    assert all(m.split("_", 1)[0] in {bq.id for bq in BQS} for m in models), models


def load_register():
    """infra/superset/register.py is a script, not a package: load it by path."""
    import importlib.util
    path = Path(__file__).resolve().parents[2] / "infra/superset/register.py"
    spec = importlib.util.spec_from_file_location("superset_register", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_every_bq_has_a_dashboard_panel_on_its_gold_tables():
    """A BQ's panel is a line in CHARTS (infra/superset/register.py); a panel made in the UI is lost on `make run`."""
    reg = load_register()
    product = [(name, table) for dash, name, schema, table, _ in reg.CHARTS if dash == "product"]
    for bq in BQS:
        mine = [name for name, table in product if table in bq.outputs]
        assert mine, f"{bq.id}: no product panel reads gold.{bq.id}_*"
        assert all(name.startswith(bq.label.split(" ", 1)[0] + " ") for name in mine), mine


def test_panels_show_no_person_names():
    """Public repo: a panel never lists the referee or manager name columns."""
    reg = load_register()
    for _, name, _, _, (form, query) in reg.CHARTS:
        cols = set(form.get("all_columns", [])) | set(query["columns"])
        assert not cols & {"referee", "outgoing", "incoming", "manager"}, name


def test_dashboard_rows_keep_one_bq_per_row():
    reg = load_register()
    names = [name for dash, name, *_ in reg.CHARTS if dash == "product"]
    for row in reg.rows_of(names):
        assert len(row) <= 2 and len({names[i].split(" ", 1)[0] for i in row}) == 1, [names[i] for i in row]
