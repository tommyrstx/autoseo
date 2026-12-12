# Content cluster tree + internal links (`scripts/cluster_map.py`)

## 1. What problem it solves
A topic cluster only works if the pillar page and its spoke articles actually link to each other. On a real site links get lost as content is added and edited, so this crawls the live site and checks the real links against the plan.

## 2. What goes in and what comes out
- **In:** a live crawl starting from the home page, plus the content plan in `data/clusters.yml` (which spokes belong under which pillar).
- **Out:** `outputs/latest/cluster_map.json` with one row per spoke, a tree the dashboard draws, every link with its anchor text, orphan pages, crawl depth and suggested fixes.

## 3. How it decides
- **Two kinds of links:**
  - *Contextual links:* links inside the article body. Clusters are judged on these only. Header, breadcrumb and footer links do not count, otherwise every spoke would "link to its pillar" through the breadcrumb.
  - *All links:* used for orphans and crawl depth, because a menu link still lets Google find a page.
- **For every spoke:** does the pillar link to it? Does it link back to the pillar? Both = healthy (green), one = one-way (amber), neither = missing (red).
- **Wrong cluster:** count where a spoke's contextual links point. If more go to another cluster than to its own, flag it. On the demo, "espresso at home" sends 4 of 5 links to the equipment cluster.
- **Orphan:** a working page in the sitemap that no other page links to. The crawl cannot reach it, so it is found through the sitemap.
- **Weak page:** only 1 inbound link.
- **Suggestions:** every missing link becomes "Add a link from X to Y with the anchor Z", using the target page's H1 as the anchor.

## 4. The three most important lines

```python
"context_links": crawler.internal_links(soup, url, only_article=True),
```
The key design choice: only links inside `<article>` count for cluster health.

```python
votes = Counter(cluster_of[t] for t in targets if t in cluster_of)
```
Each outgoing link is a "vote" for a cluster. If another cluster wins the vote, the page may be filed in the wrong place.

```python
orphan = inbound_all[spoke] == 0
```
An orphan is simply a page with zero internal links pointing to it, from anywhere on the site.

## 5. Interview question
**"Why compare against a YAML plan instead of working the clusters out automatically?"**
Because the plan is a business decision: which topics you want to own and which page leads each one. The tool's job is to check the site matches the plan. Grouping pages automatically (for example with embeddings) would be a useful extra to *suggest* a plan, but I would still want a human to confirm it.
