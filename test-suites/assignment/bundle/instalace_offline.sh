#!/usr/bin/env bash
# Offline instalace závislostí (Python 3.13, Linux x86_64). Nevyžaduje internet.
set -euo pipefail
cd "$(dirname "$0")"
python3 - <<'PY'
import sys
if sys.version_info[:2] != (3, 13):
    sys.exit("Balíček je připraven pro Python 3.13, nalezeno %s" % sys.version.split()[0])
PY
python3 -m venv .venv
.venv/bin/python -m pip install --no-index --find-links wheels absl-py nltk langdetect immutabledict
sha256sum -c SHA256SUMS --quiet && echo "Kontrolní součty v pořádku."
.venv/bin/python kvalita.py --help >/dev/null && echo "Hotovo. Používejte .venv/bin/python kvalita.py"
