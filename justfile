# Cad — the Part loop. `just` with no arguments lists these recipes.
#
# `just check <slug>` is the gate: exit 0 means Print-ready, and nothing else means it.
# `just print-file <slug>` is the only path to a Print File, and it is a human command.

default:
    @just --list --unsorted

sync: ## build or refresh .venv from uv.lock (first run downloads the OCP kernel wheel)
    uv sync

new slug: ## scaffold parts/<slug>/: brief.md, spec.toml, part.py, print-log.md
    uv run cadgate new {{slug}}

check slug: ## Regenerate + Check Gate + Named Views + Preview + Report (exit 0 = Print-ready)
    uv run cadgate check {{slug}}

check-all: ## the Check Gate across every Part in parts/
    uv run cadgate check --all

print-file slug: ## emit build/<slug>/<slug>.3mf — the Print File. Humans only.
    uv run cadgate print-file {{slug}}

print-file-force slug: ## the above, accepting a gate that did not pass. You are the human deciding.
    uv run cadgate print-file {{slug}} --force

stl slug: ## opt-in interop mesh. The Print File is the 3MF, not this.
    uv run cadgate stl {{slug}}

probe: ## print what this build123d version actually exposes (run this first)
    uv run cadgate probe

contact-sheet slug: ## the seven Named Views of a checked Part in one labelled image, for review
    uv run python scripts/contact-sheet.py {{slug}}

view: ## list every Part, then serve its Preview on localhost (never evidence; refresh by hand)
    uv run cadgate view

clean slug: ## delete build/<slug>/ — Derived Artifacts are disposable, Regenerate instead of editing
    uv run cadgate clean {{slug}}

gate-tests: ## the gate's own decision tests (temporary t-* Parts, removed afterwards)
    scripts/gate-tests.sh

lint base="origin/main": ## ruff; GLOSSARY.md's Avoid phrases (and a few distinctive words) in lines added since `base`; no `rm` of a recipe argument; the lint's tests
    ruff check src scripts
    uv run python scripts/glossary-lint.py --base {{base}}
    @scripts/recipe-lint.sh justfile
    scripts/lint-tests.sh

lint-staged: ## what the pre-commit hook runs: ruff on the staged content of src/ and scripts/ Python, the glossary lint on staged lines, the recipe check
    #!/usr/bin/env bash
    set -euo pipefail
    status=0
    # The staged content, not the working tree, and the same paths `just lint` and CI check.
    while IFS= read -r -d '' file; do
        git show ":$file" | ruff check --quiet --stdin-filename "$file" - || status=1
    done < <(git diff --cached --name-only --diff-filter=ACMR -z -- 'src/*.py' 'scripts/*.py')
    uv run python scripts/glossary-lint.py --staged || status=1
    git show :justfile > "${TMPDIR:-/tmp}/cad-staged-justfile" && scripts/recipe-lint.sh "${TMPDIR:-/tmp}/cad-staged-justfile" || status=1
    exit $status

hooks: ## run `just lint-staged` on every commit (sets this clone's core.hooksPath)
    git config core.hooksPath .githooks
