#!/usr/bin/env bash
# Build both language sites: English -> site/, Indonesian -> site/id/
set -euo pipefail
cd "$(dirname "$0")/.."
export NO_MKDOCS_2_WARNING=1
python3 tools/i18n.py audit --check      # fails if a translated page diverges from English
python3 tools/i18n.py stage
mkdocs build --strict
mkdocs build --strict -f build/mkdocs.id.yml
echo "OK: site/ (en) and site/id/ (id)"
