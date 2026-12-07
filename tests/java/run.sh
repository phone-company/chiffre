#!/usr/bin/env bash
# Prüft die Grenzen beim Teilen (ShareLimits.java) und den Austausch im Sicherungsordner (BackupSwap.java) mit echtem
# Java, ohne Android. / Checks the share limits and the backup folder replacement with plain Java, no Android needed.
# Aufruf aus dem Projektordner / run from the project folder:  bash tests/java/run.sh
set -eu
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
OUT="$(mktemp -d -t chiffre-java.XXXXXX)"
trap 'rm -rf "$OUT"' EXIT
javac -encoding UTF-8 -d "$OUT" "$ROOT/app/src/main/java/app/chiffre/ShareLimits.java" "$ROOT/app/src/main/java/app/chiffre/BackupSwap.java" \
  "$ROOT/tests/java/ShareLimitsTest.java" "$ROOT/tests/java/BackupSwapTest.java"
STATUS=0
java -Dstdout.encoding=UTF-8 -Dfile.encoding=UTF-8 -Xmx512m -cp "$OUT" app.chiffre.ShareLimitsTest || STATUS=1
echo
java -Dstdout.encoding=UTF-8 -Dfile.encoding=UTF-8 -Xmx256m -cp "$OUT" app.chiffre.BackupSwapTest || STATUS=1
exit $STATUS
