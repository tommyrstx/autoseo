# Quick wins (`scripts/quick_wins.py`)

## 1. What problem it solves
Six modules and three data sources produce dozens of findings, and a team cannot work through them all. Quick wins turns everything into one ranked to-do list, so the first thing on it is always the best use of the next hour.

## 2. What goes in and what comes out
- **In:**
  - Search Console (current 28 days)
  - Semrush backlinks and backlink gap
  - Semrush AI visibility (prompt by prompt)
  - The results of the six checking modules
- **Out:** `outputs/latest/quick_wins.json`. One row per win: type, title, page, why, what to do, impact, effort, estimated extra clicks (where it can be estimated), and the text the "Copy fix" button copies.

## 3. How it decides

**Four kinds of win**

| Type | Rule (settings in `config.yml` under `quick_wins`) | Impact, effort |
|---|---|---|
| **Keyword** | A query ranking 4 to 15 with 500+ impressions. Extra clicks are estimated as if the page climbs 3 places (never above position 2), using a standard click-through curve. Only the best query per page, top 10, and at least +25 clicks. | High at 60+ clicks, Medium at 30+; effort M |
| **Backlink** | 1) Websites link to a page that is missing or redirects: *reclaim them*. 2) A page with 1,000+ impressions but no backlinks: *earn its first links*. 3) A site with authority 40+ that links to 2+ competitors but not to the site: *pitch it*. | 1) High, S. 2) Medium, L. 3) High or Medium by authority, L |
| **GEO** | An AI prompt where **no** platform mentions Brewline but **4 or more of 5** mention a competitor | Medium, M |
| **Fix** | The important findings from the six modules: sitemap errors and warnings, schema problems, missing cluster links, cannibalisation, content decay | Follows each module's severity |

**Ranking**
- **Effort:** S = under an hour, M = about half a day, L = ongoing work such as outreach.
- **Score:** impact × impact ÷ effort. Impact counts double, so a high-impact job outranks a small tidy-up even when it takes longer.
- **No double-counting:** a broken page that has backlinks becomes one "reclaim backlinks" win, not a separate sitemap fix too.

**The buttons on the dashboard**
- **Create task:** opens a GitHub issue that's already filled in with the page, why, what to do and the estimated upside. It becomes a real, tracked task, with no server needed.
- **Copy fix:** copies the action, including any ready-to-paste schema code.
- **Mark done / Dismiss:** remembered in your browser, so finished items leave the list. "Show done and dismissed" brings them back.

## 4. The three most important lines

```python
"score": round(IMPACT[impact] ** 2 / EFFORT[effort], 2),
```
The whole ranking rule: big, easy wins first, with impact counting double.

```python
target = max(RULES["best_position"], r.position - RULES["places_gained"])
```
A realistic upside: "climb 3 places", never "reach number 1", so the estimates can be trusted.

```python
if ours > RULES["geo_max_our_platforms"] or theirs < RULES["geo_min_competitor_platforms"]:
```
The GEO rule: only flag prompts where competitors are clearly being named and the brand is not.

## 5. Interview question
**"How do you compare a backlink with a title fix? They are not the same unit."**
They aren't, so the list does not pretend they are. Every win gets an impact level and an effort level from written rules, and keyword wins also show estimated clicks. The ranking is a starting point that makes the trade-off visible. The SEO can still re-order it, and "Dismiss" exists for exactly that.
