"""
Prepares the data behind the Reporting page (dashboard/report.html).

Combines, day by day:
  SEO - Search Console clicks, impressions and position per page
  GEO - Semrush AI visibility: how often each brand is mentioned and cited in AI answers, per platform
and writes one compact file, outputs/latest/report_data.json. The Reporting page
does all the filtering (dates, channel, platform, cluster) in the browser, so the
site stays static: no server, no database.

Run:  python scripts/report_data.py
"""

import json

import pandas as pd
import yaml

from common import CONFIG, ROOT, now_utc, short_path

PATHS = CONFIG["paths"]
BRAND = CONFIG["reporting"]["brand"]


def page_clusters():
    """Page path -> cluster name, from the content plan."""
    plan = yaml.safe_load(open(ROOT / PATHS["clusters_file"], encoding="utf-8"))["clusters"]
    out = {}
    for c in plan:
        out["/" + c["pillar"]] = c["name"]
        for s in c["spokes"]:
            out["/" + s] = c["name"]
    return out


def main():
    seo = pd.read_csv(ROOT / PATHS["gsc_daily_file"])
    geo = pd.read_csv(ROOT / PATHS["ai_daily_file"])
    prompts = pd.read_csv(ROOT / PATHS["ai_prompts_file"]).fillna("")
    queries = pd.read_csv(ROOT / PATHS["gsc_dir"] / "gsc_current.csv")

    dates = sorted(set(seo["date"]) | set(geo["date"]))
    date_idx = {d: i for i, d in enumerate(dates)}
    clusters = page_clusters()
    pages = sorted({short_path(u) for u in seo["page"]})
    page_idx = {p: i for i, p in enumerate(pages)}
    platforms = list(dict.fromkeys(geo["platform"]))
    brands = [BRAND] + [b for b in dict.fromkeys(geo["brand"]) if b != BRAND]

    data = {
        "generated_at": now_utc(),
        "start": dates[0], "end": dates[-1], "dates": dates,
        "brand": BRAND, "brands": brands, "platforms": platforms,
        "pages": [{"page": p, "cluster": clusters.get(p, "Other pages")} for p in pages],
        "clusters": sorted(set(clusters.values())) + ["Other pages"],
        # Arrays instead of objects keep the file small: [date, page, clicks, impressions, position]
        "seo": [[date_idx[r.date], page_idx[short_path(r.page)], int(r.clicks), int(r.impressions), float(r.position)]
                for r in seo.itertuples()],
        # [date, platform, brand, prompts, mentions, citations, avg position in the answer]
        "geo": [[date_idx[r.date], platforms.index(r.platform), brands.index(r.brand), int(r.prompts),
                 int(r.mentions), int(r.citations), float(r.avg_position)] for r in geo.itertuples()],
        # Latest prompt-by-prompt snapshot: which AI answers mention or cite us
        "prompts": [{"prompt": r.prompt, "platform": r.platform, "page": short_path(r.related_page),
                     "mentioned": bool(r.brewline_mentioned), "position": r.brewline_position or None,
                     "cited_url": short_path(r.brewline_cited_url) if r.brewline_cited_url else "",
                     "competitors": [c for c in r.competitors_mentioned.split("; ") if c]}
                    for r in prompts.itertuples()],
        "prompts_date": prompts["date"].iloc[0] if len(prompts) else None,
        # Top queries (last 28 days only: query-level history is not kept day by day)
        "queries": [{"query": r.query, "page": short_path(r.page), "clicks": int(r.clicks),
                     "impressions": int(r.impressions), "ctr": float(r.ctr), "position": float(r.position)}
                    for r in queries.sort_values("clicks", ascending=False).itertuples()],
    }
    out = ROOT / PATHS["outputs_latest"] / "report_data.json"
    out.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    print(f"[report_data] {len(dates)} days ({dates[0]} to {dates[-1]}), {len(data['seo'])} SEO rows, "
          f"{len(data['geo'])} GEO rows -> {out.name} ({out.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
