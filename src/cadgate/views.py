"""Named Views: fixed cameras, vector projection, PNG output.

No GPU, no VTK, no window (docs/adr/0004): the solid's edges are projected to SVG by the
kernel and rasterised with librsvg. Fixed directions and fixed distances are the point —
two Iterations are only comparable if the camera never moved.

The renders are line drawings. They show silhouette, proportion, wall placement and
internal structure. They do not show surface quality or print behaviour, and no render here
will ever make that claim.
"""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .config import GateConfig

# camera direction (from the part towards the camera), and the page's up axis.
ORTHOS: dict[str, tuple[tuple[float, float, float], tuple[float, float, float]]] = {
    "front": ((0.0, -1.0, 0.0), (0.0, 0.0, 1.0)),
    "top": ((0.0, 0.0, 1.0), (0.0, 1.0, 0.0)),
    "right": ((1.0, 0.0, 0.0), (0.0, 0.0, 1.0)),
    "bottom": ((0.0, 0.0, -1.0), (0.0, -1.0, 0.0)),
}

ISOS: dict[str, tuple[tuple[float, float, float], tuple[float, float, float]]] = {
    "iso-front-right-top": ((1.0, -1.0, 1.0), (0.0, 0.0, 1.0)),
    "iso-rear-left-bottom": ((-1.0, 1.0, -1.0), (0.0, 0.0, 1.0)),
}

SECTION_VIEWS: dict[str, tuple[tuple[float, float, float], tuple[float, float, float]]] = {
    # Cut at the part's mid-Z, keep the lower half, viewed so the cut face is visible.
    "section-z-mid": ((1.0, -1.0, 1.0), (0.0, 0.0, 1.0)),
}


def _unwrap(value: Any) -> Any:
    """build123d's BoundingBox mixes properties and methods: .size is a Vector, while .min,
    .max and .center are methods. Call whatever is callable before treating it as coordinates."""
    return value() if callable(value) else value


def _xyz(value: Any) -> tuple[float, float, float]:
    """Coordinates out of whatever build123d handed over. Its Vector iterates as (x, y, z) and
    spells its components X, Y, Z; it is neither subscriptable nor lowercase-attributed."""
    value = _unwrap(value)
    try:
        parts = tuple(float(v) for v in value)
        if len(parts) == 3:
            return parts  # type: ignore[return-value]
    except TypeError:
        pass
    for names in (("X", "Y", "Z"), ("x", "y", "z")):
        if all(hasattr(value, a) for a in names):
            return (float(getattr(value, names[0])), float(getattr(value, names[1])), float(getattr(value, names[2])))
    raise TypeError(f"cannot read coordinates from {type(value).__name__}")


@dataclass
class RenderResult:
    view: str
    status: str  # "rendered" | "skipped"
    file: Path | None = None
    source_svg: Path | None = None
    projection: str = "orthographic"
    reason: str | None = None

    def to_json(self) -> dict[str, Any]:
        out: dict[str, Any] = {"view": self.view, "status": self.status}
        if self.file is not None:
            out["file"] = str(self.file)
        if self.source_svg is not None:
            out["source_svg"] = str(self.source_svg)
        out["projection"] = self.projection
        if self.reason:
            out["reason"] = self.reason
        return out


def render_views(shape: Any, config: GateConfig, out_dir: Path) -> list[RenderResult]:
    """Render the configured Named View set. A view that cannot be made is reported, not hidden."""
    out_dir.mkdir(parents=True, exist_ok=True)
    results: list[RenderResult] = []

    for view in config.views.view_set:
        if view in ORTHOS or view in ISOS:
            direction, up = (ORTHOS | ISOS)[view]
            results.append(_render_projection(shape, view, direction, up, config, out_dir))
        elif view in SECTION_VIEWS:
            results.append(_render_section(shape, view, SECTION_VIEWS[view], config, out_dir))
        else:
            results.append(
                RenderResult(view=view, status="skipped", reason="no camera defined for this view name in gate.toml")
            )
    return results


def _camera_origin(
    direction: tuple[float, float, float], distance: float, center: tuple[float, float, float]
) -> tuple[float, float, float]:
    """The camera sits on the line through the Part's centre, along the view direction.

    This matters. Measured from the world origin instead, the camera looks at the Part's centre
    from off to one side, every "orthographic" view comes out oblique, and the foreshortening is
    different in X than in Y (a 92 x 45 box projected that way measured 87.6 x 44.6, i.e. a 5% lie
    about the width). On-axis, the projection is exactly parallel at any distance.
    """
    x, y, z = direction
    norm = (x * x + y * y + z * z) ** 0.5 or 1.0
    return tuple(c + (d / norm) * distance for c, d in zip(center, (x, y, z)))


def _unit(vector: tuple[float, float, float]) -> tuple[float, float, float]:
    norm = (sum(v * v for v in vector) ** 0.5) or 1.0
    return tuple(v / norm for v in vector)  # type: ignore[return-value]


def _view_up(direction: tuple[float, float, float], requested_up: tuple[float, float, float]) -> tuple[float, float, float]:
    """A page's up axis must not be parallel to the view direction: OCCT's Cross() throws when it
    is, which is exactly what top and bottom views would do with a naive (0, 0, 1)."""
    d = _unit(direction)
    u = _unit(requested_up)
    if abs(sum(a * b for a, b in zip(d, u))) < 0.9:
        return u
    for candidate in ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)):
        if abs(sum(a * b for a, b in zip(d, candidate))) < 0.9:
            return candidate
    return (0.0, 1.0, 0.0)


def _project(
    shape: Any,
    direction: tuple[float, float, float],
    distance: float,
    center: tuple[float, float, float],
    up: tuple[float, float, float],
):
    """Project a solid's edges onto a view plane: (visible, hidden) edge lists."""
    origin = _camera_origin(direction, distance, center)
    method = getattr(shape, "project_to_viewport", None)
    if not callable(method):
        raise AttributeError("this build123d object has no project_to_viewport()")

    attempts = [
        lambda: method(origin, up, look_at=center),
        lambda: method(origin, up),
        lambda: method(origin, look_at=center),
        lambda: method(origin),
    ]
    last: Exception | None = None
    for attempt in attempts:
        try:
            return attempt()
        except TypeError as exc:
            last = exc
            continue
        except Exception as exc:  # noqa: BLE001 — kept and re-raised; only a TypeError tries the next call shape
            last = exc
            break
    raise last or AttributeError("project_to_viewport() failed")


def _render_projection(
    shape: Any,
    view: str,
    direction: tuple[float, float, float],
    up: tuple[float, float, float],
    config: GateConfig,
    out_dir: Path,
) -> RenderResult:
    svg_path = out_dir / f"{view}.svg"
    png_path = out_dir / f"{view}.png"
    projection = "isometric" if view in ISOS else "orthographic"

    import build123d as b3md

    try:
        box = shape.bounding_box()
        size = _xyz(getattr(box, "size", (1, 1, 1)))
        center = _xyz(getattr(box, "center", (0.0, 0.0, 0.0)))
        max_dimension = max(size) or 1.0
        diagonal = (sum(v * v for v in size) ** 0.5) or 1.0

        visible, hidden = _project(shape, direction, diagonal * 2.5, center, _view_up(direction, up))
        children = list(visible) + list(hidden)
        if not children:
            return RenderResult(view, "skipped", projection=projection, reason="projection produced no edges")

        compound = b3md.Compound(children=children)
        span = max(_xyz(getattr(compound.bounding_box(), "size", (max_dimension,)))) or max_dimension

        exporter = b3md.ExportSVG(scale=100.0 / span)
        exporter.add_layer("Visible")
        exporter.add_layer("Hidden", line_color=(120, 120, 120), line_type=b3md.LineType.ISO_DOT)
        exporter.add_shape(b3md.Compound(children=list(visible)), layer="Visible")
        if list(hidden):
            exporter.add_shape(b3md.Compound(children=list(hidden)), layer="Hidden")
        exporter.write(str(svg_path))
    except Exception as exc:  # noqa: BLE001 — a Named View that cannot be drawn is a skipped render with its reason
        return RenderResult(
            view,
            "skipped",
            projection=projection,
            reason=f"projection failed: {type(exc).__name__}: {exc}",
        )

    return _rasterise(view, svg_path, png_path, config, projection)


def _render_section(
    shape: Any,
    view: str,
    camera: tuple[tuple[float, float, float], tuple[float, float, float]],
    config: GateConfig,
    out_dir: Path,
) -> RenderResult:
    direction, up = camera
    svg_path = out_dir / f"{view}.svg"
    png_path = out_dir / f"{view}.png"

    import build123d as b3md

    try:
        box = shape.bounding_box()
        size = _xyz(getattr(box, "size", (1, 1, 1)))
        center = _xyz(getattr(box, "center", (0.0, 0.0, 0.0)))
        cut_z = center[2]

        half = _lower_half(b3md, shape, box, size, center, cut_z)
        if half is None:
            return RenderResult(
                view, "skipped", projection="section", reason="no section/intersection API in this build123d version"
            )

        visible, hidden = _project(half, direction, (sum(s * s for s in size) ** 0.5) * 2.5, center, _view_up(direction, up))
        children = list(visible) + list(hidden)
        if not children:
            return RenderResult(view, "skipped", projection="section", reason="section produced no edges")

        compound = b3md.Compound(children=children)
        span = max(float(v) for v in getattr(compound.bounding_box(), "size", (1.0,)) if v) or 1.0
        exporter = b3md.ExportSVG(scale=100.0 / span)
        exporter.add_layer("Visible")
        exporter.add_layer("Hidden", line_color=(120, 120, 120), line_type=b3md.LineType.ISO_DOT)
        exporter.add_shape(b3md.Compound(children=list(visible)), layer="Visible")
        if list(hidden):
            exporter.add_shape(b3md.Compound(children=list(hidden)), layer="Hidden")
        exporter.write(str(svg_path))
    except Exception as exc:  # noqa: BLE001 — a Named View that cannot be drawn is a skipped render with its reason
        return RenderResult(view, "skipped", projection="section", reason=f"section failed: {type(exc).__name__}: {exc}")

    return _rasterise(view, svg_path, png_path, config, "section")


def _lower_half(
    b3md: Any,
    shape: Any,
    box: Any,
    size: tuple[float, float, float],
    center: tuple[float, float, float],
    cut_z: float,
) -> Any:
    """Keep the material below the mid-Z plane, so the cut face exposes the interior."""
    x0, y0, z0 = _xyz(getattr(box, "min", None))
    lateral = (max(size[0], size[1]) + 20.0) * 2.0
    below = size[2] + 20.0
    height = (cut_z - z0) + below
    cutter = b3md.Box(lateral, lateral, height)
    # Pos places the cutter's centre: build123d boxes are centred on their own origin.
    cutter = b3md.Pos(center[0], center[1], (z0 - below + cut_z) / 2.0) * cutter

    try:
        return shape & cutter  # build123d algebra mode
    except Exception:  # noqa: BLE001 — build123d API drift: try the method form below
        pass
    method = getattr(shape, "intersect", None)
    if callable(method):
        try:
            return method(cutter)
        except Exception:  # noqa: BLE001 — a section that cannot be cut is a skipped render, reported by the caller
            return None
    return None


def _rasterise(
    view: str, svg_path: Path, png_path: Path, config: GateConfig, projection: str
) -> RenderResult:
    rsvg = shutil.which("rsvg-convert")
    if rsvg is None:
        return RenderResult(
            view,
            "skipped",
            source_svg=svg_path,
            projection=projection,
            reason="rsvg-convert not on PATH — the SVG render exists but no PNG was made",
        )
    try:
        subprocess.run(
            [rsvg, f"-w={config.views.render_px}", "--background-color=white", "-o", str(png_path), str(svg_path)],
            check=True,
            capture_output=True,
            text=True,
        )
    except subprocess.CalledProcessError as exc:
        return RenderResult(
            view,
            "skipped",
            source_svg=svg_path,
            projection=projection,
            reason=f"rsvg-convert failed: {(exc.stderr or exc.stdout or '').strip()}",
        )
    return RenderResult(view, "rendered", file=png_path, source_svg=svg_path, projection=projection)
