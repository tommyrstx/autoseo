#!/usr/bin/env bash
# Puts together what GitHub Pages serves:
#   /            the dashboard (index.html, app.js, styles.css)
#   /site/       the Brewline demo site
#   /outputs/    the JSON results the dashboard reads
set -euo pipefail

rm -rf _pages
mkdir -p _pages
cp dashboard/index.html dashboard/app.js dashboard/styles.css _pages/
cp -r site _pages/site
cp -r outputs _pages/outputs
rm -f _pages/site/_planted_issues.md      # the answer key stays in the repo, not on the live site
touch _pages/.nojekyll                    # serve files as they are

echo "Pages folder ready:"
find _pages -maxdepth 2 | sort | head -20
