"""gate.toml, loaded and typed."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

from .paths import GATE_TOML


@dataclass(frozen=True)
class Target:
    printer: str
    build_envelope_mm: tuple[float, float, float]
    nozzle_diameter_mm: float
    material_assumption: str


@dataclass(frozen=True)
class GateRules:
    spec_tolerance_mm: float
    minimum_wall_mm: float
    min_wall_method: str
    min_wall_timeout_s: int


@dataclass(frozen=True)
class ViewRules:
    view_set: tuple[str, ...]
    render_px: int


@dataclass(frozen=True)
class GateConfig:
    target: Target
    rules: GateRules
    views: ViewRules
    not_checked: dict[str, str]

    @property
    def source_path(self) -> Path:
        return GATE_TOML


def load_gate_config(path: Path = GATE_TOML) -> GateConfig:
    raw = tomllib.loads(path.read_text())

    target_raw = raw.get("target", {})
    envelope = tuple(float(v) for v in target_raw.get("build_envelope_mm", []))
    if len(envelope) != 3:
        raise ValueError(f"{path}: target.build_envelope_mm must be three numbers (x, y, z) in mm")

    rules_raw = raw.get("gate", {})
    views_raw = raw.get("views", {})

    return GateConfig(
        target=Target(
            printer=str(target_raw.get("printer", "unknown printer")),
            build_envelope_mm=envelope,  # type: ignore[arg-type]
            nozzle_diameter_mm=float(target_raw.get("nozzle_diameter_mm", 0.4)),
            material_assumption=str(target_raw.get("material_assumption", "unspecified")),
        ),
        rules=GateRules(
            spec_tolerance_mm=float(rules_raw.get("spec_tolerance_mm", 0.2)),
            minimum_wall_mm=float(rules_raw.get("minimum_wall_mm", 1.2)),
            min_wall_method=str(rules_raw.get("min_wall_method", "inward_offset")),
            min_wall_timeout_s=int(rules_raw.get("min_wall_timeout_s", 30)),
        ),
        views=ViewRules(
            view_set=tuple(str(v) for v in views_raw.get("set", [])),
            render_px=int(views_raw.get("render_px", 1400)),
        ),
        not_checked={str(k): str(v) for k, v in raw.get("not_checked", {}).items()},
    )
