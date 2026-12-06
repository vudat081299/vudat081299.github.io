"""Unit and anti-leakage tests for BQ-3 chronological resetting CUSUM."""
from __future__ import annotations

from datetime import date

from pipelines.analytics.bq3_cusum import compute_cusum_rows


def _sample_rows() -> list[dict]:
    return [
        {
            "team_id": "arsenal",
            "team_name_canonical": "Arsenal",
            "season_id": "2024-25",
            "match_id": "2024-25_arsenal_wolves",
            "match_date": date(2024, 8, 17),
            "kickoff_ts": "2024-08-17 15:00:00",
            "team_match_seq": 1,
            "manager_id": "mikel_arteta",
            "manager_name_canonical": "Mikel Arteta",
            "tenure_id": "arsenal_mikel_arteta_1",
            "tenure_start_date": date(2019, 12, 26),
            "is_manager_change": False,
            "goal_diff": 2,
            "shot_conversion": 0.20,
        },
        {
            "team_id": "arsenal",
            "team_name_canonical": "Arsenal",
            "season_id": "2024-25",
            "match_id": "2024-25_aston_villa_arsenal",
            "match_date": date(2024, 8, 24),
            "kickoff_ts": "2024-08-24 17:30:00",
            "team_match_seq": 2,
            "manager_id": "mikel_arteta",
            "manager_name_canonical": "Mikel Arteta",
            "tenure_id": "arsenal_mikel_arteta_1",
            "tenure_start_date": date(2019, 12, 26),
            "is_manager_change": False,
            "goal_diff": 4,
            "shot_conversion": 0.25,
        },
        {
            "team_id": "arsenal",
            "team_name_canonical": "Arsenal",
            "season_id": "2024-25",
            "match_id": "2024-25_arsenal_brighton",
            "match_date": date(2024, 8, 31),
            "kickoff_ts": "2024-08-31 12:30:00",
            "team_match_seq": 3,
            "manager_id": "mikel_arteta",
            "manager_name_canonical": "Mikel Arteta",
            "tenure_id": "arsenal_mikel_arteta_1",
            "tenure_start_date": date(2019, 12, 26),
            "is_manager_change": False,
            "goal_diff": -3,
            "shot_conversion": 0.00,
        },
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


def test_cusum_anti_leakage_future_mutation():
    base_rows = _sample_rows()
    mutated_rows = _sample_rows()
    mutated_rows[2]["goal_diff"] = 10
    mutated_rows[2]["shot_conversion"] = 0.90

    res_base = compute_cusum_rows(base_rows)
    res_mut = compute_cusum_rows(mutated_rows)
    assert res_base[:2] == res_mut[:2]
