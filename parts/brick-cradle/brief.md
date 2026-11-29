# Brief — brick-cradle

Status: **Brief approved 2026-11-28** (in chat). Replaces the earlier `monitor-brick-cradle` Part
(removed, never printed), whose designs could not hold the brick: one left nothing under the brick
when mounted under the desk, and the simplified U had its 25 mm gap across the brick's length, so
the brick could not enter.

## What it is for

Hold the LG monitor power brick (EAY65068601) under a solid-wood desk. Two identical cradles,
hung from the desk underside, each a floor under the brick with a side wall either side and a
screw ear on top of each wall. The brick slides in lengthwise through both and rests on the floors.

## Inputs

Brick data: `docs/research/lg-27up850w-power-brick.md`. The rest are your answers from the review
of the earlier Part.

| Fact | Value |
|---|---|
| Brick | 183 × 86 × 30 mm, 760 g (LG's published numbers, not a caliper reading) |
| DC lead / AC inlet | centred on the two end faces |
| Brick axis | 183 mm front-to-back |
| Desk | solid wood, 1 in |
| Screws | No. 8 × 3/4 in flat head, one per ear, four in total |
| Clearance | 3 mm wherever the brick meets plastic |
| Material, printer | **PETG**, 0.4 mm nozzle, P2S (changed from PLA 2026-11-28: the brick runs hot) |

## The shape (looking along the brick)

```
 desk ─────────────────────────────────────────────────────────
  ear ════╗ ◢                                     ◣ ╔════ ear   6 thick, screw up into the desk
          ║                                         ║
          ║      brick 86 × 30, 3 mm play           ║          33 inside
          ║                                         ║
          ╚═════════════════════════════════════════╝          floor 4
```

## The numbers

| Dimension | mm | Why |
|---|---|---|
| `inner_width` | 92 | brick 86 + 2 × 3 mm |
| `inner_height` | 33 | brick 30 + 3 mm, so it slides without binding on the desk |
| `floor_thickness`, `wall_thickness` | 4, 4 | the floor carries the brick; walls carry it up to the ears |
| `ear_width`, `ear_thickness` | 20, 6 | one No. 8 per ear, 6 mm leaves 3.4 mm under a 2.6 mm deep countersink |
| `gusset` | 6 | 45° fillet under each ear at the wall, so the ear joint does not peel |
| `inner_chamfer` | 2 | floor-to-wall inside corner, clear of the brick by the 3 mm play |
| `screw_hole_diameter` | 4.7625 | 3/16 in, over a 4.17 mm No. 8 root |
| `countersink_diameter` | 10.0 | a No. 8 flat head is 8.7–9.5 mm across |
| `hole_inset` | 9 | hole centre from the ear's outer edge; keeps the cone clear of the gusset |
| `length` | 40 | along the brick, per cradle |
| `width` × `depth` × `height` | 140 × 37 × 40 | the bounding box **as printed** (see orientation) |

## Print orientation

Lying on its end: the U profile flat on the plate, the 40 mm length straight up. Layers then run
through the walls and ears in the direction the load bends them, and the profile needs no supports.
In the Spec's axes: `width` X = 140 across, `depth` Y = 37 is the installed vertical (Y = 0 is the
floor's room-facing side, Y = 37 the face against the desk), `height` Z = 40 the cradle length.

## Material: PETG

The brick runs warm and rests on both floors around the clock. PLA softens and creeps from about
55–60 °C; PETG keeps its shape to roughly 70–80 °C and bends before it cracks, so it suits a
sustained, warm load. The geometry is unchanged: 4 mm walls and floor are well above a thin-wall
concern for PETG. The gate still reports "PLA assumed": that is `gate.toml`'s repo-wide label,
and the material is a slicer decision, not something the gate models.

Slicer: Bambu's PETG profile, 4 wall loops (so the 4 mm walls and floor print solid), no supports.
PETG holes can print a little small from ooze; if a No. 8 binds, drill the hole out to 3/16 in
rather than change the Spec before a print says so.

## Installing

Screw both cradles up about 30 mm in from where each end of the brick will be, aligned with each
other, then slide the brick in lengthwise. Both end faces stay free, so the cables need no notch.

## Unsure

- The brick numbers are LG's. If the real brick is bigger than 86 × 30, the 3 mm play shrinks.
- PETG under a constant 380 g per cradle, warm: the floor is in bending over a 92 mm span. PETG
  creeps far less than PLA when warm, but watch the floor for sag over the first weeks.
