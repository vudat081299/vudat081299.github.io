"""Write samples/zenodo_mini.csv: a SELF-MADE mini league in the Zenodo column layout (no real rows).

    python samples/make_samples.py

4 invented teams, double round robin, two seasons (2019-20 and 2020-21), 12 matches each.
Dates are chosen to cross the COVID calendar: matches before the March 2020 suspension, after the
17 June 2020 restart, in the December 2020 capped window and on 23 May 2021.
Planted problems (the tests expect exactly these):
- row 2:  home shots on target (9) > home shots (7)                      -> DQ-101
- row 9:  attendance 30,000 on 2020-06-20, behind closed doors           -> DQ-104
- row 10: kickoff written '17:30:'                                       -> DQ-108
- row 11: WeekDay 'Sat' on Sunday 2020-07-26                             -> DQ-109
- managers change at the first match of the calendar year (Zenodo pattern, DQ-201 context)
"""
from __future__ import annotations

import csv
import datetime as dt
from pathlib import Path

TEAMS = ["Alpha", "Bravo", "Charlie", "Delta"]
FIXTURES = [(0, 1), (2, 3), (0, 2), (1, 3), (0, 3), (1, 2), (1, 0), (3, 2), (2, 0), (3, 1), (3, 0), (2, 1)]
DATES = {
    "1920": ["2019-08-10", "2019-08-10", "2019-09-14", "2019-09-14", "2019-12-07", "2019-12-07",
             "2020-01-11", "2020-01-11", "2020-03-07", "2020-06-20", "2020-07-04", "2020-07-26"],
    "2021": ["2020-09-12", "2020-09-12", "2020-10-17", "2020-10-17", "2020-12-05", "2020-12-05",
             "2021-01-16", "2021-01-16", "2021-03-13", "2021-04-10", "2021-05-23", "2021-05-23"],
}
def weekday(season: str, i: int, d: str) -> str:
    if season == "1920" and i == 11:
        return "Sat"                                            # planted DQ-109 (2020-07-26 is a Sunday)
    return dt.date.fromisoformat(d).strftime("%a")


SCORES = [(2, 1), (0, 0), (3, 1), (1, 2), (1, 1), (2, 0), (0, 1), (4, 2), (1, 0), (2, 2), (0, 3), (1, 1)]
FIELDS = ["Season", "Year", "Month", "Day", "WeekDay", "Time", "Round", "HomeTeam", "AwayTeam", "HomeGoal",
          "AwayGoal", "Result", "HomeGoal-HalfTime", "AwayGoal-HalfTime", "Result-HalfTime", "Attendance",
          "Referee", "HomeShot", "AwayShot", "HomeOnTargetShot", "AwayOnTargetShot", "HomeFoul", "AwayFoul",
          "HomeCorner", "AwayCorner", "HomeYellow", "AwayYellow", "HomeRed", "AwayRed", "XGHome", "XGAway",
          "SeasonPosHome", "HomeManager", "AwayManager", "IsDerby", "VAR"]


def manager(team: str, date: str) -> str:
    return f"Coach {team[0]}{'2' if date[5:7] in ('01', '02', '03', '04', '05', '06', '07') else '1'}"


def rows() -> list[dict]:
    out = []
    for season, dates in DATES.items():
        for i, ((h, a), d, (hg, ag)) in enumerate(zip(FIXTURES, dates, SCORES)):
            y, m, dd = d.split("-")
            restricted = "2020-06-17" <= d <= "2021-05-23"
            att = 0 if restricted else 20000 + 1000 * i
            if season == "1920" and i == 9:
                att = 30000                                      # planted DQ-104
            if season == "2021" and d in ("2020-12-05", "2021-05-23"):
                att = 2000                                       # capped crowd
            hs, as_ = 10 + i % 5, 8 + i % 4
            hst, ast = 4 + i % 3, 3 + i % 2
            if season == "1920" and i == 2:
                hs, hst = 7, 9                                   # planted DQ-101
            out.append({
                "Season": season, "Year": int(y), "Month": int(m), "Day": int(dd), "WeekDay": weekday(season, i, d),
                "Time": "17:30:" if (season == "1920" and i == 10) else "15:00", "Round": float(i // 2 + 1),
                "HomeTeam": TEAMS[h], "AwayTeam": TEAMS[a], "HomeGoal": hg, "AwayGoal": ag,
                "Result": "H" if hg > ag else "A" if hg < ag else "D",
                "HomeGoal-HalfTime": float(min(hg, 1)), "AwayGoal-HalfTime": float(min(ag, 1)),
                "Result-HalfTime": "H" if min(hg, 1) > min(ag, 1) else "A" if min(hg, 1) < min(ag, 1) else "D",
                "Attendance": float(att), "Referee": f"Ref {'ABC'[i % 3]}",
                "HomeShot": float(hs), "AwayShot": float(as_), "HomeOnTargetShot": float(hst),
                "AwayOnTargetShot": float(ast), "HomeFoul": float(9 + i % 4), "AwayFoul": float(10 + i % 3),
                "HomeCorner": float(4 + i % 3), "AwayCorner": float(3 + i % 4), "HomeYellow": float(i % 3),
                "AwayYellow": float(1 + i % 2), "HomeRed": 0.0, "AwayRed": float(1 if i == 5 else 0),
                "XGHome": round(0.8 + 0.1 * i, 2), "XGAway": round(1.1 - 0.05 * i, 2), "SeasonPosHome": 1.0,
                "HomeManager": manager(TEAMS[h], d), "AwayManager": manager(TEAMS[a], d),
                "IsDerby": "No", "VAR": "Yes",
            })
    return out


if __name__ == "__main__":
    dest = Path(__file__).with_name("zenodo_mini.csv")
    with dest.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows())
    print(f"{dest.name}: {len(rows())} rows")
