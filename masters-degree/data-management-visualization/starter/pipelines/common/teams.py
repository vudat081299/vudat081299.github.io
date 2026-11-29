"""Team names: Zenodo uses short names ('Man United'), Wikipedia uses full club names.

team_id is a lowercase slug of the Zenodo name ('man-united'); one place to change if the team
adopts another canonical id later.
"""
from __future__ import annotations

import re
import unicodedata

# Wikipedia club name (after normalize()) -> Zenodo HomeTeam/AwayTeam value
WIKI_TO_ZENODO = {
    "afc bournemouth": "Bournemouth", "arsenal": "Arsenal", "aston villa": "Aston Villa",
    "birmingham city": "Birmingham", "blackburn rovers": "Blackburn", "blackpool": "Blackpool",
    "bolton wanderers": "Bolton", "bournemouth": "Bournemouth", "bradford city": "Bradford",
    "brentford": "Brentford", "brighton & hove albion": "Brighton", "brighton and hove albion": "Brighton",
    "burnley": "Burnley", "cardiff city": "Cardiff", "charlton athletic": "Charlton", "chelsea": "Chelsea",
    "coventry city": "Coventry", "crystal palace": "Crystal Palace", "derby county": "Derby",
    "everton": "Everton", "fulham": "Fulham", "huddersfield town": "Huddersfield", "hull city": "Hull",
    "ipswich town": "Ipswich", "leeds united": "Leeds", "leicester city": "Leicester",
    "liverpool": "Liverpool", "luton town": "Luton", "manchester city": "Man City",
    "manchester united": "Man United", "middlesbrough": "Middlesbrough", "newcastle united": "Newcastle",
    "norwich city": "Norwich", "nottingham forest": "Nottingham", "portsmouth": "Portsmouth",
    "queens park rangers": "QPR", "reading": "Reading", "sheffield united": "Sheffield",
    "southampton": "Southampton", "stoke city": "Stoke", "sunderland": "Sunderland",
    "swansea city": "Swansea", "tottenham hotspur": "Tottenham", "watford": "Watford",
    "west bromwich albion": "West Brom", "west ham united": "West Ham", "wigan athletic": "Wigan",
    "wolverhampton wanderers": "Wolves",
}


def normalize(name: str) -> str:
    """Lowercase, strip accents, footnote marks like [12], and 'F.C.' suffixes."""
    s = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode()
    s = re.sub(r"\[[^\]]*\]", "", s)
    s = re.sub(r"\bA\.?F\.?C\.?$|\bF\.?C\.?$", "", s.strip(), flags=re.I)
    return re.sub(r"\s+", " ", s).strip().lower()


def to_zenodo(wiki_name: str) -> str | None:
    return WIKI_TO_ZENODO.get(normalize(wiki_name))


def team_id(zenodo_name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(zenodo_name).lower()).strip("-")
