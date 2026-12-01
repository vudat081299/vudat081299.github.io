# Sources

Three sources feed the pipeline. Licences and how to cite: `docs/licences.md`. Columns: `docs/data-dictionary.md`.
Values below come from the run `4eb91a702b32` (`results/run_meta.json`, `data/bronze/manifest*.csv`).

| Id | Source | Kind | Used for | Licence |
|---|---|---|---|---|
| DS-01 | Zenodo record 22055597, match CSV | downloaded file, pinned by SHA-256 | every BQ | CC BY-NC 4.0 |
| DS-02 | 26 Wikipedia season articles, section "Managerial changes" | cached HTML, revision id per page | BQ-3, DQ-201 | CC BY-SA 4.0 |
| REF-01 | Crowd calendar, `pipelines/common/calendar.py` | hand-made reference table in code | BQ-4, DQ-104, DQ-105 | own work; dates cite DS-02 and gov.uk |

## DS-01 · Zenodo match CSV

| Field | Value |
|---|---|
| Title | Comprehensive English Premier League Match Dataset (2000-2026) |
| Record | https://zenodo.org/records/22055597 |
| DOI (this version) | 10.5281/zenodo.22055597 |
| DOI (all versions) | 10.5281/zenodo.22050038, resolves to the newest version: do not cite it for this run |
| Version | 1.1.0, published 2026-08-22 |
| File | `EPL_Match_Data_2000_2026.csv` |
| Download URL | https://zenodo.org/api/records/22055597/files/EPL_Match_Data_2000_2026.csv/content |
| Size | 4,514,376 bytes |
| SHA-256 | `ad2fd638047e4c7fe4a46ff19e9ac8d841096acbb6d7e412336fec30996b79b3` |
| MD5 (published by Zenodo) | `73bb89760f0c21b0a0dd2c39f4f99aeb` |
| Shape | 9,880 rows x 85 columns, 26 seasons x 380 matches |
| Licence | CC BY-NC 4.0 |
| Upstream (per the record) | 11v11, FBref, Sky Sports, premierleague.com, StatMuse, Transfermarkt, ESPN |

- SHA-256 pinned in `pipelines/ingestion/zenodo_matches.py` (`PINNED_SHA256`); a different file stops the run.
- Checked: `sha256sum data/landing/DS-01/ingest_date=*/EPL_Match_Data_2000_2026.csv` gives the value above,
  and so does the `.sha256` file next to it.
- Every download or check appends a row to `data/bronze/manifest.csv` (url, bytes, sha256, pinned_match, run_id).
- Landing copy: `data/landing/DS-01/ingest_date=YYYY-MM-DD/`, byte for byte; the same bytes are not landed twice.
- The record's README says 65 columns and links DOI 10.5281/zenodo.22050039 (another record of the same
  dataset). The file has 85 columns; cite 22055597, the version this run used.
- Defects found in the file: `docs/dq-rules.md` (DQ rules), `docs/data-dictionary.md` (notes per column).

## DS-02 · Wikipedia season articles

- One English Wikipedia article per season, section "Managerial changes": team, outgoing manager, manner of
  departure, date of vacancy, position in table, incoming manager, date of appointment.
- Title: "YYYY–YY FA Premier League" up to 2006-07, "YYYY–YY Premier League" from 2007-08 (`article_title` in
  `pipelines/ingestion/wiki_managers.py`).
- Fetched from `/wiki/` pages, one request every 2 s, User-Agent naming the project type; HTML cached in
  `data/cache/wikipedia/`, never committed.
- Revision id: read from the page (`wgRevisionId`); kept in `data/bronze/manifest_wiki.csv` and in the
  `revision_id` column of `bronze.wiki_manager_coverage`. Both agree for every season in this run.
- Parsed: 278 rows in `bronze.wiki_manager_changes`, 26 of 26 seasons.
- The pages change when volunteers edit them: a new run may parse a newer revision. Compare revision ids in
  `manifest_wiki.csv` before comparing numbers (L-04).

Revisions parsed by run `4eb91a702b32` (fetched 2026-12-01; later runs in the manifest read the cache):

| Season | Article | URL | Revision id | Bytes |
|---|---|---|---|---|
| 2000-01 | 2000–01 FA Premier League | https://en.wikipedia.org/wiki/2000%E2%80%9301_FA_Premier_League | 1371813087 | 599,978 |
| 2001-02 | 2001–02 FA Premier League | https://en.wikipedia.org/wiki/2001%E2%80%9302_FA_Premier_League | 1377477843 | 576,750 |
| 2002-03 | 2002–03 FA Premier League | https://en.wikipedia.org/wiki/2002%E2%80%9303_FA_Premier_League | 1384505570 | 618,741 |
| 2003-04 | 2003–04 FA Premier League | https://en.wikipedia.org/wiki/2003%E2%80%9304_FA_Premier_League | 1377475949 | 571,396 |
| 2004-05 | 2004–05 FA Premier League | https://en.wikipedia.org/wiki/2004%E2%80%9305_FA_Premier_League | 1377460135 | 579,637 |
| 2005-06 | 2005–06 FA Premier League | https://en.wikipedia.org/wiki/2005%E2%80%9306_FA_Premier_League | 1379044704 | 553,512 |
| 2006-07 | 2006–07 FA Premier League | https://en.wikipedia.org/wiki/2006%E2%80%9307_FA_Premier_League | 1386821162 | 611,245 |
| 2007-08 | 2007–08 Premier League | https://en.wikipedia.org/wiki/2007%E2%80%9308_Premier_League | 1384509247 | 715,769 |
| 2008-09 | 2008–09 Premier League | https://en.wikipedia.org/wiki/2008%E2%80%9309_Premier_League | 1386715734 | 719,269 |
| 2009-10 | 2009–10 Premier League | https://en.wikipedia.org/wiki/2009%E2%80%9310_Premier_League | 1378398479 | 749,330 |
| 2010-11 | 2010–11 Premier League | https://en.wikipedia.org/wiki/2010%E2%80%9311_Premier_League | 1386946937 | 746,042 |
| 2011-12 | 2011–12 Premier League | https://en.wikipedia.org/wiki/2011%E2%80%9312_Premier_League | 1386951607 | 811,827 |
| 2012-13 | 2012–13 Premier League | https://en.wikipedia.org/wiki/2012%E2%80%9313_Premier_League | 1388014945 | 843,472 |
| 2013-14 | 2013–14 Premier League | https://en.wikipedia.org/wiki/2013%E2%80%9314_Premier_League | 1388327983 | 878,824 |
| 2014-15 | 2014–15 Premier League | https://en.wikipedia.org/wiki/2014%E2%80%9315_Premier_League | 1386681979 | 870,469 |
| 2015-16 | 2015–16 Premier League | https://en.wikipedia.org/wiki/2015%E2%80%9316_Premier_League | 1389066107 | 1,022,620 |
| 2016-17 | 2016–17 Premier League | https://en.wikipedia.org/wiki/2016%E2%80%9317_Premier_League | 1386694186 | 997,295 |
| 2017-18 | 2017–18 Premier League | https://en.wikipedia.org/wiki/2017%E2%80%9318_Premier_League | 1378397285 | 1,104,739 |
| 2018-19 | 2018–19 Premier League | https://en.wikipedia.org/wiki/2018%E2%80%9319_Premier_League | 1388134856 | 1,043,666 |
| 2019-20 | 2019–20 Premier League | https://en.wikipedia.org/wiki/2019%E2%80%9320_Premier_League | 1386500947 | 1,068,654 |
| 2020-21 | 2020–21 Premier League | https://en.wikipedia.org/wiki/2020%E2%80%9321_Premier_League | 1388358177 | 950,273 |
| 2021-22 | 2021–22 Premier League | https://en.wikipedia.org/wiki/2021%E2%80%9322_Premier_League | 1383732454 | 1,112,482 |
| 2022-23 | 2022–23 Premier League | https://en.wikipedia.org/wiki/2022%E2%80%9323_Premier_League | 1376677138 | 1,135,753 |
| 2023-24 | 2023–24 Premier League | https://en.wikipedia.org/wiki/2023%E2%80%9324_Premier_League | 1385234693 | 1,197,130 |
| 2024-25 | 2024–25 Premier League | https://en.wikipedia.org/wiki/2024%E2%80%9325_Premier_League | 1385234983 | 1,207,061 |
| 2025-26 | 2025–26 Premier League | https://en.wikipedia.org/wiki/2025%E2%80%9326_Premier_League | 1387837949 | 1,207,759 |

To open the exact text parsed: `https://en.wikipedia.org/w/index.php?oldid=<revision id>`.

## REF-01 · Crowd calendar

- Hand-made: five dates in `pipelines/common/calendar.py` (`RESTART_BCD`, `CAPPED_1`, `CAPPED_2`, `RESTRICTED_END`).
- Each date and its source (Wikipedia "2019–20 Premier League", "2020–21 Premier League"; gov.uk press release of
  23 Nov 2020): `docs/data-card.md`, section "Crowd calendar".
- Gives `crowd_regime` per match by date: `normal` 9,408, `closed_doors` 387, `capped` 85 (`silver.fact_match`).
- Replaces `Attendance`, which is unreliable (DQ-104, DQ-106; L-07).
- Also in code, not sources of facts: `VAR_FIRST_SEASON` (VAR in every match from 2019-20, Wikipedia
  "2019–20 Premier League") and the club name map Wikipedia -> Zenodo (`pipelines/common/teams.py`,
  seed `dbt/seeds/team_name_map.csv`).
