"""
Claude weekly report: the "analyst" step.

The six Python modules collect the data and apply the rules. This script then
gives Claude a compact summary of all six results and asks for what a senior
SEO would write on a Monday morning: the three things to fix first, why, and how.
The report is saved, added to the GitHub job summary and posted to Slack.

Optional, like Slack: if the ANTHROPIC_API_KEY secret is not set, it skips quietly.

Run:  python scripts/claude_report.py
"""

import json
import os

import notify
from common import CONFIG, ROOT, now_utc

LATEST = ROOT / CONFIG["paths"]["outputs_latest"]
SETTINGS = CONFIG["claude_report"]
MODULES = ["quick_wins", "rank_tracker", "cannibalisation", "sitemap_health", "content_decay", "cluster_map",
           "schema_checker", "technical_audit"]

INSTRUCTIONS = """You are a senior SEO analyst. Every Monday you receive the results of six automated SEO checks
for a website and write a short report for the team's Slack channel.

Write:
1. One opening line on the overall state of the site this week.
2. "Top 3 priorities": for each, what is wrong, why it matters for traffic (or AI visibility), and the
   concrete fix. Start from the ranked quick wins list, but use your judgement on what matters most.
3. "New this week": anything listed as new since the last run, in one or two lines (skip if nothing is new).
4. One closing line pointing to the dashboard for the full detail.

Rules:
- Use only the numbers in the data. Never invent figures, pages or causes.
- Use UK spelling. Do not use em dashes.
- Format for Slack: *bold* with single asterisks, bullets with "•", no tables, no headings with #.
- Keep it under 250 words.
"""


def compact_results():
    """
    The parts of each module's result Claude needs, without the bulky detail
    (keeps the request small and cheap: a few thousand tokens).
    """
    summary = {}
    for name in MODULES:
        f = LATEST / f"{name}.json"
        if not f.exists():
            continue
        r = json.loads(f.read_text(encoding="utf-8"))
        item = {
            "status": r["status"],
            "headline": r["headline"],
            "kpis": {k["label"]: k["value"] for k in r.get("kpis", [])},
            "issues": [i.get("issue", "") + (f" ({i['page']})" if i.get("page") else "")
                       for i in r.get("issues", [])[:SETTINGS["max_issues_per_module"]]],
            "new_since_last_run": [i.get("issue", "") for i in r.get("new_since_last_run", [])[:10]],
        }
        # A little extra detail where it explains the "why"
        if name == "content_decay":
            item["losing_pages"] = [
                {"page": x["page"], "class": x["class"], "clicks": f"{x['clicks_prev']} to {x['clicks_cur']}",
                 "top_losing_queries": [f"{q['query']} (-{q['lost_clicks']} clicks, position "
                                        f"{q['position_prev']} to {q['position_cur']})" for q in x["top_losing_queries"]]}
                for x in r["rows"] if x["class"] in ("Decaying", "Declining")]
        if name == "cannibalisation":
            item["queries"] = [{"query": x["query"], "severity": x["severity"], "recommendation": x["recommendation"],
                                "pages": [f"{u['page']} (position {u['position']}, {u['clicks']} clicks)" for u in x["urls"]]}
                               for x in r["rows"]]
        if name == "quick_wins":
            item["top_wins"] = [f"{w['rank']}. [{w['type']}, impact {w['impact']}, effort {w['effort']}] {w['title']}"
                                for w in r["rows"][:12]]
            item["issues"] = []
        if name == "sitemap_health":
            item["issues"] = [f"{i['severity']}: {i['issue']} ({i['page']})" for i in r.get("issues", [])]
        summary[name] = item
    return summary


def ask_claude(data):
    """One request to Claude. Returns the report text."""
    import anthropic  # imported here so the rest of the project runs without it

    client = anthropic.Anthropic()          # reads ANTHROPIC_API_KEY
    response = client.beta.messages.create(
        model=SETTINGS["model"],
        max_tokens=16000,
        system=INSTRUCTIONS,
        output_config={"effort": SETTINGS["effort"]},
        # If the model declines a request for policy reasons, the API retries on a fallback model
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        messages=[{"role": "user", "content":
                   f"This week's results (site: {CONFIG['site']['live_url']}, "
                   f"dashboard: {CONFIG['dashboard']['url']}):\n\n" + json.dumps(data, indent=1)}],
    )
    if response.stop_reason == "refusal":
        raise RuntimeError("Claude declined to write the report.")
    text = "".join(b.text for b in response.content if b.type == "text").strip()
    usage = response.usage
    print(f"Claude ({response.model}): {usage.input_tokens} input tokens, {usage.output_tokens} output tokens")
    return text, response.model, usage


def main():
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("Claude report: no ANTHROPIC_API_KEY set, skipping.")
        return None

    data = compact_results()
    text, model, usage = ask_claude(data)

    report = {"run_at": now_utc(), "model": model, "report": text,
              "input_tokens": usage.input_tokens, "output_tokens": usage.output_tokens}
    (LATEST / "ai_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    notify.add_to_job_summary("### Claude's weekly report\n\n" + text)
    notify.send_slack(f"*SEO weekly report*\n\n{text}")
    return report


if __name__ == "__main__":
    main()
