"""
Alerts: the GitHub Actions job summary, plus an optional Slack message.

- Job summary: GitHub gives every run a file path in GITHUB_STEP_SUMMARY.
  Markdown written there appears on the run's page. Locally the variable is
  not set, so we print instead.
- Slack: only if the SLACK_WEBHOOK_URL secret exists. If not, skip quietly.
"""

import os

import requests

from common import CONFIG


def add_to_job_summary(markdown):
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(markdown + "\n\n")
    else:
        print("\n--- Job summary (printed because we are not on GitHub Actions) ---")
        print(markdown)


STATUS_ICON = {"ok": "🟢 OK", "warning": "🟠 Warning", "critical": "🔴 Critical", "failed": "⚫ Failed"}


def summary_markdown(summary):
    """The results table at the top of the GitHub Actions run page."""
    lines = [
        "## SEO Automation Hub: weekly run",
        "",
        f"Run at {summary['run_at']} in {summary['duration_seconds']}s. "
        f"[Open the dashboard]({summary['dashboard_url']})",
        "",
        "| Module | Status | Headline | New since last run |",
        "|---|---|---|---|",
    ]
    for m in summary["modules"]:
        new = "first run" if m["first_run"] else m["new_count"]
        lines.append(f"| {m['title']} | {STATUS_ICON.get(m['status'], m['status'])} | {m['headline']} | {new} |")
    return "\n".join(lines)


def send_slack(text):
    """Post a short message to Slack. Returns True if sent."""
    webhook = os.environ.get(CONFIG["notify"]["slack_env_var"])
    if not webhook:
        print("Slack: no webhook set, skipping.")
        return False
    try:
        r = requests.post(webhook, json={"text": text}, timeout=10)
        r.raise_for_status()
        print("Slack: message sent.")
        return True
    except requests.RequestException as e:
        # A failed alert should never fail the whole run
        print(f"Slack: could not send ({e}).")
        return False
