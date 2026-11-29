"""PNG figures for the report, drawn from gold tables. Each BQ draws its own (`figures` in its module, named in BQS);
this file only sets the style and loops over the registry.

    python -m pipelines.reporting.figures

Superset shows the same gold tables as dashboard charts (infra/superset/register.py).
"""
from __future__ import annotations

import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from pipelines.analytics import BQS  # noqa: E402
from pipelines.common import io, paths  # noqa: E402
from pipelines.reporting.style import RC  # noqa: E402

plt.rcParams.update(RC)


def main(argv: list[str] | None = None) -> list[str]:
    out = paths.results("fig")
    fact = io.read("silver", "fact_match")
    jobs = {}
    for bq in BQS:
        if bq.figures:
            jobs.update(getattr(bq.load(), bq.figures)(fact))
    for name, draw in jobs.items():
        fig, ax = plt.subplots(figsize=(7.5, 3.6), dpi=150)
        draw(ax)
        fig.tight_layout()
        fig.savefig(out / name)
        plt.close(fig)
    print(f"{len(jobs)} figures -> {out}")
    return list(jobs)


if __name__ == "__main__":
    main(sys.argv[1:])
