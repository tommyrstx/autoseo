"""
Module 6: Schema checker

Reads every JSON-LD block on every sitemap page and checks:
1. Is the JSON valid?
2. Are the schema types this page should have actually there?
3. Do those types have their required properties?
For each missing type it writes a ready-to-paste JSON-LD snippet, filled in
with the page's own title and date.

Run:  python scripts/schema_checker.py
"""

import json

import crawler
from common import CONFIG, LIVE_BASE, short_path, write_output

RULES = CONFIG["schema_checker"]
ARTICLE_TYPES = {"BlogPosting", "Article"}

# The columns of the matrix on the dashboard
MATRIX_TYPES = ["Organization", "WebSite", "BlogPosting/Article", "BreadcrumbList", "VideoObject", "FAQPage"]


# ---------------------------------------------------------------------------
# 1. What schema is on the page?
# ---------------------------------------------------------------------------

def flatten(data):
    """JSON-LD can be one object, a list, or an @graph. Return a flat list of objects."""
    if isinstance(data, list):
        return [o for item in data for o in flatten(item)]
    if isinstance(data, dict):
        if "@graph" in data:
            return flatten(data["@graph"])
        return [data]
    return []


def types_of(obj):
    t = obj.get("@type", [])
    return set(t) if isinstance(t, list) else {t}


# ---------------------------------------------------------------------------
# 2. What schema should the page have?
# ---------------------------------------------------------------------------

def video_iframe(soup):
    for frame in soup.find_all("iframe", src=True):
        if any(host in frame["src"] for host in ("youtube", "youtu.be", "vimeo")):
            return frame
    return soup.find("video")


def faq_heading(soup):
    for h in soup.find_all(["h2", "h3"]):
        if any(word in h.get_text().lower() for word in RULES["faq_heading_words"]):
            return h
    return None


def page_type(url):
    path = url.replace(LIVE_BASE, "")
    if path == "":
        return "home"
    if path.startswith("blog/"):
        return "post"
    return "other"


def expected_types(url, soup):
    kind = page_type(url)
    expected = []
    if kind == "home":
        expected += ["Organization", "WebSite"]
    if kind == "post":
        expected += ["BlogPosting/Article", "BreadcrumbList"]
    if video_iframe(soup):
        expected.append("VideoObject")
    if faq_heading(soup):
        expected.append("FAQPage")
    return expected


def has_type(found, wanted):
    if wanted == "BlogPosting/Article":
        return bool(found & ARTICLE_TYPES)
    return wanted in found


# ---------------------------------------------------------------------------
# 3. Required properties
# ---------------------------------------------------------------------------

def missing_properties(obj):
    """Return the required properties this schema object is missing."""
    t = types_of(obj)
    if t & ARTICLE_TYPES:
        return [p for p in RULES["article_required"] if not obj.get(p)]
    if "VideoObject" in t:
        return [p for p in RULES["video_required"] if not obj.get(p)]
    if "FAQPage" in t:
        entities = obj.get("mainEntity") or []
        entities = entities if isinstance(entities, list) else [entities]
        good = [q for q in entities if "Question" in types_of(q) and q.get("acceptedAnswer")]
        return [] if good else ["mainEntity (Question + Answer)"]
    return []


# ---------------------------------------------------------------------------
# 4. Ready-to-paste snippets for missing types
# ---------------------------------------------------------------------------

def snippet(kind, url, soup, lastmod):
    h1 = (crawler.h1s(soup) or [crawler.title(soup) or ""])[0]
    if kind == "BlogPosting/Article":
        obj = {"@context": "https://schema.org", "@type": "BlogPosting", "headline": h1,
               "datePublished": lastmod or "YYYY-MM-DD", "author": {"@type": "Person", "name": "AUTHOR NAME"},
               "image": "IMAGE URL", "mainEntityOfPage": url}
    elif kind == "BreadcrumbList":
        obj = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": LIVE_BASE},
            {"@type": "ListItem", "position": 2, "name": h1, "item": url}]}
    elif kind == "VideoObject":
        frame = video_iframe(soup)
        obj = {"@context": "https://schema.org", "@type": "VideoObject",
               "name": frame.get("title") or h1, "description": crawler.meta_description(soup) or "DESCRIPTION",
               "thumbnailUrl": "THUMBNAIL URL", "uploadDate": lastmod or "YYYY-MM-DD",
               "embedUrl": frame.get("src")}
    elif kind == "FAQPage":
        questions = []
        for q in faq_heading(soup).find_all_next("h3"):
            answer = q.find_next_sibling("p")
            questions.append({"@type": "Question", "name": q.get_text(strip=True),
                              "acceptedAnswer": {"@type": "Answer",
                                                 "text": answer.get_text(strip=True) if answer else ""}})
        obj = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": questions}
    elif kind == "Organization":
        obj = {"@context": "https://schema.org", "@type": "Organization", "name": "ORGANISATION NAME", "url": LIVE_BASE}
    else:  # WebSite
        obj = {"@context": "https://schema.org", "@type": "WebSite", "name": "SITE NAME", "url": LIVE_BASE}
    return '<script type="application/ld+json">\n' + json.dumps(obj, indent=2, ensure_ascii=False) + "\n</script>"


# ---------------------------------------------------------------------------
# 5. Check one page
# ---------------------------------------------------------------------------

def check_page(url, lastmod):
    """Fetch one page and analyse it. Skips 404s and redirect pages."""
    page = crawler.fetch(url)
    if not crawler.is_ok_page(page):
        return None
    return analyse_page(url, page["soup"], lastmod)


def analyse_page(url, soup, lastmod=None):
    """All the schema logic for one page. Takes parsed HTML, so tests can feed it any HTML."""
    blocks = crawler.jsonld_blocks(soup)
    invalid = [b["error"] for b in blocks if b["error"]]
    objects = [o for b in blocks if b["data"] is not None for o in flatten(b["data"])]

    found = set()
    for o in objects:
        found |= types_of(o)

    expected = expected_types(url, soup)
    missing_types = [t for t in expected if not has_type(found, t)]
    missing_props = {}
    for o in objects:
        props = missing_properties(o)
        if props:
            missing_props["/".join(sorted(types_of(o)))] = props

    # One cell per matrix column: ok, missing, incomplete or n/a
    matrix = {}
    for col in MATRIX_TYPES:
        if col not in expected:
            matrix[col] = "ok" if has_type(found, col) else "n/a"
        elif col in missing_types:
            matrix[col] = "missing"
        elif any(has_type(types_of(o), col) for o in objects if missing_properties(o)):
            matrix[col] = "incomplete"
        else:
            matrix[col] = "ok"

    # Plain-English fix note
    notes = []
    if invalid:
        notes.append(f"Fix invalid JSON-LD: {'; '.join(invalid)}. Google ignores the whole block.")
    for t in missing_types:
        notes.append(f"Add {t} schema (snippet below).")
    for t, props in missing_props.items():
        notes.append(f"Add {', '.join(props)} to the {t} schema.")

    status = "error" if invalid or missing_types else "warning" if missing_props else "ok"
    return {
        "page": short_path(url), "url": url, "page_type": page_type(url),
        "found_types": sorted(found), "expected_types": expected,
        "missing_types": missing_types, "missing_properties": missing_props,
        "invalid_json": bool(invalid), "json_errors": invalid,
        "status": status, "fix": " ".join(notes) or "Nothing to fix.",
        "matrix": matrix,
        "snippets": {t: snippet(t, url, soup, lastmod) for t in missing_types},
    }


def main():
    rows = []
    for url, lastmod in crawler.fetch_sitemap():
        row = check_page(url, lastmod)
        if row:
            rows.append(row)

    issues = []
    for r in rows:
        if r["invalid_json"]:
            issues.append({"id": f"invalid_json|{r['page']}", "page": r["page"], "issue": "Invalid JSON-LD"})
        for t in r["missing_types"]:
            issues.append({"id": f"missing_type:{t}|{r['page']}", "page": r["page"], "issue": f"Missing {t}"})
        for t, props in r["missing_properties"].items():
            issues.append({"id": f"missing_props:{t}|{r['page']}", "page": r["page"],
                           "issue": f"{t} missing {', '.join(props)}"})

    bad = [r for r in rows if r["status"] != "ok"]
    n_invalid = sum(r["invalid_json"] for r in rows)
    n_missing = sum(len(r["missing_types"]) for r in rows)
    n_props = sum(len(r["missing_properties"]) for r in rows)

    status = "critical" if n_invalid or n_missing else "warning" if n_props else "ok"
    headline = (f"{len(bad)} of {len(rows)} pages have schema problems "
                f"({n_missing} missing types, {n_invalid} invalid, {n_props} incomplete)")
    kpis = [
        {"label": "Pages checked", "value": len(rows)},
        {"label": "Pages valid", "value": len(rows) - len(bad)},
        {"label": "Missing types", "value": n_missing},
        {"label": "Invalid JSON-LD", "value": n_invalid},
        {"label": "Incomplete schema", "value": n_props},
    ]
    return write_output("schema_checker", status, headline, kpis, rows=rows, issues=issues,
                        extra={"matrix_columns": MATRIX_TYPES})


if __name__ == "__main__":
    main()
