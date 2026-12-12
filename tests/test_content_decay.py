"""Tests for the content decay rules."""
import pandas as pd

from common import LIVE_BASE

from content_decay import classify, compare_periods

RULES = {"min_baseline_clicks": 30, "decaying_drop": 0.40, "declining_drop": 0.20,
         "growing_rise": 0.20, "top_queries": 3}


def gsc(rows):
    """rows = [(page, query, clicks, impressions, position)]"""
    return pd.DataFrame(rows, columns=["page", "query", "clicks", "impressions", "position"]).assign(
        page=lambda d: LIVE_BASE + d["page"])


def test_classify_thresholds():
    assert classify(-0.55, RULES) == "Decaying"
    assert classify(-0.40, RULES) == "Decaying"        # exactly 40% counts as decaying
    assert classify(-0.30, RULES) == "Declining"
    assert classify(-0.20, RULES) == "Declining"
    assert classify(-0.10, RULES) == "Stable"
    assert classify(0.10, RULES) == "Stable"
    assert classify(0.25, RULES) == "Growing"


def test_page_totals_and_classes():
    previous = gsc([("a/", "q1", 100, 1000, 4.0), ("a/", "q2", 50, 800, 6.0),   # 150 clicks
                    ("b/", "q3", 100, 1000, 5.0)])                              # 100 clicks
    current = gsc([("a/", "q1", 40, 700, 7.0), ("a/", "q2", 45, 780, 6.5),      # 85 clicks: -43%
                   ("b/", "q3", 130, 1200, 4.0)])                               # 130 clicks: +30%
    rows, skipped = compare_periods(previous, current, RULES)
    by_page = {r["page"]: r for r in rows}
    assert by_page["/a/"]["class"] == "Decaying"
    assert by_page["/a/"]["change_pct"] == -43.3
    assert by_page["/b/"]["class"] == "Growing"
    assert skipped == []


def test_top_losing_queries_sorted_by_loss():
    previous = gsc([("a/", "q1", 100, 1000, 4.0), ("a/", "q2", 50, 800, 6.0), ("a/", "q3", 20, 300, 8.0)])
    current = gsc([("a/", "q1", 40, 700, 7.0), ("a/", "q2", 45, 780, 6.5), ("a/", "q3", 25, 320, 7.5)])
    page = compare_periods(previous, current, RULES)[0][0]
    losers = page["top_losing_queries"]
    assert [q["query"] for q in losers] == ["q1", "q2"]    # q3 grew, so it is not listed
    assert losers[0]["lost_clicks"] == 60
    assert losers[0]["position_change"] == 3.0


def test_low_traffic_pages_are_skipped():
    previous = gsc([("small/", "q", 10, 200, 9.0)])
    current = gsc([("small/", "q", 2, 180, 12.0)])           # -80%, but only 10 clicks to start with
    rows, skipped = compare_periods(previous, current, RULES)
    assert rows == []
    assert skipped[0]["page"] == "/small/"


def test_average_position_is_weighted_by_impressions():
    previous = gsc([("a/", "big", 100, 900, 2.0), ("a/", "tiny", 1, 100, 12.0)])
    current = previous.copy()
    page = compare_periods(previous, current, RULES)[0][0]
    assert page["position_prev"] == 3.0                     # (2*900 + 12*100) / 1000
