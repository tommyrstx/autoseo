"""The Claude step must be optional and must send Claude only a compact summary."""
import json

import claude_report


def test_skips_quietly_without_api_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert claude_report.main() is None


def test_compact_summary_is_small(tmp_path, monkeypatch):
    result = {"module": "sitemap_health", "status": "critical", "headline": "2 errors",
              "kpis": [{"label": "Errors", "value": 2}],
              "issues": [{"id": f"x|/p{i}/", "issue": "Missing title", "page": f"/p{i}/", "severity": "error"}
                         for i in range(200)],
              "rows": [], "new_since_last_run": []}
    (tmp_path / "sitemap_health.json").write_text(json.dumps(result))
    monkeypatch.setattr(claude_report, "LATEST", tmp_path)
    data = claude_report.compact_results()
    assert data["sitemap_health"]["headline"] == "2 errors"
    assert data["sitemap_health"]["kpis"] == {"Errors": 2}
    assert len(json.dumps(data)) < 20000          # a few thousand tokens at most
