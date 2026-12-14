# How each function works

A one-line guide to every function in the project, file by file, in the order the weekly run uses them.

## Weekly run order

`generate_dummy_data.py` → `screaming_frog_agent.py` (optional) → `run_all.py` (six modules → technical audit → quick wins → reporting data → summary) → `claude_report.py` → Pages deploy

---

## Shared helpers

### `scripts/common.py`
| Function | What it does |
|---|---|
| `load_config()` | Reads `config.yml` (every threshold and URL). |
| `crawl_base()` | Picks the site to crawl: live GitHub Pages, or localhost when `SEO_SITE_MODE=local`. |
| `to_crawl_url(url)` | Turns a live URL into the URL actually fetched (live or local). |
| `to_live_url(url)` | Turns a fetched URL back into the live URL, so reports always show live URLs. |
| `short_path(url)` | Shortens a full URL to a readable path, e.g. `/blog/coffee-beans/`. |
| `now_utc()` | Current time as an ISO timestamp, e.g. `2026-12-14T01:00:00Z`. |
| `previous_run(module)` | Loads a module's most recent result from an earlier day (`outputs/history/`). |
| `write_output(...)` | Saves a module's result in the shared JSON shape, keeps a dated copy, and lists issues that are new since the last run (by comparing issue IDs). |

### `scripts/crawler.py`
| Function | What it does |
|---|---|
| `fetch(url)` | Downloads a page politely (0.5 s pause, custom user agent), keeps it in memory so each page is fetched once per run, never crashes on network errors. |
| `fetch_sitemap()` | Reads `sitemap.xml` and returns every URL with its last-modified date. |
| `title(soup)` | The page's `<title>` text. |
| `meta_description(soup)` | The meta description text, or None. |
| `h1s(soup)` | All H1 headings on the page. |
| `canonical(soup)` | The canonical URL, or None. |
| `is_noindex(soup)` | True if the robots meta tag says `noindex`. |
| `meta_refresh_target(soup, url)` | If the page is an HTML redirect (meta refresh), where it sends you. |
| `jsonld_blocks(soup)` | Every JSON-LD block, parsed, with the error message if the JSON is invalid. |
| `internal_links(soup, url, only_article)` | Links to other pages on the site with anchor text; `only_article=True` keeps only links inside the article body. |
| `is_ok_page(page)` | True for a real working page (HTTP 200 and not a redirect page). |

### `scripts/notify.py`
| Function | What it does |
|---|---|
| `add_to_job_summary(markdown)` | Adds text to the GitHub Actions run page (prints it when run locally). |
| `summary_markdown(summary)` | Builds the results table: module, status, headline, new issues. |
| `send_slack(text)` | Posts to Slack if `SLACK_WEBHOOK_URL` is set; otherwise skips quietly. A failed post never fails the run. |

---

## Data and demo site

### `scripts/build_site.py` (the Brewline demo site)
| Function | What it does |
|---|---|
| `spoke_path()` / `pillar_path()` | Build a page's path, e.g. `blog/coffee-beans/` or `blog/coffee-beans/decaf-explained/`. |
| `rel(from, to)` | Relative link between two pages, so the site works on any host. |
| `all_spokes()` | Every spoke post with its pillar. |
| `find_page(path)` | A page's H1, used as link anchor text. |
| `linkable_spokes(pillar)` | Spokes other pages may link to (leaves out the orphan and the missing page). |
| `spoke_links()` | A spoke's in-article links: its pillar plus the next two siblings, unless a planted problem changes that. |
| `pillar_links()` | A pillar's links to its spokes (minus planted gaps) and to the other pillars. |
| `jsonld()` | Wraps schema in a `<script>` tag; can deliberately break the JSON (planted issue). |
| `blogposting()` / `breadcrumbs()` / `video_schema()` / `faq_schema()` | Build each type of JSON-LD for a page. |
| `page_html()` | The shared page template: head, nav, breadcrumb, article, footer. |
| `a()` | One link tag with its anchor text. |
| `generic_sections()` | The short filler copy every post shares. |
| `build_spoke()` / `build_pillar()` / `build_home()` / `build_simple()` / `build_redirect()` | Build each kind of page, applying any planted problems. |
| `sitemap()` | Writes `sitemap.xml` with absolute live URLs. |
| `clusters_yaml()` | Writes the content plan `data/clusters.yml` (which spokes belong to which pillar). |
| `write()` / `main()` | Save one page; build the whole site, keeping `_planted_issues.md`. |

### `scripts/generate_dummy_data.py`
| Function | What it does |
|---|---|
| `rng_for(*parts)` | A random generator that always gives the same numbers for the same inputs (repeatable data). |
| `iso_week_label(d)` / `monday_of(label)` | Convert between dates and week labels like `2026-W51`. |
| `expected_ctr(position)` | Typical click-through rate at a Google position. |
| `position_for(...)` | A keyword's position in a given week (steady, slow wave, or big swings). |
| `semrush_snapshot()` / `write_semrush()` | One week of Semrush US positions; writes 8 weeks of files. |
| `current_period()` / `gsc_row()` / `write_gsc()` | Search Console data for two 28-day periods, with decaying, declining, growing and stable pages. |
| `page_period_totals()` / `spread()` / `write_gsc_daily()` | Spread the 28-day totals across days, so daily history matches the period files exactly. |
| `fake_domain()` / `write_backlinks()` | Backlinks per page (some pages have none) and the backlink gap list, using made-up `.example` domains. |
| `write_ai_visibility()` | Semrush AI visibility: prompt-by-prompt results for the latest day, plus 6 months of daily mention and citation totals for Brewline and 3 competitors. |
| `write_screaming_frog()` | A dummy SEO Spider "Issues" export (same columns as the real one) plus the URLs behind each issue. |
| `write_csv()` / `main()` | Save a CSV; generate everything for this week. |

---

## The checking modules

### `scripts/rank_tracker.py` (module 1)
| Function | What it does |
|---|---|
| `weekly_files(market)` | All weekly snapshot files for the database, oldest first. |
| `flags_for(position, previous)` | Labels a move: Entered page 1, Dropped off page 1, Up/Down 5+. |
| `compare_weeks(current, previous)` | Joins this week to last week per keyword and works out the change. |
| `market_kpis(rows)` | Average position, top 3/10/20, improved, declined. |
| `trend(files)` | Average position per week for the last 8 weeks (the line chart). |
| `flag_issue(row, flag)` | Turns a flag into an issue with a stable ID, for "new since last run". |
| `main()` | Runs it all and saves `rank_tracker.json`. |

### `scripts/cannibalisation.py` (module 2)
| Function | What it does |
|---|---|
| `severity(positions)` | High = all competing URLs rank 5 to 20; Medium = one is in the top 5; Low = everything else. |
| `find_cannibalisation(df)` | For each query, keeps URLs with 50+ impressions and 10%+ share; 2 or more = cannibalised. Adds severity and recommendation. |
| `main()` | Reads the current Search Console export and saves `cannibalisation.json`. |

### `scripts/sitemap_health.py` (module 3)
| Function | What it does |
|---|---|
| `make_issue(kind, url, detail)` | Builds an issue with its severity and "how to fix" line from one table. |
| `check_page(url)` | Checks one sitemap URL: loads, redirects, noindex, title, meta, H1s, canonical, speed. |
| `find_duplicates(pages, field)` | Pages sharing the same title or meta description. |
| `main()` | Checks every sitemap URL and saves `sitemap_health.json`. |

### `scripts/content_decay.py` (module 4)
| Function | What it does |
|---|---|
| `classify(change)` | Decaying (down 40%+), Declining (down 20 to 40%), Growing (up 20%+), Stable. |
| `page_totals(df)` | Clicks and impressions per page, with impression-weighted average position. |
| `losing_queries(page, ...)` | The 3 queries on a page that lost the most clicks, with position change. |
| `compare_periods(previous, current)` | Compares the two periods per page; skips pages under 30 clicks. |
| `alert_markdown(rows)` / `slack_text(rows)` | The alert table for the job summary, and a short Slack version. |
| `main(send_alerts)` | Runs it all, saves `content_decay.json`, and sends alerts when run on its own. |

### `scripts/cluster_map.py` (module 5)
| Function | What it does |
|---|---|
| `crawl_site()` / `visit()` | Crawls from the home page following internal links (records crawl depth), then visits sitemap pages the crawl never reached. |
| `load_plan()` | Reads the pillar and spoke plan from `data/clusters.yml`. |
| `load_backlinks()` / `referring_domains()` | Reads the Semrush backlinks export; counts how many websites link to a page. |
| `links_to(pages, a, b)` | True if page a has an in-article link to page b. |
| `issue(kind, url, text, suggestion)` | Builds an issue with a stable ID and a suggested fix. |
| `analyse(...)` | Per spoke: pillar link both ways, sibling and cross-cluster links, wrong cluster (votes by where links point), orphan, weak inbound, no backlinks. Adds backlinks to missing pages as an unconnected branch. Builds the tree and edge list. |
| `main()` | Runs it all and saves `cluster_map.json`. |

### `scripts/schema_checker.py` (module 6)
| Function | What it does |
|---|---|
| `flatten(data)` | Turns JSON-LD (object, list or `@graph`) into a flat list of objects. |
| `types_of(obj)` | The schema types of one object. |
| `video_iframe(soup)` / `faq_heading(soup)` | Finds a video embed, or an H2/H3 with "FAQ" or "Frequently asked". |
| `page_type(url)` | Home, post (pillar or spoke), or other. |
| `expected_types(url, soup)` | What the page should have: Organization + WebSite, BlogPosting + BreadcrumbList, VideoObject, FAQPage. |
| `has_type(found, wanted)` | True if a wanted type is present (BlogPosting or Article both count). |
| `missing_properties(obj)` | Required fields that are missing, e.g. `datePublished`, `author`. |
| `snippet(kind, url, soup, lastmod)` | Ready-to-paste JSON-LD for a missing type, filled with the page's own title, date, video or FAQ questions. |
| `check_page()` / `analyse_page()` | Fetches a page; analyses its schema (separate so tests can pass in any HTML). |
| `main()` | Checks every sitemap page and saves `schema_checker.json`. |

### `scripts/technical_audit.py` (module 8, Screaming Frog)
| Function | What it does |
|---|---|
| `read_export()` | Reads the SEO Spider export: issues, their URLs, and whether it is a real crawl or dummy. |
| `own_findings()` | Collects what the own crawler found (sitemap health, schema checker, cluster map) as (issue type, page) pairs. |
| `cross_check(name, pages, found)` | Confirmed / Partly confirmed / Not found by own crawler / Screaming Frog only, using the `CROSS_CHECK` table. |
| `main()` | Cross-checks every issue and saves `technical_audit.json`. |

### `scripts/screaming_frog_agent.py` (option B, optional)
| Function | What it does |
|---|---|
| `configured()` | True when `SF_MCP_URL` and `ANTHROPIC_API_KEY` are set. |
| `crawl_with_claude()` | Connects Claude to the SEO Spider MCP server, asks it to crawl the live site and return the Issues report as JSON. |
| `save_export(data)` | Saves the crawl in the SEO Spider's export format, so `technical_audit.py` works the same with real or dummy data. |
| `main()` | Skips quietly when not connected; otherwise crawls and saves. |

---

## Combining and reporting

### `scripts/quick_wins.py` (module 7)
| Function | What it does |
|---|---|
| `benchmark_ctr(position)` | Typical click-through rate at a position, for the click estimates. |
| `win(...)` | Builds one win with its score: impact × impact ÷ effort. |
| `load(name)` | Reads another module's latest result. |
| `keyword_wins()` | Queries at positions 4 to 15 with 500+ impressions; estimates extra clicks for climbing 3 places (never above 2); best query per page, top 10. |
| `backlink_wins(cluster)` | Reclaim backlinks to missing pages; first backlinks for pages with demand but none; strong sites linking to 2+ competitors but not to Brewline. |
| `geo_wins()` | AI prompts where no platform mentions Brewline but 4 or more mention a competitor. |
| `fix_wins(skip_pages)` | The important findings from sitemap, schema, cluster, cannibalisation, decay and Screaming Frog-only issues, without double-counting. |
| `main()` | Combines and ranks all wins and saves `quick_wins.json`. |

### `scripts/report_data.py`
| Function | What it does |
|---|---|
| `page_clusters()` | Maps each page to its cluster, for the cluster filter. |
| `main()` | Packs 6 months of daily SEO and GEO data, the prompt snapshot and top queries into `report_data.json` for the Reporting page. |

### `scripts/run_all.py`
| Function | What it does |
|---|---|
| `run_url()` | Link to the current GitHub Actions run (None locally). |
| `record_failure(name, error)` | Saves a "failed" result so the dashboard shows a crashed module. |
| `main()` | Runs the six modules and quick wins (one crash never stops the rest), builds reporting data, writes `summary.json`, the job summary and alerts. Exits with an error only if a module crashed. |

### `scripts/claude_report.py`
| Function | What it does |
|---|---|
| `compact_results()` | A small summary of all results (about 2,000 tokens) for Claude. |
| `ask_claude(data)` | One request to Claude for the weekly report (top 3 priorities, why, fix), with a safety fallback model. |
| `main()` | Skips quietly without `ANTHROPIC_API_KEY`; otherwise saves the report and posts it to the job summary and Slack. |

### `scripts/check_planted.py`
| Function | What it does |
|---|---|
| `load()` / `load_for()` | Read a module's result. |
| `has_issue(result, kind, page)` | True if a module reported that kind of issue on that page. |
| `cannibalised(result, query, *pages)` | True if a query was flagged across those pages. |
| `main()` | Prints the caught / not caught checklist against `site/_planted_issues.md`; exits with an error if anything was missed. |

---

## Dashboard

### `dashboard/app.js` (main dashboard; its helpers are reused by the Reporting page)
| Function | What it does |
|---|---|
| `h(tag, attrs, ...children)` | Creates an HTML element safely (text is never treated as HTML). |
| `fmt()` / `shortPage()` / `css()` | Format numbers; shorten a page path; read a colour from the stylesheet. |
| `pill(status)` | Status badge with icon and label. |
| `kpiTiles(kpis)` / `newBox(d)` / `panelHead(mod, d)` | KPI tiles, the "New since last run" box, and a tab's heading. |
| `dataTable({...})` | Reusable table: search, filters, click-to-sort headers, Download CSV. |
| `saveCsv(columns, rows, filename)` | Downloads rows as a CSV file. |
| `chartDefaults()` | Shared Chart.js look (muted grid, readable tooltips). |
| `winState()` / `setWinState()` | Remembers which quick wins are done or dismissed (in this browser). |
| `taskUrl(win, repoUrl)` | Builds the pre-filled GitHub issue link for "Create task". |
| `renderQuickWins()` | Quick wins tab: filters, win cards and their buttons (Create task, Copy fix, Mark done, Dismiss). |
| `renderRank()` / `rankTable()` | Rank tracker tab: KPIs, 8-week chart, movers table. |
| `severityPill()` / `renderCannibalisation()` | Cannibalisation tab: competing URLs side by side with the recommendation. |
| `renderSitemap()` | Sitemap tab: issues grouped by severity, all issues, every sitemap URL. |
| `decayColour()` / `renderDecay()` | Content decay tab: bar chart by class, pages with losing queries. |
| `linkStatus()` / `renderCluster()` / `drawTree()` / `showDetails()` | Cluster map tab: the D3 tree (link health colours, backlink counts, hollow = no backlinks, unconnected missing pages), side panel with links in and out, backlinks and fixes. |
| `renderSchema()` | Schema tab: page vs type matrix, fix cards with copyable JSON-LD. |
| `renderTechnical()` | Technical audit tab: data source (real or dummy), issues grouped by type with priority, cross-check chip, how to fix and URL list. |
| `showTab(id)` | Switches tabs and draws a tab the first time it is opened. |
| `aiCard(ai)` | Claude's weekly report card at the top (when it exists). |
| `loadJson(name)` / `init()` | Load a results file; build the header, overview cards and tabs. |

### `dashboard/report.js` (Reporting page)
| Function | What it does |
|---|---|
| `rangeIdx()` | Turns the date filter into the selected period and the previous period of the same length. |
| `inRange()` / `pct()` | Small helpers: is a day in range; format a percentage. |
| `deltaTile(...)` | KPI tile with the change against the previous period, coloured good or bad. |
| `seoFor(a, b)` | Sums Search Console clicks, impressions, CTR and position for a range (and cluster). |
| `geoFor(a, b)` | Per brand: mention rate, citations, share of voice, position in AI answers, and Brewline's rank (for a range and platform). |
| `chart(canvas, config)` | Draws a chart and keeps track of it so it can be redrawn. |
| `draw()` | Rebuilds the page for the current filters: at-a-glance tiles, then SEO and GEO sections. |
| `drawSeo(...)` | Clicks per day (with previous period), pages table, top queries. |
| `drawGeo(...)` | Mention rate vs competitors, citations by platform, competitor table, prompt-by-prompt table. |
| `buildFilters()` | The filter bar: date range, custom dates, channel, AI platform, cluster, compare toggle. |
| `initReport()` | Loads `report_data.json` and draws the page. |
