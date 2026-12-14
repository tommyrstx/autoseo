"""
Checks that the automations caught every planted issue in site/_planted_issues.md.
Reads the JSON results in outputs/latest/ and prints a caught / not caught checklist.

Run after the modules:  python scripts/check_planted.py
Exit code 1 if anything was missed (handy in tests).
"""

import json
import sys

from common import CONFIG, ROOT

LATEST = ROOT / CONFIG["paths"]["outputs_latest"]


def load(module):
    f = LATEST / f"{module}.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


def has_issue(result, kind, page):
    """True if the module reported an issue of this kind on this page."""
    if result is None:
        return False
    return any(i["id"].startswith(kind) and i["id"].endswith("|" + page) for i in result["issues"])


def cannibalised(result, query, *pages):
    if result is None:
        return False
    for row in result["rows"]:
        if row["query"] == query:
            urls = {u["page"] for u in row["urls"]}
            return all(p in urls for p in pages)
    return False


def main():
    s = load("sitemap_health")
    c = load("cluster_map")
    k = load("schema_checker")
    cb = load("cannibalisation")
    qw = load("quick_wins")
    ta = load("technical_audit")
    ta_rows = {r["issue"]: r for r in ta["rows"]} if ta else {}
    win_types = {w["type"] for w in qw["rows"]} if qw else set()
    win_titles = " | ".join(w["title"] for w in qw["rows"]) if qw else ""

    checks = [
        ("404 in sitemap", "Sitemap health", has_issue(s, "not_found", "/blog/coffee-beans/kona-coffee-guide/")),
        ("Redirect page in sitemap", "Sitemap health", has_issue(s, "redirect_page", "/blog/brewing-methods/v60-brewing-guide/")),
        ("Noindex page in sitemap", "Sitemap health", has_issue(s, "noindex", "/blog/coffee-beans/decaf-explained/")),
        ("Title too long (siphon)", "Sitemap health", has_issue(s, "title_too_long", "/blog/brewing-methods/siphon-brewing/")),
        ("Title too long (espresso machines)", "Sitemap health", has_issue(s, "title_too_long", "/blog/coffee-equipment/espresso-machines-for-beginners/")),
        ("Missing meta (processing)", "Sitemap health", has_issue(s, "missing_meta", "/blog/coffee-beans/coffee-processing-methods/")),
        ("Missing meta (milk frothers)", "Sitemap health", has_issue(s, "missing_meta", "/blog/coffee-equipment/milk-frothers/")),
        ("Duplicate title (pour over)", "Sitemap health", has_issue(s, "duplicate_title", "/blog/brewing-methods/pour-over-guide/")),
        ("Duplicate title (chemex)", "Sitemap health", has_issue(s, "duplicate_title", "/blog/brewing-methods/chemex-guide/")),
        ("Two H1s", "Sitemap health", has_issue(s, "multiple_h1", "/blog/coffee-equipment/gooseneck-kettles/")),
        ("Missing canonical", "Sitemap health", has_issue(s, "missing_canonical", "/blog/brewing-methods/turkish-coffee/")),
        ("Orphan page", "Cluster map", has_issue(c, "orphan", "/blog/coffee-equipment/coffee-filters-guide/")),
        ("Spoke not linking to pillar (moka pot)", "Cluster map", has_issue(c, "spoke_missing_link", "/blog/brewing-methods/moka-pot-guide/")),
        ("Spoke not linking to pillar (light vs dark)", "Cluster map", has_issue(c, "spoke_missing_link", "/blog/coffee-beans/light-vs-dark-roast/")),
        ("Pillar not linking to spoke (cleaning)", "Cluster map", has_issue(c, "pillar_missing_link", "/blog/coffee-equipment/cleaning-your-coffee-kit/")),
        ("Wrong cluster (espresso at home)", "Cluster map", has_issue(c, "wrong_cluster", "/blog/brewing-methods/espresso-at-home/")),
        ("Cannibalisation: cold brew", "Cannibalisation", cannibalised(cb, "cold brew", "/blog/brewing-methods/cold-brew-guide/", "/blog/coffee-equipment/cold-brew-makers/")),
        ("Cannibalisation: french press", "Cannibalisation", cannibalised(cb, "french press", "/blog/brewing-methods/french-press-guide/", "/blog/coffee-equipment/french-press-buying-guide/")),
        ("Missing BlogPosting (single origin)", "Schema checker", has_issue(k, "missing_type:BlogPosting/Article", "/blog/coffee-beans/single-origin-vs-blend/")),
        ("Missing BlogPosting (scales)", "Schema checker", has_issue(k, "missing_type:BlogPosting/Article", "/blog/coffee-equipment/best-coffee-scales/")),
        ("Video without VideoObject", "Schema checker", has_issue(k, "missing_type:VideoObject", "/blog/brewing-methods/aeropress-recipes/")),
        ("FAQ without FAQPage", "Schema checker", has_issue(k, "missing_type:FAQPage", "/blog/coffee-equipment/best-burr-grinders/")),
        ("Invalid JSON-LD", "Schema checker", has_issue(k, "invalid_json", "/blog/coffee-beans/arabica-vs-robusta/")),
        ("Article missing date + author", "Schema checker", has_issue(k, "missing_props", "/blog/coffee-beans/ethiopian-coffee-guide/")),
        ("Backlinks to the 404 page (Kona)", "Cluster map", has_issue(c, "broken_backlinks", "/blog/coffee-beans/kona-coffee-guide/")),
        ("Backlinks to the redirect page (V60)", "Cluster map", has_issue(c, "broken_backlinks", "/blog/brewing-methods/v60-brewing-guide/")),
        ("Spoke with no backlinks (filters guide)", "Cluster map", has_issue(c, "no_backlinks", "/blog/coffee-equipment/coffee-filters-guide/")),
        ("Quick win: reclaim Kona backlinks", "Quick wins", "Reclaim backlinks to /blog/coffee-beans/kona-coffee-guide/" in win_titles),
        ("Quick wins include all 4 types", "Quick wins", win_types == {"Keyword", "Backlink", "GEO", "Fix"}),
        ("Screaming Frog 404 confirmed by own crawler", "Technical audit",
         ta_rows.get("Response Codes: Internal Client Error (4xx)", {}).get("cross_check", "").startswith("Confirmed")),
        ("Screaming Frog parse error confirmed by schema checker", "Technical audit",
         ta_rows.get("Structured Data: Parse Errors", {}).get("cross_check", "").startswith("Confirmed")),
        ("Screaming Frog-only issues reported (thin content)", "Technical audit",
         ta_rows.get("Content: Low Content Pages", {}).get("cross_check") == "Screaming Frog only"),
    ]

    # Healthy controls: these must NOT be flagged
    controls = [
        ("Pour over video has VideoObject", not has_issue(k, "missing_type:VideoObject", "/blog/brewing-methods/pour-over-guide/")),
        ("Cold brew FAQ has FAQPage", not has_issue(k, "missing_type:FAQPage", "/blog/brewing-methods/cold-brew-guide/")),
    ]
    if cb is not None:
        controls.append(("'burr grinder' not cannibalised", not any(r["query"] == "burr grinder" for r in cb["rows"])))

    width = max(len(name) for name, *_ in checks) + 2
    print(f"\n{'Planted issue':<{width}}{'Module':<18}Caught")
    print("-" * (width + 26))
    for name, module, ok in checks:
        mark = "yes" if ok else ("not run yet" if load_for(module) is None else "NO")
        print(f"{name:<{width}}{module:<18}{mark}")
    print(f"\n{'Healthy control (must not be flagged)':<{width}}Passed")
    print("-" * (width + 26))
    for name, ok in controls:
        print(f"{name:<{width}}{'yes' if ok else 'NO'}")

    ran = [ok for name, module, ok in checks if load_for(module) is not None]
    caught = sum(ran)
    print(f"\nCaught {caught} of {len(ran)} planted issues checked so far "
          f"({len(checks) - len(ran)} waiting on modules not built yet).")
    missed = caught < len(ran) or not all(ok for _, ok in controls)
    sys.exit(1 if missed else 0)


def load_for(module_label):
    name = {"Sitemap health": "sitemap_health", "Cluster map": "cluster_map",
            "Schema checker": "schema_checker", "Cannibalisation": "cannibalisation",
            "Quick wins": "quick_wins", "Technical audit": "technical_audit"}[module_label]
    return load(name)


if __name__ == "__main__":
    main()
