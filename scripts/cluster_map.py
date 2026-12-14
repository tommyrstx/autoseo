"""
Module 5: Content cluster tree + internal links

Crawls the site from the home page, builds a map of who links to whom, and
compares it with the content plan in data/clusters.yml (which spokes belong
under which pillar).

Two kinds of links:
- contextual links = links inside the article body. These are what we judge
  clusters on. Header, breadcrumb and footer links do not count, otherwise every
  spoke would "link to its pillar" through the breadcrumb.
- all links = every internal link. Used for orphans and crawl depth, because a
  link in the menu still lets Google find a page.

Run:  python scripts/cluster_map.py
"""

import csv
from collections import Counter, defaultdict, deque

import yaml

import crawler
from common import CONFIG, LIVE_BASE, ROOT, short_path, write_output

SETTINGS = CONFIG["cluster_map"]


# ---------------------------------------------------------------------------
# 1. Crawl: start at the home page, follow internal links, also visit sitemap URLs
# ---------------------------------------------------------------------------

def crawl_site():
    """
    Returns:
      pages  = {url: {"h1", "all_links", "context_links", "depth"}} for working pages
      depth  = crawl depth from the home page (None = cannot be reached by links)
    """
    pages = {}
    depth = {LIVE_BASE: 0}
    queue = deque([LIVE_BASE])

    def visit(url):
        page = crawler.fetch(url)
        if not crawler.is_ok_page(page):
            return None
        soup = page["soup"]
        h1 = crawler.h1s(soup)
        pages[url] = {
            "h1": h1[0] if h1 else short_path(url),
            "all_links": crawler.internal_links(soup, url),
            "context_links": crawler.internal_links(soup, url, only_article=True),
        }
        return pages[url]

    # Breadth-first crawl: depth = number of clicks from the home page
    while queue and len(pages) < CONFIG["crawler"]["max_pages"]:
        url = queue.popleft()
        page = visit(url)
        if page is None:
            continue
        for target, _anchor in page["all_links"]:
            if target not in depth:
                depth[target] = depth[url] + 1
                queue.append(target)

    # Sitemap URLs the crawl never reached: these are orphan candidates
    sitemap_urls = [u for u, _ in crawler.fetch_sitemap()]
    for url in sitemap_urls:
        if url not in pages:
            visit(url)

    return pages, depth, sitemap_urls


# ---------------------------------------------------------------------------
# 2. Analyse
# ---------------------------------------------------------------------------

def load_plan():
    with open(ROOT / CONFIG["paths"]["clusters_file"], encoding="utf-8") as f:
        plan = yaml.safe_load(f)["clusters"]
    for c in plan:
        c["pillar"] = LIVE_BASE + c["pillar"]
        c["spokes"] = [LIVE_BASE + s for s in c["spokes"]]
    return plan


def load_backlinks():
    """
    Semrush backlinks export -> {live page URL: [links]}, strongest first.
    Backlinks are links from OTHER websites; they are what gives a page authority.
    """
    path = ROOT / CONFIG["paths"]["backlinks_file"]
    by_page = defaultdict(list)
    if not path.exists():
        return by_page
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            by_page[r["target_url"]].append({"domain": r["source_domain"], "authority": int(r["authority_score"]),
                                             "anchor": r["anchor"], "type": r["link_type"]})
    for links in by_page.values():
        links.sort(key=lambda x: -x["authority"])
    return by_page


def referring_domains(backlinks, url):
    return len({b["domain"] for b in backlinks.get(url, [])})


def links_to(pages, source, target):
    """Does `source` have a contextual link to `target`?"""
    return any(t == target for t, _ in pages.get(source, {}).get("context_links", []))


def issue(kind, url, text, suggestion=None):
    return {"id": f"{kind}|{short_path(url)}", "type": kind, "page": short_path(url),
            "issue": text, "suggestion": suggestion}


def analyse(pages, depth, sitemap_urls, plan, backlinks=None):
    backlinks = backlinks or {}
    # Which cluster does each page belong to (pillar or spoke)?
    cluster_of = {}
    for c in plan:
        cluster_of[c["pillar"]] = c["name"]
        for s in c["spokes"]:
            cluster_of[s] = c["name"]
    pillar_of = {c["name"]: c["pillar"] for c in plan}

    # Inbound link counts (all links, from other pages only)
    inbound_all = Counter()
    inbound_context = Counter()
    edges = []
    for source, p in pages.items():
        for target in {t for t, _ in p["all_links"]} - {source}:
            inbound_all[target] += 1
        for target, anchor in p["context_links"]:
            if target != source:
                inbound_context[target] += 1
                edges.append({"from": short_path(source), "to": short_path(target), "anchor": anchor,
                              "cross_cluster": cluster_of.get(source) != cluster_of.get(target)})

    issues, rows, tree_children = [], [], []

    for c in plan:
        pillar = c["pillar"]
        pillar_h1 = pages.get(pillar, {}).get("h1", c["name"])
        spoke_nodes = []

        for spoke in c["spokes"]:
            if spoke not in pages:
                continue                                   # broken pages are the sitemap checker's job
            p = pages[spoke]
            down = links_to(pages, pillar, spoke)          # pillar -> spoke
            up = links_to(pages, spoke, pillar)            # spoke -> pillar
            targets = [t for t, _ in p["context_links"] if t != spoke]

            siblings_out = sum(1 for t in targets if t in c["spokes"])
            cross = sum(1 for t in targets if t in cluster_of and cluster_of[t] != c["name"])

            # Which cluster does this spoke really point at?
            votes = Counter(cluster_of[t] for t in targets if t in cluster_of)
            top_cluster, top_votes = votes.most_common(1)[0] if votes else (c["name"], 0)
            wrong_cluster = top_cluster != c["name"] and top_votes > votes[c["name"]]

            orphan = inbound_all[spoke] == 0
            link_status = "healthy" if up and down else "one-way" if up or down else "missing"
            node_status = "orphan" if orphan else "wrong-cluster" if wrong_cluster else link_status

            page_issues = []
            if orphan:
                page_issues.append(issue("orphan", spoke, "Orphan page: no internal links point to it",
                                         f"Add a link from {short_path(pillar)} to {short_path(spoke)} "
                                         f"with the anchor \"{p['h1']}\""))
            if not down:
                page_issues.append(issue("pillar_missing_link", spoke, "Pillar does not link to this spoke",
                                         f"Add a link from {short_path(pillar)} to {short_path(spoke)} "
                                         f"with the anchor \"{p['h1']}\""))
            if not up:
                page_issues.append(issue("spoke_missing_link", spoke, "Spoke does not link back to its pillar",
                                         f"Add a link from {short_path(spoke)} to {short_path(pillar)} "
                                         f"with the anchor \"{pillar_h1}\""))
            if wrong_cluster:
                page_issues.append(issue("wrong_cluster", spoke,
                                         f"Possible wrong cluster: {top_votes} of {len(targets)} links go to "
                                         f"\"{top_cluster}\"",
                                         f"Move {short_path(spoke)} under {short_path(pillar_of[top_cluster])}, or rewrite its links "
                                         f"to support \"{c['name']}\""))
            rd = referring_domains(backlinks, spoke)
            if rd == 0:
                page_issues.append(issue("no_backlinks", spoke, "No backlinks: no other website links here",
                                         f"Build 2 or 3 links to {short_path(spoke)} (guest posts, resource pages, "
                                         f"or sites that link to competitors on this topic)"))
            if not orphan and inbound_all[spoke] <= SETTINGS["weak_inbound_links"]:
                page_issues.append(issue("weak_inbound", spoke,
                                         f"Only {inbound_all[spoke]} internal link points here",
                                         f"Add links from 1 or 2 related spokes in \"{c['name']}\""))
            issues += page_issues

            rows.append({
                "cluster": c["name"], "page": short_path(spoke), "title": p["h1"],
                "pillar_links_to_spoke": down, "spoke_links_to_pillar": up,
                "sibling_links_out": siblings_out, "cross_cluster_links": cross,
                "inbound_links": inbound_all[spoke], "crawl_depth": depth.get(spoke),
                "referring_domains": rd,
                "status": node_status,
                "issues": [i["issue"] for i in page_issues],
                "suggestions": [i["suggestion"] for i in page_issues if i["suggestion"]],
            })
            spoke_nodes.append({"name": p["h1"], "url": short_path(spoke), "status": node_status,
                                "pillar_to_spoke": down, "spoke_to_pillar": up, "backlinks": rd})

        # Backlinks pointing at pages in this cluster's folder that do not work (404 or redirect):
        # shown as an unconnected branch, because that authority is not reaching the site
        folder = pillar
        for target, links in backlinks.items():
            if target.startswith(folder) and target != folder and target not in pages:
                rd = referring_domains(backlinks, target)
                name = target.rstrip("/").split("/")[-1].replace("-", " ").capitalize()
                spoke_nodes.append({"name": name, "url": short_path(target), "status": "broken-target",
                                    "pillar_to_spoke": False, "spoke_to_pillar": False, "backlinks": rd})
                issues.append(issue("broken_backlinks", target,
                                    f"{rd} websites link to a page that is missing or redirects",
                                    f"Restore {short_path(target)}, or 301 redirect it to the closest live page "
                                    f"to reclaim those {rd} backlinks"))

        statuses = Counter(n["status"] for n in spoke_nodes)
        tree_children.append({
            "name": pillar_h1, "url": short_path(pillar),
            "status": "healthy" if statuses["healthy"] == len(spoke_nodes) else "needs work",
            "backlinks": referring_domains(backlinks, pillar),
            "children": spoke_nodes,
        })

    # Orphans outside the plan (any working sitemap page with no links to it)
    planned = set(cluster_of)
    for url in sitemap_urls:
        if url in pages and url != LIVE_BASE and url not in planned and inbound_all[url] == 0:
            issues.append(issue("orphan", url, "Orphan page: no internal links point to it"))

    tree = {"name": pages.get(LIVE_BASE, {}).get("h1", "Home"), "url": "/", "status": "root",
            "backlinks": referring_domains(backlinks, LIVE_BASE), "children": tree_children}
    return rows, issues, edges, tree, depth


# ---------------------------------------------------------------------------
# 3. Report
# ---------------------------------------------------------------------------

def main():
    pages, depth, sitemap_urls = crawl_site()
    plan = load_plan()
    backlinks = load_backlinks()
    rows, issues, edges, tree, depth = analyse(pages, depth, sitemap_urls, plan, backlinks)

    pairs = len(rows) * 2                                       # each spoke has 2 planned links
    present = sum(r["pillar_links_to_spoke"] + r["spoke_links_to_pillar"] for r in rows)
    by_type = Counter(i["type"] for i in issues)
    missing = by_type["pillar_missing_link"] + by_type["spoke_missing_link"]

    serious = missing + by_type["orphan"] + by_type["wrong_cluster"]
    status = "critical" if by_type["orphan"] else "warning" if serious else "ok"
    headline = (f"{missing} missing pillar links, {by_type['orphan']} orphan page"
                f"{'' if by_type['orphan'] == 1 else 's'}, {by_type['wrong_cluster']} possible wrong cluster, "
                f"{by_type['no_backlinks']} spokes with no backlinks")

    kpis = [
        {"label": "Pages crawled", "value": len(pages)},
        {"label": "Clusters", "value": len(plan)},
        {"label": "Pillar links in place", "value": f"{present}/{pairs}"},
        {"label": "Missing pillar links", "value": missing},
        {"label": "Orphan pages", "value": by_type["orphan"]},
        {"label": "Possible wrong cluster", "value": by_type["wrong_cluster"]},
        {"label": "Max crawl depth", "value": max(d for u, d in depth.items() if u in pages)},
        {"label": "Spokes with no backlinks", "value": by_type["no_backlinks"]},
        {"label": "Broken backlink targets", "value": by_type["broken_backlinks"]},
    ]
    orphans = [i["page"] for i in issues if i["type"] == "orphan"]
    return write_output("cluster_map", status, headline, kpis, rows=rows, issues=issues,
                        extra={"tree": tree, "edges": edges, "orphans": orphans,
                               "backlinks": {short_path(u): links[:5] for u, links in backlinks.items()},
                               "depth": {short_path(u): d for u, d in depth.items() if u in pages}})


if __name__ == "__main__":
    main()
