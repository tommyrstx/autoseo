# Content decay alert (`scripts/content_decay.py`)

## 1. What problem it solves
Pages that used to bring traffic slowly lose it, and because the drop is gradual nobody notices until it is big. This compares two 28-day periods every week and raises an alert for pages losing clicks, with the queries behind the drop.

## 2. What goes in and what comes out
- **In:** two Search Console exports, `data/gsc/gsc_previous.csv` and `data/gsc/gsc_current.csv`.
- **Out:** `outputs/latest/content_decay.json` with one row per page (class, clicks before and after, change, position change, top losing queries), plus an alert in the GitHub job summary and an optional Slack message.

## 3. How it decides
1. Add up clicks and impressions per page for each period. Average position is **weighted by impressions**, so a query with 900 impressions counts more than one with 10.
2. **Skip** pages with fewer than **30 clicks** last period. A drop from 10 to 5 clicks is "50%" but means nothing.
3. **Classify** the click change:
   - **Decaying:** down 40% or more
   - **Declining:** down 20 to 40%
   - **Growing:** up 20% or more
   - **Stable:** everything in between
4. For decaying and declining pages, list the **3 queries that lost the most clicks**, with their position change. That shows *why* the page dropped.
5. **Alert:** a table in the GitHub job summary. If the `SLACK_WEBHOOK_URL` secret exists, also a short Slack message. If not, it skips quietly.

## 4. The three most important lines

```python
if clicks_prev < rules["min_baseline_clicks"]:
```
The noise filter: small pages are listed as skipped instead of raising false alarms.

```python
change = (clicks_cur - clicks_prev) / clicks_prev
```
Percentage change, the number every class is based on. Measuring against last period means a big and a small page are judged fairly.

```python
df = df.assign(weighted_pos=df["position"] * df["impressions"])
```
The first step of an impression-weighted average position, which matches how Search Console reports position for a page.

## 5. Interview question
**"How do you tell decay apart from seasonality?"**
With two 28-day windows you cannot, which is a known limit. The next step would be comparing against the same period last year (Search Console keeps 16 months), and flagging only pages that dropped both period-on-period and year-on-year.
