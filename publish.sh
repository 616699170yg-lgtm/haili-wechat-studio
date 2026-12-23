#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"
MSG="${1:-update: rebuild studio and articles}"

python3 build_studio.py
git add index.html "海荔公众号图文工作台.html" articles/ outputs/ build.py build_studio.py template_blocks.json STYLE_GUIDE.md README.md publish.sh .gitignore .nojekyll examples/

if git diff --cached --quiet; then
  echo "No changes to publish."
  exit 0
fi

git commit -m "$MSG"
git push origin main
echo "Pushed! GitHub Pages will refresh in ~30-60 seconds."
