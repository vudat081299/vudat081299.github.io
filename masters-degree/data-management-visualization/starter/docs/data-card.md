# Data card

## DS-01 · Zenodo match CSV

- Record: https://zenodo.org/records/22055597, "Comprehensive English Premier League Match Dataset (2000-2026)", v1.1.0.
- Licence: CC BY-NC 4.0. Cite the record; non-commercial use only; do not commit the file.
- File: `EPL_Match_Data_2000_2026.csv`, 4,514,376 bytes,
  SHA-256 `ad2fd638047e4c7fe4a46ff19e9ac8d841096acbb6d7e412336fec30996b79b3` (pinned in `zenodo_matches.py`).
- Shape: 9,880 rows x 85 columns (the record text says 65), 26 seasons x 380 matches, 2000-01..2025-26.
- Read `Season` as text ('0001' .. '2526'); it becomes `season_id` 'YYYY-YY'.
- Columns used: date parts, Time, Round, teams, goals (full and half time), Result, Attendance, Referee,
  shots, shots on target, fouls, corners, yellow and red cards, XGHome/XGAway, HomeManager/AwayManager,
  IsDerby, VAR.
- `XGHome`/`XGAway`: empty before 2018-19, 197 of 380 matches in 2018-19, every match from 2019-20. From
  2019-20 the values do not belong to their match (DQ-301): unusable; report it to the dataset author.
- Columns dropped in silver: `Season*`/`Qualification*` (end-of-season table, leaks the future),
  trophies, form strings, 20 cup columns.
- Not in the file (although some planning documents name them): football-data names (FTHG, HS, HY, xGH),
  `HomeAdvantageIndex`, `ManagerStartDate`, VAR incident counts. `VAR` is a Yes/No flag per match.

## DS-02 · Wikipedia season articles, section "Managerial changes"

- One article per season: "YYYY–YY FA Premier League" up to 2006-07, "YYYY–YY Premier League" after.
- Licence: CC BY-SA 4.0. Cite the article and the revision id kept in `data/bronze/manifest_wiki.csv` and in the
  `revision_id` column of `bronze.wiki_manager_coverage` (the page text each run parsed).
  Raw HTML stays in `data/cache/` (not committed).
- Fetched with `/wiki/` pages, one request every 2 s, User-Agent naming the project type.

## Crowd calendar (used instead of Attendance)

| Date | Event | Source |
|---|---|---|
| 2020-03-13 | league suspended | Wikipedia "2019–20 Premier League" |
| 2020-06-17 | restart behind closed doors (2 matches), full round 19-22 June | same article |
| 2020-12-02 | end of second lockdown: outdoor elite sport up to 4,000 (tier 1) or 2,000 (tier 2), 50 % cap, none in tier 3 | gov.uk press release, 23 Nov 2020; Wikipedia "2020–21 Premier League" |
| 2021-01-04 | third national lockdown: behind closed doors again | Wikipedia "2020–21 Premier League" |
| 2021-05-17 | up to 10,000 or 25 % of capacity; rounds 37 (18-19 May) and 38 (23 May) with home fans | same article |

`crowd_regime`: `closed_doors` 2020-06-17..2021-05-23 except the two `capped` windows
(2020-12-02..2021-01-03 and 2021-05-17..2021-05-23). A capped date only means crowds were allowed in some
places; whether a given match had fans is not known from the date.

## VAR

Used in every Premier League match from 2019-20 (Wikipedia "2019–20 Premier League"). In the file `VAR` is
"Yes" for every match from 2019-20 and "No" before.
