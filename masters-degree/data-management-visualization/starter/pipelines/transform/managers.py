"""Manager changes on the match timeline, and the cross-check Wikipedia vs Zenodo (DQ-201).

    python -m pipelines.transform.managers

build_manager_events(): each Wikipedia change -> the team's match number where it takes effect.
  in_season       the team played a league match before the vacancy and another after it
  event_match_no  first team match strictly AFTER the vacancy date (first match without the outgoing manager)
  appoint_match_no first team match on or after the appointment date
zenodo_manager_changes(): match where the Zenodo manager name differs from the team's previous match.
cross_check(): a Wikipedia in-season event is "found in Zenodo" when Zenodo shows a change for the same
  team-season whose first match falls in [vacancy - 3 days, appointment + 21 days].
dbt later: models/silver/dim_manager_event.sql + a singular test for DQ-201.
"""
from __future__ import annotations

import re
import sys
import unicodedata

import pandas as pd

from pipelines.common import io

MATCH_WINDOW_BEFORE_D = 3
MATCH_WINDOW_AFTER_D = 21


def _surname(name) -> str:
    s = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\(.*?\)", "", s).strip()
    return s.split()[-1] if s else ""


def build_manager_events(changes: pd.DataFrame, team_match: pd.DataFrame) -> pd.DataFrame:
    tm = team_match[["season_id", "team", "team_match_no", "match_date"]]
    span = tm.groupby(["season_id", "team"]).match_date.agg(first_match="min", last_match="max").reset_index()
    ev = changes.dropna(subset=["team"]).merge(span, on=["season_id", "team"], how="left")
    ev["in_season"] = (ev.vacancy_date >= ev.first_match) & (ev.vacancy_date < ev.last_match)
    ev["event_match_no"] = pd.NA
    ev["appoint_match_no"] = pd.NA
    for i, r in ev[ev.in_season].iterrows():
        g = tm[(tm.season_id == r.season_id) & (tm.team == r.team)]
        after = g[g.match_date > r.vacancy_date]
        ev.at[i, "event_match_no"] = int(after.team_match_no.min())
        if pd.notna(r.appointment_date):
            ap = g[g.match_date >= r.appointment_date]
            ev.at[i, "appoint_match_no"] = int(ap.team_match_no.min()) if len(ap) else pd.NA
    ev["event_match_no"] = ev.event_match_no.astype("Int64")
    ev["appoint_match_no"] = ev.appoint_match_no.astype("Int64")
    # A "permanent departure": the outgoing manager was not himself a caretaker/interim.
    ev["permanent_departure"] = ~ev.outgoing_interim
    return ev.reset_index(drop=True)


def zenodo_manager_changes(team_match: pd.DataFrame) -> pd.DataFrame:
    tm = team_match.sort_values(["season_id", "team", "team_match_no"])
    prev = tm.groupby(["season_id", "team"]).manager_src.shift()
    ch = tm[prev.notna() & (tm.manager_src != prev)].copy()
    ch["previous_manager_src"] = prev[ch.index]
    prev_date = tm.groupby(["season_id", "team"]).match_date.shift()[ch.index]
    ch["at_new_year"] = prev_date.dt.year < ch.match_date.dt.year     # first match of a new calendar year
    return ch[["season_id", "team", "team_match_no", "match_date", "previous_manager_src", "manager_src",
               "at_new_year"]] \
        .rename(columns={"team_match_no": "first_match_no", "match_date": "first_match_date"}).reset_index(drop=True)


def cross_check(events: pd.DataFrame, zchanges: pd.DataFrame, team_match: pd.DataFrame
                ) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(per_event, per_season). per_season columns are counts; rates are computed by the reader."""
    ev = events[events.in_season].copy()
    ev["found_in_zenodo"], ev["zenodo_name_agrees"] = False, pd.NA
    z_used = set()
    for i, r in ev.iterrows():
        lo = r.vacancy_date - pd.Timedelta(days=MATCH_WINDOW_BEFORE_D)
        hi = (r.appointment_date if pd.notna(r.appointment_date) else r.vacancy_date) \
            + pd.Timedelta(days=MATCH_WINDOW_AFTER_D)
        z = zchanges[(zchanges.season_id == r.season_id) & (zchanges.team == r.team)
                     & zchanges.first_match_date.between(lo, hi)]
        if len(z):
            ev.at[i, "found_in_zenodo"] = True
            ev.at[i, "zenodo_name_agrees"] = _surname(z.iloc[0].manager_src) == _surname(r.incoming)
            z_used.update(z.index)
    zc = zchanges.assign(found_in_wikipedia=zchanges.index.isin(z_used))
    seasons = sorted(team_match.season_id.unique())
    teamseasons = team_match[["season_id", "team"]].drop_duplicates()
    w_ts = ev[["season_id", "team"]].drop_duplicates().assign(w=True)
    z_ts = zc[["season_id", "team"]].drop_duplicates().assign(z=True)
    ts = teamseasons.merge(w_ts, how="left").merge(z_ts, how="left").fillna({"w": False, "z": False})
    rows = []
    for s in seasons:
        e, z, t = ev[ev.season_id == s], zc[zc.season_id == s], ts[ts.season_id == s]
        rows.append({
            "season_id": s,
            "wiki_events_in_season": len(e),
            "wiki_events_found_in_zenodo": int(e.found_in_zenodo.sum()),
            "zenodo_changes": len(z),
            "zenodo_changes_confirmed": int(z.found_in_wikipedia.sum()),
            "zenodo_changes_at_new_year": int(z.at_new_year.sum()),
            "teams_changed_wiki": int(t.w.sum()),
            "teams_changed_zenodo": int(t.z.sum()),
            "teams_agree": int((t.w == t.z).sum()),
            "teams": len(t),
        })
    return ev.reset_index(drop=True), pd.DataFrame(rows)


def main(argv: list[str] | None = None):
    changes = io.read("bronze", "wiki_manager_changes")
    tm = io.read("silver", "fact_team_match")
    events = build_manager_events(changes, tm)
    z = zenodo_manager_changes(tm)
    per_event, per_season = cross_check(events, z, tm)
    io.write(events, "silver", "manager_events")
    io.write(z, "silver", "zenodo_manager_changes")
    io.write(per_season, "gold", "dq_manager_crosscheck")
    print(per_season.to_string(index=False))
    return events, z, per_event, per_season


if __name__ == "__main__":
    main(sys.argv[1:])
