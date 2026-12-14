# Reporting page (`dashboard/report.html`, data from `scripts/report_data.py`)

## 1. What problem it solves
The weekly dashboard answers "what needs fixing?". Reporting answers "how is the site doing?", for any date range, with SEO and GEO side by side, so you can report to a client or manager without exporting from three tools.

## 2. What goes in and what comes out
- **In:**
  - **SEO:** Search Console clicks, impressions and position per page per day, plus the top queries for the last 28 days.
  - **GEO:** Semrush AI visibility per day, per AI platform (ChatGPT, Google AI Overviews, Google AI Mode, Perplexity, Gemini) and per brand (Brewline and three competitors). It also includes the latest prompt-by-prompt snapshot.
- **Out:** `scripts/report_data.py` packs it into one file, `outputs/latest/report_data.json` (about 240 KB). The Reporting page does all the filtering in the browser, so the site stays static: no server, no database.

## 3. How it works
- **Filters:**
  - Date range: last 7, 28 or 90 days, 6 months, or custom dates
  - Compare with the previous period of the same length
  - Channel: SEO, GEO or both
  - AI platform
  - Cluster
- **At a glance:**
  - SEO: organic clicks, impressions, CTR and average position.
  - GEO: AI mention rate, citations, share of voice, and the brand's rank against competitors.
  - Each tile shows its change against the previous period. For average position, going down counts as good.
- **SEO:** clicks per day, with the previous period as a dashed line; pages with their change against the previous period; top queries.
- **GEO: "Is the brand being cited, compared with competitors?"**
  - *Mention rate:* the share of tracked prompts whose AI answer names the brand, shown as a 7-day average against each competitor.
  - *Citations by platform:* how often an AI answer links to the brand's site.
  - *Competitor table:* mention rate, its change, citations, share of voice, and average position in the answer.
  - *Prompt by prompt:* which answers mention the brand, which page they cite, and which competitors they name instead.
- **Every table** has a "Download CSV" button.

## 4. The three most important lines

```javascript
const rows = R.data.seo.filter(([d, p]) => inRange(d, a, b) && (!F.cluster || pages[p].cluster === F.cluster));
```
(in `report.js`) Every number on the page is the same simple filter-and-sum over the daily rows, for the chosen range and cluster.

```javascript
x.share = allMentions ? x.mentions / allMentions : null;
```
Share of voice: of all brand mentions in AI answers, how many were ours.

```python
"seo": [[date_idx[r.date], page_idx[short_path(r.page)], int(r.clicks), int(r.impressions), float(r.position)]
```
(in `report_data.py`) Rows are stored as short arrays instead of named fields, which keeps 6 months of daily data small enough to load instantly.

## 5. Interview question
**"What's the difference between a mention and a citation in GEO?"**
A mention is the AI answer naming the brand. A citation is the answer linking to the brand's page as a source. Mentions build awareness; citations can send traffic. So the report tracks both, and the prompt-by-prompt table shows which of the site's pages AI tools actually quote.

## Going live with real data
- **Search Console API:** stores 16 months of history, so a weekly pull is enough.
- **Semrush AI visibility:** tracks the prompts daily. Pull it into the same `ai_visibility_daily.csv` shape, and the page needs no changes.
