"""
Module 2: Cannibalisation finder

Finds search queries where two or more of our own pages compete in Google,
splitting clicks and ranking signals between them.

The rule (thresholds in config.yml):
  A query is cannibalised when 2+ URLs EACH get
  - at least `min_impressions` impressions for it, and
  - at least `min_share` of that query's total impressions.

Severity:
  High   = none of them is in the top 5, and they all rank 5 to 20: the signal is split and nobody wins
  Medium = one URL is in the top 5 (winning), another still gets real impressions
  Low    = everything else that passes the rule (e.g. one URL ranks beyond 20)

Recommendation (follows the severity, so it is easy to explain):
  High   -> Merge and 301 the secondary page into the primary page
  Medium -> Add internal link from secondary to primary (back the winner)
  Low    -> Re-target secondary page (shift its focus to a different query)
The primary page is the one with the most clicks for the query.

Run:  python scripts/cannibalisation.py
"""

import pandas as pd

from common import CONFIG, ROOT, short_path, write_output

RULES = CONFIG["cannibalisation"]
GSC_FILE = ROOT / CONFIG["paths"]["gsc_dir"] / "gsc_current.csv"

RECOMMENDATIONS = {
    "High": ("Merge and 301",
             "Both pages sit on page 1 to 2 and neither wins. Combine the best content into the primary page and "
             "301 the secondary page to it."),
    "Medium": ("Add internal link from secondary to primary",
               "The primary page is already winning. Point the secondary page at it with the query as anchor text, "
               "so Google knows which page to rank."),
    "Low": ("Re-target secondary page",
            "The secondary page only picks up stray impressions. Adjust its title and headings to focus on its own "
            "query instead."),
}


def severity(positions, rules=RULES):
    """positions = ranking positions of the competing URLs."""
    low, high = rules["high_band"]
    if min(positions) <= rules["top_position"]:
        return "Medium"
    if all(low <= p <= high for p in positions):
        return "High"
    return "Low"


def find_cannibalisation(df, rules=RULES):
    """
    df = Search Console rows with columns page, query, clicks, impressions, position.
    Returns one row per cannibalised query.
    """
    results = []
    for query, group in df.groupby("query"):
        total_impressions = group["impressions"].sum()
        if total_impressions == 0:
            continue
        group = group.assign(share=group["impressions"] / total_impressions)

        competing = group[(group["impressions"] >= rules["min_impressions"])
                          & (group["share"] >= rules["min_share"])]
        if len(competing) < 2:
            continue

        competing = competing.sort_values(["clicks", "impressions"], ascending=False)
        level = severity(list(competing["position"]), rules)
        action, why = RECOMMENDATIONS[level]

        urls = []
        for i, r in enumerate(competing.itertuples()):
            urls.append({"page": short_path(r.page), "url": r.page, "role": "primary" if i == 0 else "secondary",
                         "clicks": int(r.clicks), "impressions": int(r.impressions),
                         "share": round(float(r.share), 3), "position": float(r.position)})
        results.append({
            "query": query,
            "total_impressions": int(total_impressions),
            "total_clicks": int(group["clicks"].sum()),
            "urls": urls,
            "severity": level,
            "recommendation": action,
            "reason": why,
        })

    order = {"High": 0, "Medium": 1, "Low": 2}
    return sorted(results, key=lambda r: (order[r["severity"]], -r["total_impressions"]))


def main():
    df = pd.read_csv(GSC_FILE)
    rows = find_cannibalisation(df)

    issues = [{"id": f"cannibal|{r['query']}", "page": r["urls"][0]["page"],
               "issue": f"\"{r['query']}\" split across {len(r['urls'])} pages ({r['severity']})"} for r in rows]
    count = {lvl: sum(r["severity"] == lvl for r in rows) for lvl in ("High", "Medium", "Low")}
    pages = {u["page"] for r in rows for u in r["urls"]}

    status = "critical" if count["High"] else "warning" if rows else "ok"
    headline = (f"{len(rows)} queries split across more than one page "
                f"({count['High']} high, {count['Medium']} medium, {count['Low']} low)") if rows \
        else "No cannibalisation found"
    kpis = [
        {"label": "Queries checked", "value": int(df["query"].nunique())},
        {"label": "Cannibalised queries", "value": len(rows)},
        {"label": "High severity", "value": count["High"]},
        {"label": "Pages involved", "value": len(pages)},
        {"label": "Impressions at stake", "value": sum(r["total_impressions"] for r in rows)},
    ]
    return write_output("cannibalisation", status, headline, kpis, rows=rows, issues=issues)


if __name__ == "__main__":
    main()
