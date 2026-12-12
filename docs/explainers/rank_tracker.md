# Rank tracker (`scripts/rank_tracker.py`)

Based on the SEO tracker I run at work (Google Sheets + Apps Script, fed by Semrush exports for UK, DE and US). Rebuilt here in Python with dummy data.

## 1. What problem it solves
Rankings move every week across three markets and 40 keywords, and nobody has time to compare spreadsheets by eye. The tracker compares this week with last week and pulls out only the movements worth acting on.

## 2. What goes in and what comes out
- **In:** weekly Semrush position exports, one CSV per market per week, e.g. `data/semrush/uk_2026-W50.csv` (keyword, position, previous position, volume, URL, traffic %).
- **Out:** `outputs/latest/rank_tracker.json` with one row per keyword per market, KPIs per market and an 8-week trend per market for the line chart.

## 3. How it decides
- For each market it takes the two newest weekly files and joins them on the keyword.
- **Change** = last week's position minus this week's. Positive means the keyword climbed.
- **Flags:**
  - *Entered page 1:* now in the top 10, last week outside it.
  - *Dropped off page 1:* last week in the top 10, now outside it.
  - *Up / Down N:* moved 5 or more places either way (`big_move` in `config.yml`).
- **KPIs per market:** average position, number of keywords in the top 3, top 10 and top 20, and how many improved and how many declined.
- **Status:** "warning" if more keywords dropped off page 1 than entered it, otherwise "ok".

## 4. The three most important lines

```python
merged = current.merge(previous[["keyword", "position"]], on="keyword", how="left",
```
Lines up this week's and last week's snapshot keyword by keyword, like a VLOOKUP in Sheets.

```python
"change": last - int(r.position),             # +3 means it climbed 3 places
```
Position 1 is best, so "old minus new" makes a climb a positive number, which is how people read it.

```python
if position <= 10 < previous:
```
"Entered page 1": in the top 10 now and outside it last week, written as one readable comparison.

## 5. Interview question
**"Why rebuild it in Python if the Sheets version works?"**
The Sheets version is great for the team to read, but it runs only when someone opens it and it is hard to test. In Python it runs on a schedule, is covered by version control, and feeds the same dashboard as the other checks. In a real setup I would keep Sheets as the front end and pull the data from the Semrush API.
