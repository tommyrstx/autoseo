"""Cross-checking Screaming Frog issues against the own crawler."""
from technical_audit import cross_check

FOUND = {"sitemap_health": {("not_found", "/a/"), ("title_too_long", "/b/")},
         "schema_checker": set(), "cluster_map": set()}


def test_confirmed_when_own_crawler_found_the_same_pages():
    label, module, matched = cross_check("Response Codes: Internal Client Error (4xx)", [{"page": "/a/"}], FOUND)
    assert label == "Confirmed by Sitemap health" and matched == 1


def test_partly_confirmed():
    label, _, matched = cross_check("Page Titles: Over 60 Characters", [{"page": "/b/"}, {"page": "/c/"}], FOUND)
    assert label == "Partly confirmed by Sitemap health" and matched == 1


def test_issue_the_own_crawler_does_not_check():
    label, module, _ = cross_check("Content: Low Content Pages", [{"page": "/a/"}], FOUND)
    assert label == "Screaming Frog only" and module is None
