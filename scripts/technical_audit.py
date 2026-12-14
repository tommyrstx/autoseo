"""
Module 8: Technical audit (Screaming Frog SEO Spider)

Reads the SEO Spider's "Issues" export (data/screaming_frog/) and cross-checks
every issue against what the project's own crawler found:
  - "Confirmed": the own checks found the same problem on the same pages,
    so two independent crawlers agree.
  - "Screaming Frog only": something only a full SEO Spider crawl reports
    (thin content, near duplicates, security headers ...). These are the
    extra value the SEO Spider adds.

Where the export comes from:
  - By default: a dummy export written by generate_dummy_data.py.
  - When the SEO Spider MCP is connected: scripts/screaming_frog_agent.py asks
    Claude to crawl the live site through the SEO Spider and replaces the export.

Run after the six checking modules:  python scripts/technical_audit.py
"""

import csv
import json
from collections import defaultdict

from common import CONFIG, ROOT, short_path, write_output

SF_DIR = ROOT / CONFIG["paths"]["screaming_frog_dir"]
LATEST = ROOT / CONFIG["paths"]["outputs_latest"]
PRIORITY_ORDER = {"High": 0, "Medium": 1, "Low": 2}
TYPE_ORDER = {"Issue": 0, "Warning": 1, "Opportunity": 2}

# Which own-check finding matches each SEO Spider issue: (module, issue id prefixes)
CROSS_CHECK = {
    "Response Codes: Internal Client Error (4xx)": ("sitemap_health", ["not_found"]),
    "Response Codes: Internal Redirection (Meta Refresh)": ("sitemap_health", ["redirect_page"]),
    "Directives: Noindex": ("sitemap_health", ["noindex"]),
    "Sitemaps: Non-Indexable URLs in Sitemap": ("sitemap_health", ["not_found", "redirect_page", "noindex"]),
    "Page Titles: Over 60 Characters": ("sitemap_health", ["title_too_long"]),
    "Page Titles: Duplicate": ("sitemap_health", ["duplicate_title"]),
    "Meta Description: Missing": ("sitemap_health", ["missing_meta"]),
    "H1: Multiple": ("sitemap_health", ["multiple_h1"]),
    "Canonicals: Missing": ("sitemap_health", ["missing_canonical"]),
    "Structured Data: Parse Errors": ("schema_checker", ["invalid_json"]),
    "Structured Data: Validation Errors": ("schema_checker", ["missing_props"]),
    "Sitemaps: Orphan URLs": ("cluster_map", ["orphan"]),
}
MODULE_TITLES = {"sitemap_health": "Sitemap health", "schema_checker": "Schema checker", "cluster_map": "Cluster map"}


def read_export():
    with open(SF_DIR / "issues_overview.csv", encoding="utf-8") as f:
        overview = list(csv.DictReader(f))
    urls = defaultdict(list)
    with open(SF_DIR / "issue_urls.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            urls[r["Issue Name"]].append({"page": short_path(r["Address"]), "detail": r["Detail"]})
    info_file = SF_DIR / "crawl_info.json"
    info = json.loads(info_file.read_text(encoding="utf-8")) if info_file.exists() else {"source": "unknown"}
    return overview, urls, info


def own_findings():
    """{module: set of (issue type, page)} from the own crawler's latest results."""
    found = {}
    for module in MODULE_TITLES:
        f = LATEST / f"{module}.json"
        result = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"issues": []}
        found[module] = {(i["id"].split("|")[0].split(":")[0], i["id"].split("|")[-1]) for i in result["issues"]}
    return found


def cross_check(name, pages, found):
    """How many of this issue's pages the own crawler also flagged."""
    if name not in CROSS_CHECK:
        return "Screaming Frog only", None, 0
    module, kinds = CROSS_CHECK[name]
    matched = sum(1 for p in pages if any((k, p["page"]) in found[module] for k in kinds))
    label = (f"Confirmed by {MODULE_TITLES[module]}" if matched == len(pages)
             else f"Partly confirmed by {MODULE_TITLES[module]}" if matched else "Not found by own crawler")
    return label, MODULE_TITLES[module], matched


def main():
    overview, urls, info = read_export()
    found = own_findings()

    rows = []
    for r in overview:
        name = r["Issue Name"]
        pages = urls.get(name, [])
        check, module, matched = cross_check(name, pages, found)
        rows.append({
            "issue": name, "category": name.split(":")[0], "type": r["Issue Type"], "priority": r["Issue Priority"],
            "urls": int(r["URLs"]), "pct_of_total": float(r["% of Total"]),
            "description": r["Description"], "how_to_fix": r["How To Fix"],
            "cross_check": check, "own_module": module, "confirmed_urls": matched,
            "pages": pages,
        })
    rows.sort(key=lambda x: (TYPE_ORDER.get(x["type"], 9), PRIORITY_ORDER.get(x["priority"], 9), -x["urls"]))

    issues = [{"id": f"sf|{r['issue']}|{p['page']}", "page": p["page"], "issue": r["issue"]}
              for r in rows for p in r["pages"]]
    count = lambda key, value: sum(1 for r in rows if r[key] == value)
    only_sf = [r for r in rows if r["cross_check"] == "Screaming Frog only"]
    checkable = [r for r in rows if r["own_module"]]
    confirmed = sum(1 for r in checkable if r["cross_check"].startswith("Confirmed"))

    high = count("priority", "High")
    status = "critical" if any(r["type"] == "Issue" and r["priority"] == "High" for r in rows) else \
        "warning" if rows else "ok"
    source = "real SEO Spider crawl" if info.get("source") == "seo_spider_mcp" else "dummy SEO Spider export"
    headline = (f"{len(rows)} issue types ({count('type', 'Issue')} issues, {count('type', 'Warning')} warnings, "
                f"{count('type', 'Opportunity')} opportunities), {high} high priority, "
                f"{confirmed} of {len(checkable)} confirmed by the own crawler")
    kpis = [
        {"label": "URLs crawled", "value": info.get("total_urls")},
        {"label": "Issues", "value": count("type", "Issue")},
        {"label": "Warnings", "value": count("type", "Warning")},
        {"label": "Opportunities", "value": count("type", "Opportunity")},
        {"label": "High priority", "value": high},
        {"label": "Confirmed by own crawler", "value": f"{confirmed}/{len(checkable)}"},
        {"label": "Screaming Frog only", "value": len(only_sf)},
    ]
    return write_output("technical_audit", status, headline, kpis, rows=rows, issues=issues,
                        extra={"source": source, "crawl_info": info})


if __name__ == "__main__":
    main()
