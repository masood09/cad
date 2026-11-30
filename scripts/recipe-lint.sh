#!/usr/bin/env bash
# A justfile recipe never passes its argument to `rm`: `just clean ../parts` once could have deleted
# every Part. Deletion goes through `cadgate`, which validates the Slug first. Exit 1 on a finding.
set -u
file="${1:-justfile}"
if grep -nE '^[[:space:]]+[^#]*\brm\b[^#]*\{\{' "$file"; then
  echo "$file: a recipe passes its argument to rm; delete through \`cadgate\`, which validates the Slug"
  exit 1
fi
