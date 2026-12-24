#!/usr/bin/env bash
# Runs ON the API server (piped over SSH by .github/workflows/deploy.yml).
#
# Moves the server checkout to DEPLOY_SHA, installs requirements, restarts the
# service, and waits for the health check. If anything after the checkout
# fails, it rolls back to the previous commit and restarts again.
#
# Required env:
#   DEPLOY_PATH         git checkout of snaportho-caseprep on the server
#   DEPLOY_SHA          commit to deploy (must be on origin/main)
#   DEPLOY_RESTART_CMD  e.g. "sudo systemctl restart caseprep"
# Optional env:
#   DEPLOY_VENV         virtualenv dir, relative to DEPLOY_PATH (default .venv)
#   DEPLOY_HEALTH_URL   local URL that must return 200 (default http://127.0.0.1:8000/health)
#   DEPLOY_BRANCH       branch the checkout tracks (default main)
set -euo pipefail

: "${DEPLOY_PATH:?DEPLOY_PATH is required}"
: "${DEPLOY_SHA:?DEPLOY_SHA is required}"
: "${DEPLOY_RESTART_CMD:?DEPLOY_RESTART_CMD is required}"
DEPLOY_VENV="${DEPLOY_VENV:-.venv}"
DEPLOY_HEALTH_URL="${DEPLOY_HEALTH_URL:-http://127.0.0.1:8000/health}"
DEPLOY_BRANCH="${DEPLOY_BRANCH:-main}"

cd "$DEPLOY_PATH"

# Never overwrite edits made on the server: they would be lost silently.
if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
  echo "::error::Server checkout has uncommitted changes to tracked files; refusing to deploy."
  git status --short --untracked-files=no
  exit 1
fi

previous_sha="$(git rev-parse HEAD)"
echo "Current: $previous_sha"
echo "Target:  $DEPLOY_SHA"

git fetch --quiet origin "$DEPLOY_BRANCH"
if ! git merge-base --is-ancestor "$DEPLOY_SHA" "origin/$DEPLOY_BRANCH"; then
  echo "::error::$DEPLOY_SHA is not on origin/$DEPLOY_BRANCH."
  exit 1
fi

install_and_restart() {
  "$DEPLOY_VENV/bin/pip" install --quiet --disable-pip-version-check -r requirements.txt
  bash -c "$DEPLOY_RESTART_CMD"
}

healthy() {
  for _ in $(seq 1 30); do
    code="$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 "$DEPLOY_HEALTH_URL" || true)"
    if [ "$code" = "200" ]; then
      return 0
    fi
    sleep 2
  done
  echo "Health check $DEPLOY_HEALTH_URL last returned: ${code:-none}"
  return 1
}

rollback() {
  echo "::warning::Deploy failed; rolling back to $previous_sha"
  git checkout --quiet "$DEPLOY_BRANCH"
  git reset --quiet --hard "$previous_sha"
  install_and_restart || true
  healthy || echo "::error::Service is still unhealthy after rollback."
}

git checkout --quiet "$DEPLOY_BRANCH"
if [ "$previous_sha" != "$DEPLOY_SHA" ]; then
  if ! git merge --quiet --ff-only "$DEPLOY_SHA"; then
    echo "::error::Server branch can't fast-forward to $DEPLOY_SHA (it has local commits)."
    exit 1
  fi
fi

if ! install_and_restart || ! healthy; then
  rollback
  exit 1
fi

echo "Deployed $(git rev-parse --short HEAD) and the health check passed."
