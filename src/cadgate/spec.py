"""Spec: a Part's requested numbers. The only source of expectations for the gate.

Specs are load-bearing. A check that took its expectations from the geometry it is checking
would not be a check, so numbers arrive here — either written directly, or imported as an
Interface from another Part's Slug.

Ownership (docs/adr/0003): a Model may write a new Spec and may propose changes to one, but
may not apply them. Once a Spec has a Print Log entry it is a Frozen Spec — the numbers
carry evidence from the printer that no Model has.
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .config import GateRules
from .paths import all_slugs, print_log_path, spec_path, valid_slug

# Rotations that position a Part for printing, as [x, y, z] degrees about the Part's own
# axes, applied before measuring, checking and rendering. The result's +Z is the build
# plate normal.
ORIENTATIONS: dict[str, tuple[float, float, float]] = {
    "upright": (0.0, 0.0, 0.0),
    "on-back": (90.0, 0.0, 0.0),
    "on-front": (-90.0, 0.0, 0.0),
    "on-left-side": (0.0, -90.0, 0.0),
    "on-right-side": (0.0, 90.0, 0.0),
    "flat-rotated": (0.0, 0.0, 90.0),
    "custom": None,  # requires [orientation].rotation_deg
}

# gate.toml keys a Part may override, and only downward.
# "Downward" is about the gate's strictness, not the number's direction: Minimum Wall may only be
# required *deeper* (a larger number is the stricter question), Spec Tolerance may only be tighter
# (a smaller number). See TIGHTEN Direction below.
TIGHTENABLE = ("spec_tolerance_mm", "minimum_wall_mm")

# For each overridable rule, the comparison that keeps an override at least as strict as the
# repo default: min() keeps tolerance small, max() keeps Minimum Wall deep.
TIGHTEN = {"spec_tolerance_mm": min, "minimum_wall_mm": max}

# What "tighter" means for each rule, in words, so a Report can say which way a rejected override
# went wrong rather than just "lower".
TIGHTENING_MEANS = {"spec_tolerance_mm": "a smaller Spec Tolerance", "minimum_wall_mm": "a deeper Minimum Wall"}


class SpecError(Exception):
    pass


@dataclass(frozen=True)
class Dimension:
    name: str
    mm: float
    # "own" | "interface" — where the number came from, shown in the Report so an imported
    # expectation is visible rather than mysterious.
    source: str


@dataclass(frozen=True)
class Spec:
    slug: str
    dimensions: dict[str, Dimension]
    orientation_name: str
    rotation_deg: tuple[float, float, float]
    interface_export: dict[str, float]
    interface_imports: list[tuple[str, str]]
    gate_overrides: dict[str, float]
    path: Path
    frozen: bool
    raw: dict = field(default_factory=dict, repr=False)

    def rules(self, base: GateRules) -> GateRules:
        """Per-Part overrides may tighten the gate, never loosen it.

        Tightening means stricter, which points opposite ways for the two rules: Spec Tolerance
        gets tighter going down, Minimum Wall gets tighter going up. min() for one, max() for the
        other, taken from TIGHTEN so the direction is stated once rather than guessed per call.
        """
        tolerance = TIGHTEN["spec_tolerance_mm"](
            base.spec_tolerance_mm, self.gate_overrides.get("spec_tolerance_mm", base.spec_tolerance_mm)
        )
        wall = TIGHTEN["minimum_wall_mm"](
            base.minimum_wall_mm, self.gate_overrides.get("minimum_wall_mm", base.minimum_wall_mm)
        )
        return GateRules(
            spec_tolerance_mm=tolerance,
            minimum_wall_mm=wall,
            min_wall_method=base.min_wall_method,
            min_wall_timeout_s=base.min_wall_timeout_s,
        )


def _read(slug: str) -> dict:
    path = spec_path(slug)
    if not path.exists():
        raise SpecError(f"no Spec at {path}")
    try:
        return tomllib.loads(path.read_text())
    except tomllib.TOMLDecodeError as exc:
        # An unreadable Spec is a gate FAIL with a Report, never a crash that leaves the last one standing.
        raise SpecError(f"{path} is not valid TOML: {exc}") from exc


# A Print Log entry starts with an ISO date. Anything else in the file — headings, the format
# reminder a template leaves behind — is not evidence, and must not make a Spec Frozen.
_LOG_ENTRY = re.compile(r"^\d{4}-\d{2}-\d{2}\b")


def is_frozen(slug: str) -> bool:
    """A Spec with real print evidence behind it: only a human may change the numbers."""
    log = print_log_path(slug)
    if not log.exists():
        return False
    return any(_LOG_ENTRY.match(line.strip()) for line in log.read_text().splitlines())


def load_spec(slug: str, _resolving: tuple[str, ...] = ()) -> Spec:
    slug = valid_slug(slug)
    if slug in _resolving:
        chain = " -> ".join(_resolving + (slug,))
        raise SpecError(f"Interface cycle: {chain}. Interface imports are one-way.")

    raw = _read(slug)

    orientation_raw = raw.get("orientation", {})
    name = str(orientation_raw.get("name", "upright"))
    rotation = orientation_raw.get("rotation_deg")
    if rotation is None:
        known = ORIENTATIONS.get(name, "upright")
        if known is None:
            raise SpecError(
                f"{slug}: orientation {name!r} needs an explicit rotation_deg "
                f"(known: {', '.join(sorted(k for k, v in ORIENTATIONS.items() if v is not None))}, custom)"
            )
        rotation = known
    rotation_deg = tuple(float(v) for v in rotation)
    if len(rotation_deg) != 3:
        raise SpecError(f"{slug}: orientation.rotation_deg must be three numbers [x, y, z]")

    dims: dict[str, Dimension] = {}
    for key, value in (raw.get("dimensions") or {}).items():
        dims[str(key)] = Dimension(str(key), float(value), "own")

    interface_export = {str(k): float(v) for k, v in (raw.get("interface") or {}).items()}

    imports: list[tuple[str, str]] = []
    for entry in (raw.get("import") or []):
        if not isinstance(entry, dict) or "slug" not in entry or "interface" not in entry:
            raise SpecError(f"{slug}: [import] entries need slug = \"...\" and interface = \"...\"")
        other_slug = valid_slug(str(entry["slug"]))
        wanted = str(entry["interface"])
        as_name = str(entry.get("as", wanted))
        imports.append((other_slug, wanted))

        other = load_spec(other_slug, _resolving + (slug,))
        if wanted not in other.interface_export:
            available = ", ".join(sorted(other.interface_export)) or "(none exported)"
            raise SpecError(
                f"{slug}: Interface {wanted!r} is not exported by {other_slug} — it exports {available}"
            )
        dims[as_name] = Dimension(as_name, other.interface_export[wanted], f"{other_slug}:{wanted}")

    overrides_raw = raw.get("gate") or {}
    gate_overrides: dict[str, float] = {}
    for key, value in overrides_raw.items():
        if str(key) not in TIGHTENABLE:
            raise SpecError(f"{slug}: [gate] may only override {', '.join(TIGHTENABLE)} (tighten), not {key!r}")
        gate_overrides[str(key)] = float(value)

    return Spec(
        slug=slug,
        dimensions=dims,
        orientation_name=name,
        rotation_deg=rotation_deg,  # type: ignore[arg-type]
        interface_export=interface_export,
        interface_imports=imports,
        gate_overrides=gate_overrides,
        path=spec_path(slug),
        frozen=is_frozen(slug),
        raw=raw,
    )


def slug_suggest(prefix: str) -> str | None:
    matches = [s for s in all_slugs() if s.startswith(prefix)]
    if len(matches) == 1:
        return matches[0]
    return None
