import pandas as pd

from pipelines.common import teams
from pipelines.ingestion import wiki_managers as wm


def test_article_title_follows_league_branding():
    assert wm.article_title(2006) == "2006–07 FA Premier League"
    assert wm.article_title(2007) == "2007–08 Premier League"
    assert wm.article_url(2020).endswith("2020%E2%80%9321_Premier_League")


def test_parse_only_the_managerial_changes_section(wiki_html):
    df = wm.parse_managerial_changes(wiki_html, "2020-21")
    assert len(df) == 4                                   # the tables above and below the section are ignored
    assert "Must Not" not in set(df.outgoing) and "Not A Change" not in set(df.outgoing)


def test_rowspan_footnotes_dates_and_flags(wiki_html):
    df = wm.parse_managerial_changes(wiki_html, "2020-21")
    assert list(df.manner[:2]) == ["Sacked", "Sacked"]    # rowspan=2 expanded
    assert df.outgoing[0] == "Coach One"                   # footnote [1] removed
    assert df.vacancy_date[1] == pd.Timestamp("2020-12-16")
    assert df.vacancy_date[3] == pd.Timestamp("2021-03-01")   # '1st March 2021'
    assert list(df.team) == ["Tottenham", "West Brom", "West Brom", "Brighton"]
    assert list(df.incoming_interim) == [False, True, False, False]
    assert list(df.outgoing_interim) == [False, False, True, False]   # 'End of caretaker spell'


def test_team_name_mapping():
    assert teams.to_zenodo("Manchester United F.C.") == "Man United"
    assert teams.to_zenodo("Wolverhampton Wanderers[a]") == "Wolves"
    assert teams.to_zenodo("AFC Bournemouth") == "Bournemouth"
    assert teams.to_zenodo("Atlantis United") is None
    assert teams.team_id("Man United") == "man-united"


def test_parse_cache_reports_coverage(tmp_path, wiki_html):
    (tmp_path / "2020-21.html").write_text(wiki_html, encoding="utf-8")
    changes, cov = wm.parse_cache(tmp_path, range(2019, 2021))
    assert list(cov.page_cached) == [False, True]
    assert cov.revision_id.tolist() == ["", wm.revision_id(wiki_html)]
    assert cov.rows.tolist() == [0, 4] and cov.team_unmapped.tolist() == [0, 0]
    assert len(changes) == 4


def test_revision_id_from_cached_page():
    assert wm.revision_id('<script>RLCONF={"wgRevisionId":1234567890,"wgArticleId":1}</script>') == "1234567890"
    assert wm.revision_id("<html>no config</html>") == ""
