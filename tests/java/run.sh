#!/usr/bin/env bash
# Prüft die Grenzen beim Teilen (ShareLimits.java) mit echtem Java, ohne Android.
# Checks the share limits (ShareLimits.java) with plain Java, no Android needed.
# Aufruf aus dem Projektordner / run from the project folder:  bash tests/java/run.sh
set -eu
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
OUT="$(mktemp -d -t chiffre-java.XXXXXX)"
trap 'rm -rf "$OUT"' EXIT
javac -encoding UTF-8 -d "$OUT" "$ROOT/app/src/main/java/app/chiffre/ShareLimits.java" "$ROOT/tests/java/ShareLimitsTest.java"
java -Dstdout.encoding=UTF-8 -Dfile.encoding=UTF-8 -Xmx512m -cp "$OUT" app.chiffre.ShareLimitsTest
