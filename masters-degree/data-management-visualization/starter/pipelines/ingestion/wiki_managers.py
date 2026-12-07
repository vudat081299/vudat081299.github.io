"""DS-02 · Managerial changes from the English Wikipedia season articles -> bronze.

    python -m pipelines.ingestion.wiki_managers            # fetch missing pages (cached), parse all
    python -m pipelines.ingestion.wiki_managers --offline  # parse the cache only
    python -m pipelines.ingestion.wiki_managers --force    # fetch every page again

Why: the Zenodo HomeManager/AwayManager columns are wrong for several recent seasons (DQ-201), and the
file has no appointment dates. Each season article has a table "Managerial changes" with team, outgoing
manager, manner of departure, date of vacancy, position, incoming manager, date of appointment.
Text is CC BY-SA 4.0: cite the article and its revision id (kept in data/bronze/manifest_wiki.csv).

Politeness: one request at a time, 2 s apart, a User-Agent naming the project type, raw HTML cached in
data/cache/wikipedia/ so a page is fetched once. The /wiki/ page is used, not the action API.
Dagster: asset `bronze_wiki_managers` does the same (manifest rows, bronze.wiki_manager_coverage with the
revision id of every page).
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import re
import sys
from io import StringIO
from pathlib import Path
from urllib.parse import quote

import pandas as pd
from bs4 import BeautifulSoup

from pipelines.common import io, paths, teams
from pipelines.common.http_client import PoliteSession

SOURCE_ID = "DS-02"
FIRST, LAST = 2000, 2025            # season start years, 2000-01 .. 2025-26


def article_title(start_year: int) -> str:
    """The league was branded 'FA Premier League' until 2006-07."""
    league = "FA Premier League" if start_year <= 2006 else "Premier League"
    return f"{start_year}–{(start_year + 1) % 100:02d} {league}"


def article_url(start_year: int) -> str:
    return "https://en.wikipedia.org/wiki/" + quote(article_title(start_year).replace(" ", "_"))


def revision_id(html: str) -> str:
    """The Wikipedia revision the cached page shows ("" when the page carries none, e.g. a test fixture)."""
    rev = re.search(r'"wgRevisionId":(\d+)', html)
    return rev.group(1) if rev else ""


def fetch_pages(cache: Path, years: range, force: bool = False, session: PoliteSession | None = None) -> list[dict]:
    cache.mkdir(parents=True, exist_ok=True)
    rows, s = [], None
    for y in years:
        sid = f"{y}-{(y + 1) % 100:02d}"
        dest = cache / f"{sid}.html"
        action = "cached"
        if force or not dest.exists():
            s = s or session or PoliteSession(delay_s=2.0)
            dest.write_bytes(s.get(article_url(y)).content)
            action = "fetched"
        rows.append({"source_id": SOURCE_ID, "season_id": sid, "url": article_url(y), "action": action,
                     "revision_id": revision_id(dest.read_text(encoding="utf-8")), "bytes": dest.stat().st_size,
                     "at_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")})
        if action == "fetched":
            print(f"{sid}: fetched {rows[-1]['bytes']} bytes rev {rows[-1]['revision_id']}")
    if s is not None and session is None:
        s.close()
    return rows


def _section_tables(soup: BeautifulSoup, anchor: str = "Managerial_changes") -> list:
    """All wikitables between the heading with id=anchor and the next heading."""
    target = soup.find(id=anchor)
    if target is None:
        return []
    block = target.find_parent("div", class_="mw-heading") or (
        target if target.name in ("h2", "h3", "h4") else target.find_parent(["h2", "h3", "h4"]))
    out = []
    for sib in block.find_next_siblings():
        cls = sib.get("class") or []
        if sib.name in ("h2", "h3", "h4") or "mw-heading" in cls:
            break
        if sib.name == "table" and "wikitable" in cls:
            out.append(sib)
        else:
            out.extend(sib.find_all("table", class_="wikitable"))
    return out


_COLS = {  # canonical column -> keywords searched in the header (lowercase)
    "team_wiki": ("team", "club"),
    "outgoing": ("outgoing",),
    "manner": ("manner",),
    "vacancy_date": ("vacancy",),
    "position": ("position",),
    "incoming": ("incoming", "replaced"),
    "appointment_date": ("appointment",),
}


def _clean(s) -> str:
    s = re.sub(r"\[[^\]]*\]", "", str(s))
    return re.sub(r"\s+", " ", s).strip()


def parse_managerial_changes(html: str, season_id: str) -> pd.DataFrame:
    """One row per change listed on the page. Rowspans are expanded by pandas.read_html."""
    soup = BeautifulSoup(html, "lxml")
    for sup in soup.select("sup.reference, sup.noprint, span.sortkey"):
        sup.decompose()
    frames = []
    for t in _section_tables(soup):
        df = pd.read_html(StringIO(str(t)))[0]
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = [" ".join(map(str, c)) for c in df.columns]
        rename = {}
        for c in df.columns:
            low = str(c).lower()
            for key, words in _COLS.items():
                if key not in rename.values() and any(w in low for w in words):
                    rename[c] = key
                    break
        df = df.rename(columns=rename)
        if not {"team_wiki", "outgoing", "incoming"} <= set(df.columns):
            continue
        frames.append(df[[c for c in _COLS if c in df.columns]])
    cols = list(_COLS)
    if not frames:
        return pd.DataFrame(columns=["season_id", *cols, "team", "incoming_interim", "outgoing_interim"])
    df = pd.concat(frames, ignore_index=True).reindex(columns=cols)
    for c in cols:
        df[c] = df[c].map(lambda v: "" if pd.isna(v) else _clean(v))
    for c in ("vacancy_date", "appointment_date"):
        df[c] = pd.to_datetime(df[c].str.replace(r"^(\d+)(st|nd|rd|th)", r"\1", regex=True),
                               format="mixed", dayfirst=True, errors="coerce")
    df = df[df.team_wiki.ne("") & df.team_wiki.str.lower().ne("team")]
    df.insert(0, "season_id", season_id)
    df["team"] = df.team_wiki.map(teams.to_zenodo)
    interim = re.compile(r"interim|caretaker|acting", re.I)
    df["incoming_interim"] = df.incoming.str.contains(interim)
    df["outgoing_interim"] = df.outgoing.str.contains(interim) | df.manner.str.contains(interim)
    return df.reset_index(drop=True)


def parse_cache(cache: Path, years: range) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(changes, coverage). coverage has one row per season: page found, its revision id, rows, unparsed dates,
    unmapped teams. The revision id lets a later run compare the text it parsed with this one."""
    frames, cov = [], []
    for y in years:
        sid = f"{y}-{(y + 1) % 100:02d}"
        f = cache / f"{sid}.html"
        if not f.exists():
            cov.append({"season_id": sid, "page_cached": False, "revision_id": "", "rows": 0,
                        "vacancy_date_missing": 0, "appointment_date_missing": 0, "team_unmapped": 0})
            continue
        html = f.read_text(encoding="utf-8")
        df = parse_managerial_changes(html, sid)
        frames.append(df)
        cov.append({"season_id": sid, "page_cached": True, "revision_id": revision_id(html), "rows": len(df),
                    "vacancy_date_missing": int(df.vacancy_date.isna().sum()),
                    "appointment_date_missing": int(df.appointment_date.isna().sum()),
                    "team_unmapped": int(df.team.isna().sum())})
    changes = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    return changes, pd.DataFrame(cov)


def write_manifest(rows: list[dict], path: Path) -> None:
    new = not path.exists()
    with path.open("a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        if new:
            w.writeheader()
        w.writerows(rows)


def main(argv: list[str] | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--offline", action="store_true")
    a = ap.parse_args(argv)
    cache = paths.layer("cache") / "wikipedia"
    years = range(FIRST, LAST + 1)
    if not a.offline:
        rows = fetch_pages(cache, years, force=a.force)
        write_manifest(rows, paths.layer("bronze") / "manifest_wiki.csv")
    changes, cov = parse_cache(cache, years)
    if a.offline and not cov.page_cached.all():
        sys.exit(f"--offline: {(~cov.page_cached).sum()} Wikipedia pages missing from {cache}; run once without --offline")
    io.write(changes, "bronze", "wiki_manager_changes")
    io.write(cov, "bronze", "wiki_manager_coverage")
    print(cov.to_string(index=False))
    return changes, cov


if __name__ == "__main__":
    main(sys.argv[1:])
