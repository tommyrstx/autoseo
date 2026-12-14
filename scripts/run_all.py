"""
Runs all six automations in order, then writes the summary and the alerts.

If one module crashes, the error is recorded and the others still run.
The script exits with an error code only if a module crashed, so a red cross
on GitHub Actions means "the code broke", never "the site has SEO issues".

Run:  python scripts/run_all.py
"""

import json
import os
import sys
import time
import traceback

import cannibalisation
import cluster_map
import content_decay
import notify
import quick_wins
import rank_tracker
import report_data
import schema_checker
import sitemap_health
import technical_audit
from common import CONFIG, ROOT, now_utc

# (file name, display title, function to run) in the order shown on the dashboard
MODULES = [
    ("rank_tracker", "Rank tracker", rank_tracker.main),
    ("cannibalisation", "Cannibalisation", cannibalisation.main),
    ("sitemap_health", "Sitemap health", sitemap_health.main),
    ("content_decay", "Content decay", lambda: content_decay.main(send_alerts=False)),
    ("cluster_map", "Cluster map", cluster_map.main),
    ("schema_checker", "Schema checker", schema_checker.main),
    ("technical_audit", "Technical audit", technical_audit.main),   # after the own checks: it cross-checks them
    ("quick_wins", "Quick wins", quick_wins.main),       # last: it combines the results above
]
LATEST = ROOT / CONFIG["paths"]["outputs_latest"]


def run_url():
    """Link to this GitHub Actions run (None when running locally)."""
    if os.environ.get("GITHUB_RUN_ID"):
        return (f"{os.environ['GITHUB_SERVER_URL']}/{os.environ['GITHUB_REPOSITORY']}"
                f"/actions/runs/{os.environ['GITHUB_RUN_ID']}")
    return None


def record_failure(name, error):
    """Write a small 'failed' result so the dashboard shows the module as broken."""
    result = {"module": name, "run_at": now_utc(), "status": "failed",
              "headline": f"Module crashed: {error}", "kpis": [], "rows": [], "issues": [],
              "new_since_last_run": [], "compared_with": None}
    LATEST.mkdir(parents=True, exist_ok=True)
    (LATEST / f"{name}.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def main():
    start = time.time()
    results = []
    for name, title, run in MODULES:
        print(f"\n=== {title} ===")
        try:
            result = run()
        except Exception as e:                      # keep going: one broken module must not stop the rest
            traceback.print_exc()
            result = record_failure(name, e)
        results.append((name, title, result))

    # Data for the Reporting page (not a check, so it has no status of its own)
    try:
        report_data.main()
    except Exception:
        traceback.print_exc()

    summary = {
        "run_at": now_utc(),
        "duration_seconds": round(time.time() - start),
        "run_url": run_url(),
        "actions_url": CONFIG["dashboard"]["repo_url"] + "/actions",
        "repo_url": CONFIG["dashboard"]["repo_url"],
        "dashboard_url": CONFIG["dashboard"]["url"],
        "site_url": CONFIG["site"]["live_url"],
        "modules": [{
            "module": name, "title": title, "status": r["status"], "headline": r["headline"],
            "new_count": len(r["new_since_last_run"]),
            "first_run": r.get("compared_with") is None and r["status"] != "failed",
        } for name, title, r in results],
    }
    (LATEST / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # Alerts: the results table first, then the content decay detail, then Slack
    notify.add_to_job_summary(notify.summary_markdown(summary))
    decay = dict((n, r) for n, _, r in results)["content_decay"]
    if decay["status"] != "failed":
        notify.add_to_job_summary(decay["alert_markdown"])
        # Without Claude, Slack gets the plain decay alert. With Claude, its weekly report covers it.
        if decay["status"] in ("warning", "critical") and not os.environ.get("ANTHROPIC_API_KEY"):
            notify.send_slack(content_decay.slack_text(decay["rows"]))

    failed = [s["title"] for s in summary["modules"] if s["status"] == "failed"]
    print(f"\nDone in {summary['duration_seconds']}s. "
          + (f"FAILED: {', '.join(failed)}" if failed else "All modules ran."))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
