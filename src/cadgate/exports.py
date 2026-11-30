"""Derived Artifacts: STEP for interchange, STL as the interop escape hatch, 3MF as the Print File,
GLB as the Preview mesh (for a human to look at in a browser; never evidence).

Units are baked into the 3MF, which is why the Print File is a 3MF and not an STL: an STL
carries no unit, so a Part crossing into a slicer on a wrong assumption is silently the wrong
size. STL exists because some tools only read meshes, and it stays opt-in.

STEP and STL come from build123d. The 3MF is written here: build123d 0.13 has no 3MF exporter,
and lib3mf 2.5's Python binding (already a build123d dependency) exposes no file read/write
convenience — only package-level QueryReader/QueryWriter. So the tessellation is taken through
build123d's STL path and the 3MF OPC package is assembled directly: three parts, one of them
declaring `unit="millimeter"`. A hand-written 3MF is a small format, not a large one; if it ever
stops being enough, the replacement is lib3mf's package API, not a different Print File.
"""

from __future__ import annotations

import re
import struct
import tempfile
import zipfile
from pathlib import Path
from typing import Any, Callable

import build123d as b3md

CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
</Types>
"""

RELS = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Target="/3D/3dmodel.model" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>
</Relationships>
"""

MODEL_HEADER = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<model unit="millimeter" xml:lang="en-US"'
    ' xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">'
)

VERTEX_PRECISION = 1_000_000  # 6 decimal places: 0.001 mm, far below any nozzle


class ExportError(Exception):
    pass


def _candidates(name: str, shape: Any) -> list[tuple[str, Callable[..., Any]]]:
    """Every plausible way this build123d version might spell one export operation."""
    out: list[tuple[str, Callable[..., Any]]] = []
    fn = getattr(b3md, name, None)
    if callable(fn):
        out.append((f"build123d.{name}(...)", fn))
    method = getattr(shape, name, None)
    if callable(method):
        out.append((f"Shape.{name}(...)", method))
    return out


def _export(shape: Any, path: Path, names: tuple[str, ...], label: str) -> Path:
    # build/<slug>/ exists only once the Part has been checked; `just stl` may come first.
    path.parent.mkdir(parents=True, exist_ok=True)
    tried: list[str] = []
    for name in names:
        for description, fn in _candidates(name, shape):
            tried.append(description)
            for args in ((str(path),), (shape, str(path)), (shape, path)):
                try:
                    fn(*args)
                except TypeError:
                    continue
                except Exception as exc:  # noqa: BLE001 — recorded in `tried`; the next exporter candidate gets its turn
                    tried.append(f"{description}{args}: {type(exc).__name__}: {exc}")
                    break
                else:
                    if not path.exists():
                        raise ExportError(f"{label}: {description} reported success but wrote no file")
                    return path
    raise ExportError(
        f"cannot export {label} with this build123d version. Tried: {', '.join(tried) or ', '.join(names)}"
    )


def export_step(shape: Any, path: Path) -> Path:
    return _export(shape, path, ("export_step", "save_step", "write_step"), "STEP")


def export_stl(shape: Any, path: Path) -> Path:
    return _export(shape, path, ("export_stl", "save_stl", "write_stl"), "STL")


def export_preview(shape: Any, path: Path) -> Path:
    """The Preview mesh: a binary glTF (GLB) for a browser to shade. For looking at, never evidence."""
    path.parent.mkdir(parents=True, exist_ok=True)
    # Called directly rather than through _export's name probing: export_gltf reports a file it cannot
    # create by returning False, not by raising, and a failure must also take its half-written file
    # with it. It is present in build123d 0.13.0; if it goes, the Report says so in a warning.
    written = False
    try:
        written = bool(b3md.export_gltf(shape, str(path), binary=True)) and path.is_file()
    finally:
        # A half-written mesh would still be listed as a Preview: a failed export leaves nothing behind.
        if not written and path.is_file():
            path.unlink()
    if not written:
        raise ExportError(f"Preview: build123d.export_gltf could not write {path}")
    return path


def export_3mf(shape: Any, path: Path) -> Path:
    """Tessellate through build123d's STL exporter, then write a 3MF package that names its unit."""
    with tempfile.TemporaryDirectory() as tmp:
        stl_path = Path(tmp) / "tessellation.stl"
        _export(shape, stl_path, ("export_stl", "save_stl", "write_stl"), "STL tessellation for 3MF")
        triangles = _read_stl_triangles(stl_path)

    if not triangles:
        raise ExportError("3MF: the tessellation produced no triangles")

    vertices: dict[tuple[float, float, float], int] = {}
    order: list[tuple[float, float, float]] = []

    def vertex_index(point: tuple[float, float, float]) -> int:
        key = (
            round(point[0] * VERTEX_PRECISION),
            round(point[1] * VERTEX_PRECISION),
            round(point[2] * VERTEX_PRECISION),
        )
        found = vertices.get(key)
        if found is not None:
            return found
        index = len(order)
        vertices[key] = index
        order.append((float(key[0]) / VERTEX_PRECISION, float(key[1]) / VERTEX_PRECISION, float(key[2]) / VERTEX_PRECISION))
        return index

    indexed = [(vertex_index(a), vertex_index(b), vertex_index(c)) for a, b, c in triangles]

    parts = [MODEL_HEADER, "<resources><object id=\"1\" type=\"model\"><mesh><vertices>"]
    parts.extend(f"<vertex x=\"{v[0]:.6f}\" y=\"{v[1]:.6f}\" z=\"{v[2]:.6f}\"/>" for v in order)
    parts.append("</vertices><triangles>")
    parts.extend(f"<triangle v1=\"{a}\" v2=\"{b}\" v3=\"{c}\"/>" for a, b, c in indexed)
    parts.append("</triangles></mesh></object></resources>")
    parts.append("<build><item objectid=\"1\"/></build></model>")

    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as package:
        package.writestr("[Content_Types].xml", CONTENT_TYPES)
        package.writestr("_rels/.rels", RELS)
        package.writestr("3D/3dmodel.model", "".join(parts))

    _verify_3mf(path, expected_triangles=len(indexed))
    return path


def _verify_3mf(path: Path, expected_triangles: int) -> None:
    """Read the package back: a Print File that a slicer cannot open is worse than no Print File."""
    try:
        with zipfile.ZipFile(path) as package:
            names = package.namelist()
            for required in ("[Content_Types].xml", "_rels/.rels", "3D/3dmodel.model"):
                if required not in names:
                    raise ExportError(f"3MF self-check failed: {required} missing from {path}")
            model = package.read("3D/3dmodel.model").decode("utf-8")
    except zipfile.BadZipFile as exc:
        raise ExportError(f"3MF self-check failed: {path} is not a valid OPC package: {exc}") from exc

    if 'unit="millimeter"' not in model:
        raise ExportError("3MF self-check failed: the model does not declare millimetres")
    written = model.count("<triangle ")
    if written != expected_triangles:
        raise ExportError(f"3MF self-check failed: {written} triangles written, {expected_triangles} expected")


def _read_stl_triangles(path: Path) -> list[tuple[tuple[float, float, float], ...]]:
    data = path.read_bytes()

    if len(data) >= 84:
        count = struct.unpack("<I", data[80:84])[0]
        if 84 + 50 * count == len(data):
            triangles: list[tuple[tuple[float, float, float], ...]] = []
            for index in range(count):
                offset = 84 + 50 * index
                values = struct.unpack("<12fH", data[offset : offset + 50])
                # A binary STL facet is [normal x3, v1 x3, v2 x3, v3 x3, byteCount]. Reading the
                # vertices from index 4 shifts every axis by one float and writes a mangled mesh.
                a, b, c = values[3:6], values[6:9], values[9:12]
                triangles.append(((a[0], a[1], a[2]), (b[0], b[1], b[2]), (c[0], c[1], c[2])))
            return triangles

    text = data.decode("utf-8", errors="replace")
    if not text.lstrip().startswith("solid"):
        raise ExportError(f"cannot read the STL tessellation at {path}: neither binary nor ASCII STL")
    triangles = []
    facet_re = re.compile(
        r"vertex\s+([-\d.eE+]+)\s+([-\d.eE+]+)\s+([-\d.eE+]+)",
    )
    for facet in re.findall(r"outer loop(.*?)endloop", text, flags=re.S):
        points = [tuple(float(v) for v in match) for match in facet_re.findall(facet)]
        if len(points) == 3:
            triangles.append((points[0], points[1], points[2]))
    return triangles
