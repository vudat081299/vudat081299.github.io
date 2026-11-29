import pandas as pd

from pipelines.transform import managers, quality


def counts(fact):
    summary, _ = quality.run_rules(fact)
    return summary.set_index("rule_id").violations


def test_planted_problems_are_found(mini_fact):
    v = counts(mini_fact)
    assert v["DQ-101"] == 1          # SOT > shots
    assert v["DQ-104"] == 1          # crowd recorded behind closed doors
    assert v["DQ-108"] == 1          # '17:30:'
    assert v["DQ-002"] == 24 and v["DQ-003"] == 24     # a 4-team mini league is not 380 matches: expected
    for rule in ("DQ-001", "DQ-004", "DQ-005", "DQ-006", "DQ-007", "DQ-008", "DQ-009", "DQ-010", "DQ-105"):
        assert v[rule] == 0, rule


def test_blocking_rules_catch_broken_rows(mini_fact):
    bad = mini_fact.copy()
    bad.loc[0, "result"] = "A"                                   # score says H
    bad = pd.concat([bad, bad.iloc[[1]]], ignore_index=True)     # duplicate match
    bad.loc[2, "home_fouls"] = -1
    v = counts(bad)
    assert v["DQ-005"] == 1 and v["DQ-001"] == 2 and v["DQ-006"] == 1
    summary, _ = quality.run_rules(bad)
    assert {"DQ-001", "DQ-005", "DQ-006"} <= set(quality.blocking(summary).rule_id)


def test_copied_attendance_rule():
    f = pd.DataFrame({"_row_in_file": [0, 1, 2, 3], "home_team": ["A", "B", "C", "C"],
                      "attendance_reported": pd.array([500, 500, 0, 0], dtype="Int64")})
    assert quality._copied_attendance(f).tolist() == [False, True, False, False]


def test_referee_variants():
    f = pd.DataFrame({"referee": ["Sam Smith", "Sam Smyth", "Kim Lee", "Kim Lee"]})
    v = quality.referee_name_variants(f)
    assert len(v) == 1 and set(v.iloc[0, :2]) == {"Sam Smith", "Sam Smyth"}


def test_zenodo_manager_changes_fall_on_new_year(mini_team_match):
    z = managers.zenodo_manager_changes(mini_team_match)
    assert len(z) == 8 and z.at_new_year.all()                  # 4 teams x 2 seasons, all on 1 January


def test_manager_events_and_cross_check(mini_team_match):
    changes = pd.DataFrame({
        "season_id": ["2019-20", "2019-20", "2020-21"],
        "team": ["Alpha", "Bravo", "Charlie"],
        "outgoing": ["X", "Y", "Z"], "incoming": ["Coach A2", "W", "V"],
        "vacancy_date": pd.to_datetime(["2020-01-05", "2019-07-01", "2020-11-01"]),
        "appointment_date": pd.to_datetime(["2020-01-08", "2019-07-10", "2020-11-03"]),
        "outgoing_interim": [False, False, False],
    })
    ev = managers.build_manager_events(changes, mini_team_match)
    assert ev.in_season.tolist() == [True, False, True]          # Bravo's change is pre-season
    alpha = mini_team_match[(mini_team_match.team == "Alpha") & (mini_team_match.season_id == "2019-20")]
    first_after = alpha[alpha.match_date > "2020-01-05"].team_match_no.min()
    assert ev.event_match_no[0] == first_after
    z = managers.zenodo_manager_changes(mini_team_match)
    per_event, per_season = managers.cross_check(ev, z, mini_team_match)
    assert per_event.found_in_zenodo.tolist() == [True, False]   # Jan change matches, November one does not
    assert per_event.zenodo_name_agrees.iloc[0]
    s = per_season.set_index("season_id")
    assert s.loc["2019-20", "zenodo_changes"] == 4 and s.loc["2019-20", "zenodo_changes_confirmed"] == 1
