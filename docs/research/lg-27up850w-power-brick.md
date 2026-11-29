# LG 27UP850-W power brick — what is documented, and what has to be measured

Research date: 2026-11-23. Purpose: the dimensions and mass the bracket must fit, and which of
them are actually published by anyone.

## Published by LG (high confidence)

LG sells the brick as a first-party replacement accessory, **"LG Monitor AC Adapter – White,
210 W"**, part number **EAY65068601**, and publishes its dimensions and weight:

| Spec | Value |
|---|---|
| Product dimension (W × H × D) | **183 × 30 × 86 mm** (7.20 × 1.18 × 3.39 in) |
| Net weight | **760 g** (1.68 lb) |
| "Length" | 1.5 m / 59.06 in — cable length, not a brick dimension |
| Part number | EAY65068601 |

Source: LG Canada accessory page, *All Spec → Dimensions & Weights*,
<https://www.lg.com/ca_en/care-accessories/monitors/adapter-power-cord/eay65068601/>

Note what this is and is not: it is the accessory LG sells today for its monitors, not a datasheet
for the brick that shipped in the 27UP850-W box. It is the best number available anywhere, and it
is a **replacement** part number — so it should be checked against the label on the brick.

## Consistent across third-party sellers, not published by LG (medium confidence)

- The OEM adapter for a 27UP850-W is **19.5 V, 10.8 A, 210 W**, and sellers cross-name it
  **EAY65068601 / EAY65068604** (also seen as "ACC-LATP1"). Sellers: AliExpress replacement-adapter
  listings for 27UP850-W and 34WP88C-B, my-adaptor.com ("27UP850 AC Adapter — LG 19.5V 10.8A 210W
  6.5x4.4mm"). Low-authority sources, but they agree with each other and with LG's 210 W accessory.
- The DC output plug is **6.5 × 4.4 mm barrel, centre positive** (an EIAJ-05-style LG monitor
  connector). Reported in a Super User thread on identifying LG monitor DC connectors and by
  adapter sellers. Unconfirmed by LG in any document I found.

## Monitor side (high confidence, relevant to heat)

- The 27UP850-* is ENERGY STAR certified as a display with **"Power Source: AC to DC external power
  supply"** and **On Mode power 73.0 W** (ENERGY STAR product finder, listing 2370859, and its
  certified-displays record). So the brick is delivering tens of watts continuously — it is a warm
  object, and the bracket must not bury it in an enclosed box.

## Not published anywhere I could find

Nothing — LG, ENERGY STAR, or any seller — gives:

- which of 183 / 86 / 30 is the vertical thickness as the brick sits on a desk;
- where the AC inlet and the DC lead exit (which end, centred or offset);
- vent or grille locations, and which faces must stay open;
- whether the body is flat, tapered or curved, and the corner radii;
- the position of any moulded ribs, label raised edges, or a clip/hook feature already on the brick.

**These are the dimensions the bracket actually depends on.** A published bounding box is enough to
start, not enough to finish.

## Measurement checklist (caliper preferred; a steel ruler is adequate except for radii)

Record each against the brick as it would hang from the bracket:

1. `brick_length` — longest horizontal dimension, widest point. Expect ≈183 mm.
2. `brick_width` — the other horizontal dimension. Expect ≈86 mm.
3. `brick_thickness` — the dimension perpendicular to the face you want against the desk. Expect
   ≈30 mm. Confirm which of the three faces is flattest and largest.
4. Corner radii of the four long-edge corners (a clip must not have to clamp a curve).
5. Which end the **DC lead** leaves, and its offset from the side edges; how far before the first
   bend/strain relief.
6. Which end the **AC inlet** is on, and how much room a IEC plug needs beside it.
7. Vents: any slots/grilles, on which faces, and how much clearance they want.
8. Mass check: 760 g with a scale, or accept LG's number.
9. Whether the label or a seam sticks out beyond the 183 × 86 × 30 box (it would foul a tight clip).

## What I still need from the desk, not the brick

- Underside material and thickness: solid wood, plywood, or chipboard with veneer? Thickness in mm.
- Is there an apron, rail, or frame under the desk to screw into, and how thick?
- Screw length you actually have for No. 8 (25 mm / 32 mm / 38 mm), and whether the underside is
  reachable at the position you want the brick.
- Clear height from desk underside to the floor or to any cable tray at that spot.
- Whether the brick should hang with its 183 mm axis pointing front-to-back or side-to-side.
