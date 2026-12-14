# Loom script (5 minutes)

A talk track to adapt into your own words. Timings are a guide: aim for under 5 minutes.

## Before you hit record

- [ ] Open these tabs, in this order:
  1. The README: https://github.com/tommyrstx/autoseo
  2. Actions: https://github.com/tommyrstx/autoseo/actions/workflows/seo-weekly.yml
  3. Dashboard: https://tommyrstx.github.io/autoseo/
  4. Code: `scripts/content_decay.py` or `scripts/cluster_map.py` on GitHub (or in your editor)
- [ ] Browser zoom at 100%, window 1280px wide, bookmarks bar hidden, notifications off.
- [ ] Run the workflow once about 10 minutes before recording, so the dashboard shows today's run.
- [ ] Optional: have a terminal ready with `pytest` (shows `21 passed`).
- [ ] Fill in "What I built and how" in the README first, so the last section is in your own words.

## Talk track

| Time | Show | Say |
|---|---|---|
| **0:00 to 0:30** | README, top of page | "Hi, I'm Tommy. This is SEO Automation Hub: six SEO automations that run every Monday on GitHub Actions against a live demo site, and publish to a dashboard. The rank tracker is a rebuild of one I run at my current job in Apps Script and Semrush. I rebuilt it with dummy data because the original holds client data." |
| **0:30 to 1:15** | Actions tab | Click **Run workflow**. "It runs on a schedule, and I can also run it on demand. Three jobs: it deploys the demo site, crawls it live and runs the six modules, then publishes the results." Open the latest finished run and scroll to the summary table. "Every run ends with this table: each module, its status and what's new since last week. Content decay also posts a table here, and to Slack if a webhook is set." |
| **1:15 to 2:00** | Dashboard, overview | "This is the dashboard. Last run time up here, one card per module with a status and a one-line headline. Each tab has KPIs, a 'new since last run' box, a sortable table and CSV export." Point at a card's status pill and headline. Then open **Quick wins**: "Everything rolls up into one ranked to-do list: keywords, backlinks, AI visibility and fixes, ranked by impact and effort. One click turns a win into a GitHub task." Click **Create task** on #1 to show the pre-filled issue. Optional, 10 seconds: click **Reporting**, switch to *Last 90 days*: "and this is the client view: SEO and AI visibility side by side, against competitors." |
| **2:00 to 3:00** | **Cluster map** tab | "Deep dive one: internal linking. It crawls the live site from the home page and builds a link graph, then compares it with my content plan in a YAML file. Green is a pillar and spoke linking both ways, amber is one way, red is missing." Click **Moka pot guide**: "This spoke never links back to its pillar." Point at **Coffee filters guide**: "This is an orphan: in the sitemap, but nothing links to it, so the crawl can only find it through the sitemap." Point at **espresso at home**: "And this one is filed under brewing methods, but 4 of its 5 links go to equipment, so it might be in the wrong cluster." Scroll to **Suggested fixes**: "Every gap turns into a concrete fix: add a link from X to Y, with the anchor text." One line on the rule: "Only links in the article body count. Breadcrumb and menu links don't, otherwise every spoke would look connected." |
| **3:00 to 3:45** | **Content decay** tab (or Cannibalisation) | "Deep dive two: content decay. It compares two 28-day Search Console periods. Pages under 30 clicks are skipped as noise. Down 40% or more is decaying, 20 to 40% is declining." Point at the moka pot row: "616 clicks down to 272, and the table shows why: 'moka pot' lost 228 clicks and slid from position 4 to 7. So the action is clear: refresh that page for that query." |
| **3:45 to 4:30** | Code: `content_decay.py`, then `config.yml`, then `tests/` | "Each module is a short Python script that reads its thresholds from one config file." Show the `classify` function. "These are the rules you just saw, in plain code." Show `config.yml`: "Change a threshold here and every run uses it." Show `tests/` or `pytest`: "21 unit tests, plus a checklist script that proves the tool catches all 18 problems I planted on the demo site, and doesn't flag the healthy pages." |
| **4:30 to 5:00** | README, "What I built and how" | Your own words: what you designed, what you built with Claude Code and how you directed and tested it, and the work tracker it is based on. Close with: "Next I'd swap the dummy data for the real Search Console and Semrush APIs, and add a year-on-year check to separate decay from seasonality. Thanks for watching." |

## Likely follow-up questions

Short answers are in the "Interview question" section of each page in [`docs/explainers/`](explainers/). The big ones:

- **How do you know it works?** Unit tests on the rules, a planted-issue answer key that is checked on every run, and a weekly run against a live site.
- **Why GitHub Actions and not a server?** Free, scheduled, every run is logged, and the results are versioned in git. No infrastructure to maintain for a weekly job.
- **Which parts did you build?** See the README section you wrote.
