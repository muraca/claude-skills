#!/usr/bin/env bash
# Usage: wait_until.sh <UTC ISO time>
# Sleeps until the time. Waits at most ~110 min per run (background commands are capped at 2 h).
# Exit 0: time reached. Exit 2: not yet, run again (prints remaining seconds). Exit 1: bad input.
set -euo pipefail

command -v jq >/dev/null || { echo "jq not found" >&2; exit 1; }
T="${1:?usage: wait_until.sh <UTC ISO time>}"
TARGET="$(jq -nr --arg t "$T" '$t | sub("\\.[0-9]+";"") | fromdateiso8601')" || { echo "bad ISO time: $T" >&2; exit 1; }
MAX=$(( $(date -u +%s) + 6600 ))

while :; do
  NOW="$(date -u +%s)"
  [ "$NOW" -ge "$TARGET" ] && { echo "reached $T"; exit 0; }
  [ "$NOW" -ge "$MAX" ] && { echo "not yet: $(( TARGET - NOW ))s left, run again"; exit 2; }
  REM=$(( TARGET - NOW )); sleep $(( REM < 30 ? REM : 30 ))
done
