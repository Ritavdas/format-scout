#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python3 build_hub.py
git add docs
if git diff --cached --quiet; then
  echo "No web changes to publish."
  exit 0
fi
git commit -m "Update daily video ideas ($(date +%Y-%m-%d))"
git push origin main
echo "Published to https://ritavdas.github.io/format-scout/"
