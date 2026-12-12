"""
Module 4: Content decay alert

Compares two 28-day Search Console periods and flags pages that are losing
clicks, with the queries behind the drop.

Rules (thresholds in config.yml):
  - Pages with fewer than `min_baseline_clicks` last period are ignored (too small to judge)
  - Decaying = clicks down 40% or more
  - Declining = clicks down 20 to 40%
  - Growing  = clicks up 20% or more
  - Stable   = everything in between

Alerts go to the GitHub job summary, and to Slack if SLACK_WEBHOOK_URL is set.

Run:  python scripts/content_decay.py
"""

import pandas as pd

import notify
from common import CONFIG, ROOT, short_path, write_output

RULES = CONFIG["content_decay"]
GSC_DIR = ROOT / CONFIG["paths"]["gsc_dir"]
CLASS_ORDER = {"Decaying": 0, "Declining": 1, "Growing": 2, "Stable": 3}


def classify(change, rules=RULES):
    """change = fractional change in clicks, e.g. -0.45 for a 45% drop."""
    if change <= -rules["decaying_drop"]:
        return "Decaying"
    if change <= -rules["declining_drop"]:
        return "Declining"
    if change >= rules["growing_rise"]:
        return "Growing"
    return "Stable"


def page_totals(df):
    """Clicks and impressions per page, plus impression-weighted average position."""
    df = df.assign(weighted_pos=df["position"] * df["impressions"])
    totals = df.groupby("page").agg(clicks=("clicks", "sum"), impressions=("impressions", "sum"),
                                    weighted_pos=("weighted_pos", "sum"))
    totals["position"] = (totals["weighted_pos"] / totals["impressions"]).round(1)
    return totals.drop(columns="weighted_pos")


def losing_queries(page, previous, current, top_n):
    """The queries on this page that lost the most clicks."""
    prev = previous[previous["page"] == page].set_index("query")
    cur = current[current["page"] == page].set_index("query")
    joined = prev[["clicks", "position"]].join(cur[["clicks", "position"]], how="outer",
                                                lsuffix="_prev", rsuffix="_cur").fillna(0)
    joined["lost"] = joined["clicks_prev"] - joined["clicks_cur"]
    worst = joined[joined["lost"] > 0].sort_values("lost", ascending=False).head(top_n)
    return [{"query": q, "clicks_prev": int(r.clicks_prev), "clicks_cur": int(r.clicks_cur),
             "lost_clicks": int(r.lost), "position_prev": round(r.position_prev, 1),
             "position_cur": round(r.position_cur, 1),
             "position_change": round(r.position_cur - r.position_prev, 1)}
            for q, r in worst.iterrows()]


def compare_periods(previous, current, rules=RULES):
    """Returns (rows for pages we judged, list of pages skipped for low traffic)."""
    before, after = page_totals(previous), page_totals(current)
    rows, skipped = [], []
    for page in before.index.union(after.index):
        b = before.loc[page] if page in before.index else None
        a = after.loc[page] if page in after.index else None
        clicks_prev = int(b["clicks"]) if b is not None else 0
        clicks_cur = int(a["clicks"]) if a is not None else 0

        if clicks_prev < rules["min_baseline_clicks"]:
            skipped.append({"page": short_path(page), "clicks_prev": clicks_prev, "clicks_cur": clicks_cur})
            continue

        change = (clicks_cur - clicks_prev) / clicks_prev
        label = classify(change, rules)
        pos_prev = float(b["position"])
        pos_cur = float(a["position"]) if a is not None else None
        rows.append({
            "page": short_path(page), "url": page, "class": label,
            "clicks_prev": clicks_prev, "clicks_cur": clicks_cur,
            "click_change": clicks_cur - clicks_prev, "change_pct": round(change * 100, 1),
            "impressions_prev": int(b["impressions"]), "impressions_cur": int(a["impressions"]) if a is not None else 0,
            "position_prev": pos_prev, "position_cur": pos_cur,
            "position_change": round(pos_cur - pos_prev, 1) if pos_cur is not None else None,
            "top_losing_queries": (losing_queries(page, previous, current, rules["top_queries"])
                                   if label in ("Decaying", "Declining") else []),
        })
    rows.sort(key=lambda r: (CLASS_ORDER[r["class"]], r["change_pct"]))
    return rows, skipped


def alert_markdown(rows):
    """The job summary section: one line per losing page, with its worst query."""
    losing = [r for r in rows if r["class"] in ("Decaying", "Declining")]
    if not losing:
        return "### Content decay\nNo pages lost more than 20% of clicks."
    lines = ["### Content decay alert", "", "| Page | Class | Clicks | Change | Biggest loss |", "|---|---|---|---|---|"]
    for r in losing:
        q = r["top_losing_queries"][0] if r["top_losing_queries"] else None
        loss = (f"\"{q['query']}\" -{q['lost_clicks']} clicks (position {q['position_prev']} to {q['position_cur']})"
                if q else "")
        lines.append(f"| `{r['page']}` | {r['class']} | {r['clicks_prev']} to {r['clicks_cur']} | "
                     f"{r['change_pct']}% | {loss} |")
    return "\n".join(lines)


def slack_text(rows):
    losing = [r for r in rows if r["class"] in ("Decaying", "Declining")]
    lines = [f":chart_with_downwards_trend: Content decay: {len(losing)} pages lost 20%+ of clicks"]
    lines += [f"• {r['page']}: {r['change_pct']}% ({r['class']})" for r in losing]
    return "\n".join(lines)


def main(send_alerts=True):
    previous = pd.read_csv(GSC_DIR / "gsc_previous.csv")
    current = pd.read_csv(GSC_DIR / "gsc_current.csv")
    rows, skipped = compare_periods(previous, current)

    count = {c: sum(r["class"] == c for r in rows) for c in CLASS_ORDER}
    losing = count["Decaying"] + count["Declining"]
    issues = [{"id": f"{r['class'].lower()}|{r['page']}", "page": r["page"],
               "issue": f"{r['class']}: clicks {r['change_pct']}%"}
              for r in rows if r["class"] in ("Decaying", "Declining")]

    status = "critical" if count["Decaying"] else "warning" if count["Declining"] else "ok"
    headline = (f"{losing} pages lost more than {int(RULES['declining_drop'] * 100)}% of clicks "
                f"({count['Decaying']} decaying, {count['Declining']} declining), {count['Growing']} growing")
    kpis = [
        {"label": "Pages checked", "value": len(rows)},
        {"label": "Decaying", "value": count["Decaying"]},
        {"label": "Declining", "value": count["Declining"]},
        {"label": "Stable", "value": count["Stable"]},
        {"label": "Growing", "value": count["Growing"]},
        {"label": "Clicks lost (losing pages)", "value": -sum(r["click_change"] for r in rows
                                                               if r["class"] in ("Decaying", "Declining"))},
    ]
    md = alert_markdown(rows)
    result = write_output("content_decay", status, headline, kpis, rows=rows, issues=issues,
                          extra={"skipped_low_traffic": skipped, "alert_markdown": md})

    # When run on its own, send the alert. run_all.py sends it itself, after the summary table.
    if send_alerts:
        notify.add_to_job_summary(md)
        if losing:
            notify.send_slack(slack_text(rows))
    return result


if __name__ == "__main__":
    main()
