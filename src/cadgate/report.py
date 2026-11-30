"""The Report: what the gate measured, what it decided, and what it refused to look at.

report.json is canonical. The stdout summary is the same facts, shortened for a terminal.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .checks import Check, gate_status
from .config import GateConfig
from .shapebuild import BuiltPart
from .spec import Spec, TIGHTENING_MEANS
from .views import RenderResult

# Every Report says it, whether or not a Preview was written: a Model must never cite one.
PREVIEW_NOTE = "A Preview is for looking at, never evidence. The gate did not use it."

# Every Verdict, mildest first.
VERDICT_ORDER = {"PASS": 0, "INCONCLUSIVE": 1, "FAIL": 2}
VERDICTS = frozenset(VERDICT_ORDER)


def build_report(
    spec: Spec,
    config: GateConfig,
    checks: list[Check],
    built: BuiltPart | None,
    renders: list[RenderResult],
    artifacts: dict[str, str | None],
    spec_error: Exception | None,
    preview_warning: str | None = None,
) -> dict[str, Any]:
    status = "FAIL" if spec_error is not None else gate_status(checks)

    report: dict[str, Any] = {
        "slug": spec.slug,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "gate": status,
        "exit_code": {"PASS": 0, "INCONCLUSIVE": 2, "FAIL": 1}[status],
        "spec": {
            "path": str(spec.path),
            "frozen": spec.frozen,
            "orientation": {"name": spec.orientation_name, "rotation_deg": list(spec.rotation_deg)},
            "dimensions": [
                {
                    "name": d.name,
                    "requested_mm": d.mm,
                    "source": d.source,
                }
                for d in sorted(spec.dimensions.values(), key=lambda d: d.name)
            ],
            "interface_exports": spec.interface_export,
            "interface_imports": [{"slug": s, "interface": i} for s, i in spec.interface_imports],
            "gate_overrides": spec.gate_overrides,
            "effective_rules": {
                "spec_tolerance_mm": spec.rules(config.rules).spec_tolerance_mm,
                "minimum_wall_mm": spec.rules(config.rules).minimum_wall_mm,
                "min_wall_method": config.rules.min_wall_method,
            },
        },
        "target": {
            "printer": config.target.printer,
            "build_envelope_mm": list(config.target.build_envelope_mm),
            "nozzle_diameter_mm": config.target.nozzle_diameter_mm,
            "material_assumption": config.target.material_assumption,
        },
        "measured": (
            None
            if built is None
            else {
                "size_mm": [_round(v) for v in built.size_mm],
                "solids": len(built.solids),
                "print_orientation_applied": built.rotation_applied,
            }
        ),
        "checks": [c.to_json() for c in checks],
        "renders": [r.to_json() for r in renders],
        "not_checked": config.not_checked,
        "artifacts": artifacts,
        "preview_note": PREVIEW_NOTE,
        "warnings": [],
    }
    if spec_error is not None:
        report["spec_error"] = f"{type(spec_error).__name__}: {spec_error}"
    unmeasurable = [note for check in checks for note in check.detail.get("declared_but_unmeasurable", [])]
    if unmeasurable:
        report["warnings"].append(
            "Spec Dimensions this gate cannot measure, declared but not checked: " + "; ".join(unmeasurable)
        )
    effective = report["spec"]["effective_rules"]
    for key, requested in sorted(spec.gate_overrides.items()):
        base = getattr(config.rules, key, None)
        if base is None:
            continue
        if abs(float(effective.get(key, base)) - requested) > 1e-9:
            means = TIGHTENING_MEANS.get(key, "a stricter number")
            report["warnings"].append(
                f"Spec [gate] {key} = {requested} ignored: tightening {key} means {means}; "
                f"a Part may only tighten the gate, effective value is {effective[key]}"
            )
    if built is not None and not built.rotation_applied:
        report["warnings"].append(
            "Print Orientation could not be applied by this build123d version; measurements are as authored"
        )
    rendered = [r for r in renders if r.status == "rendered"]
    skipped = [r for r in renders if r.status == "skipped"]
    if skipped:
        report["warnings"].append(
            f"{len(skipped)} Named View(s) not rendered: " + ", ".join(r.view for r in skipped)
        )
    if preview_warning is not None:
        report["warnings"].append(preview_warning)  # never evidence, so a warning and nothing more
    report["renders_available"] = len(rendered)
    return report


def _round(value: float, digits: int = 3) -> float:
    return round(float(value), digits)


def write_report(report: dict[str, Any], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2, sort_keys=False) + "\n")


def print_summary(report: dict[str, Any], report_path: Path) -> None:
    out = sys.stdout
    out.write(f"\n{report['slug']}  gate: {report['gate']}\n")
    out.write(
        f"  target: {report['target']['printer']}, envelope "
        f"{'x'.join(str(int(v)) for v in report['target']['build_envelope_mm'])}mm, "
        f"wall {report['spec']['effective_rules']['minimum_wall_mm']}mm "
        f"({report['target']['material_assumption']} assumed)\n"
    )
    if report.get("measured"):
        out.write(f"  measured size: {_fmt_xyz(report['measured']['size_mm'])}mm\n")
    if report.get("spec_error"):
        out.write(f"  Spec error: {report['spec_error']}\n")

    for check in report["checks"]:
        mark = {"PASS": "pass", "FAIL": "FAIL", "INCONCLUSIVE": "??  ", "NOT_CHECKED": "--  "}[check["status"]]
        approx = " (approximate)" if check.get("approximate") else ""
        out.write(f"  [{mark}] {check['name']}{approx}\n")
        detail = check.get("detail", {})
        for key in ("problems", "declared_but_unmeasurable"):
            for problem in detail.get(key, []):
                out.write(f"          - {problem}\n")
        for comparison in detail.get("comparisons", []):
            flag = "ok" if abs(comparison["delta_mm"]) <= comparison["tolerance_mm"] else "off"
            out.write(
                f"          {comparison['dimension']}: requested {comparison['requested_mm']}mm, "
                f"measured {comparison['measured_mm']}mm, delta {comparison['delta_mm']}mm [{flag}]"
                + (f" imported from {comparison['source']}" if comparison["source"] != "own" else "")
                + "\n"
            )
        if check["status"] == "INCONCLUSIVE" and "reason" in detail:
            out.write(f"          reason: {detail['reason']}\n")

    out.write(f"  renders: {report['renders_available']} of {len(report['renders'])} Named Views\n")
    for warning in report["warnings"]:
        out.write(f"  warning: {warning}\n")
    out.write("  not checked: " + "; ".join(report["not_checked"].values()) + "\n")
    out.write(f"  report: {report_path}\n")

    if report["gate"] == "PASS":
        out.write("  Print-ready by the gate. Not proof it prints well — that is Print Log's job.\n")
    elif report["gate"] == "INCONCLUSIVE":
        out.write("  The gate could not decide. That is not a pass.\n")


def _fmt_xyz(values: list[float]) -> str:
    return " x ".join(f"{v:g}" for v in values)
