# The geometry kernel arrives as PyPI wheels

build123d's kernel is OCP (Open CASCADE), which exists on PyPI only as manylinux wheels
(`cadquery-ocp-novtk`), and nixpkgs nixos-26.05 ships no build123d, no CadQuery and no OCP —
its `pythonocc-core` is a different binding (`OCC.Core.*`) that build123d cannot import. We
install build123d from PyPI with uv and pin it with `uv.lock`, and the dev shell contributes
only what the wheels need at load time (`LD_LIBRARY_PATH` with the C/C++ runtime, zlib, expat,
and X11/OpenGL for any interactive use).

## Considered Options

- **uv2nix / pyproject-nix** (`vegaelle/nix-build123d` proves it works, wheel-preference mode): a
  hermetic Nix-built Python set. Rejected for now because it adds a second dependency story to
  maintain before the workflow has proven itself; the `uv.lock` route is reversible to it later.
- **FreeCAD's Python bindings** (present in nixpkgs): rejected because FreeCAD is a large GUI
  application whose scripting model is not what a headless, checkable Part script wants.
- **PythonOCC directly**: rejected because it would mean writing the geometry layer ourselves.

## Consequences

The Python environment is reproducible through `uv.lock`, not through Nix. A dependency
upgrade is a `uv lock` change with a visible diff, and the OCP version is pinned by build123d's
own metadata rather than by nixpkgs.

**2026-11-29, ruff is the exception.** The linter comes from nixpkgs in the dev shell, pinned by
`flake.lock`: PyPI's ruff wheel is a dynamically linked binary that NixOS will not run. It is a tool
the repo is checked with, not a dependency the Part scripts import, so `uv.lock` still pins
everything the gate runs.
