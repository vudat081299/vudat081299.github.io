"""BQ-3 · When did a team's form shift structurally, and does that line up with a manager change?

    python -m pipelines.analytics.cusum

Method (Params locked in README.md, "Locked analysis plan"):
- Signal per team match: goal difference (all 26 seasons); xG difference only on the seasons whose xG
  passes DQ-301 (plausible and complete). On the Zenodo file no season passes, so xGD is skipped.
- Phase I baseline, no peeking at the season being monitored:
  mu0 = the team's mean signal in the PREVIOUS Premier League season (needs >= min_prev values);
  otherwise (promoted team, first season of the data) mu0 = mean of its first n_first matches and
  monitoring starts at match n_first + 1.
  sigma0 = pooled within-team SD of the signal in the previous season (>= min_prev values); only when the
  previous season is missing (first season of the data): the first n_first rounds, and then every team
  of that season is on the first_n rule, so monitoring starts after those rounds.
- Two-sided tabular CUSUM on z = (x - mu0) / sigma0 with reference k = 0.5 (tuned to a 1-sigma shift):
  C+ = max(0, C+ + z - k), C- = max(0, C- - z - k); alarm when C > h; both sides reset to 0 after an alarm.
- h chosen so the in-control ARL0 (i.i.d. N(0,1)) is 200 matches, by simulation + bisection.
- Change point = the match after the last time the alarming side was 0 (Montgomery, Introduction to
  Statistical Quality Control, sec. 9.1).
- Manager changes: Wikipedia in-season departures (silver.manager_events). "Coincides" = a change point within
  +/- window matches of the first match without the outgoing manager. Base rate: the same team-seasons with
  the event moved to a random match (permutation, n_perm draws) -> p-value. This is association, not cause.
Dagster later: asset `gold_team_cusum` (Python; dbt can prepare the signal table).
"""
from __future__ import annotations

import sys
from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd

from pipelines.common import io, paths
from pipelines.reporting.style import BLUE, GRAY, INK, ORANGE
from pipelines.transform import quality


@dataclass(frozen=True)
class Params:
    k: float = 0.5               # reference value, in sigma units (half the shift to detect)
    arl0: float = 200.0          # in-control average run length, in matches
    n_first: int = 10            # Phase I matches when no previous season exists
    min_prev: int = 30           # previous-season values needed to use it as baseline
    window: int = 3              # +/- matches around a manager change counted as "coincides"
    n_perm: int = 5000           # permutation draws for the base rate
    arl_runs: int = 10000        # simulated runs per h in the ARL search
    seed: int = 20260103


SIGNALS = ("gd", "xgd")
XG_SIGNALS = {"xgd"}                          # analysed only on seasons from quality.xg_usable_seasons (DQ-301)


def cusum_path(z: np.ndarray, k: float, h: float) -> pd.DataFrame:
    """Tabular two-sided CUSUM with reset after alarm. Row t: C+, C-, alarm side, change point (1-based)."""
    cp = cm = 0.0
    last0_p = last0_m = 0            # last index (1-based, 0 = before start) where C was 0
    rows = []
    for t, x in enumerate(z, start=1):
        cp = max(0.0, cp + x - k)
        cm = max(0.0, cm - x - k)
        alarm, change = "", pd.NA
        if cp > h or cm > h:
            alarm = "up" if cp >= cm else "down"
            change = (last0_p if alarm == "up" else last0_m) + 1
        rows.append((t, cp, cm, alarm, change))
        if alarm:
            cp = cm = 0.0
            last0_p = last0_m = t
        else:
            last0_p = t if cp == 0 else last0_p
            last0_m = t if cm == 0 else last0_m
    return pd.DataFrame(rows, columns=["step", "c_plus", "c_minus", "alarm", "change_step"])


def arl_two_sided(h: float, k: float, runs: int, seed: int, cap: int = 20000) -> float:
    rng = np.random.default_rng(seed)
    cp = np.zeros(runs)
    cm = np.zeros(runs)
    rl = np.full(runs, cap, dtype=float)
    alive = np.ones(runs, dtype=bool)
    t = 0
    while alive.any() and t < cap:
        t += 1
        x = rng.standard_normal(alive.sum())
        cp[alive] = np.maximum(0, cp[alive] + x - k)
        cm[alive] = np.maximum(0, cm[alive] - x - k)
        hit = alive & ((cp > h) | (cm > h))
        rl[hit] = t
        alive &= ~hit
    return float(rl.mean())


def false_alarm_share(h: float, k: float, n: int, runs: int, seed: int) -> float:
    """P(at least one alarm in n i.i.d. N(0, 1) matches): the in-control alarm rate of one team-season."""
    rng = np.random.default_rng(seed)
    z = rng.standard_normal((runs, n))
    cp = np.zeros(runs)
    cm = np.zeros(runs)
    hit = np.zeros(runs, dtype=bool)
    for t in range(n):
        cp = np.maximum(0, cp + z[:, t] - k)
        cm = np.maximum(0, cm - z[:, t] - k)
        hit |= (cp > h) | (cm > h)
    return float(hit.mean())


def choose_h(params: Params = Params(), lo: float = 2.0, hi: float = 8.0, tol: float = 0.01) -> tuple[float, float]:
    """Bisection on h so that the simulated two-sided ARL0 equals params.arl0 (same seed every step)."""
    while hi - lo > tol:
        mid = (lo + hi) / 2
        if arl_two_sided(mid, params.k, params.arl_runs, params.seed) < params.arl0:
            lo = mid
        else:
            hi = mid
    h = round((lo + hi) / 2, 3)
    return h, arl_two_sided(h, params.k, params.arl_runs, params.seed + 1)


def _prev_season(sid: str) -> str:
    y = int(sid[:4]) - 1
    return f"{y}-{(y + 1) % 100:02d}"


def baselines(tm: pd.DataFrame, signal: str, params: Params = Params()) -> pd.DataFrame:
    """One row per team-season: mu0, sigma0, rule, monitor_from. Uses only matches before monitoring starts."""
    rows = []
    tm = tm.assign(**{signal: tm[signal].astype(float)})           # nullable Int64/Float64 -> float with NaN
    by_ts = {k: g.sort_values("team_match_no") for k, g in tm.groupby(["season_id", "team"])}
    sd_prev = {}
    for s in sorted(tm.season_id.unique()):
        p = tm[tm.season_id == _prev_season(s)].dropna(subset=[signal])
        if len(p) >= params.min_prev:
            sd_prev[s] = float(np.sqrt(p.groupby("team")[signal].var(ddof=1).mean()))
        else:            # no previous season: every team of s is on first_n, so these rounds are not monitored
            early = tm[(tm.season_id == s) & (tm.team_match_no <= params.n_first)].dropna(subset=[signal])
            sd_prev[s] = float(np.sqrt(early.groupby("team")[signal].var(ddof=1).mean()))
    for (s, team), g in by_ts.items():
        prev = by_ts.get((_prev_season(s), team))
        prev_vals = prev[signal].dropna() if prev is not None else pd.Series(dtype=float)
        if len(prev_vals) >= params.min_prev:
            mu0, rule, start = float(prev_vals.mean()), "previous_season", 1
        else:
            mu0 = float(g[g.team_match_no <= params.n_first][signal].mean())
            rule, start = "first_n", params.n_first + 1
        rows.append({"season_id": s, "team": team, "signal": signal, "mu0": mu0, "sigma0": sd_prev[s],
                     "baseline_rule": rule, "monitor_from": start})
    return pd.DataFrame(rows)


def run_cusum(tm: pd.DataFrame, base: pd.DataFrame, h: float, k: float) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(path: one row per monitored team match, alarms: one row per alarm)."""
    paths_, alarms = [], []
    for b in base.itertuples(index=False):
        g = tm[(tm.season_id == b.season_id) & (tm.team == b.team) & (tm.team_match_no >= b.monitor_from)] \
            .sort_values("team_match_no")
        z = ((g[b.signal].astype(float) - b.mu0) / b.sigma0).to_numpy()
        p = cusum_path(z, k, h)
        p["team_match_no"] = g.team_match_no.to_numpy()
        p["match_date"] = g.match_date.to_numpy()
        p["x"] = g[b.signal].astype(float).to_numpy()
        p["z"] = z
        p = p.assign(season_id=b.season_id, team=b.team, signal=b.signal)
        paths_.append(p)
        a = p[p.alarm != ""].copy()
        if len(a):
            a["change_match_no"] = [int(p.team_match_no.iloc[int(c) - 1]) for c in a.change_step]
            a["change_date"] = [p.match_date.iloc[int(c) - 1] for c in a.change_step]
            alarms.append(a.rename(columns={"team_match_no": "alarm_match_no", "match_date": "alarm_date"})
                          [["season_id", "team", "signal", "alarm", "alarm_match_no", "alarm_date",
                            "change_match_no", "change_date"]])
    path = pd.concat(paths_, ignore_index=True)
    al = pd.concat(alarms, ignore_index=True) if alarms else pd.DataFrame()
    return path, al


def compare_with_managers(events: pd.DataFrame, alarms: pd.DataFrame, base: pd.DataFrame,
                          params: Params = Params()) -> tuple[pd.DataFrame, dict]:
    """Each in-season permanent departure vs the change points of the same team-season."""
    ev = events[events.in_season & events.permanent_departure & events.event_match_no.notna()]
    ev = ev.merge(base[["season_id", "team", "monitor_from"]], on=["season_id", "team"])
    ev = ev[ev.event_match_no >= ev.monitor_from].copy()
    # several departures of one team in the same window would be double counted: keep the first per team-season
    ev = ev.sort_values("event_match_no").drop_duplicates(["season_id", "team"]).reset_index(drop=True)
    cps = {key: g.change_match_no.to_numpy() for key, g in alarms.groupby(["season_id", "team"])} if len(alarms) else {}
    dirs = {key: g.alarm.to_numpy() for key, g in alarms.groupby(["season_id", "team"])} if len(alarms) else {}

    def hit(key, e):
        c = cps.get(key, np.array([]))
        return bool((np.abs(c - e) <= params.window).any())

    rows = []
    for r in ev.itertuples(index=False):
        key = (r.season_id, r.team)
        c, d = cps.get(key, np.array([])), dirs.get(key, np.array([]))
        near = np.abs(c - r.event_match_no) <= params.window
        rows.append({"season_id": r.season_id, "team": r.team, "vacancy_date": r.vacancy_date,
                     "event_match_no": int(r.event_match_no), "monitor_from": int(r.monitor_from),
                     "change_points": ",".join(map(str, c)), "coincides": bool(near.any()),
                     "down_before": bool(((c <= r.event_match_no) & (c >= r.event_match_no - params.window)
                                          & (d == "down")).any()),
                     "up_after": bool(((c >= r.event_match_no) & (c <= r.event_match_no + params.window)
                                       & (d == "up")).any()),
                     "nearest_distance": int(np.min(np.abs(c - r.event_match_no))) if len(c) else pd.NA})
    out = pd.DataFrame(rows)
    rng = np.random.default_rng(params.seed)
    null = np.zeros(params.n_perm)
    for r in out.itertuples(index=False):
        e_star = rng.integers(r.monitor_from, 39, size=params.n_perm)        # matches monitor_from..38
        c = cps.get((r.season_id, r.team), np.array([]))
        if len(c):
            null += (np.abs(e_star[:, None] - c[None, :]) <= params.window).any(axis=1)
    n = len(out)
    obs = int(out.coincides.sum()) if n else 0
    null_share = null / max(n, 1)
    info = {"events": n, "coincide": obs, "coincide_share": obs / n if n else np.nan,
            "null_mean_share": float(null_share.mean()), "null_p95_share": float(np.quantile(null_share, 0.95)),
            "p_value": float((1 + (null >= obs).sum()) / (params.n_perm + 1)),
            "down_before": int(out.down_before.sum()) if n else 0, "up_after": int(out.up_after.sum()) if n else 0}
    return out, info


def mark_manager_changes(alarms: pd.DataFrame, cmp: pd.DataFrame, window: int) -> pd.DataFrame:
    """alarms + manager_event_match_no: the departure (a row of cmp) whose match is within +/- window of the
    alarm's change point, else NA; near_manager_change says which alarms make a departure count as "coincides"."""
    if alarms.empty:
        return alarms.assign(manager_event_match_no=pd.Series(dtype="Int64"), near_manager_change=pd.Series(dtype=bool))
    ev = cmp[["season_id", "team", "event_match_no"]] if len(cmp) else pd.DataFrame(
        columns=["season_id", "team", "event_match_no"])
    m = alarms.reset_index().merge(ev, on=["season_id", "team"], how="left")
    m = m[(m.change_match_no - m.event_match_no).abs() <= window]
    near = m.groupby("index").event_match_no.min()
    out = alarms.copy()
    out["manager_event_match_no"] = near.reindex(out.index).astype("Int64")
    out["near_manager_change"] = out.manager_event_match_no.notna()
    return out


def shuffle_alarm_rate(tm: pd.DataFrame, base: pd.DataFrame, h: float, k: float, seed: int) -> float:
    """Share of team-seasons with >= 1 alarm after shuffling match order within each team-season
    (same values, no time structure): the alarm rate expected without structural change."""
    rng = np.random.default_rng(seed)
    hits = 0
    for b in base.itertuples(index=False):
        g = tm[(tm.season_id == b.season_id) & (tm.team == b.team) & (tm.team_match_no >= b.monitor_from)]
        z = ((g[b.signal].astype(float).to_numpy() - b.mu0) / b.sigma0)
        z = rng.permutation(z)
        hits += (cusum_path(z, k, h).alarm != "").any()
    return hits / len(base)


def run(tm: pd.DataFrame, events: pd.DataFrame, params: Params = Params()):
    h, arl_check = choose_h(params)
    usable = quality.xg_usable_seasons(quality.xg_season_check_tm(tm))    # DQ-301: column-level quarantine
    paths_, alarms_, cmp_, infos = [], [], [], []
    for signal in SIGNALS:
        data = tm[tm.season_id.isin(usable)] if signal in XG_SIGNALS else tm
        if data.empty:                          # no season with valid xG: the xG signal is skipped
            continue
        base = baselines(data, signal, params)
        path, alarms = run_cusum(data, base, h, params.k)
        cmp, info = compare_with_managers(events, alarms, base, params)
        alarms = mark_manager_changes(alarms, cmp, params.window)
        ts_alarm = alarms[["season_id", "team"]].drop_duplicates() if len(alarms) else alarms
        infos.append({"signal": signal, "h": h, "arl0_check": arl_check, "team_seasons": len(base),
                      "baseline_previous_season": int((base.baseline_rule == "previous_season").sum()),
                      "baseline_first_n": int((base.baseline_rule == "first_n").sum()),
                      "alarms": len(alarms), "alarms_down": int((alarms.alarm == "down").sum()) if len(alarms) else 0,
                      "alarms_up": int((alarms.alarm == "up").sum()) if len(alarms) else 0,
                      "team_seasons_with_alarm": len(ts_alarm),
                      "share_with_alarm": len(ts_alarm) / len(base),
                      "share_with_alarm_shuffled": shuffle_alarm_rate(data, base, h, params.k, params.seed),
                      "false_alarm_38": false_alarm_share(h, params.k, 38, params.arl_runs, params.seed + 2),
                      "false_alarm_28": false_alarm_share(h, params.k, 38 - params.n_first, params.arl_runs,
                                                          params.seed + 3),
                      **{f"mgr_{k_}": v for k_, v in info.items()}})
        paths_.append(path)
        alarms_.append(alarms)
        cmp_.append(cmp.assign(signal=signal))
    return (pd.concat(paths_, ignore_index=True), pd.concat(alarms_, ignore_index=True),
            pd.concat(cmp_, ignore_index=True), pd.DataFrame(infos))

# ---------------------------------------------------------------- figures
# Registered in BQS (`figures="figures"`); pipelines/reporting/figures.py draws each {png name: draw(ax)} it returns.


def draw_cusum(path: pd.DataFrame, cmp: pd.DataFrame, h: float, ax) -> None:
    hit = cmp[(cmp.signal == "gd") & cmp.coincides]
    row = hit.iloc[0] if len(hit) else cmp[cmp.signal == "gd"].iloc[0]
    p = path[(path.signal == "gd") & (path.season_id == row.season_id) & (path.team == row.team)]
    ax.plot(p.team_match_no, p.c_plus, color=BLUE, label="C+ (form up)")
    ax.plot(p.team_match_no, -p.c_minus, color=ORANGE, label="−C− (form down)")
    ax.axhline(h, color=GRAY, lw=1, ls="--")
    ax.axhline(-h, color=GRAY, lw=1, ls="--")
    ax.axvline(row.event_match_no, color=INK, lw=1)
    ax.annotate("manager change", (row.event_match_no, h), xytext=(4, -10), textcoords="offset points", fontsize=8)
    ax.set_xlabel("team match number")
    ax.set_ylabel("CUSUM (σ units)")
    ax.set_title("BQ-3 · CUSUM on goal difference, one team-season", loc="left")
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=2)


def figures(fact: pd.DataFrame) -> dict:
    return {"bq3_cusum_example.png": lambda ax: draw_cusum(io.read("gold", "bq3_cusum_path"),
                                                           io.read("gold", "bq3_manager_vs_change"),
                                                           float(io.read("gold", "bq3_summary").h.iloc[0]), ax)}


def main(argv: list[str] | None = None):
    tm = io.read("silver", "fact_team_match")
    events = io.read("silver", "manager_events")
    path, alarms, cmp, info = run(tm, events)
    io.write(path, "gold", "bq3_cusum_path")
    io.write(alarms, "gold", "bq3_alarms")
    io.write(cmp, "gold", "bq3_manager_vs_change")
    io.write(info, "gold", "bq3_summary")
    out = paths.results()
    alarms.to_csv(out / "bq3_alarms.csv", index=False)
    cmp.to_csv(out / "bq3_manager_vs_change.csv", index=False)
    info.to_csv(out / "bq3_summary.csv", index=False)
    print(info.T.to_string())
    print("params:", asdict(Params()))
    return path, alarms, cmp, info


if __name__ == "__main__":
    main(sys.argv[1:])
