# cad

CAD as code, for parts that go straight into a Bambu Lab P2S.

A **Model** (an LLM, usually Pi) writes parametric build123d scripts. Each **Part** is a Python
file plus a human-owned **Spec** of the numbers it must hit. A **Check Gate** measures the
geometry against that Spec, renders seven **Named Views**, and only then is the Part called
**Print-ready**. Slicing and printing stay manual: the repo produces a **Print File** (3MF), never
a print job.

`GLOSSARY.md` defines every term used here and in the code. `AGENTS.md` tells a Model what it may
and may not do. `docs/adr/` records why the setup is the way it is.

## The loop

1. The Model writes a **Brief** (`brief.md`): what the Part is for, its numbers and why.
2. **You review and approve it.** No geometry is generated before that.
3. The Model writes `spec.toml` (the numbers) and `part.py` (the geometry from those numbers).
4. `just check <slug>` runs the gate and Regenerates `build/<slug>/`: Report, STEP, seven PNGs.
5. You look at the renders and the Report. The Model iterates, at most three times, then escalates
   with a proposed Spec change rather than an applied one.
6. When the gate passes you run `just print-file <slug>`, slice the 3MF in Bambu Studio, print it,
   and write one line in `parts/<slug>/print-log.md`. That line is the only print evidence in the
   repo, and it makes the Spec Frozen.

## Commands

```
just sync                 # build .venv from uv.lock (first run fetches the OCP kernel wheel)
just new <slug>           # scaffold parts/<slug>/ — brief first, geometry last
just check <slug>         # the gate: Report + STEP + 7 Named Views. exit 0 = Print-ready
just check-all            # every Part in parts/
just print-file <slug>    # the Print File (3MF). Yours to run, not the Model's
just stl <slug>           # opt-in STL for a non-Bambu slicer
just view                 # every Part's Verdict + its shaded Preview on a plate grid, on localhost. Never evidence
just probe                # what this build123d build actually exposes
just lint                 # ruff, the glossary lint, the recipe check + their tests (CI runs it with just gate-tests)
just lint-staged          # the same checks on what is staged, as the pre-commit hook runs them
just hooks                # run `just lint-staged` on every commit in this clone
just clean <slug>         # throw away build/<slug>/ — Regenerate instead of editing it
```

Gate exit codes: **0 PASS**, **1 FAIL**, **2 INCONCLUSIVE** (something could not be decided — not
a pass, not a defect), **3** nothing to do.

## What the gate checks

| Check | Question |
|---|---|
| `script-runs` | Does the Part script build anything at all? |
| `valid-solid` | Is the result a valid, closed solid? |
| `bounding-box-matches-spec` | Do `width`/`depth`/`height` land within `spec_tolerance_mm`, in the declared Print Orientation? |
| `fits-build-envelope` | Does it fit 256 × 256 × 256 mm in that orientation? |
| `minimum-wall` | Approximately: does the solid survive being offset inward by 1.2 mm? |

What it deliberately does **not** check, and says so in every Report: volume and mass, overhangs
and supports, and whether the thing actually prints well. Those gaps are yours — the last one is
what `print-log.md` is for.

## Layout

```
parts/<slug>/brief.md        intent, written by the Model, approved by you
parts/<slug>/spec.toml       the numbers. Yours to change; the Model may only propose
parts/<slug>/part.py         the Part. build123d; the script is the Part
parts/<slug>/print-log.md    one line per real print. Only you write it
build/<slug>/                Derived Artifacts: report.json, renders/, <slug>.step, .3mf, .glb (Preview)
build/parts.json             the Part listing the Preview page reads; every check and clean rewrites it
build/*.html, *.js           the Preview page itself, copied there by `just view`
src/cadgate/preview_page/    the Preview page's source, and three.js 0.170.0 vendored under _vendor/
gate.toml                    Build Envelope, nozzle, tolerances, the Named View set
docs/adr/                    why: wheels not Nix, printer-as-constraint, Specs are human-owned, vector renders
```

## First run

```
direnv allow      # enter the dev shell: Python 3.13, uv, librsvg, just
just sync         # resolves 60-odd packages; cadquery-ocp-novtk is a ~100MB wheel
just check demo-plate
```

`parts/demo-plate/` exists as a working reference: a 40 × 12 × 20 mm plate that passes the gate and
produces all seven views.

## Known soft spots

- **Renders are line drawings.** Vector B-rep projections rasterised by librsvg — no shading. They
  show silhouette, proportion and internal structure. Whether they are enough for vision review is
  the thing to test first: put a known defect in a Part and see whether the Model catches it from
  the images alone. If it cannot, ADR-0004 gets superseded and a shaded view is added.
- **Minimum Wall is approximate.** The inward-offset test answers only "is anywhere thinner than
  this?". On awkward geometry it can report INCONCLUSIVE; the Report then carries a bracketed
  estimate from bisection rather than a fake number.
- **The environment is pinned by `uv.lock`, not by Nix.** The kernel is a PyPI manylinux wheel; Nix
  only supplies the runtime it needs to load (ADR-0001).
