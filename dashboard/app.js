/*
 * SEO Automation Hub dashboard
 * Loads the JSON files the Python modules write to outputs/latest/ and draws one tab per module.
 * Plain JavaScript, no build step. Chart.js draws the line and bar charts, D3 draws the cluster tree.
 */

// On GitHub Pages the dashboard sits at the site root; locally it sits in /dashboard/
const DATA = location.pathname.includes("/dashboard/") ? "../outputs/latest/" : "outputs/latest/";

const MODULES = [
    { id: "quick_wins", title: "Quick wins", render: renderQuickWins, overview: false,
      intro: "Keywords, backlinks, GEO and fixes in one list, ranked by impact and effort. Each one is a button away from a task." },
    { id: "rank_tracker", title: "Rank tracker", render: renderRank,
      intro: "Weekly Semrush positions from the US keyword database: page 1 entries and drops, big movers and the 8-week trend." },
    { id: "cannibalisation", title: "Cannibalisation", render: renderCannibalisation,
      intro: "Queries where two pages on the site compete in Google (Search Console, last 28 days)." },
    { id: "sitemap_health", title: "Sitemap health", render: renderSitemap,
      intro: "Every URL in sitemap.xml, fetched live and checked for the basics." },
    { id: "content_decay", title: "Content decay", render: renderDecay,
      intro: "Clicks this 28-day period vs the previous one, per page." },
    { id: "cluster_map", title: "Cluster map", render: renderCluster,
      intro: "Live crawl of internal links, checked against the pillar and spoke plan." },
    { id: "schema_checker", title: "Schema checker", render: renderSchema,
      intro: "JSON-LD on every page: valid, present where expected, and complete." },
    { id: "technical_audit", title: "Technical audit", render: renderTechnical,
      intro: "Screaming Frog SEO Spider crawl, cross-checked against the own crawler. Confirmed = both crawlers agree." },
];

const STATUS = {
    ok: { label: "OK", icon: "✓" },
    warning: { label: "Warning", icon: "!" },
    critical: { label: "Critical", icon: "✕" },
    failed: { label: "Failed", icon: "–" },
};

// Fixed market colours (validated for colour-blind separation on the dark surface)
const MARKET_COLOURS = { US: "#338ced", UK: "#e76624", DE: "#00a888" };
const CSS = getComputedStyle(document.documentElement);
const css = (name) => CSS.getPropertyValue(name).trim();

const state = { data: {}, rendered: new Set() };

// ---------------------------------------------------------------------------
// Small helpers
// ---------------------------------------------------------------------------

/** h("div", {class: "x"}, child, ...) -> element. Strings become text (never HTML). */
function h(tag, attrs = {}, ...children) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
        if (v === null || v === undefined || v === false) continue;
        if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
        else if (k === "class") el.className = v;
        else el.setAttribute(k, v);
    }
    for (const c of children.flat()) {
        if (c === null || c === undefined || c === false) continue;
        el.append(c instanceof Node ? c : document.createTextNode(String(c)));
    }
    return el;
}

const fmt = (n) => (typeof n === "number" ? n.toLocaleString("en-GB") : n ?? "–");
const shortPage = (p) => (p === "/" ? "home" : p.replace(/^\/blog\//, "").replace(/\/$/, "").replace(/^\//, ""));

function pill(status) {
    const s = STATUS[status] || { label: status, icon: "?" };
    return h("span", { class: `pill s-${status}` }, h("span", { class: "icon" }, s.icon), s.label);
}

function kpiTiles(kpis) {
    return h("div", { class: "kpis" },
        kpis.map((k) => h("div", { class: "kpi" },
            h("div", { class: "label" }, k.label), h("div", { class: "value" }, fmt(k.value)))));
}

function newBox(d) {
    const items = d.new_since_last_run || [];
    if (!d.compared_with) {
        return h("div", { class: "newbox empty" }, "First run: nothing to compare against yet. New issues will show here from the next run.");
    }
    if (!items.length) {
        return h("div", { class: "newbox empty" },
            `Nothing new since the last run (${new Date(d.compared_with).toLocaleDateString("en-GB")}).`);
    }
    return h("div", { class: "newbox" },
        h("h3", {}, `New since last run: ${items.length}`),
        h("ul", {}, items.map((i) => h("li", {}, i.issue, i.page ? h("span", { class: "muted" }, `  ${i.page}`) : ""))));
}

function panelHead(mod, d) {
    return h("div", { class: "panel-head" },
        h("div", {}, h("h2", {}, mod.title, " "), h("p", {}, mod.intro)),
        h("div", {}, pill(d.status)));
}

// ---------------------------------------------------------------------------
// Reusable table: search, filters, click a header to sort, download as CSV
// ---------------------------------------------------------------------------
/*
 * columns: [{ key, label, num?, value?(row), render?(row) }]
 *   value  = what sorting, searching and CSV use (defaults to row[key])
 *   render = what the cell shows (defaults to value)
 * filters: [{ label, options: [values], test(row, chosen) }]
 */
function dataTable({ columns, rows, filename, filters = [], pageSize = null }) {
    let sortKey = null, sortDir = 1, query = "";
    const chosen = filters.map(() => "");
    const valueOf = (c, r) => (c.value ? c.value(r) : r[c.key]);

    const tbody = h("tbody");
    const count = h("span", { class: "count" });
    const headRow = h("tr");

    function visibleRows() {
        let out = rows.filter((r) => filters.every((f, i) => !chosen[i] || f.test(r, chosen[i])));
        if (query) {
            const q = query.toLowerCase();
            out = out.filter((r) => columns.some((c) => String(valueOf(c, r) ?? "").toLowerCase().includes(q)));
        }
        if (sortKey) {
            const col = columns.find((c) => c.key === sortKey);
            out = [...out].sort((a, b) => {
                const x = valueOf(col, a), y = valueOf(col, b);
                if (x === y) return 0;
                if (x === null || x === undefined) return 1;
                if (y === null || y === undefined) return -1;
                return (x > y ? 1 : -1) * sortDir;
            });
        }
        return out;
    }

    function draw() {
        const out = visibleRows();
        tbody.replaceChildren(...out.map((r) => h("tr", {},
            columns.map((c) => {
                const shown = c.render ? c.render(r) : valueOf(c, r);
                return h("td", { class: c.num ? "num" : "" }, typeof shown === "number" ? fmt(shown) : shown);
            }))));
        count.textContent = `${out.length} of ${rows.length} rows`;
        headRow.querySelectorAll("th").forEach((th, i) => {
            th.querySelector(".arrow").textContent = columns[i].key === sortKey ? (sortDir > 0 ? "▲" : "▼") : "";
        });
    }

    columns.forEach((c) => headRow.append(h("th", {
        class: c.num ? "num" : "",
        onclick: () => { sortDir = sortKey === c.key ? -sortDir : 1; sortKey = c.key; draw(); },
    }, c.label, h("span", { class: "arrow" }))));

    const downloadCsv = () => saveCsv(columns, visibleRows(), filename, valueOf);

    const tools = h("div", { class: "table-tools" },
        h("input", { type: "search", placeholder: "Filter rows…", oninput: (e) => { query = e.target.value; draw(); } }),
        filters.map((f, i) => h("select", { onchange: (e) => { chosen[i] = e.target.value; draw(); } },
            h("option", { value: "" }, `${f.label}: all`),
            f.options.map((o) => h("option", { value: o }, o)))),
        h("button", { class: "btn", onclick: downloadCsv }, "Download CSV"),
        count);

    draw();
    return h("div", {}, tools, h("div", { class: "table-wrap" }, h("table", { class: "data" }, h("thead", {}, headRow), tbody)));
}

/** Save rows as a CSV file. valueOf(column, row) picks each cell's value. */
function saveCsv(columns, rows, filename, valueOf = (c, r) => r[c.key]) {
    const cell = (v) => {
        if (Array.isArray(v)) v = v.join("; ");
        else if (v && typeof v === "object") v = JSON.stringify(v);
        v = v === null || v === undefined ? "" : String(v);
        return /[",\n]/.test(v) ? `"${v.replace(/"/g, '""')}"` : v;
    };
    const lines = [columns.map((c) => cell(c.label)).join(",")]
        .concat(rows.map((r) => columns.map((c) => cell(valueOf(c, r))).join(",")));
    const blob = new Blob([lines.join("\n")], { type: "text/csv" });
    const a = h("a", { href: URL.createObjectURL(blob), download: filename });
    document.body.append(a); a.click(); a.remove();
}

// Shared Chart.js look: recessive grid, text in text colours
function chartDefaults() {
    Chart.defaults.color = css("--muted");
    Chart.defaults.borderColor = "rgba(148,163,184,0.12)";
    Chart.defaults.font.family = getComputedStyle(document.body).fontFamily;
    Chart.defaults.plugins.tooltip.backgroundColor = "#0a101c";
    Chart.defaults.plugins.tooltip.borderColor = css("--border");
    Chart.defaults.plugins.tooltip.borderWidth = 1;
    Chart.defaults.plugins.tooltip.titleColor = css("--text");
    Chart.defaults.plugins.tooltip.bodyColor = css("--text");
    Chart.defaults.plugins.tooltip.padding = 10;
}

// ---------------------------------------------------------------------------
// 0. Quick wins: one ranked, actionable list
// ---------------------------------------------------------------------------
// Buttons: "Create task" opens a pre-filled GitHub issue (a real, tracked task, no server needed),
// "Copy fix" copies the action (and any code snippet), "Done" / "Dismiss" are remembered in this browser.

const WIN_STORE = "seo-hub-quick-wins";
const winState = () => JSON.parse(localStorage.getItem(WIN_STORE) || "{}");
function setWinState(id, value) {
    const s = winState();
    if (value) s[id] = value; else delete s[id];
    localStorage.setItem(WIN_STORE, JSON.stringify(s));
}

const TYPE_ICON = { Keyword: "🔑", Backlink: "🔗", GEO: "✨", Fix: "🛠" };
const IMPACT_STATUS = { High: "critical", Medium: "serious", Low: "warning" };

function taskUrl(w, repoUrl) {
    const body = [
        `**${w.type} quick win** (impact ${w.impact}, effort ${w.effort}: ${w.effort_label})`, "",
        `**Page:** ${w.page}`, "", `**Why:** ${w.why}`, "", `**What to do:** ${w.action}`, "",
        w.est_clicks ? `**Estimated upside:** about ${w.est_clicks} clicks a month` : "",
        `**Source:** ${w.source}`, "", "_Created from the SEO Automation Hub dashboard._",
    ].filter((x) => x !== "").join("\n");
    return `${repoUrl}/issues/new?title=${encodeURIComponent(w.title)}&body=${encodeURIComponent(body)}`;
}

function renderQuickWins(d, panel, mod) {
    const repoUrl = state.summary?.repo_url || "";
    const filt = { type: "", impact: "", effort: "", q: "", showClosed: false };
    const list = h("div", { class: "wins" });
    const count = h("span", { class: "count" });

    const select = (label, key, options) => h("select", { onchange: (e) => { filt[key] = e.target.value; draw(); } },
        h("option", { value: "" }, `${label}: all`), options.map((o) => h("option", { value: o }, o)));

    const visible = () => {
        const st = winState();
        return d.rows.filter((w) => (!filt.type || w.type === filt.type) && (!filt.impact || w.impact === filt.impact)
            && (!filt.effort || w.effort === filt.effort) && (filt.showClosed || !st[w.id])
            && (!filt.q || `${w.title} ${w.page} ${w.why}`.toLowerCase().includes(filt.q.toLowerCase())));
    };

    function card(w) {
        const st = winState()[w.id];
        const copyBtn = h("button", { class: "btn", onclick: async () => {
            await navigator.clipboard.writeText(w.copy_text);
            copyBtn.textContent = "Copied"; setTimeout(() => (copyBtn.textContent = "Copy fix"), 1500);
        } }, "Copy fix");
        return h("article", { class: `win${st ? " closed" : ""}` },
            h("div", { class: "win-rank" }, `#${w.rank}`),
            h("div", { class: "win-body" },
                h("div", { class: "win-tags" },
                    h("span", { class: "chip" }, `${TYPE_ICON[w.type] || ""} ${w.type}`),
                    h("span", { class: `pill s-${IMPACT_STATUS[w.impact]}` }, `${w.impact} impact`),
                    h("span", { class: "chip" }, `Effort ${w.effort}: ${w.effort_label}`),
                    w.est_clicks ? h("span", { class: "chip up" }, `+${fmt(w.est_clicks)} clicks / month`) : "",
                    st ? h("span", { class: "chip" }, st === "done" ? "✓ Done" : "Dismissed") : ""),
                h("h3", {}, w.title),
                h("div", { class: "mono muted" }, w.page),
                h("p", {}, w.why),
                h("p", { class: "win-action" }, h("b", {}, "What to do: "), w.action),
                h("div", { class: "win-buttons" },
                    repoUrl ? h("a", { class: "btn primary", href: taskUrl(w, repoUrl), target: "_blank", rel: "noopener" }, "Create task") : "",
                    copyBtn,
                    st ? h("button", { class: "btn", onclick: () => { setWinState(w.id, null); draw(); } }, "Undo")
                       : [h("button", { class: "btn", onclick: () => { setWinState(w.id, "done"); draw(); } }, "Mark done"),
                          h("button", { class: "btn", onclick: () => { setWinState(w.id, "dismissed"); draw(); } }, "Dismiss")])));
    }

    function draw() {
        const rows = visible();
        list.replaceChildren(...(rows.length ? rows.map(card) : [h("p", { class: "muted" }, "Nothing left here. Nice work.")]));
        const closed = Object.keys(winState()).filter((id) => d.rows.some((w) => w.id === id)).length;
        count.textContent = `${rows.length} shown · ${closed} done or dismissed`;
    }

    const csvColumns = ["rank", "type", "title", "page", "impact", "effort", "est_clicks", "why", "action", "source"]
        .map((k) => ({ key: k, label: k }));
    panel.append(panelHead(mod, d), kpiTiles(d.kpis), newBox(d),
        h("div", { class: "card" },
            h("div", { class: "table-tools" },
                h("input", { type: "search", placeholder: "Search wins…", oninput: (e) => { filt.q = e.target.value; draw(); } }),
                select("Type", "type", ["Keyword", "Backlink", "GEO", "Fix"]),
                select("Impact", "impact", ["High", "Medium", "Low"]),
                select("Effort", "effort", ["S", "M", "L"]),
                h("label", { class: "check" }, h("input", { type: "checkbox", onchange: (e) => { filt.showClosed = e.target.checked; draw(); } }),
                    " Show done and dismissed"),
                h("button", { class: "btn", onclick: () => saveCsv(csvColumns, visible(), "quick_wins.csv") }, "Download CSV"),
                count),
            h("p", { class: "hint" }, "Ranked by impact and effort: big, easy wins first. \"Create task\" opens a pre-filled GitHub issue. Done and dismissed are saved in this browser."),
            list));
    draw();
}

// ---------------------------------------------------------------------------
// 1. Rank tracker
// ---------------------------------------------------------------------------

function renderRank(d, panel, mod) {
    const markets = Object.keys(d.markets);
    let current = markets[0];

    const marketKpis = h("div");
    const tableBox = h("div");
    const canvas = h("canvas", { height: 260, "aria-label": "Average position per market over the last 8 weeks" });
    const switcher = h("div", { class: "seg", role: "group", "aria-label": "Market" });

    panel.append(panelHead(mod, d), kpiTiles(d.kpis), newBox(d),
        h("div", { class: "card" },
            markets.length > 1 ? h("div", { class: "panel-head" }, h("h3", {}, "Market"), switcher)
                : h("h3", {}, `Keyword database: ${markets[0]}`),
            marketKpis,
            h("h3", {}, "Average position, last 8 weeks"),
            h("p", { class: "hint" }, "Lower is better, so the axis is flipped: up means climbing."
                + (markets.length > 1 ? " Selected market in bold." : "")),
            h("div", { class: "chart-box" }, canvas)),
        h("div", { class: "card" }, h("h3", {}, "Movers"), tableBox));

    const weeks = d.trend[markets[0]].map((p) => p.week);
    const chart = new Chart(canvas, {
        type: "line",
        data: {
            labels: weeks,
            datasets: markets.map((m) => ({
                label: m, data: d.trend[m].map((p) => p.avg_position),
                borderColor: MARKET_COLOURS[m], backgroundColor: MARKET_COLOURS[m],
                borderWidth: 2, pointRadius: 4, pointHoverRadius: 6, tension: 0.25,
            })),
        },
        options: {
            responsive: true, maintainAspectRatio: false,
            interaction: { mode: "index", intersect: false },
            scales: { y: { reverse: true, title: { display: true, text: "Average position" } } },
            plugins: {
                legend: { display: markets.length > 1, position: "top", align: "end", labels: { usePointStyle: true, pointStyle: "circle", boxWidth: 8, boxHeight: 8 } },
                tooltip: { callbacks: { label: (c) => ` ${c.dataset.label}: average position ${c.parsed.y}` } },
            },
        },
    });
    canvas.parentElement.style.height = "260px";

    function show(m) {
        current = m;
        switcher.querySelectorAll("button").forEach((b) => b.classList.toggle("on", b.dataset.m === m));
        const k = d.markets[m];
        marketKpis.replaceChildren(kpiTiles([
            { label: `${m} avg position`, value: k.avg_position }, { label: "Top 3", value: k.top_3 },
            { label: "Top 10", value: k.top_10 }, { label: "Top 20", value: k.top_20 },
            { label: "Improved", value: k.improved }, { label: "Declined", value: k.declined },
        ]));
        chart.data.datasets.forEach((ds) => {
            const on = ds.label === m;
            ds.borderWidth = on ? 3 : 1.5;
            ds.borderColor = MARKET_COLOURS[ds.label] + (on ? "" : "66");
            ds.pointRadius = on ? 4 : 2;
        });
        chart.update();
        tableBox.replaceChildren(rankTable(d.rows.filter((r) => r.market === m), m, d.weeks[m]));
    }

    markets.forEach((m) => switcher.append(h("button", { "data-m": m, onclick: () => show(m) },
        h("span", { class: "swatch", style: `background:${MARKET_COLOURS[m]}` }), m)));
    show(current);
}

function rankTable(rows, market, weeks) {
    return h("div", {},
        h("p", { class: "hint" }, `${market}: ${weeks.this_week} compared with ${weeks.last_week}. Biggest stories first.`),
        dataTable({
            rows, filename: `rank_tracker_${market}.csv`,
            columns: [
                { key: "keyword", label: "Keyword" },
                { key: "position", label: "Position", num: true },
                { key: "previous_position", label: "Last week", num: true },
                { key: "change", label: "Change", num: true, render: (r) =>
                    r.change > 0 ? h("span", { class: "up" }, `▲ ${r.change}`)
                        : r.change < 0 ? h("span", { class: "down" }, `▼ ${-r.change}`) : "–" },
                { key: "search_volume", label: "Volume", num: true },
                { key: "traffic_pct", label: "Traffic %", num: true },
                { key: "page", label: "Page", render: (r) => shortPage(r.page) },
                { key: "flags", label: "Flags", value: (r) => r.flags.join(", "),
                  render: (r) => r.flags.map((f) => h("span", { class: "chip" }, f)) },
            ],
            filters: [{
                label: "Flag", options: ["Entered page 1", "Dropped off page 1", "Moved 5+ places", "Any flag"],
                test: (r, v) => v === "Any flag" ? r.flags.length > 0
                    : v === "Moved 5+ places" ? r.flags.some((f) => /^(Up|Down) /.test(f))
                    : r.flags.includes(v),
            }],
        }));
}

// ---------------------------------------------------------------------------
// 2. Cannibalisation
// ---------------------------------------------------------------------------

const SEVERITY_STATUS = { High: "critical", Medium: "serious", Low: "warning" };

function severityPill(level) {
    const icon = { High: "✕", Medium: "!", Low: "·" }[level] || "";
    return h("span", { class: `pill s-${SEVERITY_STATUS[level] || "failed"}` }, h("span", { class: "icon" }, icon), level);
}

function renderCannibalisation(d, panel, mod) {
    panel.append(panelHead(mod, d), kpiTiles(d.kpis), newBox(d));

    if (!d.rows.length) panel.append(h("div", { class: "card" }, "No cannibalised queries."));
    for (const r of d.rows) {
        panel.append(h("div", { class: "card query-card" },
            h("div", { class: "q-head" }, h("h3", {}, `“${r.query}”`), severityPill(r.severity),
                h("span", { class: "muted" }, `${fmt(r.total_impressions)} impressions, ${fmt(r.total_clicks)} clicks`)),
            h("div", { class: "urls" }, r.urls.map((u) => h("div", { class: "url-box" },
                h("div", { class: "role" }, u.role),
                h("div", { class: "path" }, u.page),
                h("div", { class: "metrics" },
                    h("div", {}, h("b", {}, fmt(u.clicks)), "clicks"),
                    h("div", {}, h("b", {}, fmt(u.impressions)), "impressions"),
                    h("div", {}, h("b", {}, `${Math.round(u.share * 100)}%`), "share"),
                    h("div", {}, h("b", {}, u.position), "position")),
                h("div", { class: "sharebar", title: `${Math.round(u.share * 100)}% of impressions` },
                    h("span", { style: `width:${u.share * 100}%` }))))),
            h("div", { class: "reco" }, h("b", {}, `Recommendation: ${r.recommendation}. `),
                h("span", { class: "muted" }, r.reason))));
    }

    // Flat table: one row per competing URL
    const flat = d.rows.flatMap((r) => r.urls.map((u) => ({ query: r.query, severity: r.severity,
        recommendation: r.recommendation, ...u })));
    panel.append(h("div", { class: "card" }, h("h3", {}, "All competing URLs"), dataTable({
        rows: flat, filename: "cannibalisation.csv",
        columns: [
            { key: "query", label: "Query" },
            { key: "severity", label: "Severity", render: (r) => severityPill(r.severity) },
            { key: "role", label: "Role" },
            { key: "page", label: "Page" },
            { key: "clicks", label: "Clicks", num: true },
            { key: "impressions", label: "Impressions", num: true },
            { key: "share", label: "Share", num: true, render: (r) => `${Math.round(r.share * 100)}%` },
            { key: "position", label: "Position", num: true },
            { key: "recommendation", label: "Recommendation" },
        ],
        filters: [{ label: "Severity", options: ["High", "Medium", "Low"], test: (r, v) => r.severity === v }],
    })));
}

// ---------------------------------------------------------------------------
// 3. Sitemap health
// ---------------------------------------------------------------------------

const SEV = { error: { status: "critical", label: "Errors" }, warning: { status: "warning", label: "Warnings" },
              notice: { status: "ok", label: "Notices" } };

function renderSitemap(d, panel, mod) {
    panel.append(panelHead(mod, d), kpiTiles(d.kpis), newBox(d));

    const groups = h("div", { class: "card" }, h("h3", {}, "Issues by severity"));
    for (const [sev, meta] of Object.entries(SEV)) {
        const items = d.rows.filter((r) => r.severity === sev);
        if (!items.length) continue;
        groups.append(h("div", { class: "sev-group" },
            h("h4", {}, h("span", { class: `pill s-${meta.status}` }, `${items.length} ${meta.label}`)),
            items.map((i) => h("div", { class: "issue-line" },
                h("b", {}, i.issue), h("span", { class: "mono" }, i.page),
                h("span", {}, i.detail, h("br"), h("span", { class: "fix" }, `Fix: ${i.fix}`))))));
    }
    if (!d.rows.length) groups.append(h("p", {}, "No issues found."));
    panel.append(groups);

    panel.append(h("div", { class: "card" }, h("h3", {}, "All issues"), dataTable({
        rows: d.rows, filename: "sitemap_issues.csv",
        columns: [
            { key: "severity", label: "Severity", render: (r) => h("span", { class: `pill s-${SEV[r.severity].status}` }, r.severity) },
            { key: "issue", label: "Issue" },
            { key: "page", label: "Page" },
            { key: "detail", label: "Detail" },
            { key: "fix", label: "How to fix" },
        ],
        filters: [
            { label: "Severity", options: ["error", "warning", "notice"], test: (r, v) => r.severity === v },
            { label: "Issue", options: [...new Set(d.rows.map((r) => r.issue))], test: (r, v) => r.issue === v },
        ],
    })));

    panel.append(h("div", { class: "card" }, h("h3", {}, "Every sitemap URL"), dataTable({
        rows: d.pages, filename: "sitemap_pages.csv",
        columns: [
            { key: "page", label: "Page" },
            { key: "status_code", label: "HTTP", num: true },
            { key: "response_seconds", label: "Seconds", num: true },
            { key: "title_length", label: "Title chars", num: true },
            { key: "meta_length", label: "Meta chars", num: true },
            { key: "h1_count", label: "H1s", num: true },
            { key: "issues", label: "Issues", num: true },
        ],
        filters: [{ label: "Issues", options: ["Has issues", "Clean"], test: (r, v) => (v === "Clean") === (r.issues === 0) }],
    })));
}

// ---------------------------------------------------------------------------
// 4. Content decay
// ---------------------------------------------------------------------------

const DECAY_STATUS = { Decaying: "critical", Declining: "serious", Stable: "failed", Growing: "ok" };
const decayColour = (c) => ({ Decaying: css("--critical"), Declining: css("--serious"),
                              Stable: css("--neutral"), Growing: css("--good") }[c]);

function renderDecay(d, panel, mod) {
    const canvas = h("canvas", { "aria-label": "Click change per page, coloured by class" });
    const rows = [...d.rows].sort((a, b) => a.change_pct - b.change_pct);
    const legend = h("div", { class: "legend" }, Object.keys(DECAY_STATUS).map((c) =>
        h("span", {}, h("span", { class: "swatch", style: `background:${decayColour(c)}` }), c)));

    panel.append(panelHead(mod, d), kpiTiles(d.kpis), newBox(d),
        h("div", { class: "card" }, h("h3", {}, "Click change per page"),
            h("p", { class: "hint" }, "Previous 28 days vs current 28 days. Decaying = down 40%+, declining = down 20 to 40%, growing = up 20%+."),
            legend, h("div", { class: "chart-box", style: `height:${rows.length * 22 + 50}px` }, canvas)));

    new Chart(canvas, {
        type: "bar",
        data: {
            labels: rows.map((r) => shortPage(r.page).split("/").pop() || "home"),
            datasets: [{ data: rows.map((r) => r.change_pct), backgroundColor: rows.map((r) => decayColour(r.class)),
                         borderRadius: 4, borderSkipped: "start", barThickness: 14 }],
        },
        options: {
            indexAxis: "y", responsive: true, maintainAspectRatio: false,
            scales: { x: { title: { display: true, text: "Change in clicks (%)" } }, y: { grid: { display: false } } },
            plugins: {
                legend: { display: false },
                tooltip: { callbacks: {
                    title: (items) => rows[items[0].dataIndex].page,
                    label: (c) => {
                        const r = rows[c.dataIndex];
                        return [` ${r.class}: ${r.change_pct}%`, ` Clicks ${fmt(r.clicks_prev)} to ${fmt(r.clicks_cur)}`,
                                ` Position ${r.position_prev} to ${r.position_cur}`];
                    } } },
            },
        },
    });

    panel.append(h("div", { class: "card" }, h("h3", {}, "Pages"), dataTable({
        rows: d.rows, filename: "content_decay.csv",
        columns: [
            { key: "page", label: "Page" },
            { key: "class", label: "Class", render: (r) => h("span", { class: `pill s-${DECAY_STATUS[r.class]}` }, r.class) },
            { key: "clicks_prev", label: "Clicks before", num: true },
            { key: "clicks_cur", label: "Clicks now", num: true },
            { key: "change_pct", label: "Change %", num: true,
              render: (r) => h("span", { class: r.change_pct < 0 ? "down" : r.change_pct > 0 ? "up" : "" }, `${r.change_pct}%`) },
            { key: "position_change", label: "Position change", num: true,
              render: (r) => r.position_change > 0 ? `+${r.position_change} (worse)` : r.position_change < 0 ? `${r.position_change} (better)` : "0" },
            { key: "top_losing_queries", label: "Top losing queries",
              value: (r) => r.top_losing_queries.map((q) => `${q.query} (-${q.lost_clicks})`).join("; "),
              render: (r) => r.top_losing_queries.map((q) => h("div", {}, `“${q.query}” `,
                  h("span", { class: "down" }, `-${q.lost_clicks} clicks`),
                  h("span", { class: "muted" }, `, position ${q.position_prev} to ${q.position_cur}`))) },
        ],
        filters: [{ label: "Class", options: Object.keys(DECAY_STATUS), test: (r, v) => r.class === v }],
    })));

    if (d.skipped_low_traffic && d.skipped_low_traffic.length) {
        panel.append(h("p", { class: "muted" }, `Skipped (under the minimum clicks to judge): `,
            d.skipped_low_traffic.map((s) => s.page).join(", ")));
    }
}

// ---------------------------------------------------------------------------
// 5. Cluster map (D3 collapsible tree)
// ---------------------------------------------------------------------------

const NODE_STATUS = {
    healthy: { colour: "--good", label: "Two-way link" },
    "one-way": { colour: "--warning", label: "One-way link" },
    missing: { colour: "--critical", label: "No link either way" },
    orphan: { colour: "--critical", label: "Orphan" },
    "wrong-cluster": { colour: "--serious", label: "Possible wrong cluster" },
    "broken-target": { colour: "--critical", label: "Other sites link here, but the page is missing or redirects" },
};

function linkStatus(n) {
    if (n.status === "broken-target") return "detached";      // not part of the site: no link at all
    if (n.pillar_to_spoke && n.spoke_to_pillar) return "healthy";
    if (n.pillar_to_spoke || n.spoke_to_pillar) return "one-way";
    return "missing";
}

function renderCluster(d, panel, mod) {
    const treeWrap = h("div", { id: "tree-wrap" });
    const side = h("div", { class: "card side" }, h("h3", {}, "Page details"),
        h("p", { class: "muted" }, "Click a page in the tree to see its internal links. Click a pillar to fold it."));
    const legend = h("div", { class: "legend" },
        h("span", {}, h("i", { style: `border-color:${css("--good")}` }), "Pillar and spoke link both ways"),
        h("span", {}, h("i", { style: `border-color:${css("--warning")}` }), "Only one way"),
        h("span", {}, h("i", { style: `border-color:${css("--critical")};border-top-style:dashed` }), "Missing both ways"),
        h("span", {}, h("span", { class: "swatch", style: `background:${css("--serious")};border-radius:50%` }), "Possible wrong cluster"),
        h("span", {}, h("span", { class: "swatch", style: `border:2px solid ${css("--good")};border-radius:50%` }), "No backlinks (hollow)"),
        h("span", {}, h("span", { class: "swatch", style: `border:2px dashed ${css("--critical")};border-radius:50%` }), "Unconnected: backlinks to a missing page"),
        h("span", {}, "↗ = websites linking to the page"));

    panel.append(panelHead(mod, d), kpiTiles(d.kpis), newBox(d),
        h("div", { class: "grid-tree" },
            h("div", { class: "card" }, h("h3", {}, "Content clusters"), legend, treeWrap),
            h("div", {}, side,
                h("div", { class: "card" }, h("h3", {}, `Orphan pages (${d.orphans.length})`),
                    d.orphans.length ? h("ul", {}, d.orphans.map((o) => h("li", { class: "mono" }, o)))
                        : h("p", { class: "muted" }, "None. Every page has at least one internal link.")))));

    drawTree(d, treeWrap, side);

    const suggestions = [...new Set(d.rows.flatMap((r) => r.suggestions))];   // orphan + missing pillar link give the same fix
    panel.append(h("div", { class: "card" }, h("h3", {}, `Suggested fixes (${suggestions.length})`),
        h("ul", {}, suggestions.map((s) => h("li", {}, s)))));

    const yes = (v) => (v ? h("span", { class: "up" }, "✓ yes") : h("span", { class: "down" }, "✕ no"));
    panel.append(h("div", { class: "card" }, h("h3", {}, "Spoke pages"), dataTable({
        rows: d.rows, filename: "cluster_map.csv",
        columns: [
            { key: "cluster", label: "Cluster" },
            { key: "page", label: "Spoke" },
            { key: "pillar_links_to_spoke", label: "Pillar → spoke", render: (r) => yes(r.pillar_links_to_spoke) },
            { key: "spoke_links_to_pillar", label: "Spoke → pillar", render: (r) => yes(r.spoke_links_to_pillar) },
            { key: "sibling_links_out", label: "Sibling links", num: true },
            { key: "cross_cluster_links", label: "Cross-cluster", num: true },
            { key: "inbound_links", label: "Inbound", num: true },
            { key: "crawl_depth", label: "Depth", num: true, render: (r) => r.crawl_depth ?? "unreachable" },
            { key: "referring_domains", label: "Backlinks", num: true },
            { key: "issues", label: "Issues", value: (r) => r.issues.join("; "),
              render: (r) => r.issues.map((i) => h("div", {}, i)) },
        ],
        filters: [
            { label: "Cluster", options: [...new Set(d.rows.map((r) => r.cluster))], test: (r, v) => r.cluster === v },
            { label: "Status", options: Object.keys(NODE_STATUS), test: (r, v) => r.status === v },
        ],
    })));
}

function drawTree(d, wrap, side) {
    const root = d3.hierarchy(d.tree);
    const rowH = 21, colW = [0, 220, 220];
    const margin = { top: 14, left: 10, right: 330 };
    let selected = null;

    function render() {
        d3.tree().nodeSize([rowH, 1])(root);
        let minX = Infinity, maxX = -Infinity;
        root.each((n) => { minX = Math.min(minX, n.x); maxX = Math.max(maxX, n.x); n.y = colW.slice(0, n.depth + 1).reduce((a, b) => a + b, 0); });
        const height = maxX - minX + margin.top * 2 + 10;
        const width = colW.reduce((a, b) => a + b, 0) + margin.left + margin.right;

        wrap.replaceChildren();
        const svg = d3.select(wrap).append("svg").attr("width", width).attr("height", height)
            .attr("role", "img").attr("aria-label", "Content cluster tree");
        const g = svg.append("g").attr("transform", `translate(${margin.left + 6},${margin.top - minX})`);

        // Links: pillar -> spoke coloured by link health
        g.selectAll("path").data(root.links()).join("path")
            .attr("fill", "none")
            .attr("stroke-width", (l) => (l.target.depth === 2 ? 2 : 1.5))
            .attr("stroke", (l) => l.target.depth !== 2 ? css("--neutral")
                : linkStatus(l.target.data) === "detached" ? "none"
                : css(NODE_STATUS[linkStatus(l.target.data)].colour))
            .attr("stroke-dasharray", (l) => (l.target.depth === 2 && linkStatus(l.target.data) === "missing" ? "5,4" : null))
            .attr("d", d3.linkHorizontal().x((n) => n.y).y((n) => n.x))
            .append("title").text((l) => l.target.depth === 2 && linkStatus(l.target.data) !== "detached"
                ? `${NODE_STATUS[linkStatus(l.target.data)].label}: pillar → spoke ${l.target.data.pillar_to_spoke ? "yes" : "no"}, spoke → pillar ${l.target.data.spoke_to_pillar ? "yes" : "no"}`
                : "");

        const node = g.selectAll("g.node").data(root.descendants()).join("g")
            .attr("class", (n) => `node${selected === n.data.url ? " selected" : ""}`)
            .attr("transform", (n) => `translate(${n.y},${n.x})`)
            .on("click", (e, n) => {
                if (n.depth === 1) {                     // fold / unfold a pillar
                    [n.children, n._children] = [n._children || null, n.children || null];
                }
                selected = n.data.url;
                showDetails(d, n.data, side);
                render();
            });

        // Filled dot = has backlinks. Hollow dot = no website links to it. Dashed = page is missing.
        const noLinks = (n) => n.depth === 2 && (n.data.backlinks === 0 || n.data.status === "broken-target");
        node.append("circle")
            .attr("r", (n) => (n.depth === 2 ? 5 : 7))
            .attr("fill", (n) => noLinks(n) ? css("--surface")
                : n.depth === 2 ? css(NODE_STATUS[n.data.status].colour)
                : n._children ? css("--muted") : css("--accent"))
            // .style (not .attr) so it wins over the stylesheet's default outline
            .style("stroke", (n) => noLinks(n) ? css(NODE_STATUS[n.data.status].colour) : null)
            .style("stroke-width", (n) => (noLinks(n) ? "2px" : null))
            .style("stroke-dasharray", (n) => (n.data.status === "broken-target" ? "2,2" : null));
        node.append("text")
            .attr("x", (n) => (n.depth === 2 ? 10 : -4))
            .attr("dy", (n) => (n.depth === 2 ? "0.32em" : "-0.9em"))
            .text((n) => n.data.name + (n._children ? `  (+${n._children.length})` : ""));
        node.filter((n) => n.depth === 2)
            .append("text").attr("class", "tag").attr("dy", "0.32em")
            .attr("x", function () { return 14 + this.parentNode.querySelector("text").getComputedTextLength(); })
            .text((n) => {
                const b = n.data.backlinks ?? 0;
                if (n.data.status === "broken-target") return `↗ ${b}  page missing, links wasted`;
                const tags = [b ? `↗ ${b}` : "no backlinks"];
                if (n.data.status === "orphan") tags.push("orphan");
                if (n.data.status === "wrong-cluster") tags.push("wrong cluster?");
                return tags.join("  ·  ");
            });
    }
    render();
}

function showDetails(d, node, side) {
    const url = node.url;
    const inbound = d.edges.filter((e) => e.to === url && e.from !== url);
    const outbound = d.edges.filter((e) => e.from === url && e.to !== url);
    const row = d.rows.find((r) => r.page === url);
    const status = node.status in NODE_STATUS ? NODE_STATUS[node.status].label : node.status;

    side.replaceChildren(...[
        h("h3", {}, node.name),
        h("div", { class: "mono muted" }, url),
        h("p", {}, "Status: ", h("b", {}, status), row ? `  ·  depth ${row.crawl_depth ?? "unreachable"}` : ""),
        h("h4", {}, `Links in (${inbound.length})`),
        inbound.length ? h("ul", {}, inbound.map((e) => h("li", {}, h("span", { class: "mono" }, shortPage(e.from)), ` “${e.anchor}”`)))
            : h("p", { class: "down" }, "No contextual links point here."),
        h("h4", {}, `Links out (${outbound.length})`),
        outbound.length ? h("ul", {}, outbound.map((e) => h("li", {}, h("span", { class: "mono" }, shortPage(e.to)),
            e.cross_cluster ? h("span", { class: "muted" }, " (other cluster)") : "")))
            : h("p", { class: "muted" }, "None."),
        h("h4", {}, `Backlinks (${node.backlinks ?? 0} websites)`),
        (d.backlinks?.[url] || []).length
            ? h("ul", {}, d.backlinks[url].map((b) => h("li", {}, h("span", { class: "mono" }, b.domain),
                h("span", { class: "muted" }, ` authority ${b.authority}, “${b.anchor}”`))))
            : h("p", { class: "down" }, "No other website links to this page."),
        row && row.suggestions.length ? [h("h4", {}, "Suggested fixes"), h("ul", {}, row.suggestions.map((s) => h("li", {}, s)))] : "",
        h("p", { class: "muted", style: "font-size:.78rem;margin-top:12px" }, "Counts contextual links in the article body only."),
    ].flat().filter(Boolean));
}

// ---------------------------------------------------------------------------
// 6. Schema checker
// ---------------------------------------------------------------------------

const CELL = { ok: ["✓", "ok", "Present"], missing: ["✕", "missing", "Missing"],
               incomplete: ["!", "incomplete", "Missing required properties"], "n/a": ["·", "na", "Not expected"] };

function renderSchema(d, panel, mod) {
    panel.append(panelHead(mod, d), kpiTiles(d.kpis), newBox(d));

    const columns = [
        { key: "page", label: "Page", render: (r) => shortPage(r.page) },
        { key: "status", label: "Status", render: (r) => pill({ error: "critical", warning: "warning", ok: "ok" }[r.status]) },
        ...d.matrix_columns.map((t) => ({
            key: `m_${t}`, label: t.replace("BlogPosting/Article", "Article"), value: (r) => r.matrix[t],
            render: (r) => { const [icon, cls, title] = CELL[r.matrix[t]]; return h("span", { class: `cell ${cls}`, title }, icon); },
        })),
        { key: "invalid_json", label: "Invalid JSON", render: (r) => (r.invalid_json ? h("span", { class: "down" }, "yes") : "no") },
    ];
    panel.append(h("div", { class: "card" }, h("h3", {}, "Pages vs expected schema types"),
        h("p", { class: "hint" }, "✓ present   ✕ missing   ! missing required properties   · not expected on this page"),
        dataTable({
            rows: d.rows, filename: "schema_checker.csv", columns,
            filters: [{ label: "Show", options: ["Pages with problems", "Healthy pages"],
                        test: (r, v) => (v === "Healthy pages") === (r.status === "ok") }],
        })));

    const problems = d.rows.filter((r) => r.status !== "ok");
    panel.append(h("h3", {}, `Fixes (${problems.length} pages)`));
    for (const r of problems) {
        const card = h("div", { class: "card" },
            h("div", { class: "q-head", style: "display:flex;gap:10px;align-items:center" },
                h("h3", { style: "margin:0" }, r.page), pill({ error: "critical", warning: "warning" }[r.status])),
            h("p", {}, r.fix),
            r.json_errors.length ? h("p", { class: "error mono" }, r.json_errors.join("; ")) : "");
        for (const [type, code] of Object.entries(r.snippets)) {
            const btn = h("button", { class: "btn", onclick: async () => {
                await navigator.clipboard.writeText(code); btn.textContent = "Copied"; setTimeout(() => (btn.textContent = "Copy"), 1500);
            } }, "Copy");
            card.append(h("div", { class: "snippet-head" }, h("b", {}, `Ready-to-paste ${type}`), btn),
                h("pre", { class: "snippet" }, code));
        }
        panel.append(card);
    }
}

// ---------------------------------------------------------------------------
// 7. Technical audit (Screaming Frog SEO Spider)
// ---------------------------------------------------------------------------

const SF_TYPE_STATUS = { Issue: "critical", Warning: "warning", Opportunity: "ok" };
const SF_PRIORITY_STATUS = { High: "critical", Medium: "serious", Low: "warning" };

function renderTechnical(d, panel, mod) {
    const real = d.source === "real SEO Spider crawl";
    panel.append(panelHead(mod, d), kpiTiles(d.kpis),
        h("div", { class: `newbox ${real ? "" : "empty"}` },
            h("b", {}, real ? "Source: live SEO Spider crawl via Claude (MCP)" : "Source: dummy SEO Spider export"),
            ` · crawled ${d.crawl_info?.crawled_at || "–"}. `,
            real ? "" : "Connects to a real crawl when the SEO Spider MCP is set up (see docs/screaming-frog-setup.md)."),
        newBox(d));

    for (const type of ["Issue", "Warning", "Opportunity"]) {
        const rows = d.rows.filter((r) => r.type === type);
        if (!rows.length) continue;
        const group = h("div", { class: "card" },
            h("h3", {}, h("span", { class: `pill s-${SF_TYPE_STATUS[type]}` }, `${rows.length} ${type === "Opportunity" ? "Opportunities" : type + "s"}`)));
        for (const r of rows) {
            const confirmed = r.cross_check.startsWith("Confirmed");
            group.append(h("div", { class: "sf-issue" },
                h("div", { class: "win-tags" },
                    h("span", { class: `pill s-${SF_PRIORITY_STATUS[r.priority]}` }, `${r.priority} priority`),
                    h("span", { class: "chip" }, `${r.urls} URL${r.urls === 1 ? "" : "s"} · ${r.pct_of_total}%`),
                    h("span", { class: `chip ${confirmed ? "up" : ""}` }, `${confirmed ? "✓ " : ""}${r.cross_check}`)),
                h("h4", {}, r.issue),
                h("p", { class: "muted" }, r.description),
                h("p", {}, h("b", {}, "How to fix: "), r.how_to_fix),
                h("details", {}, h("summary", {}, `Show ${r.pages.length} URL${r.pages.length === 1 ? "" : "s"}`),
                    h("ul", {}, r.pages.map((p) => h("li", {}, h("span", { class: "mono" }, p.page),
                        p.detail ? h("span", { class: "muted" }, `  ${p.detail}`) : ""))))));
        }
        panel.append(group);
    }

    panel.append(h("div", { class: "card" }, h("h3", {}, "All issues"), dataTable({
        rows: d.rows, filename: "technical_audit.csv",
        columns: [
            { key: "issue", label: "Issue" },
            { key: "type", label: "Type" },
            { key: "priority", label: "Priority", render: (r) => h("span", { class: `pill s-${SF_PRIORITY_STATUS[r.priority]}` }, r.priority) },
            { key: "urls", label: "URLs", num: true },
            { key: "pct_of_total", label: "% of total", num: true },
            { key: "cross_check", label: "Cross-check" },
            { key: "how_to_fix", label: "How to fix" },
        ],
        filters: [
            { label: "Type", options: ["Issue", "Warning", "Opportunity"], test: (r, v) => r.type === v },
            { label: "Priority", options: ["High", "Medium", "Low"], test: (r, v) => r.priority === v },
            { label: "Cross-check", options: ["Confirmed", "Screaming Frog only"], test: (r, v) => r.cross_check.startsWith(v) },
        ],
    })));
}

// ---------------------------------------------------------------------------
// Page set-up: header, overview cards, tabs
// ---------------------------------------------------------------------------

function showTab(id) {
    const mod = MODULES.find((m) => m.id === id) || MODULES[0];
    document.querySelectorAll(".tabs button").forEach((b) => b.setAttribute("aria-selected", b.dataset.id === mod.id));
    document.querySelectorAll(".ov-card").forEach((c) => c.classList.toggle("active", c.dataset.id === mod.id));
    document.querySelectorAll(".panel").forEach((p) => p.classList.toggle("active", p.id === `panel-${mod.id}`));
    if (!state.rendered.has(mod.id)) {           // draw on first view, so charts get the right width
        const panel = document.getElementById(`panel-${mod.id}`);
        const d = state.data[mod.id];
        try {
            if (!d) throw new Error("No results file yet.");
            if (d.status === "failed") panel.append(panelHead(mod, d), h("p", { class: "error" }, d.headline));
            else mod.render(d, panel, mod);
        } catch (e) {
            panel.append(h("p", { class: "error" }, `Could not show ${mod.title}: ${e.message}`));
            console.error(e);
        }
        state.rendered.add(mod.id);
    }
    history.replaceState(null, "", `#${mod.id}`);
}

/** Claude's report is Slack-formatted: turn *bold* into <b>, keep line breaks. Text only, never HTML. */
function aiCard(ai) {
    const body = h("div", { class: "ai-text" });
    ai.report.split(/(\*[^*\n]+\*)/).forEach((part) => {
        body.append(/^\*[^*]+\*$/.test(part) ? h("b", {}, part.slice(1, -1)) : document.createTextNode(part));
    });
    return h("section", { class: "card ai-card" },
        h("div", { class: "panel-head" }, h("h3", {}, "Claude's weekly report"),
            h("span", { class: "muted" }, `Written by ${ai.model} from this run's results`)),
        body);
}

async function loadJson(name) {
    const r = await fetch(`${DATA}${name}.json`, { cache: "no-store" });
    if (!r.ok) throw new Error(`${name}.json: HTTP ${r.status}`);
    return r.json();
}

async function init() {
    chartDefaults();
    let summary;
    try {
        summary = await loadJson("summary");
    } catch (e) {
        document.getElementById("panels").append(h("p", { class: "error" },
            "No results yet. Run the workflow (or python scripts/run_all.py) first."));
        return;
    }
    state.summary = summary;
    const results = await Promise.all(MODULES.map((m) => loadJson(m.id).catch(() => null)));
    MODULES.forEach((m, i) => (state.data[m.id] = results[i]));

    const when = new Date(summary.run_at);
    document.getElementById("last-run").textContent =
        `Last run: ${when.toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short", timeZone: "UTC" })} UTC`;
    document.getElementById("top-links").append(
        h("a", { class: "primary", href: "report.html" }, "Reporting"),
        h("a", { href: summary.run_url || summary.actions_url, target: "_blank", rel: "noopener" },
            summary.run_url ? "View this run on GitHub Actions" : "GitHub Actions"),
        h("a", { href: summary.site_url, target: "_blank", rel: "noopener" }, "Demo site"),
        h("a", { href: summary.repo_url, target: "_blank", rel: "noopener" }, "Code"));

    // Claude's weekly report (only when the optional AI step has run)
    const ai = await loadJson("ai_report").catch(() => null);
    if (ai && ai.report) document.getElementById("overview").before(aiCard(ai));

    const overview = document.getElementById("overview");
    const tabs = document.getElementById("tabs");
    const panels = document.getElementById("panels");
    for (const m of MODULES) {
        const s = summary.modules.find((x) => x.module === m.id) || { status: "failed", headline: "No result", new_count: 0 };
        if (m.overview !== false) overview.append(h("button", { class: `ov-card st-${s.status}`, "data-id": m.id, onclick: () => showTab(m.id) },
            h("h3", {}, m.title, pill(s.status)),
            h("p", {}, s.headline),
            s.new_count ? h("div", { class: "new" }, `${s.new_count} new since last run`) : ""));
        tabs.append(h("button", { role: "tab", "data-id": m.id, onclick: () => showTab(m.id) }, m.title));
        panels.append(h("section", { class: "panel", id: `panel-${m.id}`, role: "tabpanel" }));
    }
    showTab(location.hash.slice(1) || MODULES[0].id);
}

// Only on the main dashboard page (report.html reuses the helpers in this file)
if (document.getElementById("tabs")) init();
