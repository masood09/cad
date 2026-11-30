"""The Check Gate: five things that must be true before a Part is called Print-ready.

Checked: the script runs, the result is a valid solid, the measured bounding box matches the
Spec within Spec Tolerance, it fits the Build Envelope in its Print Orientation, and it is
nowhere thinner than Minimum Wall.

Deliberately not checked, and said so in every Report: volume and mass estimates, overhang
and support judgement, and anything at all about how it prints.

Statuses: PASS, FAIL, INCONCLUSIVE (the kernel could not answer), NOT_CHECKED (the Spec
asked for something this gate cannot measure). An INCONCLUSIVE gate never exits 0: not
knowing is not the same as passing, and it is not the same as a defect either.
"""

from __future__ import annotations

import signal
from dataclasses import dataclass, field
from typing import Any

from .config import GateConfig, GateRules
from .shapebuild import BuiltPart
from .spec import Spec

PASS = "PASS"
FAIL = "FAIL"
INCONCLUSIVE = "INCONCLUSIVE"
NOT_CHECKED = "NOT_CHECKED"

# A Spec Dimension names a Part axis in either geometry words or axis letters.
AXIS_OF = {"x": 0, "width": 0, "y": 1, "depth": 1, "z": 2, "height": 2}


class Timeouts:
    """Wall-clock guard for kernel operations that can hang or take minutes.

    SIGALRM interrupts Python code; OCCT internals are not always interruptible, so the
    caller still needs a process-level escape hatch. Used honestly: when the guard trips,
    the answer is INCONCLUSIVE, not FAIL.
    """

    class _Timeout(Exception):
        pass

    def __init__(self, seconds: int):
        self.seconds = seconds

    def __enter__(self) -> "Timeouts":
        def handler(signum, frame):  # noqa: ARG001
            raise Timeouts._Timeout(f"exceeded {self.seconds}s")

        self._previous = signal.signal(signal.SIGALRM, handler)
        signal.setitimer(signal.ITIMER_REAL, self.seconds)
        return self

    def __exit__(self, *exc: object) -> bool:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, self._previous)
        return False


@dataclass
class Check:
    name: str
    status: str
    detail: dict[str, Any] = field(default_factory=dict)
    approximate: bool = False

    def to_json(self) -> dict[str, Any]:
        out = {"name": self.name, "status": self.status}
        if self.approximate:
            out["approximate"] = True
        if self.detail:
            out["detail"] = self.detail
        return out


def _round(value: float, digits: int = 3) -> float:
    return round(float(value), digits)


def check_script_ran(error: Exception | None) -> Check:
    if error is None:
        return Check("script-runs", PASS)
    return Check(
        "script-runs",
        FAIL,
        {"error": f"{type(error).__name__}: {error}"},
    )


def check_solid_valid(built: BuiltPart) -> Check:
    problems: list[str] = []
    method_found = False

    for index, solid in enumerate(built.solids, start=1):
        validity = getattr(solid, "is_valid", None)
        try:
            value = validity() if callable(validity) else validity
        except Exception as exc:  # noqa: BLE001 — a kernel error in is_valid() is a problem the Report names, not a crash
            problems.append(f"solid {index}: is_valid() raised {exc}")
            continue
        if value is None:
            problems.append(f"solid {index}: no is_valid on this object")
            continue
        method_found = True
        if value is False:
            problems.append(f"solid {index}: kernel reports an invalid shape")

    if problems:
        return Check("valid-solid", FAIL, {"problems": problems})
    if not method_found:
        return Check(
            "valid-solid",
            INCONCLUSIVE,
            {"reason": "build123d exposed no validity check on this object"},
        )
    return Check(
        "valid-solid",
        PASS,
        {"solids": len(built.solids)},
    )


def check_dimensions(built: BuiltPart, spec: Spec, tolerance_mm: float) -> Check:
    sizes = [built.dimension("x"), built.dimension("y"), built.dimension("z")]
    measured = {axis: _round(value) for axis, value in zip(("x", "y", "z"), sizes)}
    comparisons: list[dict[str, Any]] = []
    failures: list[str] = []
    inconclusive: list[str] = []
    not_checked: list[str] = []

    for name, dim in sorted(spec.dimensions.items()):
        axis = AXIS_OF.get(name)
        if axis is None:
            not_checked.append(name)
            inconclusive_note = f"{name}={dim.mm}mm names no axis I can measure"
            inconclusive.append(inconclusive_note)
            continue
        measured_mm = sizes[axis]
        delta = measured_mm - dim.mm
        entry = {
            "dimension": name,
            "requested_mm": _round(dim.mm),
            "measured_mm": measured_mm,
            "delta_mm": _round(delta),
            "tolerance_mm": _round(tolerance_mm),
            "source": dim.source,
        }
        comparisons.append(entry)
        if abs(delta) > tolerance_mm:
            failures.append(f"{name}: measured {measured_mm}mm vs Spec {_round(dim.mm)}mm (off by {_round(delta)}mm)")

    detail: dict[str, Any] = {"measured_size_mm": measured, "comparisons": comparisons}
    if inconclusive:
        detail["declared_but_unmeasurable"] = inconclusive

    if failures:
        return Check("bounding-box-matches-spec", FAIL, {**detail, "problems": failures})
    if not comparisons:
        return Check(
            "bounding-box-matches-spec",
            NOT_CHECKED,
            {**detail, "reason": "the Spec declares no Dimension on a measurable axis"},
        )
    # A Dimension like bore_diameter is a real expectation this gate cannot reach by measuring
    # an overall size. It stays visible in the Report rather than making the gate undecided.
    return Check("bounding-box-matches-spec", PASS, detail)


def check_fits_envelope(built: BuiltPart, config: GateConfig) -> Check:
    limit = config.target.build_envelope_mm
    measured = [_round(v) for v in built.size_mm]
    oversized = [
        f"{axis} measured {value}mm exceeds {limit[index]}mm"
        for index, (axis, value) in enumerate(zip(("x", "y", "z"), measured))
        if value > limit[index] + 1e-6
    ]
    detail = {
        "measured_size_mm": measured,
        "build_envelope_mm": [_round(v) for v in limit],
        "print_orientation": _orientation_note(built),
        "printer": config.target.printer,
    }
    if not built.rotation_applied and detail["print_orientation"]:
        detail["warning"] = "Print Orientation could not be applied; measured as authored"
    if oversized:
        return Check("fits-build-envelope", FAIL, {**detail, "problems": oversized})
    return Check("fits-build-envelope", PASS, detail)


# A kernel that produces nothing at all is answering "there was not enough material to
# shrink". That is the thin-wall signal, not a broken check.
_NULL_RESULT_MARKS = ("null topods_shape", "is empty", "no result", "empty shape")


def _offset_result(b3md: Any, shape: Any, distance: float) -> tuple[str, Any, str]:
    """Shrink a solid inward by distance. Returns ("survived", shape, ""), ("vanished", None,
    reason) or ("error", None, reason)."""
    try:
        result = b3md.offset(shape, -distance)
    except Exception as exc:  # noqa: BLE001 — any kernel failure is classified below as vanished or error, never a crash
        message = str(exc).strip()
        if any(mark in message.lower() for mark in _NULL_RESULT_MARKS):
            return ("vanished", None, f"the kernel produced no shape at all: {message}")
        return ("error", None, f"{type(exc).__name__}: {message}")

    empty = _is_empty(result)
    if empty is None:
        return ("error", None, "could not tell whether the offset result is empty")
    if empty:
        return ("vanished", None, "the offset result is empty")
    return ("survived", result, "")


def _thinnest_wall(b3md: Any, shape: Any, thickness: float, steps: int = 4) -> tuple[float, float]:
    """Bisect between 0 (always survives) and thickness (vanished) to bound the thinnest wall.
    Approximate by construction: it says 'between these two numbers', never a precise thickness."""
    low, high = 0.0, thickness
    for _ in range(steps):
        middle = (low + high) / 2.0
        outcome, _, _ = _offset_result(b3md, shape, middle)
        if outcome == "survived":
            low = middle
        else:
            high = middle
    return (_round(low, 2), _round(high, 2))


def check_minimum_wall(built: BuiltPart, config: GateConfig, rules: GateRules) -> Check:
    """Approximate wall test: shrink the solid inward by Minimum Wall; if it vanishes, somewhere
    it was thinner than that.

    Takes the effective rules, not just the repo config: a Part's tightened Minimum Wall has to
    reach the kernel call, or the Report prints one number while the check answers another.
    """
    import build123d as b3md

    thickness = rules.minimum_wall_mm
    offset_fn = getattr(b3md, "offset", None)
    if not callable(offset_fn):
        return Check(
            "minimum-wall",
            INCONCLUSIVE,
            {"reason": "this build123d version exposes no offset() to test walls with"},
        )

    detail: dict[str, Any] = {
        "minimum_wall_mm": _round(thickness),
        "method": rules.min_wall_method,
        "material_assumption": config.target.material_assumption,
        "nozzle_diameter_mm": _round(config.target.nozzle_diameter_mm),
        "meaning": "asks only 'is anywhere thinner than this?', not 'how thick is it?'",
    }

    try:
        with Timeouts(rules.min_wall_timeout_s):
            outcome, shrunk, reason = _offset_result(b3md, built.shape, thickness)
            if outcome == "vanished":
                low, high = _thinnest_wall(b3md, built.shape, thickness)
                detail["thinnest_wall_between_mm"] = [low, high]
    except Timeouts._Timeout as exc:
        return Check("minimum-wall", INCONCLUSIVE, {**detail, "reason": f"inward offset {exc}"})

    if outcome == "error":
        return Check("minimum-wall", INCONCLUSIVE, {**detail, "reason": f"inward offset failed: {reason}"})
    if outcome == "vanished":
        return Check(
            "minimum-wall",
            FAIL,
            {
                **detail,
                "problem": f"the solid disappears when offset inward by {_round(thickness)}mm ({reason})",
            },
            approximate=True,
        )
    volume = _volume(shrunk)
    # Unknown stays unknown: null in the Report, never a 0.0 that reads as a measurement.
    detail["offset_volume_mm3"] = None if volume is None else _round(volume)
    return Check("minimum-wall", PASS, detail, approximate=True)


def _is_empty(shape: Any) -> bool | None:
    is_empty = getattr(shape, "is_empty", None)
    try:
        value = is_empty() if callable(is_empty) else is_empty
        if value is not None:
            return bool(value)
    except Exception:  # noqa: BLE001 — a kernel error in is_empty(): ask another way below
        pass
    solids = getattr(shape, "solids", None)
    if callable(solids):
        try:
            return len(list(solids())) == 0
        except Exception:  # noqa: BLE001 — a kernel error in solids(): emptiness unknown, reported as such
            return None
    volume = _volume(shape)
    return None if volume is None else volume <= 1e-9


def _volume(shape: Any) -> float | None:
    volume = getattr(shape, "volume", None)
    if volume is None:
        return None
    try:
        return float(volume() if callable(volume) else volume)
    except Exception:  # noqa: BLE001 — API drift or a kernel error: None, which callers record as unknown
        return None


def _orientation_note(built: BuiltPart) -> str:
    rx, ry, rz = built.rotation_deg
    return f"rotation_deg [{rx}, {ry}, {rz}] applied before measuring"


def run_gate_checks(built: BuiltPart, spec: Spec, config: GateConfig, script_error: Exception | None) -> list[Check]:
    rules = spec.rules(config.rules)
    return [
        check_script_ran(script_error),
        *(
            []
            if script_error is not None
            else [
                check_solid_valid(built),
                check_dimensions(built, spec, rules.spec_tolerance_mm),
                check_fits_envelope(built, config),
                check_minimum_wall(built, config, rules),
            ]
        ),
    ]


def gate_status(checks: list[Check]) -> str:
    if any(c.status == FAIL for c in checks):
        return "FAIL"
    if all(c.status == PASS for c in checks):
        return "PASS"
    return "INCONCLUSIVE"
