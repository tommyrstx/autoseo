"""
Module 1: Rank tracker

A Python rebuild of a Google Sheets + Apps Script rank tracker fed by Semrush
exports. Tracks the Semrush US keyword database, with dummy data.

For each tracked database it compares this week's Semrush snapshot with last week's,
works out who moved, flags the stories worth telling (entered page 1,
dropped off page 1, big moves) and builds an 8-week trend.

Run:  python scripts/rank_tracker.py
"""

import pandas as pd

from common import CONFIG, ROOT, short_path, write_output

RULES = CONFIG["rank_tracker"]
MARKET_NAMES = {"us": "the US", "uk": "the UK", "de": "Germany"}
SEMRUSH_DIR = ROOT / CONFIG["paths"]["semrush_dir"]


def weekly_files(market):
    """All snapshots for one market, oldest first. Week labels sort correctly as text (2026-W49 < 2026-W50)."""
    files = sorted(SEMRUSH_DIR.glob(f"{market}_*.csv"))
    return [(f.stem.split("_", 1)[1], f) for f in files]


def flags_for(position, previous):
    """The stories worth telling about one keyword."""
    flags = []
    if position <= 10 < previous:
        flags.append("Entered page 1")
    if previous <= 10 < position:
        flags.append("Dropped off page 1")
    change = previous - position                      # positive = moved up
    if change >= RULES["big_move"]:
        flags.append(f"Up {change}")
    elif change <= -RULES["big_move"]:
        flags.append(f"Down {-change}")
    return flags


def compare_weeks(current, previous, market):
    """Join this week to last week and work out the change per keyword."""
    merged = current.merge(previous[["keyword", "position"]], on="keyword", how="left",
                           suffixes=("", "_last_week"))
    rows = []
    for r in merged.itertuples():
        last = int(r.position_last_week) if pd.notna(r.position_last_week) else int(r.previous_position)
        rows.append({
            "market": market.upper(),
            "keyword": r.keyword,
            "position": int(r.position),
            "previous_position": last,
            "change": last - int(r.position),             # +3 means it climbed 3 places
            "search_volume": int(r.search_volume),
            "traffic_pct": float(r.traffic_pct),
            "page": short_path(r.url),
            "url": r.url,
            "flags": flags_for(int(r.position), last),
        })
    return rows


def market_kpis(rows):
    positions = [r["position"] for r in rows]
    return {
        "avg_position": round(sum(positions) / len(positions), 1),
        "top_3": sum(p <= 3 for p in positions),
        "top_10": sum(p <= 10 for p in positions),
        "top_20": sum(p <= 20 for p in positions),
        "improved": sum(r["change"] > 0 for r in rows),
        "declined": sum(r["change"] < 0 for r in rows),
        "keywords": len(rows),
    }


def trend(files):
    """Average position and top 10 count for the last N weeks (for the line chart)."""
    points = []
    for week, f in files[-RULES["trend_weeks"]:]:
        df = pd.read_csv(f)
        points.append({"week": week, "avg_position": round(df["position"].mean(), 1),
                       "top_10": int((df["position"] <= 10).sum())})
    return points


def flag_issue(row, flag):
    """One flag as an issue. The id leaves out the number ('Up 7' -> 'Up') so the same
    kind of move on the same keyword is not counted as new every week."""
    kind = flag.split(" ")[0] if flag.startswith(("Up", "Down")) else flag
    return {"id": f"{kind}|{row['market']}|{row['keyword']}", "page": row["page"],
            "issue": f"{row['market']} \"{row['keyword']}\": {flag} "
                     f"({row['previous_position']} to {row['position']})"}


def main():
    all_rows, per_market, trends, weeks = [], {}, {}, {}
    for market in RULES["markets"]:
        files = weekly_files(market)
        if len(files) < 2:
            raise RuntimeError(f"Need at least 2 weekly snapshots for {market}. Run generate_dummy_data.py first.")
        (prev_week, prev_file), (this_week, this_file) = files[-2], files[-1]

        rows = compare_weeks(pd.read_csv(this_file), pd.read_csv(prev_file), market)
        all_rows += rows
        per_market[market.upper()] = market_kpis(rows)
        trends[market.upper()] = trend(files)
        weeks[market.upper()] = {"this_week": this_week, "last_week": prev_week}

    # Biggest stories first: page 1 changes, then size of move
    all_rows.sort(key=lambda r: (-len(r["flags"]), -abs(r["change"])))

    issues = [flag_issue(r, flag) for r in all_rows for flag in r["flags"]]

    entered = sum("Entered page 1" in r["flags"] for r in all_rows)
    dropped = sum("Dropped off page 1" in r["flags"] for r in all_rows)
    big = sum(any(f.startswith(("Up", "Down")) for f in r["flags"]) for r in all_rows)

    status = "warning" if dropped > entered else "ok"
    this_week = weeks[RULES["markets"][0].upper()]["this_week"]
    where = (MARKET_NAMES.get(RULES["markets"][0], RULES["markets"][0].upper()) if len(per_market) == 1
             else f"{len(per_market)} markets")
    kw = lambda n: f"{n} keyword{'' if n == 1 else 's'}"
    headline = (f"Week {this_week}: {kw(entered)} entered page 1, {dropped} dropped off, "
                f"{big} moved {RULES['big_move']}+ places in {where}")

    kpis = []
    for m, k in per_market.items():
        kpis.append({"label": f"{m} avg position", "value": k["avg_position"]})
    kpis += [{"label": "Entered page 1", "value": entered},
             {"label": "Dropped off page 1", "value": dropped},
             {"label": f"Moved {RULES['big_move']}+ places", "value": big}]

    return write_output("rank_tracker", status, headline, kpis, rows=all_rows, issues=issues,
                        extra={"markets": per_market, "trend": trends, "weeks": weeks})


if __name__ == "__main__":
    main()
