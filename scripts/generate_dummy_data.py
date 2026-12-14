"""
Generates realistic dummy SEO data for the demo site.

1. Semrush-style weekly position snapshots (US database)  -> data/semrush/
2. Search Console-style exports for two 28-day periods       -> data/gsc/

Repeatable: every number comes from a random generator seeded with a fixed seed
plus the week, so the same week always gives the same data, and each new week
gives a new, slightly different snapshot. That is what lets the rank tracker
show real week-to-week movement.

Run:            python scripts/generate_dummy_data.py
Pretend week:   python scripts/generate_dummy_data.py --week 2026-W51
"""

import argparse
import csv
import math
import random
from datetime import date, timedelta
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG = yaml.safe_load(open(ROOT / "config.yml"))
BASE_URL = CONFIG["site"]["live_url"]
SEMRUSH_DIR = ROOT / CONFIG["paths"]["semrush_dir"]
GSC_DIR = ROOT / CONFIG["paths"]["gsc_dir"]

SEED = 2026
HISTORY_WEEKS = 8

# ---------------------------------------------------------------------------
# Keywords tracked in Semrush: (keyword, page path, base monthly volume, typical position, style)
# style: steady = small wobble, wave = slow climb and fall, swing = big jumps week to week
# ---------------------------------------------------------------------------
KEYWORDS = [
    ("coffee brewing methods", "blog/brewing-methods/", 2900, 6, "wave"),
    ("how to make coffee", "blog/brewing-methods/", 18100, 24, "steady"),
    ("pour over coffee", "blog/brewing-methods/pour-over-guide/", 6600, 4, "steady"),
    ("v60 recipe", "blog/brewing-methods/pour-over-guide/", 2400, 9, "wave"),
    ("french press", "blog/brewing-methods/french-press-guide/", 14800, 3, "steady"),
    ("french press ratio", "blog/brewing-methods/french-press-guide/", 1900, 5, "steady"),
    ("cold brew", "blog/brewing-methods/cold-brew-guide/", 22200, 8, "wave"),
    ("cold brew ratio", "blog/brewing-methods/cold-brew-guide/", 2900, 6, "steady"),
    ("aeropress recipes", "blog/brewing-methods/aeropress-recipes/", 1600, 7, "wave"),
    ("espresso at home", "blog/brewing-methods/espresso-at-home/", 1300, 14, "swing"),
    ("moka pot", "blog/brewing-methods/moka-pot-guide/", 9900, 9, "wave"),
    ("chemex", "blog/brewing-methods/chemex-guide/", 5400, 18, "wave"),
    ("turkish coffee", "blog/brewing-methods/turkish-coffee/", 8100, 12, "swing"),
    ("siphon coffee", "blog/brewing-methods/siphon-brewing/", 880, 5, "steady"),
    ("coffee beans", "blog/coffee-beans/", 27100, 21, "wave"),
    ("best coffee beans", "blog/coffee-beans/", 6600, 16, "swing"),
    ("arabica vs robusta", "blog/coffee-beans/arabica-vs-robusta/", 4400, 5, "wave"),
    ("single origin coffee", "blog/coffee-beans/single-origin-vs-blend/", 1300, 11, "wave"),
    ("light vs dark roast", "blog/coffee-beans/light-vs-dark-roast/", 2400, 8, "steady"),
    ("dark roast coffee", "blog/coffee-beans/light-vs-dark-roast/", 3600, 19, "swing"),
    ("ethiopian coffee", "blog/coffee-beans/ethiopian-coffee-guide/", 2900, 10, "wave"),
    ("colombian coffee", "blog/coffee-beans/colombian-coffee-guide/", 3600, 13, "steady"),
    ("how to store coffee beans", "blog/coffee-beans/how-to-store-coffee-beans/", 1600, 3, "steady"),
    ("decaf coffee", "blog/coffee-beans/decaf-explained/", 9900, 28, "swing"),
    ("kona coffee", "blog/coffee-beans/kona-coffee-guide/", 4400, 11, "swing"),
    ("coffee processing methods", "blog/coffee-beans/coffee-processing-methods/", 590, 7, "steady"),
    ("coffee equipment", "blog/coffee-equipment/", 1900, 15, "wave"),
    ("burr grinder", "blog/coffee-equipment/best-burr-grinders/", 8100, 6, "wave"),
    ("best coffee grinder", "blog/coffee-equipment/best-burr-grinders/", 12100, 12, "swing"),
    ("coffee scale", "blog/coffee-equipment/best-coffee-scales/", 4400, 4, "steady"),
    ("best french press", "blog/coffee-equipment/french-press-buying-guide/", 3600, 10, "wave"),
    ("cold brew maker", "blog/coffee-equipment/cold-brew-makers/", 6600, 9, "wave"),
    ("gooseneck kettle", "blog/coffee-equipment/gooseneck-kettles/", 5400, 7, "steady"),
    ("espresso machine for beginners", "blog/coffee-equipment/espresso-machines-for-beginners/", 1900, 13, "swing"),
    ("milk frother", "blog/coffee-equipment/milk-frothers/", 22200, 26, "wave"),
    ("coffee filters", "blog/coffee-equipment/coffee-filters-guide/", 3600, 34, "steady"),
    ("how to clean coffee maker", "blog/coffee-equipment/cleaning-your-coffee-kit/", 6600, 17, "wave"),
    ("descale coffee machine", "blog/coffee-equipment/cleaning-your-coffee-kit/", 4400, 22, "swing"),
    ("coffee journal", "", 1000, 2, "steady"),
    ("brewline", "", 320, 1, "steady"),
]

# Keyword database(s) to track. One database: Semrush US.
# volume = multiplier on the base volumes above; harder_by = how much harder it is to rank there
MARKETS = {"us": {"volume": 3.2, "harder_by": 0}}


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def rng_for(*parts):
    """A random generator that always gives the same numbers for the same inputs."""
    return random.Random("-".join(str(p) for p in [SEED, *parts]))


def iso_week_label(d):
    year, week, _ = d.isocalendar()
    return f"{year}-W{week:02d}"


def monday_of(label):
    """'2026-W50' -> the Monday of that week."""
    year, week = label.split("-W")
    return date.fromisocalendar(int(year), int(week), 1)


def expected_ctr(position):
    """Rough click-through rate by Google position (position 1 ~ 30%)."""
    return min(0.32, 0.32 / position ** 0.95)


# ---------------------------------------------------------------------------
# 1. Semrush weekly snapshots
# ---------------------------------------------------------------------------

def position_for(keyword, base, style, market, monday):
    """Where a keyword ranks in a given week. Same inputs always give the same answer."""
    week_number = monday.toordinal() // 7                      # a counter that goes up by 1 each week
    fixed = rng_for("shape", keyword, market)                  # this keyword's personality in this market
    weekly = rng_for("week", keyword, market, iso_week_label(monday))  # this week's noise

    start = base + MARKETS[market]["harder_by"] + fixed.uniform(-2, 2)
    if style == "steady":
        pos = start + weekly.gauss(0, 0.8)
    elif style == "wave":
        # A slow wave: climbs for a few weeks, then slides back (period 6 to 12 weeks)
        period = fixed.randint(6, 12)
        phase = fixed.uniform(0, period)
        pos = start + fixed.uniform(3, 6) * math.sin(2 * math.pi * (week_number + phase) / period) \
            + weekly.gauss(0, 1)
    else:  # swing
        pos = start + weekly.gauss(0, 6)

    return max(1, min(100, round(pos)))


def semrush_snapshot(market, monday):
    previous_monday = monday - timedelta(weeks=1)
    rows = []
    for keyword, path, volume, base, style in KEYWORDS:
        rows.append({
            "keyword": keyword,
            "position": position_for(keyword, base, style, market, monday),
            "previous_position": position_for(keyword, base, style, market, previous_monday),
            "search_volume": int(round(volume * MARKETS[market]["volume"], -1)),
            "url": BASE_URL + path,
        })
    # Share of estimated traffic, like Semrush's "Traffic %" column
    traffic = [r["search_volume"] * expected_ctr(r["position"]) for r in rows]
    total = sum(traffic)
    for r, t in zip(rows, traffic):
        r["traffic_pct"] = round(100 * t / total, 2)
    return rows


def write_semrush(current_monday):
    SEMRUSH_DIR.mkdir(parents=True, exist_ok=True)
    written = []
    for i in range(HISTORY_WEEKS - 1, -1, -1):              # oldest week first
        monday = current_monday - timedelta(weeks=i)
        label = iso_week_label(monday)
        for market in MARKETS:
            out = SEMRUSH_DIR / f"{market}_{label}.csv"
            write_csv(out, semrush_snapshot(market, monday),
                      ["keyword", "position", "previous_position", "search_volume", "url", "traffic_pct"])
            written.append(out.name)
    return written


# ---------------------------------------------------------------------------
# 2. Search Console exports (previous 28 days vs current 28 days)
# ---------------------------------------------------------------------------
# For each page: its trend and its queries as (query, impressions last period, position last period).
# trend: stable, growing, declining (clicks -20 to -40%), decaying (clicks -40% or more)

GSC_PAGES = {
    "": ("stable", [("brewline", 900, 1.2), ("brewline coffee", 400, 1.5), ("coffee journal", 1300, 2.4)]),
    "about/": ("stable", [("brewline about", 60, 1.8)]),
    "contact/": ("stable", [("brewline contact", 40, 1.6)]),
    "blog/brewing-methods/": ("stable", [("coffee brewing methods", 2600, 6.1), ("how to make coffee", 4200, 22.0),
                                         ("types of coffee brewing", 700, 9.3)]),
    "blog/brewing-methods/pour-over-guide/": ("stable", [("pour over coffee", 5200, 4.1), ("v60 recipe", 1800, 8.7),
                                                         ("pour over ratio", 900, 5.2)]),
    "blog/brewing-methods/french-press-guide/": ("stable", [("french press", 3000, 3.2), ("french press ratio", 1500, 4.8),
                                                            ("how to use a french press", 1100, 3.9)]),
    "blog/brewing-methods/cold-brew-guide/": ("stable", [("cold brew", 2400, 8.4), ("cold brew ratio", 2000, 5.9),
                                                         ("how to make cold brew", 1600, 6.5)]),
    "blog/brewing-methods/aeropress-recipes/": ("declining", [("aeropress recipes", 1400, 5.1), ("inverted aeropress", 700, 6.3)]),
    "blog/brewing-methods/espresso-at-home/": ("stable", [("espresso at home", 1000, 13.5), ("burr grinder", 40, 38.0)]),
    "blog/brewing-methods/moka-pot-guide/": ("decaying", [("moka pot", 4800, 4.2), ("how to use a moka pot", 1900, 3.6),
                                                          ("stovetop espresso", 800, 7.4)]),
    "blog/brewing-methods/chemex-guide/": ("stable", [("chemex", 1200, 17.6), ("chemex recipe", 500, 12.2)]),
    "blog/brewing-methods/turkish-coffee/": ("stable", [("turkish coffee", 2900, 11.8), ("how to make turkish coffee", 900, 8.1)]),
    "blog/brewing-methods/siphon-brewing/": ("stable", [("siphon coffee", 700, 5.3), ("vacuum coffee maker", 300, 9.0)]),
    "blog/coffee-beans/": ("stable", [("coffee beans", 6100, 20.5), ("best coffee beans", 2300, 15.8)]),
    "blog/coffee-beans/arabica-vs-robusta/": ("decaying", [("arabica vs robusta", 3900, 4.6), ("arabica beans", 700, 12.0),
                                                           ("robusta coffee", 900, 6.8)]),
    "blog/coffee-beans/single-origin-vs-blend/": ("stable", [("single origin coffee", 1000, 10.9), ("coffee blend", 400, 14.2)]),
    "blog/coffee-beans/light-vs-dark-roast/": ("stable", [("light vs dark roast", 1900, 7.7), ("dark roast coffee", 1200, 18.6)]),
    "blog/coffee-beans/ethiopian-coffee-guide/": ("growing", [("ethiopian coffee", 1800, 9.8), ("yirgacheffe", 600, 11.5)]),
    "blog/coffee-beans/colombian-coffee-guide/": ("stable", [("colombian coffee", 2200, 12.9), ("colombian coffee beans", 600, 10.1)]),
    "blog/coffee-beans/how-to-store-coffee-beans/": ("stable", [("how to store coffee beans", 1500, 3.1), ("freeze coffee beans", 800, 4.4)]),
    "blog/coffee-beans/decaf-explained/": ("stable", [("decaf coffee", 300, 29.0)]),
    "blog/coffee-beans/coffee-processing-methods/": ("stable", [("coffee processing methods", 500, 6.9), ("arabica beans", 150, 31.0),
                                                                ("washed vs natural coffee", 300, 5.5)]),
    "blog/coffee-equipment/": ("stable", [("coffee equipment", 1500, 14.6), ("coffee gear", 500, 12.3)]),
    "blog/coffee-equipment/best-burr-grinders/": ("stable", [("burr grinder", 1800, 4.0), ("best coffee grinder", 3900, 11.7)]),
    "blog/coffee-equipment/best-coffee-scales/": ("declining", [("coffee scale", 2600, 4.2), ("best coffee scale", 900, 5.6)]),
    "blog/coffee-equipment/french-press-buying-guide/": ("stable", [("french press", 900, 9.5), ("best french press", 1700, 9.9)]),
    "blog/coffee-equipment/cold-brew-makers/": ("growing", [("cold brew", 1100, 11.2), ("cold brew maker", 2300, 8.8)]),
    "blog/coffee-equipment/gooseneck-kettles/": ("stable", [("gooseneck kettle", 2100, 6.8), ("pour over kettle", 600, 8.4)]),
    "blog/coffee-equipment/espresso-machines-for-beginners/": ("growing", [("espresso machine for beginners", 1500, 12.6),
                                                                            ("best beginner espresso machine", 700, 10.4)]),
    "blog/coffee-equipment/milk-frothers/": ("stable", [("milk frother", 4800, 25.4), ("how to froth milk", 1300, 9.6)]),
    "blog/coffee-equipment/coffee-filters-guide/": ("stable", [("coffee filters", 900, 33.5)]),
    "blog/coffee-equipment/cleaning-your-coffee-kit/": ("stable", [("how to clean coffee maker", 2000, 16.9),
                                                                   ("descale coffee machine", 1100, 21.7)]),
}


def current_period(trend, rank, impressions, position, rng):
    """
    Turn last period's (impressions, position) into this period's, based on the page trend.
    rank = 0 for the page's biggest query, 1 for the next, and so on.
    Clicks are worked out later from impressions x expected CTR at that position.
    """
    if trend == "decaying":
        # The main queries take the biggest hit, like a competitor overtaking you
        imp_change, pos_change = (0.70, 2.8) if rank < 2 else (0.90, 1.0)
    elif trend == "declining":
        imp_change, pos_change = (0.88, 1.0)
    elif trend == "growing":
        imp_change, pos_change = (1.20, -1.3)
    else:
        imp_change, pos_change = (1.0, 0.0)

    new_imp = impressions * imp_change * rng.uniform(0.96, 1.04)
    new_pos = max(1.0, position + pos_change + rng.uniform(-0.3, 0.3))
    return new_imp, new_pos


def gsc_row(path, query, impressions, position):
    impressions = int(round(impressions))
    clicks = int(round(impressions * expected_ctr(position)))
    return {
        "page": BASE_URL + path,
        "query": query,
        "clicks": clicks,
        "impressions": impressions,
        "ctr": round(clicks / impressions, 4) if impressions else 0,
        "position": round(position, 1),
    }


def write_gsc(week_label):
    GSC_DIR.mkdir(parents=True, exist_ok=True)
    previous, current = [], []
    for path, (trend, queries) in GSC_PAGES.items():
        # Sort so rank 0 is the biggest query
        for rank, (query, imp, pos) in enumerate(sorted(queries, key=lambda q: -q[1])):
            rng = rng_for("gsc", path, query, week_label)
            prev_imp = imp * rng.uniform(0.97, 1.03)
            previous.append(gsc_row(path, query, prev_imp, pos))
            cur_imp, cur_pos = current_period(trend, rank, prev_imp, pos, rng)
            current.append(gsc_row(path, query, cur_imp, cur_pos))

    cols = ["page", "query", "clicks", "impressions", "ctr", "position"]
    write_csv(GSC_DIR / "gsc_previous.csv", previous, cols)
    write_csv(GSC_DIR / "gsc_current.csv", current, cols)
    return previous, current


# ---------------------------------------------------------------------------
# 3. Search Console DAILY history (for the reporting page's date filter)
# ---------------------------------------------------------------------------
# The two 28-day exports above are the source of truth. Here we spread those
# totals across the days of each period, so the reporting page and the content
# decay module always agree. Older days continue the previous period's level.

DAILY_HISTORY_DAYS = 182
WEEKDAY_FACTOR = [1.06, 1.08, 1.06, 1.03, 0.98, 0.86, 0.80]     # Monday ... Sunday


def page_period_totals(rows):
    totals = {}
    for r in rows:
        t = totals.setdefault(r["page"], {"clicks": 0, "impressions": 0, "weighted": 0.0})
        t["clicks"] += r["clicks"]
        t["impressions"] += r["impressions"]
        t["weighted"] += r["position"] * r["impressions"]
    for t in totals.values():
        t["position"] = t["weighted"] / t["impressions"] if t["impressions"] else 0
    return totals


def spread(total, days, rng):
    """Split a period total across days with a weekday pattern and a little noise."""
    weights = [WEEKDAY_FACTOR[d.weekday()] * rng.uniform(0.9, 1.1) for d in days]
    scale = total / sum(weights)
    return [round(w * scale) for w in weights]


def write_gsc_daily(previous, current, end_day):
    prev_t, cur_t = page_period_totals(previous), page_period_totals(current)
    all_days = [end_day - timedelta(days=i) for i in range(DAILY_HISTORY_DAYS - 1, -1, -1)]
    cur_days, prev_days, older_days = all_days[-28:], all_days[-56:-28], all_days[:-56]

    rows = []
    for page in cur_t:
        rng = rng_for("gsc_daily", page, end_day.isoformat())
        p, c = prev_t[page], cur_t[page]
        # Older history: the previous period's level, a touch lower the further back we go
        older_level = [p["clicks"] / 28 * (0.88 + 0.12 * i / len(older_days)) for i in range(len(older_days))]
        clicks = [round(v * WEEKDAY_FACTOR[d.weekday()] * rng.uniform(0.85, 1.15)) for v, d in zip(older_level, older_days)]
        clicks += spread(p["clicks"], prev_days, rng) + spread(c["clicks"], cur_days, rng)
        impr_ratio_old = p["impressions"] / max(p["clicks"], 1)
        impressions = [round(cl * impr_ratio_old * rng.uniform(0.95, 1.05)) for cl in clicks[:len(older_days)]]
        impressions += spread(p["impressions"], prev_days, rng) + spread(c["impressions"], cur_days, rng)
        for i, d in enumerate(all_days):
            base = c["position"] if d in cur_days else p["position"]
            rows.append({"date": d.isoformat(), "page": page, "clicks": clicks[i],
                         "impressions": max(impressions[i], clicks[i]),
                         "position": round(max(1.0, base + rng.uniform(-0.4, 0.4)), 1)})
    write_csv(GSC_DIR / "gsc_daily.csv", rows, ["date", "page", "clicks", "impressions", "position"])
    return len(rows)


# ---------------------------------------------------------------------------
# 4. Semrush backlinks + backlink gap
# ---------------------------------------------------------------------------
# Referring domains per page. Several spokes have none on purpose (they show as
# unconnected branches in the cluster tree), and the missing Kona page (404)
# still has backlinks pointing at it: links we are losing.

REFERRING_DOMAINS = {
    "": 24, "blog/brewing-methods/": 18, "blog/coffee-beans/": 15, "blog/coffee-equipment/": 12,
    "blog/brewing-methods/pour-over-guide/": 11, "blog/brewing-methods/french-press-guide/": 8,
    "blog/brewing-methods/cold-brew-guide/": 9, "blog/brewing-methods/aeropress-recipes/": 4,
    "blog/brewing-methods/espresso-at-home/": 2, "blog/brewing-methods/moka-pot-guide/": 3,
    "blog/brewing-methods/chemex-guide/": 2, "blog/brewing-methods/turkish-coffee/": 0,
    "blog/brewing-methods/siphon-brewing/": 0, "blog/brewing-methods/v60-brewing-guide/": 3,
    "blog/coffee-beans/arabica-vs-robusta/": 7, "blog/coffee-beans/single-origin-vs-blend/": 1,
    "blog/coffee-beans/light-vs-dark-roast/": 3, "blog/coffee-beans/ethiopian-coffee-guide/": 2,
    "blog/coffee-beans/colombian-coffee-guide/": 0, "blog/coffee-beans/how-to-store-coffee-beans/": 5,
    "blog/coffee-beans/decaf-explained/": 0, "blog/coffee-beans/kona-coffee-guide/": 9,
    "blog/coffee-beans/coffee-processing-methods/": 0, "blog/coffee-equipment/best-burr-grinders/": 10,
    "blog/coffee-equipment/best-coffee-scales/": 3, "blog/coffee-equipment/french-press-buying-guide/": 2,
    "blog/coffee-equipment/cold-brew-makers/": 4, "blog/coffee-equipment/gooseneck-kettles/": 1,
    "blog/coffee-equipment/espresso-machines-for-beginners/": 2, "blog/coffee-equipment/milk-frothers/": 0,
    "blog/coffee-equipment/coffee-filters-guide/": 0, "blog/coffee-equipment/cleaning-your-coffee-kit/": 0,
    "about/": 2, "contact/": 0,
}

# Made-up referring sites (.example is a reserved, never-real domain ending)
DOMAIN_WORDS = ["brew", "bean", "roast", "crema", "kettle", "grind", "cafe", "barista", "mug", "drip",
                "home", "kitchen", "daily", "notes", "lab", "guide", "weekly", "club", "corner", "review"]

COMPETITORS = ["Kettlebrook Roasters", "Morrow & Grind", "Crema Journal"]


def fake_domain(rng):
    a, b = rng.sample(DOMAIN_WORDS, 2)
    return f"{a}{b}{rng.choice(['', 'hq', 'online', 'mag', 'hub'])}.example"


def write_backlinks():
    rng = rng_for("backlinks")
    rows = []
    for path, n in REFERRING_DOMAINS.items():
        target = BASE_URL + path
        for _ in range(n):
            domain = fake_domain(rng)
            rows.append({
                "source_domain": domain,
                "source_url": f"https://{domain}/{rng.choice(['guides', 'blog', 'resources', 'news'])}/{rng.randint(100, 999)}",
                "target_url": target,
                "anchor": rng.choice([path.strip("/").split("/")[-1].replace("-", " ") or "Brewline", "Brewline", "this guide",
                                      "read more", "coffee guide"]),
                "authority_score": rng.randint(8, 78),
                "link_type": "follow" if rng.random() < 0.8 else "nofollow",
                "first_seen": (date(2025, 1, 1) + timedelta(days=rng.randint(0, 600))).isoformat(),
            })
    write_csv(ROOT / CONFIG["paths"]["semrush_dir"] / "backlinks.csv", rows,
              ["source_domain", "source_url", "target_url", "anchor", "authority_score", "link_type", "first_seen"])

    # Backlink gap: sites that link to competitors but not to us
    gap_targets = ["blog/brewing-methods/", "blog/coffee-equipment/best-burr-grinders/", "blog/coffee-beans/",
                   "blog/brewing-methods/cold-brew-guide/", "blog/coffee-equipment/espresso-machines-for-beginners/",
                   "blog/coffee-beans/colombian-coffee-guide/", "blog/coffee-equipment/milk-frothers/"]
    gap = []
    for i in range(14):
        linked = rng.sample(COMPETITORS, rng.choice([1, 2, 2, 3]))
        gap.append({"domain": fake_domain(rng), "authority_score": rng.randint(22, 74),
                    "links_to_competitors": "; ".join(linked), "competitor_count": len(linked),
                    "suggested_page": BASE_URL + gap_targets[i % len(gap_targets)]})
    write_csv(ROOT / CONFIG["paths"]["semrush_dir"] / "backlink_gap.csv", gap,
              ["domain", "authority_score", "links_to_competitors", "competitor_count", "suggested_page"])
    return len(rows), len(gap)


# ---------------------------------------------------------------------------
# 5. Semrush AI visibility (GEO): are we mentioned and cited in AI answers?
# ---------------------------------------------------------------------------

AI_PLATFORMS = {"ChatGPT": 1.0, "Google AI Overviews": 1.15, "Google AI Mode": 1.0, "Perplexity": 1.1, "Gemini": 0.85}
BRANDS = ["Brewline"] + COMPETITORS
PROMPTS_TRACKED = 50

# Each brand's share of prompts it is mentioned in: (182 days ago, today). Brewline is growing.
MENTION_RATE = {"Brewline": (0.17, 0.26), "Kettlebrook Roasters": (0.41, 0.42),
                "Morrow & Grind": (0.35, 0.28), "Crema Journal": (0.15, 0.16)}
CITE_RATIO = {"Brewline": 0.55, "Kettlebrook Roasters": 0.62, "Morrow & Grind": 0.5, "Crema Journal": 0.45}

# The 50 tracked prompts, each with the Brewline page that should answer it,
# and how strong Brewline is on that topic (1 = normal, low = competitors win)
AI_PROMPTS = [
    ("how to make pour over coffee", "blog/brewing-methods/pour-over-guide/", 1.6),
    ("best pour over ratio", "blog/brewing-methods/pour-over-guide/", 1.3),
    ("french press vs pour over", "blog/brewing-methods/french-press-guide/", 1.2),
    ("how long to steep french press", "blog/brewing-methods/french-press-guide/", 1.4),
    ("how to make cold brew at home", "blog/brewing-methods/cold-brew-guide/", 1.5),
    ("cold brew vs iced coffee", "blog/brewing-methods/cold-brew-guide/", 1.1),
    ("best aeropress recipe", "blog/brewing-methods/aeropress-recipes/", 0.9),
    ("can you make espresso without a machine", "blog/brewing-methods/espresso-at-home/", 0.3),
    ("how to use a moka pot", "blog/brewing-methods/moka-pot-guide/", 0.25),
    ("moka pot vs espresso", "blog/brewing-methods/moka-pot-guide/", 0.3),
    ("how to make chemex coffee", "blog/brewing-methods/chemex-guide/", 0.8),
    ("how to make turkish coffee", "blog/brewing-methods/turkish-coffee/", 0.7),
    ("what is siphon coffee", "blog/brewing-methods/siphon-brewing/", 0.9),
    ("best coffee brewing method for beginners", "blog/brewing-methods/", 1.2),
    ("arabica vs robusta caffeine", "blog/coffee-beans/arabica-vs-robusta/", 0.35),
    ("is arabica better than robusta", "blog/coffee-beans/arabica-vs-robusta/", 0.4),
    ("single origin vs blend", "blog/coffee-beans/single-origin-vs-blend/", 1.0),
    ("light roast vs dark roast caffeine", "blog/coffee-beans/light-vs-dark-roast/", 1.1),
    ("what does ethiopian coffee taste like", "blog/coffee-beans/ethiopian-coffee-guide/", 1.3),
    ("best colombian coffee beans", "blog/coffee-beans/colombian-coffee-guide/", 0.6),
    ("how to store coffee beans", "blog/coffee-beans/how-to-store-coffee-beans/", 1.5),
    ("should you freeze coffee beans", "blog/coffee-beans/how-to-store-coffee-beans/", 1.2),
    ("how is decaf coffee made", "blog/coffee-beans/decaf-explained/", 0.2),
    ("what is kona coffee", "blog/coffee-beans/kona-coffee-guide/", 0.1),
    ("washed vs natural coffee", "blog/coffee-beans/coffee-processing-methods/", 0.8),
    ("best coffee beans for espresso", "blog/coffee-beans/", 0.7),
    ("best burr grinder under 200", "blog/coffee-equipment/best-burr-grinders/", 1.2),
    ("burr vs blade grinder", "blog/coffee-equipment/best-burr-grinders/", 1.4),
    ("do i need a coffee scale", "blog/coffee-equipment/best-coffee-scales/", 0.8),
    ("best french press to buy", "blog/coffee-equipment/french-press-buying-guide/", 0.6),
    ("best cold brew maker", "blog/coffee-equipment/cold-brew-makers/", 1.3),
    ("is a gooseneck kettle worth it", "blog/coffee-equipment/gooseneck-kettles/", 1.0),
    ("best espresso machine for beginners", "blog/coffee-equipment/espresso-machines-for-beginners/", 0.5),
    ("best milk frother for lattes", "blog/coffee-equipment/milk-frothers/", 0.3),
    ("paper vs metal coffee filter", "blog/coffee-equipment/coffee-filters-guide/", 0.3),
    ("how to clean a coffee grinder", "blog/coffee-equipment/cleaning-your-coffee-kit/", 0.6),
    ("how to descale a coffee machine", "blog/coffee-equipment/cleaning-your-coffee-kit/", 0.5),
    ("essential coffee equipment for home", "blog/coffee-equipment/", 1.0),
    ("what coffee gear do i need to start", "blog/coffee-equipment/", 0.9),
    ("best coffee blog", "", 1.1),
    ("how much coffee per cup", "blog/brewing-methods/", 1.0),
    ("why is my coffee bitter", "blog/brewing-methods/", 0.8),
    ("why is my coffee sour", "blog/brewing-methods/", 0.8),
    ("what grind size for pour over", "blog/brewing-methods/pour-over-guide/", 1.2),
    ("what grind size for french press", "blog/brewing-methods/french-press-guide/", 1.1),
    ("how long do coffee beans last", "blog/coffee-beans/how-to-store-coffee-beans/", 1.3),
    ("best way to make coffee at home", "blog/brewing-methods/", 1.1),
    ("what water temperature for coffee", "blog/coffee-equipment/gooseneck-kettles/", 0.9),
    ("how to froth milk without a frother", "blog/coffee-equipment/milk-frothers/", 0.35),
    ("light roast vs medium roast", "blog/coffee-beans/light-vs-dark-roast/", 1.0),
]


MEAN_STRENGTH = sum(s for _, _, s in AI_PROMPTS) / len(AI_PROMPTS)


def write_ai_visibility(end_day):
    days = [end_day - timedelta(days=i) for i in range(DAILY_HISTORY_DAYS - 1, -1, -1)]

    # 5a. Prompt-level snapshot for the latest day: who is mentioned and cited, per prompt and platform
    rng = rng_for("ai_prompts", end_day.isoformat())
    prompt_rows = []
    for prompt, path, strength in AI_PROMPTS:
        for platform, platform_mult in AI_PLATFORMS.items():
            mentioned = []
            for brand in BRANDS:
                # Brewline's chance depends on how strong its page is on this topic (averaging 1.0)
                topic = strength / MEAN_STRENGTH if brand == "Brewline" else 1.0
                rate = MENTION_RATE[brand][1] * platform_mult * topic
                if rng.random() < min(0.95, rate):
                    mentioned.append(brand)
            rng.shuffle(mentioned)                          # order = position in the AI answer
            ours = "Brewline" in mentioned
            prompt_rows.append({
                "date": end_day.isoformat(), "prompt": prompt, "platform": platform,
                "related_page": BASE_URL + path,
                "brewline_mentioned": int(ours),
                "brewline_position": mentioned.index("Brewline") + 1 if ours else "",
                "brewline_cited_url": BASE_URL + path if ours and rng.random() < CITE_RATIO["Brewline"] else "",
                "competitors_mentioned": "; ".join(b for b in mentioned if b != "Brewline"),
            })
    write_csv(ROOT / CONFIG["paths"]["semrush_dir"] / "ai_prompts.csv", prompt_rows,
              ["date", "prompt", "platform", "related_page", "brewline_mentioned", "brewline_position",
               "brewline_cited_url", "competitors_mentioned"])

    # 5b. Daily totals per platform and brand (the trend lines)
    daily = []
    for i, d in enumerate(days):
        progress = i / (len(days) - 1)
        rng = rng_for("ai_daily", d.isoformat())
        for platform, platform_mult in AI_PLATFORMS.items():
            for brand in BRANDS:
                start, end = MENTION_RATE[brand]
                rate = (start + (end - start) * progress) * platform_mult * rng.uniform(0.85, 1.15)
                mentions = min(PROMPTS_TRACKED, round(PROMPTS_TRACKED * rate))
                daily.append({"date": d.isoformat(), "platform": platform, "brand": brand,
                              "prompts": PROMPTS_TRACKED, "mentions": mentions,
                              "citations": round(mentions * CITE_RATIO[brand] * rng.uniform(0.9, 1.1)),
                              "avg_position": round(rng.uniform(1.6, 3.4) - (0.4 if brand == "Kettlebrook Roasters" else 0), 1)})
    # The latest day matches the prompt snapshot exactly, so both views agree
    for row in daily:
        if row["date"] == end_day.isoformat():
            here = [p for p in prompt_rows if p["platform"] == row["platform"]]
            if row["brand"] == "Brewline":
                row["mentions"] = sum(p["brewline_mentioned"] for p in here)
                row["citations"] = sum(1 for p in here if p["brewline_cited_url"])
            else:
                row["mentions"] = sum(row["brand"] in p["competitors_mentioned"] for p in here)
                row["citations"] = round(row["mentions"] * CITE_RATIO[row["brand"]])
    write_csv(ROOT / CONFIG["paths"]["semrush_dir"] / "ai_visibility_daily.csv", daily,
              ["date", "platform", "brand", "prompts", "mentions", "citations", "avg_position"])
    return len(prompt_rows), len(daily)


# ---------------------------------------------------------------------------
# 6. Screaming Frog SEO Spider export (technical audit)
# ---------------------------------------------------------------------------
# The same shape as the SEO Spider's "Issues" report, plus the URLs behind each
# issue. Some issues match what the own crawler finds (so the two can be
# cross-checked); others are things only a full SEO Spider crawl reports.
# When the SEO Spider MCP is connected, scripts/screaming_frog_agent.py replaces
# these files with a real crawl.

SF_DIR = ROOT / "data" / "screaming_frog"
SF_TOTAL_URLS = 37          # HTML pages plus CSS, SVG and the sitemap, as the SEO Spider counts them

ALL_POSTS = [p for p in REFERRING_DOMAINS if p.startswith("blog/") and p.count("/") == 3
             and p not in ("blog/coffee-beans/kona-coffee-guide/", "blog/brewing-methods/v60-brewing-guide/")]
ALL_HTML = ["", "about/", "contact/", "blog/brewing-methods/", "blog/coffee-beans/", "blog/coffee-equipment/"] + ALL_POSTS

# (Issue Name, Issue Type, Priority, Description, How To Fix, [(path, detail)])
SF_ISSUES = [
    ("Response Codes: Internal Client Error (4xx)", "Issue", "High",
     "Internal URLs that return a 4XX error, such as 404 Not Found.",
     "Fix or remove internal links and sitemap entries pointing to these URLs, or 301 redirect them to the closest live page.",
     [("blog/coffee-beans/kona-coffee-guide/", "404 Not Found")]),
    ("Structured Data: Parse Errors", "Issue", "High",
     "URLs with structured data that cannot be parsed, so search engines ignore it.",
     "Fix the JSON-LD syntax so it is valid JSON.",
     [("blog/coffee-beans/arabica-vs-robusta/", "JSON-LD: trailing comma at line 18")]),
    ("Sitemaps: Orphan URLs", "Warning", "High",
     "URLs in the XML sitemap that were not found by crawling internal links.",
     "Link to these pages from relevant pages, or remove them from the sitemap if they are not needed.",
     [("blog/coffee-equipment/coffee-filters-guide/", "0 inlinks")]),
    ("Sitemaps: Non-Indexable URLs in Sitemap", "Warning", "High",
     "URLs in the XML sitemap that are not indexable (error, redirect or noindex).",
     "Only include canonical, indexable 200 URLs in XML sitemaps.",
     [("blog/coffee-beans/kona-coffee-guide/", "Client Error"), ("blog/brewing-methods/v60-brewing-guide/", "Redirected"),
      ("blog/coffee-beans/decaf-explained/", "noindex")]),
    ("Directives: Noindex", "Warning", "High",
     "URLs that tell search engines not to index them.",
     "Check the noindex is intended. If the page should rank, remove the directive.",
     [("blog/coffee-beans/decaf-explained/", "meta robots: noindex, follow")]),
    ("Response Codes: Internal Redirection (Meta Refresh)", "Warning", "Medium",
     "Internal URLs that redirect using a meta refresh instead of a server-side redirect.",
     "Use a 301 redirect where possible, and update links to point to the final URL.",
     [("blog/brewing-methods/v60-brewing-guide/", "Meta refresh to /blog/brewing-methods/pour-over-guide/")]),
    ("Page Titles: Duplicate", "Opportunity", "Medium",
     "Pages with the same page title as another page.",
     "Write a unique, descriptive title for each page.",
     [("blog/brewing-methods/pour-over-guide/", "Pour Over Coffee Guide: Step by Step | Brewline"),
      ("blog/brewing-methods/chemex-guide/", "Pour Over Coffee Guide: Step by Step | Brewline")]),
    ("Page Titles: Over 60 Characters", "Opportunity", "Medium",
     "Page titles over 60 characters, which may be truncated in search results.",
     "Shorten titles so the key message fits within about 60 characters.",
     [("blog/brewing-methods/siphon-brewing/", "78 characters"),
      ("blog/coffee-equipment/espresso-machines-for-beginners/", "85 characters")]),
    ("H1: Multiple", "Warning", "Medium",
     "Pages with more than one H1.",
     "Use one H1 that describes the page, and H2s for sections.",
     [("blog/coffee-equipment/gooseneck-kettles/", "2 H1s")]),
    ("Canonicals: Missing", "Warning", "Medium",
     "Pages without a canonical link element.",
     "Add a self-referencing canonical to every indexable page.",
     [("blog/brewing-methods/turkish-coffee/", "No canonical")]),
    ("Meta Description: Missing", "Opportunity", "Low",
     "Pages without a meta description.",
     "Write a unique 70 to 160 character description for each page.",
     [("blog/coffee-beans/coffee-processing-methods/", ""), ("blog/coffee-equipment/milk-frothers/", "")]),
    ("Structured Data: Validation Errors", "Issue", "Medium",
     "Structured data missing properties that Google requires for rich results.",
     "Add the missing required properties.",
     [("blog/coffee-beans/ethiopian-coffee-guide/", "BlogPosting: missing datePublished, author")]),
    # Only a full SEO Spider crawl reports these
    ("Content: Low Content Pages", "Opportunity", "Medium",
     "Pages with a word count below 200, which may be too thin to rank.",
     "Expand the content to fully answer the topic, or merge thin pages into stronger ones.",
     [(p, f"{wc} words") for p, wc in zip(ALL_POSTS, [142, 156, 171, 138, 149, 133, 161, 147, 152, 129, 158, 144,
                                                       166, 137, 150, 141, 163, 135, 148, 155, 139, 160, 146, 134,
                                                       153, 143])]),
    ("Content: Near Duplicates", "Opportunity", "Low",
     "Pages with content at least 90% similar to another page.",
     "Make each page's content unique, or canonicalise or merge the duplicates.",
     [(p, f"{sim}% similar to {other}") for p, sim, other in [
         ("blog/brewing-methods/pour-over-guide/", 94, "/blog/brewing-methods/chemex-guide/"),
         ("blog/brewing-methods/chemex-guide/", 94, "/blog/brewing-methods/pour-over-guide/"),
         ("blog/brewing-methods/french-press-guide/", 92, "/blog/coffee-equipment/french-press-buying-guide/"),
         ("blog/coffee-equipment/french-press-buying-guide/", 92, "/blog/brewing-methods/french-press-guide/"),
         ("blog/brewing-methods/cold-brew-guide/", 91, "/blog/coffee-equipment/cold-brew-makers/"),
         ("blog/coffee-equipment/cold-brew-makers/", 91, "/blog/brewing-methods/cold-brew-guide/"),
         ("blog/coffee-beans/ethiopian-coffee-guide/", 93, "/blog/coffee-beans/colombian-coffee-guide/"),
         ("blog/coffee-beans/colombian-coffee-guide/", 93, "/blog/coffee-beans/ethiopian-coffee-guide/")]]),
    ("Security: Missing Content-Security-Policy Header", "Warning", "Low",
     "URLs missing a Content-Security-Policy response header.",
     "Set a Content-Security-Policy header to reduce the risk of cross-site scripting.",
     [(p, "") for p in ALL_HTML]),
    ("Security: Missing Secure Referrer-Policy Header", "Warning", "Low",
     "URLs missing a secure Referrer-Policy response header.",
     "Set Referrer-Policy to 'strict-origin-when-cross-origin' or stricter.",
     [(p, "") for p in ALL_HTML]),
    ("Links: Pages With High Crawl Depth", "Opportunity", "Low",
     "Pages 3 or more clicks from the start page.",
     "Link to important pages from higher in the site structure.",
     [(p, "Crawl depth 3") for p in ["blog/coffee-beans/decaf-explained/", "blog/coffee-equipment/cleaning-your-coffee-kit/"]]),
]


def write_screaming_frog(end_day):
    SF_DIR.mkdir(parents=True, exist_ok=True)
    overview, urls = [], []
    for name, kind, priority, desc, fix, pages in SF_ISSUES:
        overview.append({"Issue Name": name, "Issue Type": kind, "Issue Priority": priority, "URLs": len(pages),
                         "% of Total": round(100 * len(pages) / SF_TOTAL_URLS, 2),
                         "Description": desc, "How To Fix": fix})
        for path, detail in pages:
            urls.append({"Issue Name": name, "Address": BASE_URL + path, "Detail": detail})
    write_csv(SF_DIR / "issues_overview.csv", overview,
              ["Issue Name", "Issue Type", "Issue Priority", "URLs", "% of Total", "Description", "How To Fix"])
    write_csv(SF_DIR / "issue_urls.csv", urls, ["Issue Name", "Address", "Detail"])
    (SF_DIR / "crawl_info.json").write_text(
        '{"source": "dummy", "crawled_at": "%s", "total_urls": %d, "note": "Dummy SEO Spider export. '
        'Replaced by a real crawl when the SEO Spider MCP is connected."}\n' % (end_day.isoformat(), SF_TOTAL_URLS),
        encoding="utf-8")
    return len(overview), len(urls)


# ---------------------------------------------------------------------------

def write_csv(path, rows, columns):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description="Generate dummy Semrush and Search Console data.")
    parser.add_argument("--week", help="ISO week to treat as 'this week', e.g. 2026-W51 (default: today)")
    args = parser.parse_args()

    week_label = args.week or iso_week_label(date.today())
    monday = monday_of(week_label)

    files = write_semrush(monday)
    previous, current = write_gsc(week_label)
    end_day = monday - timedelta(days=1)            # daily data runs up to the day before this week
    n_daily = write_gsc_daily(previous, current, end_day)
    n_links, n_gap = write_backlinks()
    n_prompts, n_ai = write_ai_visibility(end_day)
    n_sf, n_sf_urls = write_screaming_frog(end_day)

    print(f"Week {week_label}")
    print(f"  Semrush: {len(files)} files ({HISTORY_WEEKS} weeks x {len(MARKETS)} markets, {len(KEYWORDS)} keywords each)")
    print(f"  Search Console: {len(previous)} rows previous period, {len(current)} rows current period, "
          f"{n_daily} daily rows (up to {end_day})")
    print(f"  Backlinks: {n_links} links, {n_gap} gap domains")
    print(f"  AI visibility: {n_prompts} prompt results, {n_ai} daily rows")
    print(f"  Screaming Frog (dummy export): {n_sf} issues, {n_sf_urls} issue URLs")


if __name__ == "__main__":
    main()
