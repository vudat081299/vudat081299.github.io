"""Unit and anti-leakage tests for BQ-3 chronological resetting CUSUM (synthetic managers)."""
from __future__ import annotations

from datetime import date

import pytest

from pipelines.analytics.bq3_cusum import compute_cusum_rows


def _row(seq: int, match_date: date, goal_diff: int, shot_conversion: float, **overrides) -> dict:
    row = {
        "team_id": "arsenal",
        "team_name_canonical": "Arsenal",
        "season_id": "2024-25",
        "match_id": f"2024-25_arsenal_m{seq}",
        "match_date": match_date,
        "kickoff_ts": f"{match_date} 15:00:00",
        "team_match_seq": seq,
        "manager_id": "manager_a",
        "manager_name_canonical": "Manager A",
        "tenure_id": "arsenal_manager_a_1",
        "tenure_start_date": date(2019, 12, 22),
        "tenure_start_source": "ds08_appointment",
        "start_ds08_revision_id": "1000000001",
        "is_caretaker": False,
        "is_manager_change": False,
        "goal_diff": goal_diff,
        "shot_conversion": shot_conversion,
    }
    row.update(overrides)
    return row


def _sample_rows() -> list[dict]:
    return [
        _row(1, date(2024, 8, 17), 2, 0.20),
        _row(2, date(2024, 8, 24), 4, 0.25),
        _row(3, date(2024, 8, 31), -3, 0.00),
    ]


def test_cusum_resets_and_flags_break():
    res = compute_cusum_rows(_sample_rows())
    assert len(res) == 3
    # Match 1: c_pos = max(0, 0 + 2 - 0.5) = 1.5
    assert res[0]["cusum_pos_gd"] == 1.5
    assert res[0]["is_break_up"] is False
    # Match 2: c_pos = max(0, 1.5 + 4 - 0.5) = 5.0 -> triggers break_up and resets for match 3
    assert res[1]["cusum_pos_gd"] == 5.0
    assert res[1]["is_break_up"] is True
    # Match 3: c_pos reset to 0.0 -> max(0, 0 - 3 - 0.5) = 0.0; c_neg = max(0, 0 + 3 - 0.5) = 2.5
    assert res[2]["cusum_pos_gd"] == 0.0
    assert res[2]["cusum_neg_gd"] == 2.5


@pytest.mark.dq_id("DQ-011")
def test_cusum_anti_leakage_future_mutation():
    base_rows = _sample_rows()
    mutated_rows = _sample_rows()
    mutated_rows[2]["goal_diff"] = 10
    mutated_rows[2]["shot_conversion"] = 0.90

    res_base = compute_cusum_rows(base_rows)
    res_mut = compute_cusum_rows(mutated_rows)
    assert res_base[:2] == res_mut[:2]


def test_req05_columns_pass_through():
    rows = _sample_rows()
    rows[2].update(
        manager_id="unlisted_caretaker",
        manager_name_canonical=None,
        tenure_id="arsenal_unlisted_caretaker_1",
        tenure_start_date=date(2024, 8, 26),
        tenure_start_source="unlisted_caretaker",
        start_ds08_revision_id="1000000002",
        is_caretaker=True,
        is_manager_change=True,
    )
    res = compute_cusum_rows(rows)
    assert [r["tenure_start_source"] for r in res] == ["ds08_appointment"] * 2 + ["unlisted_caretaker"]
    assert [r["start_ds08_revision_id"] for r in res] == ["1000000001"] * 2 + ["1000000002"]
    assert [r["is_caretaker"] for r in res] == [False, False, True]


def test_break_near_manager_change_needs_a_ds08_date():
    # break at match 2 (c_pos = 5.0), 14 days after the tenure start
    near = [_row(1, date(2024, 8, 17), 2, 0.2), _row(2, date(2024, 8, 24), 4, 0.2)]
    for r in near:
        r["tenure_start_date"] = date(2024, 8, 10)
    assert compute_cusum_rows(near)[1]["break_near_manager_change"] is True

    # spell_start tenure: no DS-08 date, so the same break is not linked to a manager change (REQ-05)
    spell = [
        _row(1, date(2024, 8, 17), 2, 0.2, tenure_start_date=None, tenure_start_source="spell_start", start_ds08_revision_id=None),
        _row(2, date(2024, 8, 24), 4, 0.2, tenure_start_date=None, tenure_start_source="spell_start", start_ds08_revision_id=None),
    ]
    res = compute_cusum_rows(spell)
    assert res[1]["is_break_up"] is True
    assert res[1]["break_near_manager_change"] is False
