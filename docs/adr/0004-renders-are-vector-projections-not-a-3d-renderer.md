# Renders are vector projections of the B-rep, not a 3D renderer

Vision review needs images, and a check is only a check if two Iterations produce comparable
images. We render each Named View by projecting the solid's edges to SVG with the kernel
(`Shape.project_to_viewport` + `ExportSVG`) and rasterising with librsvg, at fixed camera
directions and a fixed distance derived from the Part's own bounding box. No GPU, no VTK, no
window: `build123d.viewer` pulls pyvista/VTK/vedo, and a viewer that needs a display server is
the wrong tool for a headless gate.

## Considered Options

- **`build123d.viewer` / pyvista screenshot**: rejected for now — heavy optional dependencies and
  shading parameters that would silently change between Iterations.
- **povray ray-tracing** (present in nixpkgs): rejected as slow and an extra scene translation
  step, kept as the fallback if projections turn out to be unreadable.

## Consequences

This is the decision most likely to need amending, and it is deliberately provisional: the
renders are line drawings, so they expose silhouette, proportion, wall placement and internal
structure but nothing about surface quality. On the first three Parts the human introduces a
known defect and checks whether the Model catches it from the renders alone. If it cannot, an
 eighth shaded view gets added and this ADR is superseded.

**2026-11-29, the Preview (#1) does not supersede this.** A Preview is a shaded view for humans,
drawn by the browser from a mesh: never evidence, not a Named View, and never shown to the Model's
review. The repo still has no GPU, VTK or offscreen renderer. The eighth shaded view above would be
evidence for the Model, and remains a separate decision.
