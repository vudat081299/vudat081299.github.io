import numpy as np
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
    assert v["DQ-109"] == 1          # WeekDay 'Sat' on Sunday 2020-07-26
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


def _xg_league(rng, seasons=("2019-20", "2020-21"), n=200):
    rows = []
    for s in seasons:
        sot = rng.poisson(4.5, size=(n, 2))
        goals = rng.binomial(sot, 0.3)
        xg = np.round(0.3 * sot + rng.normal(0, 0.3, size=(n, 2)).clip(-0.5, 0.5) + 0.2, 2)
        rows.append(pd.DataFrame({"season_id": s, "home_goals": goals[:, 0], "away_goals": goals[:, 1],
                                  "home_sot": sot[:, 0], "away_sot": sot[:, 1],
                                  "xg_home": xg[:, 0], "xg_away": xg[:, 1]}))
    return pd.concat(rows, ignore_index=True)


def test_xg_plausibility_quarantines_a_shuffled_season():
    rng = np.random.default_rng(11)
    f = _xg_league(rng)
    m = f.season_id == "2020-21"                                   # pair xG with other matches of the season
    f.loc[m, ["xg_home", "xg_away"]] = f.loc[m, ["xg_home", "xg_away"]].sample(frac=1, random_state=1).to_numpy()
    chk = quality.xg_season_check(f).set_index("season_id")
    assert chk.loc["2019-20", "r_xg_goals"] >= 0.3 and chk.loc["2019-20", "r_xg_sot"] >= 0.3
    assert chk.loc["2019-20", "usable"] and not chk.loc["2020-21", "plausible"]
    assert quality.xg_usable_seasons(quality.xg_season_check(f)) == ["2019-20"]
    rule = next(r for r in quality.RULES if r.id == "DQ-301")
    assert rule.severity == "quarantine" and rule.violations(f).sum() == m.sum()


def test_xg_needs_coverage_to_be_usable():
    rng = np.random.default_rng(12)
    f = _xg_league(rng, seasons=("2018-19",))
    f.loc[f.index[:120], ["xg_home", "xg_away"]] = np.nan          # 40 % of the season has xG
    chk = quality.xg_season_check(f).iloc[0]
    assert chk.plausible and not chk.usable


def test_quarantine_does_not_block(mini_fact):
    summary, _ = quality.run_rules(mini_fact)
    assert "DQ-301" not in set(quality.blocking(summary).rule_id)


def test_referee_variants():
    f = pd.DataFrame({"referee": ["Ref Alpha", "Ref Alphe", "Ref Bravo", "Ref Bravo"]})
    v = quality.referee_name_variants(f)
    assert len(v) == 1 and set(v.iloc[0, :2]) == {"Ref Alpha", "Ref Alphe"}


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
