# Cannibalisation finder (`scripts/cannibalisation.py`)

## 1. What problem it solves
When two of your own pages rank for the same query, Google splits clicks and ranking signals between them, and often neither ranks as well as one strong page would. This finds those queries and suggests what to do.

## 2. What goes in and what comes out
- **In:** a Search Console export for the last 28 days, `data/gsc/gsc_current.csv` (page, query, clicks, impressions, CTR, position).
- **Out:** `outputs/latest/cannibalisation.json` with one row per cannibalised query: the competing URLs side by side, a severity and a recommendation.

## 3. How it decides
1. Group the rows by query.
2. A URL **counts as competing** if it gets at least **50 impressions** for the query **and** at least **10%** of that query's impressions. Two or more competing URLs = cannibalisation. Both thresholds are in `config.yml`, so one stray impression never triggers an alert.
3. **Severity:**
   - **Medium:** one URL is in the top 5. It is winning; the other is a distraction.
   - **High:** none is in the top 5 and all rank 5 to 20. The signal is split and nobody wins.
   - **Low:** everything else, e.g. one URL ranks beyond position 20.
4. **Recommendation follows the severity:** High = *Merge and 301*, Medium = *Add internal link from secondary to primary*, Low = *Re-target secondary page*.
5. The **primary** page is the one with the most clicks for the query.

On the demo data: "cold brew" is High, "french press" is Medium, "arabica beans" is Low, and "burr grinder" is correctly ignored (the second page has only 39 impressions).

## 4. The three most important lines

```python
competing = group[(group["impressions"] >= rules["min_impressions"])
                  & (group["share"] >= rules["min_share"])]
```
The core rule: keep only URLs with enough impressions and a big enough share of the query.

```python
if min(positions) <= rules["top_position"]:
```
If any competing URL is already in the top 5, it is "Medium": back the winner rather than merge.

```python
action, why = RECOMMENDATIONS[level]
```
Recommendations live in one dictionary, so the logic is written down in plain words, not hidden in if-statements.

## 5. Interview question
**"Isn't merging cold brew guide and cold brew makers wrong? One is a how-to, one is a product round-up."**
Fair challenge. The rule is deliberately simple and explainable, and intent is the next thing I would add: for example, if the secondary page gets most of its clicks from its *own* queries (like "cold brew maker"), recommend re-targeting instead of merging. The tool gives a starting point; the SEO still makes the call.
