"""Tests for the cannibalisation rules, using small hand-made Search Console tables."""
import pandas as pd

from cannibalisation import find_cannibalisation, severity
from common import LIVE_BASE as BASE

RULES = {"min_impressions": 50, "min_share": 0.10, "high_band": [5, 20], "top_position": 5}


def gsc(rows):
    """rows = [(page, query, clicks, impressions, position)]"""
    return pd.DataFrame(rows, columns=["page", "query", "clicks", "impressions", "position"]).assign(
        page=lambda d: BASE + d["page"])


def test_both_pages_mid_ranking_is_high_and_merge():
    df = gsc([("a/", "cold brew", 100, 2000, 8.0), ("b/", "cold brew", 40, 1000, 11.0)])
    rows = find_cannibalisation(df, RULES)
    assert len(rows) == 1
    assert rows[0]["severity"] == "High"
    assert rows[0]["recommendation"] == "Merge and 301"
    assert rows[0]["urls"][0]["role"] == "primary"           # most clicks = primary
    assert rows[0]["urls"][0]["page"] == "/a/"


def test_one_page_in_top_5_is_medium_and_internal_link():
    df = gsc([("a/", "french press", 300, 3000, 3.2), ("b/", "french press", 30, 900, 9.5)])
    row = find_cannibalisation(df, RULES)[0]
    assert row["severity"] == "Medium"
    assert row["recommendation"] == "Add internal link from secondary to primary"


def test_one_page_beyond_20_is_low_and_retarget():
    df = gsc([("a/", "arabica beans", 20, 700, 12.0), ("b/", "arabica beans", 2, 150, 31.0)])
    row = find_cannibalisation(df, RULES)[0]
    assert row["severity"] == "Low"
    assert row["recommendation"] == "Re-target secondary page"


def test_too_few_impressions_is_not_cannibalisation():
    # Second page has only 40 impressions (under 50)
    df = gsc([("a/", "burr grinder", 160, 1800, 4.0), ("b/", "burr grinder", 0, 40, 38.0)])
    assert find_cannibalisation(df, RULES) == []


def test_too_small_a_share_is_not_cannibalisation():
    # Second page has 60 impressions (over 50) but only 5% of the query
    df = gsc([("a/", "coffee", 500, 1140, 4.0), ("b/", "coffee", 1, 60, 25.0)])
    assert find_cannibalisation(df, RULES) == []


def test_one_page_per_query_is_fine():
    df = gsc([("a/", "moka pot", 200, 4000, 4.0), ("b/", "chemex", 50, 1200, 12.0)])
    assert find_cannibalisation(df, RULES) == []


def test_severity_rules_directly():
    assert severity([3.0, 12.0], RULES) == "Medium"
    assert severity([6.0, 19.0], RULES) == "High"
    assert severity([12.0, 31.0], RULES) == "Low"
