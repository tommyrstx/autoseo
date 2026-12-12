"""
Module 3: Sitemap health checker

Fetches sitemap.xml, visits every URL in it and checks the basics a sitemap
URL should pass: it loads, it does not redirect, it is indexable, and it has a
sensible title, meta description, one H1 and a self-referencing canonical.

Issues never fail the workflow. They are reported with a severity and a fix.

Run:  python scripts/sitemap_health.py
"""

from collections import defaultdict

import crawler
from common import CONFIG, short_path, write_output

RULES = CONFIG["sitemap_health"]

# Every issue type in one place: severity + how to fix it
ISSUE_TYPES = {
    "not_found":        ("error",   "URL does not load",            "Restore the page, or 301 it to the closest page and remove it from the sitemap."),
    "noindex":          ("error",   "Noindex page in sitemap",      "Remove it from the sitemap, or remove the noindex tag if it should rank."),
    "missing_title":    ("error",   "Missing title",                "Add a unique title tag that includes the main keyword."),
    "redirect":         ("warning", "Redirects",                    "List the final URL in the sitemap instead of the redirecting one."),
    "redirect_page":    ("warning", "Redirect page (meta refresh)", "Replace with a 301 if possible, and list the final URL in the sitemap."),
    "title_too_long":   ("warning", "Title too long",               "Shorten the title to 60 characters or fewer so it is not cut off in results."),
    "duplicate_title":  ("warning", "Duplicate title",              "Give each page its own title that matches its own topic."),
    "missing_meta":     ("warning", "Missing meta description",     "Write a 70 to 160 character description that sells the click."),
    "duplicate_meta":   ("warning", "Duplicate meta description",   "Write a unique description for each page."),
    "no_h1":            ("warning", "Missing H1",                   "Add one H1 that states the page topic."),
    "multiple_h1":      ("warning", "More than one H1",             "Keep one H1 and turn the others into H2s."),
    "missing_canonical":("warning", "Missing canonical",            "Add a self-referencing canonical tag."),
    "canonical_other":  ("warning", "Canonical points elsewhere",   "Only list canonical URLs in the sitemap, or fix the canonical tag."),
    "meta_length":      ("notice",  "Meta description length",      "Aim for 70 to 160 characters."),
    "slow":             ("notice",  "Slow response",                "Check page weight and hosting. Aim for under 1.5 seconds."),
}
SEVERITY_ORDER = {"error": 0, "warning": 1, "notice": 2}


def make_issue(kind, url, detail):
    severity, label, fix = ISSUE_TYPES[kind]
    return {"id": f"{kind}|{short_path(url)}", "page": short_path(url), "url": url,
            "issue": label, "type": kind, "severity": severity, "detail": detail, "fix": fix}


def check_page(url):
    """Check one sitemap URL. Returns (page_summary, issues)."""
    page = crawler.fetch(url)
    soup = page["soup"]
    issues = []
    summary = {"page": short_path(url), "url": url, "status_code": page["status"],
               "response_seconds": page["seconds"]}

    # 1. Does it load?
    if page["status"] != 200:
        issues.append(make_issue("not_found", url, f"Returns HTTP {page['status'] or 'no response'}"))
        return summary, issues

    # 2. Does it redirect? (server redirect, or an HTML meta refresh page)
    if page["http_redirect"]:
        issues.append(make_issue("redirect", url, f"Redirects to {short_path(page['final_url'])}"))
    refresh = crawler.meta_refresh_target(soup, url)
    if refresh:
        issues.append(make_issue("redirect_page", url, f"Meta refresh to {short_path(refresh)}"))
        summary["redirects_to"] = short_path(refresh)
        return summary, issues          # no point checking content on a redirect page

    if page["seconds"] and page["seconds"] > RULES["slow_response_seconds"]:
        issues.append(make_issue("slow", url, f"{page['seconds']}s response"))

    # 3. Indexable?
    if crawler.is_noindex(soup):
        issues.append(make_issue("noindex", url, "meta robots contains noindex"))

    # 4. Title
    title = crawler.title(soup)
    summary["title"] = title
    summary["title_length"] = len(title) if title else 0
    if not title:
        issues.append(make_issue("missing_title", url, "No <title> tag"))
    elif len(title) > RULES["title_max_length"]:
        issues.append(make_issue("title_too_long", url, f"{len(title)} characters: \"{title}\""))

    # 5. Meta description
    meta = crawler.meta_description(soup)
    summary["meta_description"] = meta
    summary["meta_length"] = len(meta) if meta else 0
    if not meta:
        issues.append(make_issue("missing_meta", url, "No meta description"))
    elif not RULES["meta_description_min_length"] <= len(meta) <= RULES["meta_description_max_length"]:
        issues.append(make_issue("meta_length", url, f"{len(meta)} characters"))

    # 6. H1s
    headings = crawler.h1s(soup)
    summary["h1_count"] = len(headings)
    if len(headings) == 0:
        issues.append(make_issue("no_h1", url, "No H1 on the page"))
    elif len(headings) > 1:
        issues.append(make_issue("multiple_h1", url, f"{len(headings)} H1s: " + " / ".join(headings)))

    # 7. Canonical
    canon = crawler.canonical(soup)
    summary["canonical"] = canon
    if not canon:
        issues.append(make_issue("missing_canonical", url, "No canonical tag"))
    elif canon.rstrip("/") != url.rstrip("/"):
        issues.append(make_issue("canonical_other", url, f"Canonical is {canon}"))

    return summary, issues


def find_duplicates(pages, field, kind):
    """Pages that share the same title (or meta description)."""
    groups = defaultdict(list)
    for p in pages:
        if p.get(field):
            groups[p[field]].append(p)
    issues = []
    for value, same in groups.items():
        if len(same) > 1:
            for p in same:
                others = ", ".join(o["page"] for o in same if o is not p)
                issues.append(make_issue(kind, p["url"], f"Same as {others}: \"{value}\""))
    return issues


def main():
    sitemap = crawler.fetch_sitemap()
    pages, issues = [], []
    for url, _lastmod in sitemap:
        summary, page_issues = check_page(url)
        pages.append(summary)
        issues += page_issues

    issues += find_duplicates(pages, "title", "duplicate_title")
    issues += find_duplicates(pages, "meta_description", "duplicate_meta")
    issues.sort(key=lambda i: (SEVERITY_ORDER[i["severity"]], i["page"]))

    count = {s: sum(1 for i in issues if i["severity"] == s) for s in SEVERITY_ORDER}
    pages_with_issues = {i["page"] for i in issues}
    for p in pages:
        p["issues"] = sum(1 for i in issues if i["page"] == p["page"])
    times = [p["response_seconds"] for p in pages if p["response_seconds"]]

    status = "critical" if count["error"] else "warning" if count["warning"] else "ok"
    headline = (f"{count['error']} errors and {count['warning']} warnings across {len(sitemap)} sitemap URLs"
                if issues else f"All {len(sitemap)} sitemap URLs are healthy")

    kpis = [
        {"label": "URLs in sitemap", "value": len(sitemap)},
        {"label": "Clean URLs", "value": len(sitemap) - len(pages_with_issues)},
        {"label": "Errors", "value": count["error"]},
        {"label": "Warnings", "value": count["warning"]},
        {"label": "Notices", "value": count["notice"]},
        {"label": "Avg response (s)", "value": round(sum(times) / len(times), 2) if times else None},
    ]
    return write_output("sitemap_health", status, headline, kpis, rows=issues, issues=issues,
                        extra={"pages": pages})


if __name__ == "__main__":
    main()
