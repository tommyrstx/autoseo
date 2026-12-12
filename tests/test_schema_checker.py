"""Tests for the schema checker, using small HTML pages written in the test."""
import json

from bs4 import BeautifulSoup

from common import LIVE_BASE
from schema_checker import analyse_page, flatten, missing_properties

POST_URL = LIVE_BASE + "blog/demo/post/"

ARTICLE = {"@context": "https://schema.org", "@type": "BlogPosting", "headline": "Demo",
           "datePublished": "2025-01-01", "author": {"@type": "Person", "name": "A"}, "image": "x.jpg"}
BREADCRUMB = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": []}


def page(*schemas, body="<h1>Demo post</h1>", raw=None):
    """Build a test page from schema dicts (or raw JSON-LD text)."""
    blocks = [json.dumps(s) for s in schemas] + ([raw] if raw else [])
    scripts = "".join(f'<script type="application/ld+json">{b}</script>' for b in blocks)
    return BeautifulSoup(f"<html><head>{scripts}</head><body>{body}</body></html>", "lxml")


def test_healthy_post_passes():
    row = analyse_page(POST_URL, page(ARTICLE, BREADCRUMB))
    assert row["status"] == "ok"
    assert row["missing_types"] == []


def test_missing_article_is_flagged_with_a_snippet():
    row = analyse_page(POST_URL, page(BREADCRUMB), lastmod="2025-06-11")
    assert row["missing_types"] == ["BlogPosting/Article"]
    snippet = row["snippets"]["BlogPosting/Article"]
    assert '"headline": "Demo post"' in snippet               # filled with the page's own H1
    assert '"datePublished": "2025-06-11"' in snippet         # and its date


def test_invalid_json_is_flagged():
    row = analyse_page(POST_URL, page(BREADCRUMB, raw='{"@type": "BlogPosting", "headline": "x",}'))
    assert row["invalid_json"] is True
    assert row["status"] == "error"


def test_missing_required_properties():
    incomplete = {k: v for k, v in ARTICLE.items() if k not in ("datePublished", "author")}
    assert missing_properties(incomplete) == ["datePublished", "author"]
    row = analyse_page(POST_URL, page(incomplete, BREADCRUMB))
    assert row["matrix"]["BlogPosting/Article"] == "incomplete"


def test_video_iframe_needs_videoobject():
    body = '<h1>Demo</h1><iframe src="https://www.youtube-nocookie.com/embed/abc" title="Demo video"></iframe>'
    row = analyse_page(POST_URL, page(ARTICLE, BREADCRUMB, body=body))
    assert "VideoObject" in row["missing_types"]


def test_faq_heading_needs_faqpage():
    body = "<h1>Demo</h1><h2>Frequently asked questions</h2><h3>Why?</h3><p>Because.</p>"
    row = analyse_page(POST_URL, page(ARTICLE, BREADCRUMB, body=body))
    assert row["missing_types"] == ["FAQPage"]
    assert '"name": "Why?"' in row["snippets"]["FAQPage"]    # snippet uses the page's real question


def test_faqpage_without_questions_is_incomplete():
    assert missing_properties({"@type": "FAQPage", "mainEntity": []}) == ["mainEntity (Question + Answer)"]


def test_home_page_needs_organization_and_website():
    row = analyse_page(LIVE_BASE, page({"@type": "Organization", "name": "X"}))
    assert row["missing_types"] == ["WebSite"]


def test_flatten_handles_graph_and_lists():
    data = {"@graph": [{"@type": "Organization"}, [{"@type": "WebSite"}]]}
    assert [o["@type"] for o in flatten(data)] == ["Organization", "WebSite"]
