#!/usr/bin/env bash
# `just lint`'s checks on what is staged, for the pre-commit hook: ruff on the staged content of
# src/ and scripts/ Python (the paths CI checks), the glossary lint on staged lines, and the recipe
# check on the staged justfile. Every check runs; exit 1 if any failed.
set -uo pipefail
cd "$(git rev-parse --show-toplevel)"
status=0
while IFS= read -r -d '' file; do
  git show ":$file" | ruff check --quiet --stdin-filename "$file" - || status=1
done < <(git diff --cached --name-only --diff-filter=ACMR -z -- 'src/*.py' 'scripts/*.py')
uv run python scripts/glossary-lint.py --staged || status=1
if git cat-file -e :justfile 2>/dev/null; then
  staged_justfile=$(mktemp)
  git show :justfile > "$staged_justfile"
  scripts/recipe-lint.sh "$staged_justfile" || status=1
  rm -f "$staged_justfile"
fi
exit $status
