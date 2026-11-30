# AGENTS.md

## Agent skills

### Issue tracker

Issues and specs live in GitHub Issues on `masood09/cad`, via the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

Default vocabulary: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: `GLOSSARY.md` at the repo root plus `docs/adr/`. See `docs/agents/domain.md`.

## Checks

`just lint` (ruff, the glossary lint, the recipe check and their tests) and `just gate-tests` are the guardrails, run by CI
on every pull request and on main; `just hooks` runs `just lint-staged` on each commit. Reviewing a
diff: `CODING_STANDARDS.md`.

## The Part loop

A **Part** is `parts/<slug>/{part.py, spec.toml, brief.md, print-log.md}`. The Python script is
the Part; STEP, STL, 3MF, PNG and the GLB **Preview** mesh are **Derived Artifacts** in `build/`,
gitignored and regenerable. `GLOSSARY.md` is the vocabulary — read it before writing about any of
this, and use **Model** for the LLM (never for geometry: that is a **Part script**).

Load `part-loop` (`.agents/skills/part-loop/SKILL.md`) before generating geometry.

### Hard rules

1. **No Regenerate before Brief Review.** Write `brief.md`, get a human's approval, then write
   `spec.toml` and `part.py`. This is a hard pause, not a suggestion.
2. `just check <slug>` is the gate. Its exit code is the only definition of **Print-ready**: 0
   PASS, 1 FAIL, 2 INCONCLUSIVE. Never report success without exit 0. Never describe an
   INCONCLUSIVE gate as a pass.
3. **The Spec belongs to the human.** You may write a `spec.toml` from scratch, and rewrite one
   freely before the Part has a Print Log entry. After that it is a **Frozen Spec** and its numbers
   are theirs alone: report a mismatch with the measured evidence and propose a diff. The same rule
   applies mid-loop — a Spec number changes because a human said so, not because a check failed, and
   you say which it is. Never edit `gate.toml` or anything under `build/`; expect `[gate]` overrides
   to appear as a warning in every Report.
4. Three **Iterations**, then stop: present the Report, all seven **Named View** renders, and what
   you would change.
5. Never run `just print-file`, and never run `cadgate print-file` either, with or without
   `--force`. Emitting a Print File is the human's decision, not a step in the loop.
6. Read `parts/<slug>/print-log.md` before starting an Iteration. It is the only evidence from the
   printer rather than from the kernel.
7. The Report names what the gate did not check (volume and mass, overhangs and supports, print
   outcome). Do not fill those gaps with guesses, and do not claim the gate checked them.
