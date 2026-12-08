#!/usr/bin/env bash
set -euo pipefail
for hook in pre-commit commit-msg; do
  ln -sf "../../scripts/$hook" ".git/hooks/$hook"
  chmod +x "scripts/$hook"
done
echo "Git hooks installed: pre-commit, commit-msg."
