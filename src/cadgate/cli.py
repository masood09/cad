"""cadgate — the command line of the Check Gate.

    cadgate check <slug>            regenerate + gate + renders + Preview + report   (exit 0 = Print-ready)
    cadgate check --all             the gate across every Part
    cadgate print-file <slug>       emit the 3MF Print File, only if the gate passed
    cadgate stl <slug>              opt-in interop mesh
    cadgate new <slug>              scaffold brief + spec + Part script + Print Log
    cadgate probe                   what this build123d version actually exposes
    cadgate view [--no-serve]       list every Part, then serve the Preview page on localhost
    cadgate clean <slug>            delete build/<slug>/ and update the Preview page's listing

Exit codes: 0 gate PASS, 1 gate FAIL, 2 gate INCONCLUSIVE, 3 nothing to do (bad slug, no such Part).
"""

from __future__ import annotations

import argparse
import copy
import shutil
import sys
from pathlib import Path

from .checks import run_gate_checks
from .config import GateConfig, load_gate_config
from .exports import ExportError, export_3mf, export_preview, export_stl, export_step
from .paths import (
    all_slugs,
    build_dir,
    part_dir,
    preview_path,
    print_log_path,
    renders_dir,
    report_path,
    valid_slug,
)
from .report import build_report, print_summary, write_report
from .shapebuild import BuiltPart, PartScriptError, load_part
from .spec import Spec, SpecError, load_spec
from .view import serve, write_listing, write_site
from .views import RenderResult, render_views

EXIT_PASS, EXIT_FAIL, EXIT_INCONCLUSIVE, EXIT_USAGE = 0, 1, 2, 3


# --- the Preview: for looking at, never evidence. Nothing here may move a Verdict or an exit code. ---


def _discard_preview(slug: str) -> Path:
    """Delete this Part's last Preview mesh before the run: a Preview never outlives the run that made it."""
    preview = preview_path(slug)
    if preview.is_file():
        preview.unlink()
    return preview


def _export_preview(built: BuiltPart, preview: Path) -> tuple[str | None, str | None]:
    """The Preview artifact path and, if the export failed, the Report warning that says so.

    Exported from a copy: build123d's export_gltf turns the shape it is given Y-up and strips its
    triangulation while it works, and the gate's shape must stay as measured.
    """
    try:
        return str(export_preview(copy.deepcopy(built.shape), preview)), None
    except Exception as exc:  # noqa: BLE001 — a Preview is never evidence, so it never fails a check
        return None, (
            f"Preview mesh not written ({type(exc).__name__}: {exc}). "
            f"The Preview is never evidence; the Verdict does not depend on it"
        )


def _refresh_listing(config: GateConfig) -> None:
    """Rewrite the Preview page's Part listing, so a hand refresh never pairs a new mesh with an old
    Verdict. It is never evidence, so no failure here reaches the exit code."""
    try:
        write_listing(config)
    except Exception as exc:  # noqa: BLE001 — see above
        print(f"note: Part listing for the Preview page not written ({type(exc).__name__}: {exc})", file=sys.stderr)


def gate_one(slug: str, config: GateConfig) -> int:
    slug = valid_slug(slug)
    if not part_dir(slug).exists():
        print(f"no Part named {slug!r} in parts/. Known: {', '.join(all_slugs()) or '(none)'}", file=sys.stderr)
        return EXIT_USAGE

    preview = _discard_preview(slug)

    spec_error: Exception | None = None
    spec: Spec | None = None
    try:
        spec = load_spec(slug)
    except SpecError as exc:
        spec_error = exc

    built: BuiltPart | None = None
    script_error: Exception | None = None
    if spec is not None:
        try:
            built = load_part(slug, spec)
        except (PartScriptError, ImportError) as exc:
            script_error = exc

    checks = run_gate_checks(built, spec, config, script_error) if spec is not None else []
    renders: list[RenderResult] = []
    if built is not None:
        renders = render_views(built.shape, config, renders_dir(slug))

    artifacts: dict[str, str | None] = {"stl": None, "3mf": None}
    if built is not None:
        try:
            step_path = export_step(built.shape, build_dir(slug) / f"{slug}.step")
            artifacts["step"] = str(step_path)
        except ExportError as exc:
            artifacts["step"] = None
            print(f"note: {exc}", file=sys.stderr)
    else:
        artifacts["step"] = None

    artifacts["preview"], preview_warning = _export_preview(built, preview) if built is not None else (None, None)

    if spec is None:
        # A Spec that cannot be read is itself a gate failure: no expectations, no check.
        spec_placeholder = Spec(
            slug=slug,
            dimensions={},
            orientation_name="upright",
            rotation_deg=(0.0, 0.0, 0.0),
            interface_export={},
            interface_imports=[],
            gate_overrides={},
            path=part_dir(slug) / "spec.toml",
            frozen=False,
        )
        report = build_report(spec_placeholder, config, checks, built, renders, artifacts, spec_error)
    else:
        report = build_report(spec, config, checks, built, renders, artifacts, spec_error)

    if preview_warning is not None:
        report["warnings"].append(preview_warning)

    report_file = report_path(slug)
    write_report(report, report_file)
    print_summary(report, report_file)
    _refresh_listing(config)

    if spec is not None and spec.frozen and report["gate"] != "PASS":
        print(
            f"note: {slug} is a Frozen Spec — it has real print evidence behind it. If the gate now "
            f"fails, the geometry is wrong, not the numbers.",
            file=sys.stderr,
        )

    return report["exit_code"]


def cmd_check(args: argparse.Namespace, config: GateConfig) -> int:
    if args.all:
        slugs = all_slugs()
        if not slugs:
            print("no Parts found in parts/", file=sys.stderr)
            return EXIT_USAGE
        worst = EXIT_PASS
        for slug in slugs:
            code = gate_one(slug, config)
            worst = max(worst, code) if code != EXIT_USAGE else worst
        print(f"\ncheck-all: {len(slugs)} Part(s), worst result: {['PASS', 'FAIL', 'INCONCLUSIVE', 'USAGE'][worst]}")
        return worst

    if not args.slug:
        print("cadgate check needs a slug or --all", file=sys.stderr)
        return EXIT_USAGE
    return gate_one(args.slug, config)


def cmd_print_file(args: argparse.Namespace, config: GateConfig) -> int:
    slug = valid_slug(args.slug)
    code = gate_one(slug, config)
    if code != EXIT_PASS and not args.force:
        print(
            f"refusing to emit a Print File for {slug}: the gate did not pass "
            f"({'PASS' if code == 0 else 'FAIL' if code == 1 else 'INCONCLUSIVE'}). "
            f"Fix the geometry, or pass --force if you are the human deciding that anyway.",
            file=sys.stderr,
        )
        return code

    built = load_part(slug, load_spec(slug))
    path = export_3mf(built.shape, build_dir(slug) / f"{slug}.3mf")
    print(f"Print File: {path}")
    print("Slice it yourself. This repo has no connection to the printer, and never will.")
    return EXIT_PASS


def cmd_stl(args: argparse.Namespace, config: GateConfig) -> int:
    slug = valid_slug(args.slug)
    built = load_part(slug, load_spec(slug))
    path = export_stl(built.shape, build_dir(slug) / f"{slug}.stl")
    print(f"interop mesh: {path}")
    return EXIT_PASS


def cmd_new(args: argparse.Namespace, config: GateConfig) -> int:
    slug = valid_slug(args.slug)
    target = part_dir(slug)
    if target.exists():
        print(f"parts/{slug} already exists", file=sys.stderr)
        return EXIT_USAGE
    target.mkdir(parents=True)
    (target / "brief.md").write_text(_BRIEF_TEMPLATE.format(slug=slug))
    (target / "spec.toml").write_text(_SPEC_TEMPLATE.format(slug=slug))
    (target / "part.py").write_text(_PART_TEMPLATE.format(slug=slug))
    (target / "print-log.md").write_text(_PRINT_LOG_TEMPLATE.format(slug=slug))
    print(f"created parts/{slug}/ — brief.md, spec.toml, part.py, print-log.md")
    print("Next: fill in brief.md and get the Brief reviewed. No gate runs before that approval.")
    return EXIT_PASS


def cmd_clean(args: argparse.Namespace, config: GateConfig) -> int:
    # The Slug was validated in main(), so this can only ever be a directory directly under build/.
    target = build_dir(args.slug)
    shutil.rmtree(target, ignore_errors=True)
    _refresh_listing(config)
    print(f"removed {target}. Regenerate with `just check {args.slug}`")
    return EXIT_PASS


def cmd_view(args: argparse.Namespace, config: GateConfig) -> int:
    listing = write_site(config)
    print(f"Part listing: {listing}")
    if not args.no_serve:
        serve(args.port)
    return EXIT_PASS


def cmd_probe(args: argparse.Namespace) -> int:  # noqa: ARG001
    import importlib.metadata

    import build123d as b3md

    print(f"build123d {importlib.metadata.version('build123d')}")
    print(f"python {sys.version.split()[0]}")

    from build123d import Box

    probe_shape = Box(10, 10, 10)

    names = [
        "project_to_viewport",
        "ExportSVG",
        "Compound",
        "offset",
        "rotated",
        "intersection",
        "Pos",
        "export_step",
        "export_stl",
        "save_3mf",
        "export_3mf",
    ]
    for name in names:
        print(f"  build123d.{name}: {'yes' if hasattr(b3md, name) else 'NO'}")
    for name in ["is_valid", "solids", "bounding_box", "volume", "faces", "project_to_viewport", "export_step", "export_stl", "save_3mf"]:
        attr = getattr(probe_shape, name, None)
        print(f"  Shape.{name}: {'yes' if attr is not None else 'NO'}")
    box = probe_shape.bounding_box()
    print(f"  BoundingBox attrs: {[a for a in ('min', 'max', 'center', 'size', 'diagonal') if hasattr(box, a)]}")
    print(f"  bounding_box().size = {tuple(box.size) if hasattr(box, 'size') else 'n/a'}")
    print(f"  rsvg-convert: {'yes' if shutil.which('rsvg-convert') else 'NO (renders will be SVG only)'}")
    return EXIT_PASS


_BRIEF_TEMPLATE = """# Brief — {slug}

Status: NEEDS REVIEW — do not generate geometry until a human approves this.

## What it is
One paragraph: what this Part is for and where it sits.

## What it must survive
Load, force, handling, fit. What breaks it, and how much margin is enough.

## The numbers, and why each one exists
| Dimension | mm | Why |
|---|---|---|
| width | 40 | |

## Interfaces with other Parts
Which faces, bores or slots must match another Part, and which Slug owns that number.

## Risks and open questions for the human
Print Orientation is a decision, not an inference. Say what you assumed and what you are
unsure of.
"""

_SPEC_TEMPLATE = """# Spec — {slug}. The requested numbers. A Model may write this file, may propose changes to
# it, and may not apply them once it carries Print Log evidence.

slug = "{slug}"

[orientation]
# Print Orientation: which way the Part sits on the build plate. The gate measures the
# bounding box and Minimum Wall after this rotation; +Z is the plate normal.
name = "upright"   # upright | on-back | on-front | on-left-side | on-right-side | flat-rotated | custom
# rotation_deg = [0, 0, 0]   # required only for name = "custom"

[dimensions]
# width -> X, depth -> Y, height -> Z: the gate can measure these. Any other name is recorded
# but not measurable. Fill these in from the approved Brief, each with a comment saying why the
# number exists. Until at least one is set, the gate cannot pass.
# width = 40.0   # clears the 38mm connector it plugs into
# bore_diameter = 8.1   # declared, but this gate cannot measure a bore

# Export numbers so another Part may import them as an Interface (one-way, no cycles):
# [interface]
# bore_diameter = 8.0

# Import an Interface from another Slug:
# [[import]]
# slug = "other-part"
# interface = "bore_diameter"
# as = "bore_diameter"

# Tighten the gate for this Part only. Looser values are rejected:
# [gate]
# spec_tolerance_mm = 0.1
# minimum_wall_mm = 1.6
"""

_PART_TEMPLATE = """\"\"\"Part script for {slug}.

The geometry. Numbers arrive from spec.toml as `dimensions` (width -> X, depth -> Y,
height -> Z, plus any imported Interface Dimension).

`just check {slug}` is the only judge. Its exit code is the definition of Print-ready.
\"\"\"

# from build123d import Box, Cylinder, Pos, Rot, extrude   # import what you actually use


def model(dimensions):
    \"\"\"Return one build123d Shape, built from the Spec's numbers rather than literals.\"\"\"
    raise NotImplementedError(
        "No geometry yet. Write brief.md, get the Brief approved, fill in spec.toml, then build here."
    )
"""

_PRINT_LOG_TEMPLATE = """# Print Log — {slug}

One line per real print. The Model reads this file and never writes it. It is the only place
this repo holds evidence from the printer rather than from the kernel.

Format: `date | Part revision | material | orientation | result | what changes next`

"""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cadgate", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="run the Check Gate for one Part, or all of them")
    check.add_argument("slug", nargs="?")
    check.add_argument("--all", action="store_true", help="every Part in parts/")

    print_file = sub.add_parser("print-file", help="emit the 3MF Print File (human-only command)")
    print_file.add_argument("slug")
    print_file.add_argument("--force", action="store_true", help="emit even if the gate did not pass")

    stl = sub.add_parser("stl", help="emit an interop STL (not the Print File)")
    stl.add_argument("slug")

    new = sub.add_parser("new", help="scaffold brief.md, spec.toml, part.py and print-log.md")
    new.add_argument("slug")

    sub.add_parser("probe", help="report what this build123d version exposes")

    clean = sub.add_parser("clean", help="delete build/<slug>/ and update the Preview page's listing")
    clean.add_argument("slug")

    view = sub.add_parser("view", help="list every Part and serve its Preview page (never evidence)")
    view.add_argument("--no-serve", action="store_true", help="write the listing and exit")
    view.add_argument("--port", type=int, default=8765, help="localhost port (default 8765)")

    args = parser.parse_args(argv)

    if getattr(args, "slug", None) is not None:
        try:
            args.slug = valid_slug(args.slug)
        except ValueError as exc:
            print(f"cadgate: {exc}", file=sys.stderr)
            return EXIT_USAGE

    try:
        config = load_gate_config()
    except FileNotFoundError:
        print("no gate.toml at the repo root — the gate has no numbers", file=sys.stderr)
        return EXIT_USAGE

    if args.command == "check":
        return cmd_check(args, config)
    if args.command == "print-file":
        return cmd_print_file(args, config)
    if args.command == "stl":
        return cmd_stl(args, config)
    if args.command == "new":
        return cmd_new(args, config)
    if args.command == "view":
        return cmd_view(args, config)
    if args.command == "clean":
        return cmd_clean(args, config)
    if args.command == "probe":
        return cmd_probe(args)
    return EXIT_USAGE


if __name__ == "__main__":
    sys.exit(main())
