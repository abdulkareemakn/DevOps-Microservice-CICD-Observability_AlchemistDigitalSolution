#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

export PATH="/usr/local/bin:/usr/bin:/bin:$PATH"

log() { printf '%s %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$*"; }
die() { log "ERROR: $*" >&2; exit 1; }

load_env() {
  local env_file="${ENV_FILE:-.env}"
  [[ -f "$env_file" ]] || die "$env_file not found in $ROOT_DIR"
  # shellcheck disable=SC1090
  set -a && source "$env_file" && set +a
  : "${POSTGRES_USER:?POSTGRES_USER missing from .env}"
  : "${POSTGRES_DB:?POSTGRES_DB missing from .env}"
}

require_running() {
  local service="$1"
  docker compose ps --status running --services | grep -qx "$service" \
    || die "service '$service' is not running"
}

backup_postgres() {
  local out="$BACKUP_DIR/postgres_$TIMESTAMP.sql.gz"
  require_running db
  log "Dumping Postgres database $POSTGRES_DB"
  docker compose exec -T db pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --no-owner \
    | gzip -9 >"$out.partial"
  mv "$out.partial" "$out"
  log "Saved $out ($(du -h "$out" | cut -f1))"
}

backup_redis() {
  local out="$BACKUP_DIR/redis_$TIMESTAMP.rdb.gz"
  require_running redis
  log "Snapshotting Redis"
  docker compose exec -T redis sh -c 'redis-cli --rdb /tmp/snapshot.rdb >/dev/null && cat /tmp/snapshot.rdb && rm -f /tmp/snapshot.rdb' \
    | gzip -9 >"$out.partial"
  mv "$out.partial" "$out"
  log "Saved $out ($(du -h "$out" | cut -f1))"
}

prune() {
  log "Deleting snapshots older than $RETENTION_DAYS days"
  find "$BACKUP_DIR" -maxdepth 1 -type f \
    \( -name 'postgres_*.sql.gz' -o -name 'redis_*.rdb.gz' -o -name '*.partial' \) \
    -mtime "+$((RETENTION_DAYS - 1))" -print -delete
}

main() {
  load_env
  BACKUP_DIR="${BACKUP_DIR:-$ROOT_DIR/backups}"
  RETENTION_DAYS="${RETENTION_DAYS:-7}"
  TIMESTAMP="$(date +%Y%m%d_%H%M%S)"
  mkdir -p "$BACKUP_DIR"

  trap 'rm -f "$BACKUP_DIR"/*_"$TIMESTAMP".*.partial' EXIT

  backup_postgres
  backup_redis
  prune
  log "Backup complete"
}

main "$@"
