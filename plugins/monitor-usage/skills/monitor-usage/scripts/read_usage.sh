#!/usr/bin/env bash
# Print the active profile's usage as one JSON object.
# Env: CLAUDE_USAGE_SNAPSHOT (override path), CLAUDE_USAGE_STALE_MIN (default 15).
# Exit 0 ok (check .stale), 1 unusable (reason on stderr).
set -euo pipefail

F="${CLAUDE_USAGE_SNAPSHOT:-$HOME/Library/Application Support/Claude Usage/widget/snapshot.json}"
STALE_MIN="${CLAUDE_USAGE_STALE_MIN:-15}"

command -v jq >/dev/null || { echo "jq not found: install it (brew install jq)" >&2; exit 1; }
[ -r "$F" ] || { echo "snapshot not found: $F (Claude Usage app installed and running? macOS only; see SKILL.md Prerequisites)" >&2; exit 1; }

jq --argjson stale "$STALE_MIN" --argjson now "$(date -u +%s)" '
  def ts: sub("\\.[0-9]+";"") | fromdateiso8601;
  (.profiles // [] | map(select(.isActive)) | first) as $p
  | if $p == null then error("no active profile in snapshot") else
    ($p.lastUpdated | ts) as $upd
    | ($p.sessionResetTime | ts) as $sr
    | ($p.weeklyResetTime | ts) as $wr
    | {
        sessionPercentage: $p.sessionPercentage,
        sessionResetTime: $p.sessionResetTime,
        minutesToSessionReset: ((($sr - $now) / 60) | floor),
        weeklyPercentage: $p.weeklyPercentage,
        weeklyResetTime: $p.weeklyResetTime,
        minutesToWeeklyReset: ((($wr - $now) / 60) | floor),
        lastUpdated: $p.lastUpdated,
        staleMinutes: ((($now - $upd) / 60) | floor),
        stale: (($now - $upd) > ($stale * 60))
      } end' "$F" || { echo "snapshot unreadable or malformed: $F" >&2; exit 1; }
