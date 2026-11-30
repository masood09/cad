"""Run a Part script and hand back its solids, rotated into its declared Print Orientation.

A Part script exposes either:
    def model(dimensions: dict[str, float]) -> build123d.Shape   # preferred
    def model() -> build123d.Shape
or a module-level `part = <Shape>` built at import time.

Numbers come from the Spec (with Interface dimensions already resolved), so geometry that
ignores them is visible: a Dimension in the Spec that nothing measures is reported as
"no Dimension named", never silently accepted.
"""

from __future__ import annotations

import importlib.util
import inspect
import sys
from dataclasses import dataclass
from typing import Any

from .paths import part_script
from .spec import Spec


class PartScriptError(Exception):
    pass


@dataclass
class BuiltPart:
    shape: Any
    solids: list[Any]
    rotation_applied: bool
    rotation_deg: tuple[float, float, float]

    def dimension(self, name: str) -> float:
        """Overall size along a Part axis, after Print Orientation, in mm."""
        sizes = _bbox_size(self.shape)
        axis = {"x": 0, "width": 0, "y": 1, "depth": 1, "z": 2, "height": 2}[name]
        return float(sizes[axis])

    @property
    def size_mm(self) -> tuple[float, float, float]:
        return tuple(float(v) for v in _bbox_size(self.shape))  # type: ignore[return-value]


def _unwrap(value: Any) -> Any:
    """build123d's BoundingBox mixes properties (.size) with methods (.min, .max, .center)."""
    return value() if callable(value) else value


def _bbox_size(shape: Any) -> tuple[float, float, float]:
    box = shape.bounding_box()
    size = _unwrap(getattr(box, "size", None))
    if size is not None:
        # build123d returns a Vector here: has .x/.y/.z, is iterable, but is not subscriptable.
        if all(hasattr(size, a) for a in ("x", "y", "z")):
            return (float(size.x), float(size.y), float(size.z))
        parts = tuple(float(v) for v in size)
        if len(parts) == 3:
            return parts  # type: ignore[return-value]
    # Other bounding box shapes: min/max corners.
    lo, hi = _unwrap(box.min), _unwrap(box.max)
    return (float(hi.x - lo.x), float(hi.y - lo.y), float(hi.z - lo.z))


def load_part(slug: str, spec: Spec) -> BuiltPart:
    path = part_script(slug)
    if not path.exists():
        raise PartScriptError(f"no Part script at {path}")

    module_name = f"cadgate_part_{slug.replace('-', '_')}"
    spec_obj = importlib.util.spec_from_file_location(module_name, path)
    if spec_obj is None or spec_obj.loader is None:
        raise PartScriptError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec_obj)
    sys.modules[module_name] = module
    try:
        spec_obj.loader.exec_module(module)
    except Exception as exc:  # the Part script raised; that is check 1 failing
        raise PartScriptError(f"{path}: {type(exc).__name__}: {exc}") from exc

    shape = None
    try:
        shape = _resolve_shape(module, {name: dim.mm for name, dim in spec.dimensions.items()})
    except Exception as exc:  # the Part script raised while building: check 1 failing
        raise PartScriptError(f"{path}: {type(exc).__name__}: {exc}") from exc
    if shape is None:
        raise PartScriptError(
            f"{path}: define `def model(dimensions)` returning a build123d Shape, or a module-level `part`"
        )

    rotated, applied, note = _apply_rotation(shape, spec.rotation_deg)
    solids = _solids(rotated)
    if not solids:
        raise PartScriptError(f"{path}: the Part produced no solid — nothing to check or print")

    built = BuiltPart(
        shape=rotated,
        solids=solids,
        rotation_applied=applied,
        rotation_deg=spec.rotation_deg,
    )
    if note:
        print(f"note: {note}", file=sys.stderr)
    return built


def _resolve_shape(module: Any, dimensions: dict[str, float]) -> Any:
    for name in ("model", "build", "part_model"):
        fn = getattr(module, name, None)
        if not callable(fn):
            continue
        # Decide by signature, not by catching TypeError: a TypeError raised inside the Part
        # script is a bug in the Part, not a mismatch with how the gate calls it.
        try:
            takes_dimensions = len(inspect.signature(fn).parameters) >= 1
        except (TypeError, ValueError):
            takes_dimensions = True
        return fn(dict(dimensions)) if takes_dimensions else fn()

    for name in ("part", "PART", "shape", "result"):
        value = getattr(module, name, None)
        if value is not None and hasattr(value, "bounding_box"):
            return value
    return None


def _apply_rotation(shape: Any, rotation_deg: tuple[float, float, float]) -> tuple[Any, bool, str | None]:
    rx, ry, rz = rotation_deg
    if (rx, ry, rz) == (0.0, 0.0, 0.0):
        return shape, True, None

    import build123d as b3md

    # build123d 0.13 spells this as a transform multiplied into the shape.
    rot = getattr(b3md, "Rot", None)
    if rot is not None:
        try:
            return rot(rx, ry, rz) * shape, True, None
        except Exception as exc:  # noqa: BLE001 — the Report says the Part was measured unrotated, and why
            return shape, False, f"build123d.Rot failed, measuring unrotated: {exc}"

    # Older/other spellings, kept as fallbacks.
    rotated = getattr(b3md, "rotated", None)
    if callable(rotated):
        try:
            return rotated(shape, (rx, ry, rz)), True, None
        except Exception as exc:  # noqa: BLE001 — the Report says the Part was measured unrotated, and why
            return shape, False, f"build123d.rotated failed, measuring unrotated: {exc}"

    method = getattr(shape, "rotated", None)
    if callable(method):
        try:
            return method((rx, ry, rz)), True, None
        except Exception as exc:  # noqa: BLE001 — the Report says the Part was measured unrotated, and why
            return shape, False, f"Shape.rotated failed, measuring unrotated: {exc}"

    wrapped = getattr(shape, "wrapped", None)
    if wrapped is not None and hasattr(wrapped, "Rotate"):
        try:
            from OCP.gp import gp_Pnt, gp_Vec

            wrapped.Rotate(gp_Pnt(0, 0, 0), gp_Vec(0, 0, 1), rz)
            wrapped.Rotate(gp_Pnt(0, 0, 0), gp_Vec(1, 0, 0), rx)
            wrapped.Rotate(gp_Pnt(0, 0, 0), gp_Vec(0, 1, 0), ry)
            return shape, True, None
        except Exception as exc:  # noqa: BLE001 — the Report says the Part was measured unrotated, and why
            return shape, False, f"OCP rotate failed, measuring unrotated: {exc}"

    return shape, False, "no rotation API found on this build123d version; measuring unrotated"


def _solids(shape: Any) -> list[Any]:
    solids = getattr(shape, "solids", None)
    if callable(solids):
        try:
            return list(solids())
        except Exception:  # noqa: BLE001 — build123d API drift: ask another way below
            pass
    if hasattr(shape, "wrapped") and type(shape).__name__ in ("Solid",):
        return [shape]
    return [shape] if hasattr(shape, "bounding_box") else []
