"""Tests for how quick wins are scored and ranked."""
from quick_wins import IMPACT, benchmark_ctr, win


def test_high_impact_beats_small_tidy_up():
    big = win("Keyword", "big", "/a/", "", "", "High", "M", "test")       # 9 / 2 = 4.5
    tidy = win("Fix", "tidy", "/b/", "", "", "Medium", "S", "test")      # 4 / 1 = 4.0
    assert big["score"] > tidy["score"]


def test_easy_beats_hard_at_same_impact():
    easy = win("Fix", "easy", "/a/", "", "", "High", "S", "test")
    hard = win("Backlink", "hard", "/b/", "", "", "High", "L", "test")
    assert easy["score"] > hard["score"]


def test_copy_text_includes_snippet():
    w = win("Fix", "schema", "/a/", "why", "Add FAQPage schema.", "Medium", "S", "test", copy_extra="<script>...</script>")
    assert w["copy_text"].startswith("Add FAQPage schema.") and "<script>" in w["copy_text"]


def test_benchmark_ctr_falls_with_position():
    assert benchmark_ctr(1) > benchmark_ctr(3) > benchmark_ctr(10)
    assert set(IMPACT) == {"High", "Medium", "Low"}
