#!/usr/bin/env bash

set -euo pipefail

main() {
  local tag="${1:?usage: deploy.sh <commit-sha>}"
  local root
  root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
  cd "$root"

  # shellcheck disable=SC1091
  set -a && source .env && set +a
  local health_url="http://127.0.0.1:${HTTP_PORT:-80}/api/health"

  mkdir -p .deploy
  local previous=""
  [[ -f .deploy/current ]] && previous="$(cat .deploy/current)"

  echo "Deploying $tag (previous: ${previous:-none})"
  if release "$tag" "$health_url"; then
    echo "$tag" >.deploy/current
    echo "Deploy of $tag healthy"
    return 0
  fi

  echo "Deploy of $tag failed health checks" >&2
  if [[ -n "$previous" ]]; then
    echo "Rolling back to $previous" >&2
    git checkout --quiet --force "$previous"
    if release "$previous" "$health_url"; then
      echo "Rollback to $previous healthy" >&2
    else
      echo "Rollback to $previous is also unhealthy" >&2
    fi
  fi
  return 1
}

release() {
  local tag="$1" health_url="$2"
  export IMAGE_TAG="$tag"
  docker compose pull --quiet app api-1 api-2 proxy
  docker compose up -d --no-build --remove-orphans --wait --wait-timeout 180 || return 1

  local attempt
  for attempt in $(seq 1 15); do
    if curl -fsS "$health_url"; then
      echo
      return 0
    fi
    echo "Health check $attempt/15 failed; retrying" >&2
    sleep 2
  done
  return 1
}

main "$@"
