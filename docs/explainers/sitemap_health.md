# Sitemap health checker (`scripts/sitemap_health.py`)

## 1. What problem it solves
The sitemap tells Google "these are the pages I want indexed", so every URL in it should load, be indexable and have clean basics. This visits every sitemap URL on the live site and lists what is wrong, with a fix for each.

## 2. What goes in and what comes out
- **In:** the live `sitemap.xml`, then each page in it (fetched with a 0.5 second pause and the user agent `SEOAutomationHub/1.0`).
- **Out:** `outputs/latest/sitemap_health.json` with one row per issue (severity, page, detail, how to fix) and a summary of every URL checked.

## 3. How it decides
For each URL, in this order:
1. **Does it load?** Anything other than HTTP 200 is an **error**. Content checks stop there.
2. **Does it redirect?** A server redirect, or an HTML **meta refresh** page (GitHub Pages cannot do real redirects), is a **warning**. A redirect page also stops the content checks.
3. **Indexable?** A `noindex` page in the sitemap is an **error**: the sitemap and the page contradict each other.
4. **Title:** missing = error, over 60 characters = warning.
5. **Meta description:** missing = warning, outside 70 to 160 characters = notice.
6. **H1:** none or more than one = warning.
7. **Canonical:** missing, or pointing to another URL = warning.
8. **Across all pages:** duplicate titles and duplicate meta descriptions = warning.
9. Slow responses (over 1.5 seconds) = notice.

Issues never fail the workflow. A red cross on GitHub only ever means the code broke.

## 4. The three most important lines

```python
refresh = crawler.meta_refresh_target(soup, url)
```
Catches "soft" redirects done in HTML, which a status-code check alone would miss.

```python
elif canon.rstrip("/") != url.rstrip("/"):
```
Checks the canonical points to the page itself, ignoring a trailing slash so `/page` and `/page/` count as the same.

```python
issues += find_duplicates(pages, "title", "duplicate_title")
```
Duplicates can only be found once every page is fetched, so this runs after the per-page loop.

## 5. Interview question
**"Why a 0.5 second delay? Isn't that slow?"**
It is polite crawling: it keeps load on the server low and avoids being rate-limited or blocked. 34 pages take about 17 seconds, which is nothing for a weekly job. For a big site I would raise concurrency carefully and respect `robots.txt` crawl-delay.
