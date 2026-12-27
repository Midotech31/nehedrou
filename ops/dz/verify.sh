#!/bin/bash
# Disposable runner only. Exercise the kit as delivered, with no Render services.
set -euo pipefail
cd "$(dirname "$0")"
[[ -n "${DZ_STATE:-}" && ! -e "$DZ_STATE" ]]
pilot() { bash pilot.sh "$@"; }
dc() { docker compose -p nehdz --env-file "$DZ_STATE/pilot.env" -f compose.yaml "$@"; }
check() {
  echo "HTTP $1"
  curl --silent --show-error --fail --max-time 15 -H 'Host: pilot.example.invalid' -H 'X-Forwarded-Proto: https' "http://127.0.0.1:18080/$1" >/dev/null
}
pilot init pilot.example.invalid
pilot up
pilot status
pilot seed
pilot acceptance
dc exec -T web sh -c 'echo fictional > /private/media/probe.txt'
for path in healthz/ fr/ en/ ar/ fr/login/ ar/try/; do check "$path"; done
count() { dc exec -T db psql -U postgres -d "$1" -Atc 'SELECT count(*) FROM core_user'; }
before=$(count nehedrou)
[[ "$before" -ge 11 ]]
pilot restart
check healthz/
[[ "$(count nehedrou)" == "$before" ]]
pilot backup
# The backup command must itself resume the web service before returning.
pilot acceptance
snapshot=$(basename "$DZ_STATE"/archives/snapshot-*.enc)
pilot restore-test "$snapshot"
copy=$(dc exec -T db psql -U postgres -d postgres -Atc "SELECT datname FROM pg_database WHERE datname LIKE 'restore_%'")
[[ "$copy" == restore_* && "$(count "$copy")" == "$before" ]]
dc exec -T web cmp /private/media/probe.txt "/private/$copy/probe.txt"
dc exec -T web python /app/ops/dz/compare_restore.py "$copy"
dc exec -T web python manage.py review_queue >/dev/null
check fr/
echo "PASS: 6 public URLs, $before fixture accounts, restart, encrypted backup, separate restore and byte comparison"
