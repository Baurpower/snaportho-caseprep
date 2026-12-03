#!/usr/bin/env bash
# CasePrep EC2 deploy entrypoint.
#
# Runs ON the EC2 box. GitHub Actions reaches it through a dedicated SSH key
# whose authorized_keys entry forces the stable wrapper (deploy/ssh-entrypoint.sh,
# installed as /home/ubuntu/bin/caseprep-deploy), which runs this file as
# committed on origin/main:
#
#   command="/home/ubuntu/bin/caseprep-deploy",restrict ssh-ed25519 AAAA... caseprep-gha-deploy
#
# so that key can do nothing else. The requested action arrives in
# $SSH_ORIGINAL_COMMAND:
#
#   deploy <40-char sha>   check out <sha> (must be on origin/main), apply key
#                          updates from stdin, restart, health-check, and roll
#                          back automatically if the service doesn't come up.
#   status                 print the deployed commit and /health.
#
# stdin (deploy only): zero or more KEY=VALUE lines. Only names in MANAGED_KEYS
# are accepted; anything not sent is left untouched in .env. Values are never
# echoed.

main() {
  set -euo pipefail

  local APP_DIR=/home/ubuntu/snaportho-caseprep
  local SERVICE=caseprep.service
  local HEALTH_URL=http://127.0.0.1:8000/health
  local HEALTH_TIMEOUT_S=120
  local MANAGED_KEYS=" ANTHROPIC_API_KEY OPENAI_API_KEY OPENAI_PROJECT_ID PINECONE_API_KEY CASEPREP_GRAPH_SERVICE_KEY CASEPREP_INTERNAL_API_KEY "

  cd "$APP_DIR"

  # One deploy at a time.
  exec 9>/tmp/caseprep-deploy.lock
  flock -w 300 9 || { echo "another deploy is running"; exit 1; }

  local cmd="${SSH_ORIGINAL_COMMAND:-${1:-}} "
  local action="${cmd%% *}"
  local arg; arg="$(echo "${cmd#* }" | awk '{print $1}')"

  health_ready() {
    curl -fsS --max-time 5 "$HEALTH_URL" 2>/dev/null \
      | python3 -c 'import json,sys; sys.exit(0 if json.load(sys.stdin).get("ready") is True else 1)' 2>/dev/null
  }

  wait_healthy() {
    local deadline=$(( $(date +%s) + HEALTH_TIMEOUT_S ))
    sleep 3
    while (( $(date +%s) < deadline )); do
      if health_ready; then return 0; fi
      sleep 3
    done
    return 1
  }

  case "$action" in
    status)
      echo "deployed: $(git rev-parse HEAD) ($(git log -1 --format=%s))"
      curl -fsS --max-time 5 "$HEALTH_URL" || true; echo
      systemctl is-active "$SERVICE" || true
      exit 0
      ;;
    deploy) ;;
    *) echo "usage: deploy <sha> | status"; exit 2 ;;
  esac

  [[ "$arg" =~ ^[0-9a-f]{40}$ ]] || { echo "deploy needs a full 40-char commit sha"; exit 2; }
  local target="$arg"

  if [[ -n "$(git status --porcelain --untracked-files=no)" ]]; then
    echo "refusing to deploy: server checkout has local edits to tracked files:"
    git status --short --untracked-files=no
    exit 1
  fi

  local prev; prev="$(git rev-parse HEAD)"
  git fetch -q origin main
  git cat-file -e "${target}^{commit}" 2>/dev/null || { echo "commit $target not found on origin"; exit 1; }
  git merge-base --is-ancestor "$target" origin/main || { echo "refusing: $target is not on origin/main"; exit 1; }

  # ---- key updates (from stdin) -------------------------------------------
  local ts; ts="$(date -u +%Y%m%dT%H%M%SZ)"
  local env_backup=".env.bak-deploy-$ts"
  cp -p .env "$env_backup"
  chmod 600 "$env_backup"

  updates="$(mktemp)"  # global so the EXIT trap can see it
  chmod 600 "$updates"
  trap 'rm -f "$updates"' EXIT
  if [[ ! -t 0 ]]; then cat > "$updates"; fi

  local changed_names=""
  if [[ -s "$updates" ]]; then
    changed_names="$(MANAGED_KEYS="$MANAGED_KEYS" python3 "${DEPLOY_LIB:-$APP_DIR/deploy}/apply_env_updates.py" "$updates" .env)"
  fi
  echo "keys updated: ${changed_names:-none}"

  # ---- code ----------------------------------------------------------------
  echo "code: ${prev:0:7} -> ${target:0:7}"
  git checkout -q main 2>/dev/null || git checkout -q -B main origin/main
  git reset -q --hard "$target"

  local reqs_changed=0
  if ! git diff --quiet "$prev" "$target" -- requirements.txt; then
    reqs_changed=1
    echo "requirements.txt changed; installing"
    .venv/bin/pip install -q -r requirements.txt
  fi

  # ---- restart + verify ------------------------------------------------------
  sudo -n systemctl restart "$SERVICE"
  if wait_healthy; then
    echo "healthy on ${target:0:7}"
    # keep the 10 newest deploy backups of .env
    ls -1t .env.bak-deploy-* 2>/dev/null | tail -n +11 | xargs -r rm -f
    exit 0
  fi

  echo "!! not healthy within ${HEALTH_TIMEOUT_S}s; recent logs:"
  sudo -n journalctl -u "$SERVICE" -n 40 --no-pager | sed -E 's/(sk-[A-Za-z0-9_-]{6})[A-Za-z0-9_-]+/\1…/g' || true

  echo "!! rolling back to ${prev:0:7} and previous .env"
  git reset -q --hard "$prev"
  cp -p "$env_backup" .env
  if (( reqs_changed )); then .venv/bin/pip install -q -r requirements.txt || true; fi
  sudo -n systemctl restart "$SERVICE"
  if wait_healthy; then
    echo "rollback healthy on ${prev:0:7}"
  else
    echo "!! ROLLBACK ALSO UNHEALTHY — needs a human: sudo journalctl -u $SERVICE"
  fi
  exit 1
}

main "$@"
exit $?
