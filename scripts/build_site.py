"""
Builds the Brewline demo site into site/.

Why a script and not hand-written HTML?
Every page shares one template, so generating them keeps the site consistent
and makes each planted SEO problem easy to see: look for the word PLANTED.

Run:  python scripts/build_site.py
"""

import json
import os
import shutil
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SITE_DIR = ROOT / "site"
CONFIG = yaml.safe_load(open(ROOT / "config.yml"))
BASE_URL = CONFIG["site"]["live_url"]          # e.g. https://tommyrstx.github.io/autoseo/site/

AUTHOR = {"@type": "Person", "name": "Brewline Editorial Team"}
COVER_IMAGE = BASE_URL + "assets/cover.svg"

# ---------------------------------------------------------------------------
# 1. The pages
#    path    = URL path under the site root (always ends with /)
#    flags   = planted problems for this page (see site/_planted_issues.md)
# ---------------------------------------------------------------------------

PILLARS = {
    "brewing-methods": dict(
        title="Coffee Brewing Methods: The Complete Guide | Brewline",
        h1="Coffee brewing methods",
        summary="Every way to brew great coffee at home, from pour over and French press to cold brew and espresso, explained in plain words.",
        date="2025-03-04",
    ),
    "coffee-beans": dict(
        title="Coffee Beans Explained: Types and Roasts | Brewline",
        h1="Coffee beans explained",
        summary="A plain guide to coffee beans: species, origins, roast levels and processing, so you can pick a bag you will actually enjoy.",
        date="2025-03-11",
    ),
    "coffee-equipment": dict(
        title="Coffee Equipment: What You Actually Need | Brewline",
        h1="Coffee equipment guide",
        summary="The coffee kit worth buying and the kit you can skip, from grinders and scales to kettles, with honest advice for every budget.",
        date="2025-03-18",
    ),
}

# Spokes, grouped by the pillar they are planned under (this becomes data/clusters.yml).
SPOKES = {
    "brewing-methods": [
        dict(slug="pour-over-guide", title="Pour Over Coffee Guide: Step by Step | Brewline",
             h1="Pour over coffee guide",
             summary="Learn to brew clean, bright pour over coffee at home with a simple recipe, the right grind size and a steady pour.",
             date="2025-04-02", video=True, video_schema=True),
        dict(slug="french-press-guide", title="How to Use a French Press | Brewline",
             h1="How to use a French press",
             summary="A step by step French press method for a rich, full-bodied cup, including the ratio, grind size and steeping time we use.",
             date="2025-04-09"),
        dict(slug="cold-brew-guide", title="How to Make Cold Brew Coffee at Home | Brewline",
             h1="How to make cold brew coffee",
             summary="Make smooth, low-acid cold brew coffee at home with a jar, a filter and our tested ratio. No special kit needed.",
             date="2025-04-16", faq=True, faq_schema=True),
        dict(slug="aeropress-recipes", title="AeroPress Recipes for Every Taste | Brewline",
             h1="AeroPress recipes",
             summary="Five AeroPress recipes we brew every week, from a quick daily cup to an inverted method for a stronger, sweeter coffee.",
             date="2025-04-23",
             video=True, video_schema=False),                       # PLANTED: video, no VideoObject
        dict(slug="espresso-at-home", title="How to Make Espresso at Home | Brewline",
             h1="How to make espresso at home",
             summary="What you need to pull a good espresso shot at home, how to dial in your grinder and the common mistakes to avoid.",
             date="2025-04-30",
             links_override="wrong_cluster"),                       # PLANTED: links mostly to equipment
        dict(slug="moka-pot-guide", title="Moka Pot Guide: Stovetop Espresso | Brewline",
             h1="Moka pot guide",
             summary="How to brew strong stovetop coffee in a moka pot without bitterness, with tips on heat, grind size and timing.",
             date="2025-05-07",
             link_pillar=False),                                    # PLANTED: no link back to pillar
        dict(slug="chemex-guide", title="Pour Over Coffee Guide: Step by Step | Brewline",  # PLANTED: duplicate title
             h1="Chemex brewing guide",
             summary="Brew a clean, sweet Chemex coffee for two or more with our tested recipe, plus tips on filters, grind and bloom time.",
             date="2025-05-14"),
        dict(slug="turkish-coffee", title="How to Make Turkish Coffee | Brewline",
             h1="How to make Turkish coffee",
             summary="The traditional way to make Turkish coffee in a cezve, with a very fine grind, gentle heat and a thick layer of foam.",
             date="2025-05-21",
             no_canonical=True),                                    # PLANTED: missing canonical
        dict(slug="siphon-brewing",
             title="Siphon Coffee Brewing: The Complete Beginner's Guide to Vacuum Pots | Brewline",  # PLANTED: title too long
             h1="Siphon coffee brewing",
             summary="Siphon brewing looks like a science experiment but makes a clean, aromatic cup. Here is how a vacuum pot works and how to use one.",
             date="2025-05-28"),
    ],
    "coffee-beans": [
        dict(slug="arabica-vs-robusta", title="Arabica vs Robusta: What Is the Difference? | Brewline",
             h1="Arabica vs robusta",
             summary="Arabica and robusta are the two main coffee species. Here is how they differ in flavour, caffeine, price and where they grow.",
             date="2025-06-04",
             schema="broken"),                                      # PLANTED: invalid JSON-LD
        dict(slug="single-origin-vs-blend", title="Single Origin vs Blend Coffee | Brewline",
             h1="Single origin vs blend coffee",
             summary="Single origin or blend? What each label really means, how they taste and which one suits the way you brew at home.",
             date="2025-06-11",
             schema="no_article"),                                  # PLANTED: missing BlogPosting
        dict(slug="light-vs-dark-roast", title="Light vs Dark Roast Coffee | Brewline",
             h1="Light vs dark roast coffee",
             summary="How roast level changes flavour, body and caffeine, and how to choose between light, medium and dark roast beans.",
             date="2025-06-18",
             link_pillar=False),                                    # PLANTED: no link back to pillar
        dict(slug="ethiopian-coffee-guide", title="Ethiopian Coffee: A Guide to Flavour | Brewline",
             h1="Ethiopian coffee guide",
             summary="Ethiopia is the birthplace of coffee. Learn about its growing regions, floral and fruity flavours and how best to brew it.",
             date="2025-06-25",
             schema="missing_fields"),                              # PLANTED: no datePublished or author
        dict(slug="colombian-coffee-guide", title="Colombian Coffee: What Makes It Special | Brewline",
             h1="Colombian coffee guide",
             summary="Why Colombian coffee is so popular, what it tastes like, and the regions and processing styles worth looking out for.",
             date="2025-07-02"),
        dict(slug="how-to-store-coffee-beans", title="How to Store Coffee Beans | Brewline",
             h1="How to store coffee beans",
             summary="Keep your coffee beans fresh for longer with simple storage rules on air, light, heat and moisture. Plus: should you freeze them?",
             date="2025-07-09"),
        dict(slug="decaf-explained", title="Decaf Coffee Explained | Brewline",
             h1="Decaf coffee explained",
             summary="How caffeine is removed from coffee beans, which decaf methods keep the most flavour and how much caffeine is left.",
             date="2025-07-16",
             noindex=True),                                         # PLANTED: noindex but in sitemap
        dict(slug="kona-coffee-guide", title="Kona Coffee Guide | Brewline",
             h1="Kona coffee guide",
             summary="Kona coffee guide.",
             date="2025-07-23",
             missing_file=True),                                    # PLANTED: in sitemap, page does not exist (404)
        dict(slug="coffee-processing-methods", title="Coffee Processing: Washed, Natural, Honey | Brewline",
             h1="Coffee processing methods",
             summary="How washed, natural and honey processing change the taste of your coffee, explained with simple examples.",
             date="2025-07-30",
             no_meta=True),                                         # PLANTED: missing meta description
    ],
    "coffee-equipment": [
        dict(slug="best-burr-grinders", title="Best Burr Grinders for Home Brewing | Brewline",
             h1="Best burr grinders",
             summary="The burr grinders we rate for home brewing at every budget, and why a good grinder matters more than an expensive machine.",
             date="2025-08-06",
             faq=True, faq_schema=False),                           # PLANTED: FAQ section, no FAQPage
        dict(slug="best-coffee-scales", title="Best Coffee Scales for Precise Brewing | Brewline",
             h1="Best coffee scales",
             summary="Why a coffee scale makes your brewing consistent, what features matter and the scales we would buy again.",
             date="2025-08-13",
             schema="no_article"),                                  # PLANTED: missing BlogPosting
        dict(slug="french-press-buying-guide", title="Best French Press: Buying Guide | Brewline",
             h1="French press buying guide",
             summary="What to look for in a French press: glass or steel, size, filter quality and the models that hold up to daily use.",
             date="2025-08-20"),
        dict(slug="cold-brew-makers", title="Best Cold Brew Makers Tested | Brewline",
             h1="Best cold brew makers",
             summary="We tested cold brew makers from simple jars to dedicated brewers. Here are the ones that make the smoothest cold brew.",
             date="2025-08-27"),
        dict(slug="gooseneck-kettles", title="Gooseneck Kettles: Are They Worth It? | Brewline",
             h1="Gooseneck kettles",
             summary="A gooseneck kettle gives you control over your pour. Here is when it is worth buying and which features really matter.",
             date="2025-09-03",
             two_h1=True),                                          # PLANTED: two H1s
        dict(slug="espresso-machines-for-beginners",
             title="Espresso Machines for Beginners: Everything You Need to Know Before Buying | Brewline",  # PLANTED: title too long
             h1="Espresso machines for beginners",
             summary="Your first espresso machine, explained: pump pressure, boilers, steam wands and the budget models that are worth it.",
             date="2025-09-10"),
        dict(slug="milk-frothers", title="Milk Frothers for Lattes at Home | Brewline",
             h1="Milk frothers",
             summary="Handheld, electric or steam wand? How to froth milk for lattes and flat whites at home and which frother to buy.",
             date="2025-09-17",
             no_meta=True),                                         # PLANTED: missing meta description
        dict(slug="coffee-filters-guide", title="Coffee Filters: Paper, Metal or Cloth? | Brewline",
             h1="Coffee filters guide",
             summary="Paper, metal or cloth coffee filters: how each one changes the body and clarity of your cup, and which to choose.",
             date="2025-09-24",
             orphan=True),                                          # PLANTED: nothing links to this page
        dict(slug="cleaning-your-coffee-kit", title="How to Clean Your Coffee Kit | Brewline",
             h1="How to clean your coffee kit",
             summary="How often to clean your grinder, kettle, brewer and espresso machine, and the simple cleaning routine we follow.",
             date="2025-10-01",
             pillar_skips=True),                                    # PLANTED: pillar does not link here
    ],
}

# The page that redirects (GitHub Pages has no server redirects, so it uses a meta refresh)
REDIRECT = dict(path="blog/brewing-methods/v60-brewing-guide/",          # PLANTED: redirect in sitemap
                target="blog/brewing-methods/pour-over-guide/")

# Featured posts linked from the home page
HOME_FEATURED = ["blog/brewing-methods/pour-over-guide/",
                 "blog/coffee-beans/arabica-vs-robusta/",
                 "blog/coffee-equipment/best-burr-grinders/"]


# ---------------------------------------------------------------------------
# 2. Helpers
# ---------------------------------------------------------------------------

def spoke_path(pillar, slug):
    return f"blog/{pillar}/{slug}/"


def pillar_path(pillar):
    return f"blog/{pillar}/"


def rel(from_path, to_path):
    """Relative link between two page paths, so the site works on any host or folder."""
    depth = from_path.count("/")               # "blog/x/y/" has depth 3
    return "../" * depth + to_path


def all_spokes():
    for pillar, spokes in SPOKES.items():
        for s in spokes:
            yield pillar, s


def find_page(path):
    """Return (h1) for any page path, used for link anchor text."""
    for pillar, p in PILLARS.items():
        if pillar_path(pillar) == path:
            return p["h1"]
    for pillar, s in all_spokes():
        if spoke_path(pillar, s["slug"]) == path:
            return s["h1"]
    raise KeyError(path)


def linkable_spokes(pillar):
    """Spokes that other pages may link to (not the orphan, not the missing page)."""
    return [s for s in SPOKES[pillar] if not s.get("orphan") and not s.get("missing_file")]


# ---------------------------------------------------------------------------
# 3. Which pages link to which (the contextual links inside <article>)
# ---------------------------------------------------------------------------

def spoke_links(pillar, spoke):
    """Default: link to own pillar + the next two siblings. Planted pages override this."""
    if spoke.get("links_override") == "wrong_cluster":
        # Filed under brewing methods, but nearly every link goes to the equipment cluster
        return [pillar_path("coffee-equipment"),
                spoke_path("coffee-equipment", "espresso-machines-for-beginners"),
                spoke_path("coffee-equipment", "best-burr-grinders"),
                spoke_path("coffee-equipment", "best-coffee-scales"),
                pillar_path(pillar)]

    links = []
    if spoke.get("link_pillar", True):
        links.append(pillar_path(pillar))

    siblings = [s for s in linkable_spokes(pillar)]
    names = [s["slug"] for s in siblings]
    if spoke["slug"] in names:
        i = names.index(spoke["slug"])
        picks = [siblings[(i + 1) % len(siblings)], siblings[(i + 2) % len(siblings)]]
    else:
        picks = siblings[:2]                   # the orphan itself still links out
    links += [spoke_path(pillar, s["slug"]) for s in picks]
    return links


def pillar_links(pillar):
    """A pillar links to its spokes (minus planted gaps) and to the other two pillars."""
    links = [spoke_path(pillar, s["slug"]) for s in linkable_spokes(pillar)
             if not s.get("pillar_skips")]
    links += [pillar_path(p) for p in PILLARS if p != pillar]
    return links


# ---------------------------------------------------------------------------
# 4. JSON-LD builders
# ---------------------------------------------------------------------------

def jsonld(obj, broken=False):
    text = json.dumps(obj, indent=2, ensure_ascii=False)
    if broken:
        # PLANTED: a trailing comma makes this invalid JSON
        text = text.rstrip()[:-1].rstrip() + ",\n}"
    return f'<script type="application/ld+json">\n{text}\n</script>'


def blogposting(page, url, missing_fields=False):
    obj = {
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "headline": page["h1"],
        "description": page["summary"],
        "image": COVER_IMAGE,
        "datePublished": page["date"],
        "dateModified": page["date"],
        "author": AUTHOR,
        "publisher": {"@type": "Organization", "name": "Brewline"},
        "mainEntityOfPage": url,
    }
    if missing_fields:
        del obj["datePublished"]
        del obj["author"]
    return obj


def breadcrumbs(trail):
    """trail = [(name, url), ...]"""
    return {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": name, "item": url}
            for i, (name, url) in enumerate(trail)
        ],
    }


VIDEO_ID = "brewline-demo"   # dummy video id: the iframe is only there for the schema check


def video_schema(page):
    return {
        "@context": "https://schema.org",
        "@type": "VideoObject",
        "name": f"{page['h1']} video",
        "description": page["summary"],
        "thumbnailUrl": COVER_IMAGE,
        "uploadDate": page["date"],
        "embedUrl": f"https://www.youtube-nocookie.com/embed/{VIDEO_ID}",
    }


FAQS = {
    "cold-brew-guide": [
        ("How long should cold brew steep?", "Between 12 and 18 hours in the fridge. Longer gets bitter."),
        ("What ratio should I use for cold brew?", "Start with 1 part coffee to 8 parts water, then dilute to taste."),
    ],
    "best-burr-grinders": [
        ("Are burr grinders better than blade grinders?", "Yes. Burrs give an even grind, which means a more even extraction."),
        ("Flat or conical burrs?", "Both work well at home. Conical burrs are usually cheaper and quieter."),
    ],
}


def faq_schema(slug):
    return {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": q,
             "acceptedAnswer": {"@type": "Answer", "text": a}}
            for q, a in FAQS[slug]
        ],
    }


# ---------------------------------------------------------------------------
# 5. The HTML template
# ---------------------------------------------------------------------------

def page_html(path, title, meta, body, schemas=(), canonical=True, noindex=False,
              breadcrumb=None, extra_head=""):
    css = rel(path, "assets/style.css")
    head = [f"<title>{title}</title>"]
    if meta:
        head.append(f'<meta name="description" content="{meta}">')
    if canonical:
        head.append(f'<link rel="canonical" href="{BASE_URL}{path}">')
    if noindex:
        head.append('<meta name="robots" content="noindex, follow">')
    head.append(f'<link rel="stylesheet" href="{css}">')
    head += list(schemas)
    if extra_head:
        head.append(extra_head)

    nav = (f'<header class="site-header"><a class="logo" href="{rel(path, "")}">Brewline</a>'
           f'<nav><a href="{rel(path, "about/")}">About</a>'
           f'<a href="{rel(path, "contact/")}">Contact</a></nav></header>')

    crumbs = ""
    if breadcrumb:
        parts = [f'<a href="{rel(path, p)}">{n}</a>' for n, p in breadcrumb[:-1]]
        parts.append(f"<span>{breadcrumb[-1][0]}</span>")
        crumbs = '<nav class="breadcrumb">' + " &rsaquo; ".join(parts) + "</nav>"

    head_html = "\n    ".join(head)
    return f"""<!DOCTYPE html>
<html lang="en-GB">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    {head_html}
</head>
<body>
{nav}
<main>
{crumbs}
<article>
{body}
</article>
</main>
<footer class="site-footer">Brewline Coffee Journal is a demo site with made-up content.</footer>
</body>
</html>
"""


def a(from_path, to_path, text=None):
    return f'<a href="{rel(from_path, to_path)}">{text or find_page(to_path)}</a>'


def generic_sections():
    return f"""<h2>Why it matters</h2>
<p>Small changes make a big difference to the cup. Getting the details right means fewer bitter or sour brews and more coffee you actually look forward to.</p>
<h2>Getting started</h2>
<p>Start simple, change one thing at a time and taste as you go. Write down what you did so you can repeat the cups you love.</p>"""


# ---------------------------------------------------------------------------
# 6. Build each page type
# ---------------------------------------------------------------------------

def build_spoke(pillar, s):
    path = spoke_path(pillar, s["slug"])
    url = BASE_URL + path
    pillar_name = PILLARS[pillar]["h1"]

    trail = [("Home", ""), (pillar_name, pillar_path(pillar)), (s["h1"], path)]

    # Body copy
    parts = [f"<h1>{s['h1']}</h1>",
             f"<p class=\"lede\">{s['summary']}</p>",
             generic_sections()]

    if s.get("two_h1"):
        parts.append("<h1>Our top pick</h1>")                     # PLANTED: second H1
        parts.append("<p>If you only buy one, pick a kettle with a thermometer built into the lid.</p>")

    if s.get("video"):
        parts.append("<h2>Watch the method</h2>")
        parts.append(f'<iframe width="560" height="315" src="https://www.youtube-nocookie.com/embed/{VIDEO_ID}" '
                     f'title="{s["h1"]} video" allowfullscreen></iframe>')

    if s.get("faq"):
        parts.append("<h2>Frequently asked questions</h2>")
        for q, ans in FAQS[s["slug"]]:
            parts.append(f"<h3>{q}</h3>\n<p>{ans}</p>")

    # Contextual links
    links = spoke_links(pillar, s)
    sentences = []
    for target in links:
        if target == pillar_path(pillar):
            sentences.append(f"<p>This article is part of our {a(path, target, pillar_name + ' guide')}.</p>")
        elif target.count("/") == 2:            # another pillar
            sentences.append(f"<p>For more, read our {a(path, target, find_page(target) + ' guide')}.</p>")
        else:
            sentences.append(f"<p>You may also like: {a(path, target)}.</p>")
    parts.append("<h2>Keep reading</h2>")
    parts += sentences

    # Structured data
    schemas = []
    kind = s.get("schema", "ok")
    if kind == "broken":
        schemas.append(jsonld(blogposting(s, url), broken=True))
    elif kind == "missing_fields":
        schemas.append(jsonld(blogposting(s, url, missing_fields=True)))
    elif kind == "no_article":
        pass                                                   # PLANTED: no BlogPosting at all
    else:
        schemas.append(jsonld(blogposting(s, url)))
    schemas.append(jsonld(breadcrumbs([(n, BASE_URL + p) for n, p in trail])))
    if s.get("video") and s.get("video_schema"):
        schemas.append(jsonld(video_schema(s)))
    if s.get("faq") and s.get("faq_schema"):
        schemas.append(jsonld(faq_schema(s["slug"])))

    html = page_html(path, s["title"], None if s.get("no_meta") else s["summary"],
                     "\n".join(parts), schemas,
                     canonical=not s.get("no_canonical"),
                     noindex=s.get("noindex", False),
                     breadcrumb=trail)
    return path, html


def build_pillar(pillar):
    p = PILLARS[pillar]
    path = pillar_path(pillar)
    url = BASE_URL + path
    trail = [("Home", ""), (p["h1"], path)]

    links = pillar_links(pillar)
    spoke_items = "\n".join(f"<li>{a(path, t)}</li>" for t in links if t.count("/") == 3)
    other = " and ".join(a(path, t, find_page(t)) for t in links if t.count("/") == 2)

    body = f"""<h1>{p['h1']}</h1>
<p class="lede">{p['summary']}</p>
<h2>In this guide</h2>
<ul>
{spoke_items}
</ul>
{generic_sections()}
<h2>Related guides</h2>
<p>Next, explore {other}.</p>"""

    article = blogposting(p, url)
    article["@type"] = "Article"
    schemas = [jsonld(article), jsonld(breadcrumbs([(n, BASE_URL + q) for n, q in trail]))]
    return path, page_html(path, p["title"], p["summary"], body, schemas, breadcrumb=trail)


def build_home():
    path = ""
    pillar_cards = "\n".join(
        f"<li>{a(path, pillar_path(k), v['h1'])}: {v['summary']}</li>" for k, v in PILLARS.items())
    featured = "\n".join(f"<li>{a(path, t)}</li>" for t in HOME_FEATURED)
    body = f"""<h1>Brewline Coffee Journal</h1>
<p class="lede">Honest guides to brewing better coffee at home: methods, beans and the kit that is worth your money.</p>
<h2>Start here</h2>
<ul>
{pillar_cards}
</ul>
<h2>Popular right now</h2>
<ul>
{featured}
</ul>"""
    schemas = [
        jsonld({"@context": "https://schema.org", "@type": "Organization", "name": "Brewline",
                "url": BASE_URL, "logo": COVER_IMAGE}),
        jsonld({"@context": "https://schema.org", "@type": "WebSite", "name": "Brewline Coffee Journal",
                "url": BASE_URL}),
    ]
    return path, page_html(path, "Brewline Coffee Journal | Brewing Guides and Bean Reviews",
                           "Honest guides to brewing better coffee at home: brewing methods, coffee beans and the equipment that is worth your money.",
                           body, schemas)


def build_simple(path, title, h1, meta, text):
    body = f"<h1>{h1}</h1>\n<p class=\"lede\">{text}</p>"
    return path, page_html(path, title, meta, body, breadcrumb=[("Home", ""), (h1, path)])


def build_redirect():
    path, target = REDIRECT["path"], REDIRECT["target"]
    return path, f"""<!DOCTYPE html>
<html lang="en-GB">
<head>
    <meta charset="utf-8">
    <title>Redirecting | Brewline</title>
    <meta http-equiv="refresh" content="0; url={rel(path, target)}">
    <link rel="canonical" href="{BASE_URL}{target}">
</head>
<body><p>This page has moved to <a href="{rel(path, target)}">our pour over guide</a>.</p></body>
</html>
"""


# ---------------------------------------------------------------------------
# 7. Sitemap, robots.txt, clusters.yml
# ---------------------------------------------------------------------------

def sitemap(paths_with_dates):
    rows = "\n".join(f"  <url><loc>{BASE_URL}{p}</loc><lastmod>{d}</lastmod></url>"
                     for p, d in paths_with_dates)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
{rows}
</urlset>
"""


def clusters_yaml():
    plan = {"clusters": []}
    for pillar, spokes in SPOKES.items():
        plan["clusters"].append({
            "name": PILLARS[pillar]["h1"],
            "pillar": pillar_path(pillar),
            # The missing (404) page is left out: it is a sitemap problem, not a cluster one
            "spokes": [spoke_path(pillar, s["slug"]) for s in spokes if not s.get("missing_file")],
        })
    header = ("# The content plan: which spoke posts belong under which pillar.\n"
              "# The cluster map compares the real internal links against this plan.\n"
              "# Generated by scripts/build_site.py\n")
    return header + yaml.safe_dump(plan, sort_keys=False)


STYLE = """body{margin:0;font-family:Georgia,serif;background:#faf6f1;color:#2b2118;line-height:1.6}
.site-header{display:flex;justify-content:space-between;align-items:center;padding:16px 32px;background:#3b2a1e}
.site-header a{color:#f3e6d8;text-decoration:none;margin-left:20px;font-family:system-ui,sans-serif}
.site-header .logo{font-weight:700;font-size:1.3rem;margin-left:0}
main{max-width:760px;margin:0 auto;padding:24px 20px 60px}
.breadcrumb{font-family:system-ui,sans-serif;font-size:.85rem;color:#7a6654;margin-bottom:16px}
.breadcrumb a{color:#7a6654}
h1{font-size:2.2rem;line-height:1.2}
.lede{font-size:1.15rem;color:#5a4636}
a{color:#a0522d}
iframe{max-width:100%;border:0;background:#3b2a1e}
.site-footer{text-align:center;font-family:system-ui,sans-serif;font-size:.8rem;color:#7a6654;padding:24px}
"""

COVER_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630">
<rect width="1200" height="630" fill="#3b2a1e"/>
<text x="600" y="330" font-family="Georgia,serif" font-size="96" fill="#f3e6d8" text-anchor="middle">Brewline</text>
</svg>
"""


# ---------------------------------------------------------------------------
# 8. Build everything
# ---------------------------------------------------------------------------

def write(path, html):
    out = SITE_DIR / path / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")


def main():
    # Start clean, but keep the hand-written planted issues list
    keep = SITE_DIR / "_planted_issues.md"
    saved = keep.read_text(encoding="utf-8") if keep.exists() else None
    if SITE_DIR.exists():
        shutil.rmtree(SITE_DIR)
    SITE_DIR.mkdir()
    if saved:
        keep.write_text(saved, encoding="utf-8")

    (SITE_DIR / "assets").mkdir()
    (SITE_DIR / "assets/style.css").write_text(STYLE, encoding="utf-8")
    (SITE_DIR / "assets/cover.svg").write_text(COVER_SVG, encoding="utf-8")

    in_sitemap = []   # (path, lastmod)

    path, html = build_home(); write(path, html); in_sitemap.append((path, "2025-12-01"))
    for p, t, h, m, txt in [
        ("about/", "About Brewline | Brewline", "About Brewline",
         "Brewline Coffee Journal is a small team of home baristas writing honest, practical coffee guides.",
         "We are a small team of home baristas. We test every method and every piece of kit before we write about it."),
        ("contact/", "Contact Us | Brewline", "Contact us",
         "Get in touch with the Brewline Coffee Journal team with questions, corrections or ideas for new coffee guides.",
         "Questions, corrections or ideas for a new guide? We read every message."),
    ]:
        path, html = build_simple(p, t, h, m, txt); write(path, html); in_sitemap.append((path, "2025-12-01"))

    for pillar in PILLARS:
        path, html = build_pillar(pillar); write(path, html)
        in_sitemap.append((path, PILLARS[pillar]["date"]))

    for pillar, s in all_spokes():
        path = spoke_path(pillar, s["slug"])
        in_sitemap.append((path, s["date"]))                  # missing page is still listed (PLANTED)
        if s.get("missing_file"):
            continue
        path, html = build_spoke(pillar, s); write(path, html)

    path, html = build_redirect(); write(path, html)
    in_sitemap.append((path, "2025-02-01"))                    # PLANTED: redirect listed in sitemap

    (SITE_DIR / "sitemap.xml").write_text(sitemap(in_sitemap), encoding="utf-8")
    (SITE_DIR / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {BASE_URL}sitemap.xml\n",
                                         encoding="utf-8")
    (ROOT / "data/clusters.yml").write_text(clusters_yaml(), encoding="utf-8")

    pages = len(list(SITE_DIR.rglob("index.html")))
    print(f"Built {pages} pages, {len(in_sitemap)} URLs in the sitemap -> {SITE_DIR}")


if __name__ == "__main__":
    main()
