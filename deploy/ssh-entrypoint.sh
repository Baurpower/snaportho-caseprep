#!/usr/bin/env bash
# Installed once on EC2 as /home/ubuntu/bin/caseprep-deploy and named in the
# GitHub Actions deploy key's authorized_keys `command=` option.
#
# It never changes: it always runs the deploy script *as committed on
# origin/main*, from a temp copy, so the deploy logic can evolve through PRs
# and `git reset` can't rewrite the script while it runs.
set -euo pipefail
cd /home/ubuntu/snaportho-caseprep
git fetch -q origin main
lib="$(mktemp -d)"
trap 'rm -rf "$lib"' EXIT
git show origin/main:deploy/remote-deploy.sh > "$lib/remote-deploy.sh"
git show origin/main:deploy/apply_env_updates.py > "$lib/apply_env_updates.py"
DEPLOY_LIB="$lib" bash "$lib/remote-deploy.sh"
