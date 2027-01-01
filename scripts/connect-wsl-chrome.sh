#!/usr/bin/env bash
# Print the agent-browser command that lists tabs through Chrome on the Windows host.
# WSL2 NAT: that host is usually the nameserver in /etc/resolv.conf.
# This script does not attach. Chrome shows an Allow prompt on the first connect.
set -euo pipefail

PORT="${GEMINI_CDP_PORT:-9223}"
SESSION="${GEMINI_BROWSER_SESSION:-gemini-pool}"

if [[ -n "${GEMINI_CDP_URL:-}" ]]; then
  URL="$GEMINI_CDP_URL"
else
  HOST="$(awk '/^nameserver / { print $2; exit }' /etc/resolv.conf)"
  if [[ -z "${HOST}" ]]; then
    echo "Could not read a nameserver from /etc/resolv.conf. Set GEMINI_CDP_URL." >&2
    exit 1
  fi
  URL="http://${HOST}:${PORT}"
fi

echo "agent-browser --session ${SESSION} --cdp ${URL} tab list --json"
echo "Set GEMINI_CDP_URL to override the discovered host. Do not re-run connect while the session is already attached."
