# How it all fits together

## The weekly run (`.github/workflows/seo-weekly.yml`)
Every Monday at 01:00 UTC, or when someone clicks **Run workflow**:

1. **Deploy demo site.** Publishes the Brewline site and the dashboard to GitHub Pages, so there is a live site to crawl.
2. **Run SEO automations.**
   - Installs Python and runs the tests.
   - Waits until the live sitemap answers.
   - Adds this week's dummy data (`generate_dummy_data.py`).
   - Runs all six modules (`run_all.py`) and the planted-issue checklist (`check_planted.py`).
   - Commits the results back to the repo as `chore: weekly SEO run <date>`.
3. **Publish results.** Deploys Pages again so the dashboard shows the new results.

## The shared pieces
- **`config.yml`:** every threshold and URL. Change a number here and every script uses it.
- **`scripts/common.py`:** writes each module's result in the same shape, keeps a dated copy in `outputs/history/`, and works out **new since last run** by comparing issue ids with the last earlier run.
- **`scripts/crawler.py`:** fetches pages politely, keeps each page in memory so the three crawl modules download the site only once, and holds the small HTML helpers (title, H1s, canonical, JSON-LD, links).
- **`scripts/run_all.py`:** runs the six modules. If one crashes, the rest still run, and the run is marked failed at the end. SEO issues never fail the run.
- **`scripts/notify.py`:** writes the job summary table, and sends Slack only if a webhook secret exists.
- **`dashboard/`:** plain HTML, CSS and JavaScript that reads the JSON files. No build step, no server.

## Every module writes the same shape
```json
{
  "module": "content_decay",
  "run_at": "2026-12-12T02:04:54Z",
  "status": "critical",
  "headline": "4 pages lost more than 20% of clicks ...",
  "kpis": [{"label": "Pages checked", "value": 27}],
  "rows": [],
  "issues": [{"id": "decaying|/blog/...", "issue": "..."}],
  "new_since_last_run": []
}
```
Because every module has the same shape, the dashboard, the job summary and the history comparison work the same for all six.

## The demo site and the answer key
- `scripts/build_site.py` generates the Brewline site. Every deliberate problem is marked `PLANTED` in the code.
- `site/_planted_issues.md` lists all 18 planted problems.
- `scripts/check_planted.py` proves the modules catch every one: **24 of 24 checks caught**, plus 3 healthy pages that must *not* be flagged.

## Interview question
**"How do you know your checks actually work?"**
Three layers. Unit tests check the rules on small hand-made examples (21 tests). The demo site has 18 planted problems and 3 healthy controls, and a checklist script proves every problem is caught and no control is flagged. And it runs every week on a live site, so it is tested against real HTTP, not just files on disk.
