"""Part script for brick-cradle.

A cradle hung under the desk: floor under the brick, a wall either side, a screw ear on top of
each wall. Two of them carry one brick. Authored in Print Orientation (Spec [orientation]): the
U profile is drawn in X/Y on the plate and extruded up Z by the cradle's length.

    Y = 37  ════╗◢                           ◣╔════   ears, against the desk
                ║                             ║
                ║        inside 92 × 33       ║
    Y = 4       ║◣___________________________◢║        2 mm inside chamfers
    Y = 0       ╚═════════════════════════════╝        floor, room side

Every number comes from spec.toml.
"""

from __future__ import annotations

from build123d import Cone, Cylinder, Polyline, Pos, Rot, extrude, make_face


def model(d):
    width = d["width"]
    depth = d["depth"]
    length = d["height"]
    inner_w = d["inner_width"]
    inner_h = d["inner_height"]
    floor_t = d["floor_thickness"]
    wall_t = d["wall_thickness"]
    ear_w = d["ear_width"]
    ear_t = d["ear_thickness"]
    gusset = d["gusset"]
    chamfer = d["inner_chamfer"]
    hole_d = d["screw_hole_diameter"]
    csk_d = d["countersink_diameter"]
    inset = d["hole_inset"]

    # The Spec has to agree with itself and with the brick.
    checks = {
        "width": (width, 2 * ear_w + 2 * wall_t + inner_w),
        "depth": (depth, floor_t + inner_h),
        "inner_width": (inner_w - d["brick_width"], 6.0),
        "inner_height": (inner_h - d["brick_thickness"], 3.0),
    }
    for name, (got, want) in checks.items():
        if abs(got - want) > 1e-9:
            raise ValueError(f"{name}: {got} != {want}")
    if inset + csk_d / 2 > ear_w - gusset + 1.0:
        raise ValueError("countersink runs into the gusset; move hole_inset outward")
    if ear_t - (csk_d - hole_d) / 2 < 2.0:
        raise ValueError("less than 2 mm of ear left under the countersink")

    # The U profile, one closed outline, counter-clockwise from the floor's left corner.
    wl = ear_w                    # left wall, outer face
    wr = width - ear_w            # right wall, outer face
    il = wl + wall_t              # inside, left
    ir = wr - wall_t              # inside, right
    ear_y = depth - ear_t         # underside of the ears
    outline = Polyline(
        (wl, 0),
        (wr, 0),
        (wr, ear_y - gusset),
        (wr + gusset, ear_y),
        (width, ear_y),
        (width, depth),
        (ir, depth),
        (ir, floor_t + chamfer),
        (ir - chamfer, floor_t),
        (il + chamfer, floor_t),
        (il, floor_t + chamfer),
        (il, depth),
        (0, depth),
        (0, ear_y),
        (wl - gusset, ear_y),
        (wl, ear_y - gusset),
        close=True,
    )
    cradle = extrude(make_face(outline), amount=length)

    # Screw holes through the ears along Y (installed vertical), countersunk on the ears'
    # underside, where the screw head goes. Cone: 90 degrees, wide end at the underside.
    csk_depth = (csk_d - hole_d) / 2
    over = 0.5  # cut a little past each face, so no zero-thickness skins are left
    for x in (inset, width - inset):
        hole = Pos(x, ear_y + ear_t / 2, length / 2) * Rot(-90, 0, 0) * Cylinder(
            hole_d / 2, ear_t + 2 * over
        )
        cone_h = csk_depth + over
        cone = Pos(x, ear_y - over + cone_h / 2, length / 2) * Rot(-90, 0, 0) * Cone(
            csk_d / 2 + over, hole_d / 2, cone_h
        )
        cradle = cradle - hole - cone

    return cradle
