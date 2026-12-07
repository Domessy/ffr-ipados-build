#!/usr/bin/env bash
set -euo pipefail

ipa=$1
test -s "$ipa"
diagnostic=$(mktemp)
trap 'rm -f -- "$diagnostic"' EXIT

# A CachyOS reboot can occur between archive compilation and delivery.
# Retry connection establishment only. A broken stream may have reached
# the gateway, so preserve its status and diagnostic for recovery.
for ((attempt=1; attempt<=12; attempt++)); do
    if LC_ALL=C ssh -o ConnectTimeout=20 -o ServerAliveInterval=30 -o ServerAliveCountMax=6 \
        ffr-cachyos oot2-write-slim-v22 < "$ipa" 2> "$diagnostic"; then
        cat "$diagnostic" >&2
        exit 0
    else
        status=$?
    fi
    if (( attempt == 12 || status != 255 )) ||
        ! grep -Eq '^ssh: connect to host .+ port [0-9]+: ((Operation|Connection) timed out|Connection refused|No route to host|Network is unreachable)$' "$diagnostic"; then
        cat "$diagnostic" >&2
        exit "$status"
    fi
    printf 'CachyOS SSH unavailable before delivery (attempt %d/12); waiting 45 seconds.\n' "$attempt"
    sleep 45
done
