"""
Shared helpers used by every module:
- load the config
- work out which site to crawl (live GitHub Pages or a local copy)
- write each module's results in the same JSON shape, keep a dated history copy,
  and work out what is new since the last run
"""

import json
import os
from datetime import datetime, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def load_config():
    with open(ROOT / "config.yml", encoding="utf-8") as f:
        return yaml.safe_load(f)


CONFIG = load_config()


# ---------------------------------------------------------------------------
# Live site vs local copy
# ---------------------------------------------------------------------------
# The sitemap and canonicals always contain the LIVE URLs. When we test locally we
# fetch from localhost instead, but still report the live URL so results look the same.

LIVE_BASE = CONFIG["site"]["live_url"]


def crawl_base():
    """The base URL we actually fetch from. SEO_SITE_MODE=local switches to localhost."""
    mode = os.environ.get("SEO_SITE_MODE", CONFIG["site"]["mode"])
    return CONFIG["site"]["local_url"] if mode == "local" else LIVE_BASE


def to_crawl_url(url):
    """Live URL -> the URL we fetch (same thing unless running locally)."""
    return url.replace(LIVE_BASE, crawl_base(), 1)


def to_live_url(url):
    """Fetched URL -> the live URL we report."""
    return url.replace(crawl_base(), LIVE_BASE, 1)


def short_path(url):
    """https://.../site/blog/x/ -> /blog/x/  (easier to read in tables)"""
    return "/" + to_live_url(url).replace(LIVE_BASE, "", 1)


# ---------------------------------------------------------------------------
# Writing results
# ---------------------------------------------------------------------------

def now_utc():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def previous_run(module):
    """Load this module's most recent result from an earlier day, or None on the first run."""
    history = ROOT / CONFIG["paths"]["outputs_history"]
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if not history.exists():
        return None
    days = sorted(d.name for d in history.iterdir() if d.is_dir() and d.name < today)
    for day in reversed(days):
        f = history / day / f"{module}.json"
        if f.exists():
            return json.loads(f.read_text(encoding="utf-8"))
    return None


def write_output(module, status, headline, kpis, rows, issues, extra=None):
    """
    Save one module's results.

    issues = list of dicts, each with a stable "id" (e.g. "404|/blog/x/").
             Comparing ids with the last run tells us what is new.
    """
    prev = previous_run(module)
    if prev is None:
        new = []                                    # first run: nothing to compare against
    else:
        old_ids = {i["id"] for i in prev.get("issues", [])}
        new = [i for i in issues if i["id"] not in old_ids]

    result = {
        "module": module,
        "run_at": now_utc(),
        "status": status,                           # ok | warning | critical  (failed = crashed, set by run_all)
        "headline": headline,
        "kpis": kpis,
        "rows": rows,
        "issues": issues,
        "new_since_last_run": new,
        "compared_with": prev["run_at"] if prev else None,
    }
    if extra:
        result.update(extra)

    text = json.dumps(result, indent=2, ensure_ascii=False)
    latest = ROOT / CONFIG["paths"]["outputs_latest"]
    dated = ROOT / CONFIG["paths"]["outputs_history"] / datetime.now(timezone.utc).strftime("%Y-%m-%d")
    for folder in (latest, dated):
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{module}.json").write_text(text, encoding="utf-8")

    print(f"[{module}] {status.upper()}: {headline}")
    if prev is not None:
        print(f"[{module}] {len(new)} new since last run ({prev['run_at']})")
    return result
