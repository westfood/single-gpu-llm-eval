#!/usr/bin/env bash
set -euo pipefail
out=$(cd "$1" && pwd)
if [[ -n ${CHROME_BIN:-} ]]; then
  chrome=$CHROME_BIN
elif [[ -x '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' ]]; then
  chrome='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
else
  chrome=$(command -v chromium || command -v google-chrome)
fi
profile=$(mktemp -d)
trap 'rm -rf "$profile"' EXIT
url=$(python3 -c 'from pathlib import Path; import sys; print(Path(sys.argv[1]).as_uri())' "$out/report.html")
"$chrome" --headless --disable-gpu --disable-extensions --user-data-dir="$profile" \
  --no-pdf-header-footer --print-to-pdf="$out/report.pdf" "$url"
