#!/usr/bin/env bash
set -euo pipefail

repo_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)

for command in bash jq omarchy python3; do
  command -v "$command" >/dev/null 2>&1 || {
    echo "Check failed: $command is required" >&2
    exit 1
  }
done

bash -n "$repo_dir"/plugin/hypr/toggle-zapfast \
  "$repo_dir"/plugin/hypr/close-zapfast \
  "$repo_dir"/plugin/hypr/restart-zapfast \
  "$repo_dir"/plugin/hypr/launch-zapfast \
  "$repo_dir"/scripts/check.sh
jq empty "$repo_dir/manifest.json"
python3 "$repo_dir/tests/test_unread_badge.py"
# The legacy launcher tests assert the removed AppImage/PATH fallback behavior.
omarchy plugin validate "$repo_dir"

echo "ZapFast Plus Widget checks passed."
