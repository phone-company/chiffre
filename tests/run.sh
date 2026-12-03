#!/usr/bin/env bash
# Startet alle automatischen Prüfungen für Chiffre. / Runs all automated checks for Chiffre.
# Aufruf aus dem Projektordner / run from the project folder:  bash tests/run.sh
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PORT="${CHIFFRE_TEST_PORT:-8765}"

if ! python3 -c "import playwright" 2>/dev/null; then
  echo "Playwright fehlt / missing:  python3 -m pip install playwright && python3 -m playwright install chromium"
  exit 2
fi

# Die App wird wie im Browser über einen kleinen lokalen Server geladen (nur 127.0.0.1, nichts geht ins Netz).
( cd "$ROOT/app/src/main/assets" && exec python3 -m http.server "$PORT" --bind 127.0.0.1 >/dev/null 2>&1 ) &
SERVER=$!
trap 'kill $SERVER 2>/dev/null' EXIT
sleep 1

LOG="$(mktemp -t chiffre-tests.XXXXXX)"
CHIFFRE_TEST_PORT="$PORT" python3 "$ROOT/tests/test_chiffre.py" "$ROOT" | tee "$LOG"
STATUS=${PIPESTATUS[0]}

echo
grep "^FEHLER" "$LOG" || true
echo "Protokoll / log: $LOG"
exit "$STATUS"
