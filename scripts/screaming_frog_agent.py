"""
Screaming Frog agent: Claude crawls the live site through the SEO Spider MCP.

How it connects (option B):
  The SEO Spider runs on a computer with its MCP server switched on (port 11435).
  A Cloudflare Tunnel gives it a public address, e.g. https://seo-spider.example.com/mcp,
  protected by Cloudflare Access. Claude's API connects to that address with
  the MCP connector, runs the crawl, reads the Issues report and returns it as JSON.
  This script saves it in the same shape as the SEO Spider's own export, so
  technical_audit.py works the same with real or dummy data.

Needs (repository secrets):
  SF_MCP_URL         the public MCP address (from the Cloudflare Tunnel)
  SF_MCP_TOKEN       a token the tunnel accepts (see docs/screaming-frog-setup.md)
  ANTHROPIC_API_KEY  for Claude
Without them it skips quietly and the dummy export is used.

Important: the SEO Spider app must be open on that computer while the weekly run
happens, and the MCP feature needs a paid SEO Spider licence.

Run:  python scripts/screaming_frog_agent.py
"""

import csv
import json
import os
import re

from common import CONFIG, LIVE_BASE, ROOT, now_utc

SETTINGS = CONFIG["screaming_frog"]
SF_DIR = ROOT / CONFIG["paths"]["screaming_frog_dir"]

TASK = """Use the SEO Spider tools to crawl {site} (start at that URL and also crawl its XML sitemap at
{site}sitemap.xml). When the crawl has finished, read the Issues report.

Reply with ONLY a JSON object, no other text, in exactly this shape:
{{
  "total_urls": <number of URLs crawled>,
  "issues": [
    {{
      "issue_name": "<SEO Spider issue name, e.g. Page Titles: Duplicate>",
      "issue_type": "Issue" | "Warning" | "Opportunity",
      "priority": "High" | "Medium" | "Low",
      "description": "<the SEO Spider's description>",
      "how_to_fix": "<the SEO Spider's how-to-fix text>",
      "urls": [{{"address": "<full URL>", "detail": "<short detail, may be empty>"}}]
    }}
  ]
}}
Include every issue the SEO Spider reports for this crawl. Do not change any SEO Spider settings
beyond what the crawl needs, and do not write files outside the SEO Spider's own export folder."""


def configured():
    return all(os.environ.get(SETTINGS[k]) for k in ("mcp_url_env", "anthropic_key_env"))


def crawl_with_claude():
    import anthropic  # only needed when the agent is switched on

    client = anthropic.Anthropic()
    server = {"type": "url", "url": os.environ[SETTINGS["mcp_url_env"]], "name": "seo-spider"}
    if os.environ.get(SETTINGS["mcp_token_env"]):
        server["authorization_token"] = os.environ[SETTINGS["mcp_token_env"]]

    with client.beta.messages.stream(
        model=SETTINGS["model"],
        max_tokens=64000,
        output_config={"effort": SETTINGS["effort"]},
        betas=["mcp-client-2025-11-20", "server-side-fallback-2026-07-01"],
        fallbacks="default",
        mcp_servers=[server],
        tools=[{"type": "mcp_toolset", "mcp_server_name": "seo-spider"}],
        messages=[{"role": "user", "content": TASK.format(site=LIVE_BASE)}],
    ) as stream:
        response = stream.get_final_message()

    if response.stop_reason == "refusal":
        raise RuntimeError("Claude declined the crawl request.")
    text = "".join(b.text for b in response.content if b.type == "text")
    match = re.search(r"\{.*\}", text, re.S)                # the JSON object in the reply
    if not match:
        raise RuntimeError("Claude did not return the issues as JSON.")
    data = json.loads(match.group(0))
    print(f"SEO Spider via Claude ({response.model}): {len(data['issues'])} issue types, "
          f"{data.get('total_urls')} URLs; {response.usage.input_tokens} in / {response.usage.output_tokens} out tokens")
    return data


def save_export(data):
    """Write the crawl in the same files and columns as the SEO Spider's own export."""
    total = data.get("total_urls") or 1
    overview, urls = [], []
    for i in data["issues"]:
        overview.append({"Issue Name": i["issue_name"], "Issue Type": i["issue_type"], "Issue Priority": i["priority"],
                         "URLs": len(i["urls"]), "% of Total": round(100 * len(i["urls"]) / total, 2),
                         "Description": i.get("description", ""), "How To Fix": i.get("how_to_fix", "")})
        urls += [{"Issue Name": i["issue_name"], "Address": u["address"], "Detail": u.get("detail", "")} for u in i["urls"]]
    for name, rows, cols in [
        ("issues_overview.csv", overview, ["Issue Name", "Issue Type", "Issue Priority", "URLs", "% of Total",
                                           "Description", "How To Fix"]),
        ("issue_urls.csv", urls, ["Issue Name", "Address", "Detail"]),
    ]:
        with open(SF_DIR / name, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            w.writerows(rows)
    (SF_DIR / "crawl_info.json").write_text(json.dumps(
        {"source": "seo_spider_mcp", "crawled_at": now_utc(), "total_urls": data.get("total_urls")}, indent=2),
        encoding="utf-8")


def main():
    if not configured():
        print("Screaming Frog agent: SEO Spider MCP not connected (SF_MCP_URL or ANTHROPIC_API_KEY missing), "
              "using the existing export.")
        return None
    data = crawl_with_claude()
    SF_DIR.mkdir(parents=True, exist_ok=True)
    save_export(data)
    return data


if __name__ == "__main__":
    main()
