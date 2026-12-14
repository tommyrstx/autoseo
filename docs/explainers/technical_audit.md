# Technical audit (`scripts/technical_audit.py` + `scripts/screaming_frog_agent.py`)

## 1. What problem it solves
The project's own crawler checks a focused set of basics. A full Screaming Frog SEO Spider crawl checks hundreds of things. This module brings the SEO Spider's issues into the dashboard and cross-checks them against the own crawler, so you see what both agree on and what only Screaming Frog found.

## 2. What goes in and what comes out
- **In:** the SEO Spider "Issues" export in `data/screaming_frog/`:
  - `issues_overview.csv`, with the SEO Spider's own columns: Issue Name, Issue Type, Issue Priority, URLs, % of Total, Description, How To Fix
  - `issue_urls.csv`, the URLs behind each issue
  - `crawl_info.json`, which says whether the data is a real crawl or the dummy export
- **Out:** `outputs/latest/technical_audit.json`, one row per issue type, with its cross-check result and URLs.

## 3. How it decides
- **Where the data comes from:**
  - By default, a dummy export (`generate_dummy_data.py`). Its issues match the demo site: the planted problems, plus thin content, near duplicates and missing security headers.
  - With the SEO Spider MCP connected (`docs/screaming-frog-setup.md`), `screaming_frog_agent.py` asks Claude to crawl the live site through the SEO Spider and saves the real Issues report in the same format.
- **Cross-check:** each SEO Spider issue that the own crawler also checks is matched page by page:
  - *Confirmed by Sitemap health / Schema checker / Cluster map:* both crawlers found it on the same pages.
  - *Partly confirmed:* only some pages match.
  - *Screaming Frog only:* the own crawler does not check this.
- **Quick wins:** Screaming Frog-only issues with High or Medium priority become Fix wins. The confirmed ones are already in the list from the own modules.
- **Status:** critical if there is a high-priority "Issue", otherwise warning.

## 4. The three most important lines

```python
CROSS_CHECK = {"Response Codes: Internal Client Error (4xx)": ("sitemap_health", ["not_found"]), ...}
```
A plain lookup table: which own check matches each SEO Spider issue.

```python
matched = sum(1 for p in pages if any((k, p["page"]) in found[module] for k in kinds))
```
Counts how many of the SEO Spider's URLs the own crawler flagged for the same problem.

```python
mcp_servers=[server], tools=[{"type": "mcp_toolset", "mcp_server_name": "seo-spider"}],
```
(in `screaming_frog_agent.py`) Connects Claude to the SEO Spider's MCP server, so Claude can run the crawl and read the report.

## 5. Interview question
**"Why keep your own crawler if you have Screaming Frog?"**
They do different jobs. The own crawler runs in the cloud every week with no computer switched on and no licence. Screaming Frog goes deeper, but needs a licensed app running on a machine. Running both and cross-checking means the weekly run never depends on one laptop being on, and agreement between two independent crawlers makes the findings more trustworthy. In the demo, all 12 issues both can check are confirmed, and Screaming Frog adds 5 the own crawler does not cover.
