"""
Shared fetch and parse helpers for the crawl-based modules
(sitemap health, cluster map, schema checker).

Polite by design: a custom user agent and a pause between requests.
Each URL is fetched once per run and kept in memory, so when run_all.py runs
all three crawl modules, the site is only downloaded once.
"""

import json
import re
import time
from urllib.parse import urljoin, urldefrag

import requests
from bs4 import BeautifulSoup

from common import CONFIG, crawl_base, to_crawl_url, to_live_url

SETTINGS = CONFIG["crawler"]
SESSION = requests.Session()
SESSION.headers["User-Agent"] = SETTINGS["user_agent"]

_cache = {}


# ---------------------------------------------------------------------------
# Fetching
# ---------------------------------------------------------------------------

def fetch(url):
    """
    Fetch one page (url = the live URL). Returns a dict:
      url, status, final_url, http_redirect, seconds, html, soup
    Never raises: network errors come back as status 0.
    """
    if url in _cache:
        return _cache[url]

    time.sleep(SETTINGS["delay_seconds"])                # be polite
    target = to_crawl_url(url)
    try:
        r = SESSION.get(target, timeout=SETTINGS["timeout_seconds"], allow_redirects=True)
        final = to_live_url(r.url)
        is_html = "html" in r.headers.get("Content-Type", "")
        page = {
            "url": url,
            "status": r.status_code,
            "final_url": final,
            "http_redirect": final.rstrip("/") != url.rstrip("/"),   # ignore a trailing-slash-only hop
            "seconds": round(r.elapsed.total_seconds(), 3),
            "html": r.text if is_html else "",
            "soup": BeautifulSoup(r.text, "lxml") if is_html else None,
        }
    except requests.RequestException as e:
        page = {"url": url, "status": 0, "final_url": url, "http_redirect": False,
                "seconds": None, "html": "", "soup": None, "error": str(e)}

    _cache[url] = page
    return page


def fetch_sitemap():
    """Return [(live_url, lastmod)] from sitemap.xml."""
    url = crawl_base() + "sitemap.xml"
    r = SESSION.get(url, timeout=SETTINGS["timeout_seconds"])
    r.raise_for_status()
    soup = BeautifulSoup(r.content, "xml")
    out = []
    for node in soup.find_all("url"):
        loc = node.find("loc").get_text(strip=True)
        lastmod = node.find("lastmod")
        out.append((loc, lastmod.get_text(strip=True) if lastmod else None))
    return out


# ---------------------------------------------------------------------------
# Parsing helpers (all take a BeautifulSoup object)
# ---------------------------------------------------------------------------

def title(soup):
    return soup.title.get_text(strip=True) if soup and soup.title else None


def meta_description(soup):
    tag = soup.find("meta", attrs={"name": "description"})
    return tag.get("content", "").strip() if tag else None


def h1s(soup):
    return [h.get_text(strip=True) for h in soup.find_all("h1")]


def canonical(soup):
    tag = soup.find("link", rel="canonical")
    return tag.get("href") if tag else None


def is_noindex(soup):
    tag = soup.find("meta", attrs={"name": "robots"})
    return bool(tag and "noindex" in tag.get("content", "").lower())


def meta_refresh_target(soup, page_url):
    """If the page is a meta refresh redirect, return the live URL it sends you to."""
    tag = soup.find("meta", attrs={"http-equiv": re.compile("^refresh$", re.I)})
    if not tag:
        return None
    match = re.search(r"url\s*=\s*(.+)", tag.get("content", ""), re.I)
    if not match:
        return None
    return urljoin(page_url, match.group(1).strip(" '\""))


def jsonld_blocks(soup):
    """Return a list of {"raw": text, "data": parsed or None, "error": message or None}."""
    blocks = []
    for tag in soup.find_all("script", type="application/ld+json"):
        raw = tag.string or tag.get_text()
        try:
            blocks.append({"raw": raw, "data": json.loads(raw), "error": None})
        except json.JSONDecodeError as e:
            blocks.append({"raw": raw, "data": None, "error": f"{e.msg} (line {e.lineno})"})
    return blocks


def internal_links(soup, page_url, only_article=False):
    """
    Links from this page to other pages on our site, as [(live_url, anchor_text)].
    only_article=True keeps only links inside <article> (the contextual links).
    """
    scope = soup.find("article") if only_article else soup
    if scope is None:
        return []
    links = []
    for a in scope.find_all("a", href=True):
        href = urldefrag(urljoin(page_url, a["href"]))[0]
        if href.startswith(CONFIG["site"]["live_url"]):
            links.append((href, a.get_text(" ", strip=True)))
    return links


def is_ok_page(page):
    """A real, working page: status 200 and not a meta refresh redirect."""
    return (page["status"] == 200 and page["soup"] is not None
            and not meta_refresh_target(page["soup"], page["url"]))
