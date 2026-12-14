/*
 * Reporting page: SEO (Search Console) and GEO (Semrush AI visibility) over any date range.
 * All filtering happens here in the browser, on outputs/latest/report_data.json.
 * Uses the helpers from app.js: h(), fmt(), kpi tiles, dataTable(), saveCsv(), chartDefaults().
 */

// Fixed brand colours: ours first. Checked for colour-blind separation on the dark surface.
const BRAND_COLOURS = ["#338ced", "#e76624", "#00a888", "#d28e05"];

const R = { data: null, charts: [] };
const F = { preset: "28", from: "", to: "", compare: true, channel: "all", platform: "", cluster: "" };

// ---------------------------------------------------------------------------
// Date range helpers
// ---------------------------------------------------------------------------

function rangeIdx() {
    const dates = R.data.dates;
    let end = dates.length - 1, start;
    if (F.preset === "custom" && F.from && F.to) {
        start = Math.max(0, dates.findIndex((d) => d >= F.from));
        const e = dates.findLastIndex((d) => d <= F.to);
        end = e < 0 ? end : e;
    } else {
        start = Math.max(0, end - Number(F.preset) + 1);
    }
    const len = end - start + 1;
    return { start, end, len, prevStart: start - len, prevEnd: start - 1 };
}

const inRange = (i, a, b) => i >= a && i <= b;
const pct = (v, digits = 1) => (v === null || isNaN(v) ? "–" : `${(v * 100).toFixed(digits)}%`);

/** A KPI tile with the change against the previous period. goodWhenUp=false for things like position. */
function deltaTile(label, value, now, before, { goodWhenUp = true, points = false, show = (v) => fmt(v) } = {}) {
    let delta = "";
    if (F.compare && before !== null && before !== undefined && now !== null) {
        const diff = points ? (now - before) * 100 : before ? (now - before) / before * 100 : null;
        if (diff !== null && isFinite(diff)) {
            const up = diff > 0, good = up === goodWhenUp;
            const text = points ? `${up ? "+" : ""}${diff.toFixed(1)} pts` : `${up ? "+" : ""}${diff.toFixed(1)}%`;
            delta = h("div", { class: `delta ${Math.abs(diff) < 0.05 ? "" : good ? "up" : "down"}` },
                `${up ? "▲" : diff < 0 ? "▼" : "■"} ${text} vs previous`);
        }
    }
    return h("div", { class: "kpi" }, h("div", { class: "label" }, label), h("div", { class: "value" }, show(value)), delta);
}

// ---------------------------------------------------------------------------
// SEO numbers
// ---------------------------------------------------------------------------

function seoFor(a, b) {
    const pages = R.data.pages;
    const rows = R.data.seo.filter(([d, p]) => inRange(d, a, b) && (!F.cluster || pages[p].cluster === F.cluster));
    let clicks = 0, impressions = 0, weighted = 0;
    const byDay = new Map(), byPage = new Map();
    for (const [d, p, c, i, pos] of rows) {
        clicks += c; impressions += i; weighted += pos * i;
        byDay.set(d, (byDay.get(d) || 0) + c);
        const x = byPage.get(p) || { clicks: 0, impressions: 0, weighted: 0 };
        x.clicks += c; x.impressions += i; x.weighted += pos * i;
        byPage.set(p, x);
    }
    return { clicks, impressions, ctr: impressions ? clicks / impressions : null,
             position: impressions ? weighted / impressions : null, byDay, byPage, empty: rows.length === 0 };
}

// ---------------------------------------------------------------------------
// GEO numbers: per brand, how often AI answers mention and cite it
// ---------------------------------------------------------------------------

function geoFor(a, b) {
    const nb = R.data.brands.length;
    const brands = R.data.brands.map(() => ({ prompts: 0, mentions: 0, citations: 0, posSum: 0, posN: 0 }));
    const byDay = new Map();                // day -> per brand [mentions, prompts]
    const byPlatform = R.data.platforms.map(() => R.data.brands.map(() => 0));
    for (const [d, pl, br, prompts, mentions, citations, pos] of R.data.geo) {
        if (!inRange(d, a, b) || (F.platform && R.data.platforms[pl] !== F.platform)) continue;
        const x = brands[br];
        x.prompts += prompts; x.mentions += mentions; x.citations += citations;
        if (mentions) { x.posSum += pos; x.posN += 1; }
        byPlatform[pl][br] += citations;
        if (!byDay.has(d)) byDay.set(d, Array.from({ length: nb }, () => [0, 0]));
        byDay.get(d)[br][0] += mentions; byDay.get(d)[br][1] += prompts;
    }
    const allMentions = brands.reduce((s, x) => s + x.mentions, 0);
    brands.forEach((x) => {
        x.rate = x.prompts ? x.mentions / x.prompts : null;
        x.share = allMentions ? x.mentions / allMentions : null;
        x.position = x.posN ? x.posSum / x.posN : null;
    });
    const ranked = [...brands.keys()].sort((i, j) => (brands[j].rate ?? 0) - (brands[i].rate ?? 0));
    return { brands, byDay, byPlatform, ourRank: ranked.indexOf(0) + 1, empty: allMentions === 0 && !byDay.size };
}

// ---------------------------------------------------------------------------
// Draw
// ---------------------------------------------------------------------------

function chart(canvas, config) {
    const c = new Chart(canvas, config);
    R.charts.push(c);
    return c;
}

function draw() {
    R.charts.forEach((c) => c.destroy());
    R.charts = [];
    const out = document.getElementById("report");
    out.replaceChildren();

    const r = rangeIdx();
    const dates = R.data.dates;
    const hasPrev = r.prevStart >= 0;
    const label = `${dates[r.start]} to ${dates[r.end]} (${r.len} days)` +
        (F.compare ? (hasPrev ? `, compared with ${dates[r.prevStart]} to ${dates[r.prevEnd]}` : ", no earlier data to compare") : "");
    out.append(h("p", { class: "muted range-label" }, label));

    const seo = seoFor(r.start, r.end), seoPrev = hasPrev ? seoFor(r.prevStart, r.prevEnd) : null;
    const geo = geoFor(r.start, r.end), geoPrev = hasPrev ? geoFor(r.prevStart, r.prevEnd) : null;
    const own = geo.brands[0], ownPrev = geoPrev?.brands[0];      // the own brand is always first in the list
    const showSeo = F.channel !== "geo", showGeo = F.channel !== "seo";

    // 1. At a glance: SEO and GEO together
    const tiles = [];
    if (showSeo) tiles.push(
        deltaTile("Organic clicks", seo.clicks, seo.clicks, seoPrev?.clicks),
        deltaTile("Impressions", seo.impressions, seo.impressions, seoPrev?.impressions),
        deltaTile("CTR", seo.ctr, seo.ctr, seoPrev?.ctr, { points: true, show: (v) => pct(v) }),
        deltaTile("Avg position", seo.position, seo.position, seoPrev?.position,
            { goodWhenUp: false, show: (v) => (v ? v.toFixed(1) : "–") }));
    if (showGeo) tiles.push(
        deltaTile(`AI mention rate${F.platform ? ` (${F.platform})` : ""}`, own.rate, own.rate, ownPrev?.rate,
            { points: true, show: (v) => pct(v) }),
        deltaTile("AI citations", own.citations, own.citations, ownPrev?.citations),
        deltaTile("AI share of voice", own.share, own.share, ownPrev?.share, { points: true, show: (v) => pct(v) }),
        h("div", { class: "kpi" }, h("div", { class: "label" }, "Rank vs competitors"),
            h("div", { class: "value" }, `${geo.ourRank} of ${R.data.brands.length}`)));
    out.append(h("h2", { class: "section-title" }, "At a glance"), h("div", { class: "kpis" }, tiles));

    if (showSeo) drawSeo(out, r, seo, seoPrev);
    if (showGeo) drawGeo(out, r, geo, geoPrev);
}

function drawSeo(out, r, seo, seoPrev) {
    const dates = R.data.dates;
    const canvas = h("canvas", { "aria-label": "Organic clicks per day" });
    out.append(h("h2", { class: "section-title" }, "SEO: Google search"),
        h("div", { class: "card" }, h("h3", {}, "Organic clicks per day"),
            h("p", { class: "hint" }, F.compare ? "Solid line: selected period. Dashed: the period before, lined up day by day." : "Selected period."),
            h("div", { class: "chart-box", style: "height:260px" }, canvas)));

    const days = [...Array(r.len).keys()];
    const datasets = [{ label: "Selected period", data: days.map((i) => seo.byDay.get(r.start + i) || 0),
                        borderColor: BRAND_COLOURS[0], backgroundColor: BRAND_COLOURS[0], borderWidth: 2,
                        pointRadius: r.len > 60 ? 0 : 3, tension: 0.25 }];
    if (F.compare && seoPrev) datasets.push({ label: "Previous period", data: days.map((i) => seoPrev.byDay.get(r.prevStart + i) || 0),
        borderColor: css("--neutral"), backgroundColor: css("--neutral"), borderDash: [5, 4], borderWidth: 2,
        pointRadius: 0, tension: 0.25 });
    chart(canvas, { type: "line", data: { labels: days.map((i) => dates[r.start + i]), datasets },
        options: { responsive: true, maintainAspectRatio: false, interaction: { mode: "index", intersect: false },
            scales: { y: { beginAtZero: true, title: { display: true, text: "Clicks" } }, x: { ticks: { maxTicksLimit: 10 } } },
            plugins: { legend: { display: datasets.length > 1, align: "end", labels: { usePointStyle: true, pointStyle: "circle", boxWidth: 8, boxHeight: 8 } } } } });

    // Pages table with change vs previous period
    const rows = [...seo.byPage.entries()].map(([p, x]) => {
        const before = seoPrev?.byPage.get(p);
        return { page: R.data.pages[p].page, cluster: R.data.pages[p].cluster, clicks: x.clicks, impressions: x.impressions,
                 ctr: x.impressions ? x.clicks / x.impressions : 0, position: x.impressions ? x.weighted / x.impressions : null,
                 change: before && before.clicks ? (x.clicks - before.clicks) / before.clicks : null };
    }).sort((a, b) => b.clicks - a.clicks);
    out.append(h("div", { class: "card" }, h("h3", {}, "Pages"), dataTable({
        rows, filename: `seo_pages_${R.data.dates[r.start]}_${R.data.dates[r.end]}.csv`,
        columns: [
            { key: "page", label: "Page" }, { key: "cluster", label: "Cluster" },
            { key: "clicks", label: "Clicks", num: true }, { key: "impressions", label: "Impressions", num: true },
            { key: "ctr", label: "CTR", num: true, render: (x) => pct(x.ctr) },
            { key: "position", label: "Avg position", num: true, render: (x) => (x.position ? x.position.toFixed(1) : "–") },
            { key: "change", label: "Clicks vs previous", num: true, render: (x) => x.change === null ? "–"
                : h("span", { class: x.change < 0 ? "down" : "up" }, `${x.change > 0 ? "+" : ""}${(x.change * 100).toFixed(1)}%`) },
        ],
    })));

    const queries = R.data.queries.filter((q) => !F.cluster || R.data.pages.find((p) => p.page === q.page)?.cluster === F.cluster);
    out.append(h("div", { class: "card" }, h("h3", {}, "Top queries"),
        h("p", { class: "hint" }, "Always the last 28 days: Search Console query detail is not stored day by day."),
        dataTable({ rows: queries, filename: "top_queries_last_28_days.csv", columns: [
            { key: "query", label: "Query" }, { key: "page", label: "Page" },
            { key: "clicks", label: "Clicks", num: true }, { key: "impressions", label: "Impressions", num: true },
            { key: "ctr", label: "CTR", num: true, render: (x) => pct(x.ctr) }, { key: "position", label: "Position", num: true },
        ] })));
}

function drawGeo(out, r, geo, geoPrev) {
    const dates = R.data.dates, brands = R.data.brands;
    out.append(h("h2", { class: "section-title" }, "GEO: AI search visibility"));
    if (geo.empty) { out.append(h("div", { class: "card" }, "No AI visibility data for this range.")); return; }

    // Mention rate over time per brand (7-day rolling average, so the lines are readable)
    const trend = h("canvas", { "aria-label": "AI mention rate per brand over time" });
    const byPlatform = h("canvas", { "aria-label": "AI citations per platform and brand" });
    out.append(h("div", { class: "grid-2" },
        h("div", { class: "card" }, h("h3", {}, `Is ${R.data.brand} being mentioned? AI mention rate vs competitors`),
            h("p", { class: "hint" }, `Share of the ${R.data.platforms.length > 1 && !F.platform ? "tracked prompts across platforms" : "tracked prompts"} whose AI answer names the brand. 7-day average.`),
            h("div", { class: "chart-box", style: "height:280px" }, trend)),
        h("div", { class: "card" }, h("h3", {}, `Is ${R.data.brand} being cited? Citations by platform`),
            h("p", { class: "hint" }, "Times an AI answer linked to the brand's site in the selected period."),
            h("div", { class: "chart-box", style: "height:280px" }, byPlatform))));

    const days = [...Array(r.len).keys()].map((i) => r.start + i);
    const rolling = (bi) => days.map((d, k) => {
        let m = 0, p = 0;
        for (let j = Math.max(0, k - 6); j <= k; j++) { const x = geo.byDay.get(days[j]); if (x) { m += x[bi][0]; p += x[bi][1]; } }
        return p ? +(m / p * 100).toFixed(1) : null;
    });
    chart(trend, { type: "line",
        data: { labels: days.map((d) => dates[d]), datasets: brands.map((b, bi) => ({
            label: b, data: rolling(bi), borderColor: BRAND_COLOURS[bi], backgroundColor: BRAND_COLOURS[bi],
            borderWidth: bi === 0 ? 3 : 2, pointRadius: 0, tension: 0.3 })) },
        options: { responsive: true, maintainAspectRatio: false, interaction: { mode: "index", intersect: false },
            scales: { y: { beginAtZero: true, title: { display: true, text: "Mention rate (%)" } }, x: { ticks: { maxTicksLimit: 8 } } },
            plugins: { legend: { align: "end", labels: { usePointStyle: true, pointStyle: "circle", boxWidth: 8, boxHeight: 8 } },
                tooltip: { callbacks: { label: (c) => ` ${c.dataset.label}: ${c.parsed.y}%` } } } } });

    const shownPlatforms = R.data.platforms.map((p, i) => [p, i]).filter(([p]) => !F.platform || p === F.platform);
    chart(byPlatform, { type: "bar",
        data: { labels: shownPlatforms.map(([p]) => p), datasets: brands.map((b, bi) => ({
            label: b, data: shownPlatforms.map(([, i]) => geo.byPlatform[i][bi]), backgroundColor: BRAND_COLOURS[bi],
            borderRadius: 4, borderSkipped: "start", borderColor: css("--surface"), borderWidth: 1 })) },
        options: { responsive: true, maintainAspectRatio: false,
            scales: { y: { beginAtZero: true, title: { display: true, text: "Citations" } }, x: { grid: { display: false } } },
            plugins: { legend: { align: "end", labels: { usePointStyle: true, pointStyle: "rect", boxWidth: 8, boxHeight: 8 } } } } });

    // Competitor comparison table
    const comp = brands.map((b, i) => {
        const x = geo.brands[i], p = geoPrev?.brands[i];
        return { brand: b, rate: x.rate, citations: x.citations, share: x.share, position: x.position,
                 change: p && p.rate !== null && x.rate !== null ? x.rate - p.rate : null };
    });
    out.append(h("div", { class: "card" }, h("h3", {}, `${R.data.brand} vs competitors`), dataTable({
        rows: comp, filename: "ai_visibility_competitors.csv", columns: [
            { key: "brand", label: "Brand", render: (x) => h("span", {}, h("span", { class: "swatch", style: `background:${BRAND_COLOURS[brands.indexOf(x.brand)]}` }), x.brand) },
            { key: "rate", label: "Mention rate", num: true, render: (x) => pct(x.rate) },
            { key: "change", label: "Change vs previous", num: true, render: (x) => x.change === null ? "–"
                : h("span", { class: x.change < 0 ? "down" : "up" }, `${x.change > 0 ? "+" : ""}${(x.change * 100).toFixed(1)} pts`) },
            { key: "citations", label: "Citations", num: true },
            { key: "share", label: "Share of voice", num: true, render: (x) => pct(x.share) },
            { key: "position", label: "Avg position in answer", num: true, render: (x) => (x.position ? x.position.toFixed(1) : "–") },
        ] })));

    // Prompt by prompt (latest snapshot)
    const prompts = R.data.prompts.filter((p) => (!F.platform || p.platform === F.platform)
        && (!F.cluster || R.data.pages.find((x) => x.page === p.page)?.cluster === F.cluster));
    out.append(h("div", { class: "card" }, h("h3", {}, "Prompt by prompt"),
        h("p", { class: "hint" }, `Latest snapshot (${R.data.prompts_date}). Which AI answers mention or cite ${R.data.brand}, and who they name instead.`),
        dataTable({ rows: prompts, filename: "ai_prompts.csv", columns: [
            { key: "prompt", label: "Prompt" }, { key: "platform", label: "Platform" },
            { key: "mentioned", label: `${R.data.brand} mentioned`, render: (x) => x.mentioned ? h("span", { class: "up" }, `✓ yes (#${x.position})`) : h("span", { class: "down" }, "✕ no") },
            { key: "cited_url", label: "Cited page", render: (x) => x.cited_url || "–" },
            { key: "competitors", label: "Competitors named", value: (x) => x.competitors.join(", ") },
            { key: "page", label: `${R.data.brand} page for this topic` },
        ], filters: [
            { label: R.data.brand, options: ["Mentioned", "Not mentioned"], test: (x, v) => (v === "Mentioned") === x.mentioned },
            { label: "Competitor", options: brands.slice(1), test: (x, v) => x.competitors.includes(v) },
        ] })));
}

// ---------------------------------------------------------------------------
// Filter bar
// ---------------------------------------------------------------------------

function buildFilters() {
    const d = R.data;
    const from = h("input", { type: "date", min: d.start, max: d.end, value: d.dates[Math.max(0, d.dates.length - 28)] });
    const to = h("input", { type: "date", min: d.start, max: d.end, value: d.end });
    const custom = h("span", { class: "custom-range", style: "display:none" }, from, " to ", to);
    const onCustom = () => { F.from = from.value; F.to = to.value; draw(); };
    from.addEventListener("change", onCustom);
    to.addEventListener("change", onCustom);

    const sel = (label, key, options, onChange) => h("label", { class: "field" }, h("span", {}, label),
        h("select", { onchange: (e) => { F[key] = e.target.value; onChange?.(e.target.value); draw(); } },
            options.map(([v, t]) => h("option", { value: v, selected: F[key] === v ? "" : null }, t))));

    document.getElementById("filters").append(
        sel("Date range", "preset", [["7", "Last 7 days"], ["28", "Last 28 days"], ["90", "Last 90 days"], ["182", "Last 6 months"], ["custom", "Custom"]],
            (v) => { custom.style.display = v === "custom" ? "" : "none"; if (v === "custom") { F.from = from.value; F.to = to.value; } }),
        custom,
        sel("Channel", "channel", [["all", "SEO + GEO"], ["seo", "SEO only"], ["geo", "GEO only"]]),
        sel("AI platform", "platform", [["", "All platforms"], ...d.platforms.map((p) => [p, p])]),
        sel("Cluster", "cluster", [["", "All pages"], ...d.clusters.map((c) => [c, c])]),
        h("label", { class: "check" }, h("input", { type: "checkbox", checked: "", onchange: (e) => { F.compare = e.target.checked; draw(); } }),
            " Compare with previous period"));
}

async function initReport() {
    chartDefaults();
    try {
        R.data = await loadJson("report_data");
    } catch (e) {
        document.getElementById("report").append(h("p", { class: "error" }, "No reporting data yet. Run the workflow first."));
        return;
    }
    document.getElementById("data-range").textContent = `Data from ${R.data.start} to ${R.data.end}`;
    buildFilters();
    draw();
}

initReport();
