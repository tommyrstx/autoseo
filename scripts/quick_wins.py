"""
Module 7: Quick wins

One ranked to-do list that combines four kinds of opportunity:
  Keyword  - queries ranking just off the top spots, where a small push brings real clicks (Search Console)
  Backlink - links being lost (backlinks to broken pages), and sites that link to competitors but not to the site (Semrush)
  GEO      - AI prompts where competitors are mentioned and the site is not (Semrush AI visibility)
  Fix      - the most important findings from the six checking modules

Every win gets an impact (High / Medium / Low) and an effort:
  S = under an hour, M = about half a day, L = ongoing work such as outreach
and is ranked by impact x impact / effort (impact counts double), so big, easy wins come first
and a high-impact job outranks a small tidy-up even if it takes longer.

Run after the other modules:  python scripts/quick_wins.py
"""

import csv
import json
from collections import defaultdict

import pandas as pd

from common import CONFIG, ROOT, short_path, write_output

RULES = CONFIG["quick_wins"]
BRAND = CONFIG["reporting"]["brand"]
PATHS = CONFIG["paths"]
LATEST = ROOT / PATHS["outputs_latest"]

IMPACT = {"High": 3, "Medium": 2, "Low": 1}
EFFORT = {"S": 1, "M": 2, "L": 3}
EFFORT_LABEL = {"S": "Under an hour", "M": "About half a day", "L": "Ongoing (outreach)"}


def benchmark_ctr(position):
    """Typical click-through rate at a Google position (position 1 is about 30%)."""
    return min(0.32, 0.32 / max(position, 1) ** 0.95)


def win(kind, title, page, why, action, impact, effort, source, est_clicks=None, copy_extra=""):
    page_path = short_path(page) if page.startswith("http") else page
    return {
        "id": f"{kind}|{title}",
        "type": kind, "title": title, "page": page_path, "why": why, "action": action,
        "impact": impact, "effort": effort, "effort_label": EFFORT_LABEL[effort],
        "est_clicks": est_clicks, "source": source,
        "score": round(IMPACT[impact] ** 2 / EFFORT[effort], 2),
        "copy_text": action + (f"\n\n{copy_extra}" if copy_extra else ""),
    }


def load(name):
    f = LATEST / f"{name}.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


# ---------------------------------------------------------------------------
# Keyword wins (Search Console)
# ---------------------------------------------------------------------------

def keyword_wins():
    df = pd.read_csv(ROOT / PATHS["gsc_dir"] / "gsc_current.csv")
    low, high = RULES["striking_distance"]
    best_per_page = {}
    for r in df.itertuples():
        if not (low <= r.position <= high and r.impressions >= RULES["min_impressions"]):
            continue
        # Extra clicks if the page climbs a few places for this query (a realistic, not best-case, estimate)
        target = max(RULES["best_position"], r.position - RULES["places_gained"])
        gain = round(r.impressions * max(0.0, benchmark_ctr(target) - r.ctr))
        if gain >= RULES["min_extra_clicks"] and gain > best_per_page.get(r.page, (0, None))[0]:
            best_per_page[r.page] = (gain, r)

    top = sorted(best_per_page.values(), key=lambda x: -x[0])[:RULES["max_keyword_wins"]]
    wins = []
    for gain, r in top:
        target = max(RULES["best_position"], round(r.position - RULES["places_gained"]))
        impact = "High" if gain >= 60 else "Medium" if gain >= 30 else "Low"
        wins.append(win(
            "Keyword", f"Push \"{r.query}\" from position {r.position} towards {target}", r.page,
            f"{r.impressions:,} impressions but only {r.clicks} clicks in 28 days. Climbing {RULES['places_gained']} "
            f"places is worth about {gain} extra clicks a month.",
            f"Optimise {short_path(r.page)} for \"{r.query}\": put the phrase in the title and H1, answer it in the "
            f"first paragraph, and add 1 or 2 internal links to the page with \"{r.query}\" as the anchor.",
            impact, "M", "Search Console", est_clicks=gain))
    return wins


# ---------------------------------------------------------------------------
# Backlink wins (Semrush backlinks + backlink gap)
# ---------------------------------------------------------------------------

def backlink_wins(cluster):
    wins, handled_pages = [], set()

    # Links we are losing: other sites link to pages that are missing or redirect
    for i in (cluster or {}).get("issues", []):
        if i["type"] == "broken_backlinks":
            handled_pages.add(i["page"])
            wins.append(win("Backlink", f"Reclaim backlinks to {i['page']}", i["page"],
                            i["issue"] + ". Their authority is not reaching the site.",
                            i["suggestion"] + " Also take the URL out of the sitemap if it stays gone.",
                            "High", "S", "Semrush backlinks"))

    # Pages with search demand but no backlinks at all
    gsc = pd.read_csv(ROOT / PATHS["gsc_dir"] / "gsc_current.csv").groupby("page")["impressions"].sum()
    for row in (cluster or {}).get("rows", []):
        url = CONFIG["site"]["live_url"] + row["page"].lstrip("/")
        if row.get("referring_domains") == 0 and gsc.get(url, 0) >= 1000:
            wins.append(win("Backlink", f"Earn first backlinks for {row['page']}", row["page"],
                            f"{int(gsc[url]):,} impressions in 28 days but no other website links to it.",
                            f"Build 2 or 3 links to {row['page']}: pitch it to the sites in the backlink gap list, "
                            f"or link to it from guest posts on related topics.",
                            "Medium", "L", "Semrush backlinks"))

    # Backlink gap: strong sites that link to several competitors but not to us
    with open(ROOT / PATHS["backlink_gap_file"], encoding="utf-8") as f:
        for r in csv.DictReader(f):
            authority, count = int(r["authority_score"]), int(r["competitor_count"])
            if authority < RULES["min_gap_authority"] or count < RULES["min_gap_competitors"]:
                continue
            wins.append(win("Backlink", f"Get a link from {r['domain']}", r["suggested_page"],
                            f"Authority {authority}. Already links to {r['links_to_competitors']}, but not to {BRAND}.",
                            f"Pitch {short_path(r['suggested_page'])} to {r['domain']}: show why it is a better or "
                            f"newer resource than the competitor pages they link to.",
                            "High" if authority >= 60 else "Medium", "L", "Semrush backlink gap"))
    return wins, handled_pages


# ---------------------------------------------------------------------------
# GEO wins (Semrush AI visibility)
# ---------------------------------------------------------------------------

def geo_wins():
    df = pd.read_csv(ROOT / PATHS["ai_prompts_file"]).fillna("")
    wins = []
    for (prompt, page), g in df.groupby(["prompt", "related_page"]):
        ours = int(g["brewline_mentioned"].sum())
        theirs = int((g["competitors_mentioned"] != "").sum())
        if ours > RULES["geo_max_our_platforms"] or theirs < RULES["geo_min_competitor_platforms"]:
            continue
        rivals = sorted({c for cell in g["competitors_mentioned"] for c in cell.split("; ") if c})
        wins.append(win("GEO", f"Get cited for \"{prompt}\"", page,
                        f"AI answers on {theirs} of {len(g)} platforms mention {', '.join(rivals)}, and none mention {BRAND}.",
                        f"Make {short_path(page)} the clearest answer to \"{prompt}\": a direct 2 to 3 sentence answer "
                        f"near the top, a short FAQ, up-to-date facts, and FAQPage schema. AI tools quote pages that "
                        f"answer the question plainly.",
                        "Medium", "M", "Semrush AI visibility"))
    return wins


# ---------------------------------------------------------------------------
# Fix wins (from the six checking modules)
# ---------------------------------------------------------------------------

def fix_wins(skip_pages):
    wins = []
    sitemap = load("sitemap_health") or {"issues": []}
    for i in sitemap["issues"]:
        if i["severity"] == "notice" or (i["type"] in ("not_found", "redirect_page") and i["page"] in skip_pages):
            continue                                   # broken pages with backlinks are already a Backlink win
        wins.append(win("Fix", f"{i['issue']}: {i['page']}", i["page"], i["detail"], i["fix"],
                        "High" if i["severity"] == "error" else "Medium", "S", "Sitemap health"))

    schema = load("schema_checker") or {"rows": []}
    for r in schema["rows"]:
        if r["status"] == "ok":
            continue
        snippets = "\n\n".join(r["snippets"].values())
        wins.append(win("Fix", f"Fix schema on {r['page']}", r["page"],
                        "Missing or broken structured data: " + ", ".join(
                            (["invalid JSON-LD"] if r["invalid_json"] else []) + r["missing_types"] +
                            [f"{t} missing {', '.join(p)}" for t, p in r["missing_properties"].items()]) + ".",
                        r["fix"], "Medium" if r["status"] == "error" else "Low", "S", "Schema checker",
                        copy_extra=snippets))

    cluster = load("cluster_map") or {"issues": []}
    seen = set()
    for i in cluster["issues"]:
        if i["type"] in ("no_backlinks", "broken_backlinks", "weak_inbound") or not i.get("suggestion"):
            continue
        if i["suggestion"] in seen:                    # orphan and "pillar missing link" share the same fix
            continue
        seen.add(i["suggestion"])
        wins.append(win("Fix", i["issue"] + f": {i['page']}", i["page"], i["issue"] + ".", i["suggestion"],
                        "Medium" if i["type"] != "wrong_cluster" else "Low",
                        "S" if i["type"] != "wrong_cluster" else "M", "Cluster map"))

    cannibal = load("cannibalisation") or {"rows": []}
    for r in cannibal["rows"]:
        pages = " and ".join(u["page"] for u in r["urls"])
        effort = "M" if r["severity"] == "High" else "S"
        wins.append(win("Fix", f"Stop \"{r['query']}\" being split across pages", r["urls"][0]["page"],
                        f"{pages} compete for \"{r['query']}\" ({r['severity']} severity).",
                        f"{r['recommendation']}. {r['reason']}", r["severity"], effort, "Cannibalisation"))

    # Screaming Frog: issues only the full SEO Spider crawl found (the rest are already listed above)
    audit = load("technical_audit") or {"rows": []}
    for r in audit["rows"]:
        if r["cross_check"] != "Screaming Frog only" or r["priority"] == "Low":
            continue
        examples = ", ".join(p["page"] for p in r["pages"][:3]) + (" ..." if len(r["pages"]) > 3 else "")
        wins.append(win("Fix", f"{r['issue']} ({r['urls']} URLs)", r["pages"][0]["page"] if r["pages"] else "/",
                        f"{r['description']} Found by the Screaming Frog crawl on {r['urls']} URLs, e.g. {examples}",
                        r["how_to_fix"], r["priority"], "M" if r["category"] == "Content" else "S", "Screaming Frog"))

    decay = load("content_decay") or {"rows": []}
    for r in decay["rows"]:
        if r["class"] not in ("Decaying", "Declining"):
            continue
        q = r["top_losing_queries"][0] if r["top_losing_queries"] else None
        why = f"Clicks {r['clicks_prev']} to {r['clicks_cur']} ({r['change_pct']}%)" + (
            f", mostly \"{q['query']}\" (position {q['position_prev']} to {q['position_cur']})." if q else ".")
        wins.append(win("Fix", f"Refresh {r['page']} ({r['class'].lower()})", r["page"], why,
                        f"Update {r['page']}: refresh facts and dates, expand the section that answers "
                        f"\"{q['query'] if q else 'the main query'}\", and compare it with the pages now ranking above it.",
                        "High" if r["class"] == "Decaying" else "Medium", "M", "Content decay",
                        est_clicks=-r["click_change"]))
    return wins


# ---------------------------------------------------------------------------

def main():
    cluster = load("cluster_map")
    blinks, handled = backlink_wins(cluster)
    wins = keyword_wins() + blinks + geo_wins() + fix_wins(handled)
    wins.sort(key=lambda w: (-w["score"], -IMPACT[w["impact"]], -(w["est_clicks"] or 0)))
    for n, w in enumerate(wins, 1):
        w["rank"] = n

    by_type = defaultdict(int)
    for w in wins:
        by_type[w["type"]] += 1
    high = sum(w["impact"] == "High" for w in wins)
    quick = sum(w["effort"] == "S" for w in wins)
    clicks = sum(w["est_clicks"] or 0 for w in wins if w["type"] == "Keyword")

    headline = f"{len(wins)} quick wins: {high} high impact, {quick} take under an hour"
    kpis = [
        {"label": "Quick wins", "value": len(wins)},
        {"label": "High impact", "value": high},
        {"label": "Under an hour", "value": quick},
        {"label": "Keyword upside (clicks / 28 days)", "value": clicks},
        {"label": "Keyword", "value": by_type["Keyword"]},
        {"label": "Backlink", "value": by_type["Backlink"]},
        {"label": "GEO", "value": by_type["GEO"]},
        {"label": "Fix", "value": by_type["Fix"]},
    ]
    issues = [{"id": w["id"], "page": w["page"], "issue": w["title"]} for w in wins]
    return write_output("quick_wins", "warning" if high else "ok", headline, kpis, rows=wins, issues=issues)


if __name__ == "__main__":
    main()
