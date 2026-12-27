#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
state=${DZ_STATE:-/etc/nehedrou-dz}
[[ "$state" =~ ^/[a-zA-Z0-9_./-]+$ ]] || exit 2
if [[ ${1:-} == init ]]; then
  domain=${2:?supply a DNS hostname}
  [[ "$domain" =~ ^[a-z0-9][a-z0-9.-]+\.[a-z]{2,}$ ]] || exit 2
  mkdir -p "$state"
  chmod 700 "$state"
  mkdir "$state/archives"
  chown 10001:10001 "$state/archives"
  python3 - "$domain" "$state" <<'PY'
import base64, secrets, sys
from pathlib import Path
host, root = sys.argv[1:]
with (Path(root)/'pilot.env').open('x') as f:
    print('DOMAIN='+host, 'BACKUP_DIR='+root+'/archives', 'BUILD_ID=pilot-1.0.2', sep='\n', file=f)
    for key in ['APP_DB_PASSWORD', 'PG_ADMIN_PASSWORD','DJANGO_SECRET_KEY']:
        print(key+'='+secrets.token_hex(40), file=f)
    print('NEHEDROU_BACKUP_KEY='+base64.urlsafe_b64encode(secrets.token_bytes(32)).decode(), file=f)
PY
  exit 0
fi
[[ -f "$state/pilot.env" ]]
dc() { docker compose --env-file "$state/pilot.env" -p "${DZ_PROJECT:-nehdz}" -f compose.yaml "$@"; }
op() { dc run --rm --no-deps -T operator python manage.py "$@"; }
case ${1:-} in
  up) dc config -q; dc build web; dc up -d --wait --wait-timeout 320 db web ;;
  status) dc ps; dc exec -T web python manage.py check --deploy ;;
  admin) dc exec web python manage.py createsuperuser ;;
  seed)
    # Local lab only. Never send credentials to stdout.
    test ! -e "$state/fixture"
    openssl rand -hex 24 > "$state/fixture"
    export DEMO_PASSWORD="$(cat "$state/fixture")"
    dc run --rm --no-deps -T -e DEMO_PASSWORD operator python manage.py seed_demo_roles
    dc run --rm --no-deps -T -e DEMO_PASSWORD operator python manage.py seed_followup_demo ;;
  restart) dc restart db web; dc up -d --wait --wait-timeout 320 db web ;;
  acceptance)
    dc exec -T web python /app/ops/dz/acceptance.py
    dc exec -T web python manage.py migrate --check
    dc exec -T web python manage.py check_readiness --json ;;
  backup)
    # Refuse concurrent maintenance and never bring a deliberately stopped site online.
    exec 9>"$state/backup.lock"
    flock -n 9 || { echo "Backup already in progress" >&2; exit 1; }
    [[ "$(dc ps --status running --services web)" == web ]] || { echo "Web must be running" >&2; exit 1; }
    file="snapshot-$(date -u +%Y%m%dT%H%M%SZ).enc"
    dc stop web
    trap 'dc up -d --no-recreate --wait --wait-timeout 320 web && dc exec -T web python /app/ops/dz/acceptance.py || exit 1' EXIT
    op backup_nehedrou --destination "/archives/$file" --quiescent
    op restore_nehedrou --source "/archives/$file" --verify-only
    echo "$file" ;;
  restore-test)
    file=${2:?supply snapshot filename}
    [[ "$file" =~ ^snapshot-[0-9]+T[0-9]+Z\.enc$ ]]
    target="restore_$(date -u +%Y%m%d%H%M%S)"
    dc exec -T db createdb -U postgres -O nehedrou "$target"
    op restore_nehedrou --source "/archives/$file" --postgres-database "$target" --media-destination "/private/$target"
    dc run --rm --no-deps -T -e POSTGRES_DB="$target" -e NEHEDROU_MEDIA_ROOT="/private/$target" operator python manage.py migrate --check
    echo "Isolated copy $target" ;;
  stop) dc stop web db ;;
  *) echo 'init DOMAIN | up | status | admin | seed | restart | acceptance | backup | restore-test FILE | stop'; exit 2 ;;
esac
