---
name: part-loop
description: Drive a build123d Part in this repo from a plain-language request to a gate-passing geometry and a Report. Use when asked to design, model, iterate on, review or fix a Part in ~/code/cad, or when a `just check` result needs interpreting.
---

# Part loop

The repo's vocabulary is in `../../GLOSSARY.md`. Use it: the LLM is the **Model**, the Python file
is a **Part script**, `parts/<slug>/spec.toml` is the **Spec**, `build/<slug>/` holds **Derived
Artifacts**. Never call geometry a "model".

Work through the phases in order. Do not skip the pause in phase 2.

## 1. Read first

- `GLOSSARY.md` — the terms.
- `gate.toml` — the machine's limits and the gate's numbers. Read it; do not assume 256 mm.
- `parts/<slug>/print-log.md` if the Part already exists, plus its `report.json` if one exists.
  Past print evidence outranks your geometric intuition.
- If `.venv/` does not exist yet, run `just sync` once.

## 2. Brief, then stop

Write `parts/<slug>/brief.md` (or update it): what the Part is for, what it must survive, every
number and why it exists, interfaces with other Parts, and what you are unsure about. Say your
assumptions plainly, especially **Print Orientation** — which way the Part sits on the plate is a
decision a human makes, not something geometry implies.

Present the Brief and wait for approval. Generate no geometry before a human approves it. This is
a hard pause: an unreviewed Brief means the numbers being checked are yours.

## 3. Spec and geometry

`just new <slug>` scaffolds both if they do not exist.

`spec.toml` holds the requested numbers under `[dimensions]` (`width` → X, `depth` → Y, `height`
→ Z), the `[orientation]`, any `[interface]` exports and `[[import]]` of another Slug's
**Dimension**, and `[gate]` overrides that may only tighten `spec_tolerance_mm` /
`minimum_wall_mm`.

`part.py` exposes `def model(dimensions) -> build123d.Shape` and uses those numbers rather than
literals. Prefer the builder mode (`with Part() as p: ... Box()/Cylinder()/extrude()`) or direct
operations; keep the script linear enough that a human can follow which Dimension feeds what.
Shell Parts (hollows) count: Minimum Wall applies to the shell, not just the outer solid.

## 4. Regenerate and check

```
just check <slug>
```

That regenerates `build/<slug>/` (Report + STEP + renders + the Preview mesh), runs the five
checks, and exits 0 only if all five pass. Read the stdout summary, then `build/<slug>/report.json`
for the full detail. Your evidence is the Report and the renders; the Preview (`<slug>.glb`, shown by
`just view`) is the human's to look at.

If it fails before the gate runs: `just probe` tells you what this build123d version exposes, and
`cadgate probe` output belongs in your report to the human when an API is missing.

## 5. Look at the renders

Read the PNGs in `build/<slug>/renders/` with your file-reading tool — actually look at them, they
are the point of the loop. They are line drawings: use them for silhouette, proportion, wall
placement, internal structure and whether the Part is obviously the thing the Brief described.
They cannot show surface quality or print behaviour; never claim they do.

If a view is missing, `report.json` says why (`status: "skipped"` with a reason) — report that
rather than reviewing the remaining views as if the set were complete.

## 6. Iterate, then escalate

Fix geometry, re-run `just check <slug>`. Three Iterations maximum. After three, stop and present:
the last Report, all renders, what you tried, and what you would change in the Spec — as a proposal
for the human to approve, never as an edit you made. If the Spec is Frozen (has Print Log entries),
the geometry is what is wrong.

If the gate is INCONCLUSIVE, say which check could not be decided and why. An INCONCLUSIVE gate is
not a pass and not a defect.

## 7. Hand off

When the gate passes, tell the human it is ready for `just print-file <slug>` — a command you do
not run. Remind them to add one line to `print-log.md` after the print: date, revision, material,
orientation, result, what changes next. That line is what makes "Print-ready" mean something.

## Never, in any phase

`just print-file`, `just print-file-force`, `cadgate print-file` in any form; editing
`spec.toml` of an existing Part; editing `gate.toml`; editing or hand-writing anything under
`build/`; reporting a gate you did not run.
