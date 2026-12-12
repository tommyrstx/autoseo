# Planted SEO issues (answer key)

Not linked from the site. Used to check that every automation catches what it should.
Paths are relative to the site root (`https://tommyrstx.github.io/autoseo/site/`).

| # | Problem | Page(s) | Caught by |
|---|---|---|---|
| 1 | URL in sitemap returns 404 | `blog/coffee-beans/kona-coffee-guide/` | Sitemap health |
| 2 | Redirect page (meta refresh) in sitemap | `blog/brewing-methods/v60-brewing-guide/` redirects to `pour-over-guide/` | Sitemap health |
| 3 | `noindex` page in sitemap | `blog/coffee-beans/decaf-explained/` | Sitemap health |
| 4 | Title too long (over 60 characters) | `blog/brewing-methods/siphon-brewing/`, `blog/coffee-equipment/espresso-machines-for-beginners/` | Sitemap health |
| 5 | Missing meta description | `blog/coffee-beans/coffee-processing-methods/`, `blog/coffee-equipment/milk-frothers/` | Sitemap health |
| 6 | Duplicate title | `blog/brewing-methods/pour-over-guide/` and `blog/brewing-methods/chemex-guide/` | Sitemap health |
| 7 | Two H1s | `blog/coffee-equipment/gooseneck-kettles/` | Sitemap health |
| 8 | Missing canonical | `blog/brewing-methods/turkish-coffee/` | Sitemap health |
| 9 | Orphan page (in sitemap, no internal links to it) | `blog/coffee-equipment/coffee-filters-guide/` | Cluster map |
| 10 | Spoke does not link back to its pillar | `blog/brewing-methods/moka-pot-guide/`, `blog/coffee-beans/light-vs-dark-roast/` | Cluster map |
| 11 | Pillar does not link to one of its spokes | `blog/coffee-equipment/` does not link to `cleaning-your-coffee-kit/` | Cluster map |
| 12 | Spoke filed under the wrong cluster | `blog/brewing-methods/espresso-at-home/` (links mostly to the equipment cluster) | Cluster map |
| 13 | Keyword cannibalisation | "cold brew": `brewing-methods/cold-brew-guide/` vs `coffee-equipment/cold-brew-makers/`. "french press": `brewing-methods/french-press-guide/` vs `coffee-equipment/french-press-buying-guide/` | Cannibalisation (dummy GSC data) |
| 14 | Missing BlogPosting/Article schema | `blog/coffee-beans/single-origin-vs-blend/`, `blog/coffee-equipment/best-coffee-scales/` | Schema checker |
| 15 | Video embed with no VideoObject schema | `blog/brewing-methods/aeropress-recipes/` | Schema checker |
| 16 | FAQ section with no FAQPage schema | `blog/coffee-equipment/best-burr-grinders/` | Schema checker |
| 17 | Broken JSON-LD (invalid JSON) | `blog/coffee-beans/arabica-vs-robusta/` | Schema checker |
| 18 | Article schema missing `datePublished` and `author` | `blog/coffee-beans/ethiopian-coffee-guide/` | Schema checker |

## Healthy controls (should NOT be flagged)

- `blog/brewing-methods/pour-over-guide/` has a video **with** VideoObject schema.
- `blog/brewing-methods/cold-brew-guide/` has an FAQ section **with** FAQPage schema.
- "burr grinder" query: a second page gets a few impressions, but too few to count as cannibalisation.

## Side effects to expect

- The orphan page (#9) is also reported as "pillar does not link to spoke", because nothing links to it.
- The broken JSON-LD page (#17) is also reported as "missing BlogPosting": Google ignores an invalid block completely, so the schema is effectively not there.
- Links in the header, footer and breadcrumb do not count as cluster links. Only links inside the article body do. Otherwise every spoke would "link to its pillar" through the breadcrumb.
