#!/usr/bin/env python3
"""Contact sheet: the seven Named Views of a Part, one image, labelled.

Not part of the Check Gate. The gate writes build/<slug>/renders/<view>.png; a human reviewing an
Iteration has to hold seven images side by side, so this assembles them into
build/<slug>/renders/contact-sheet.png with each view's measured size under it.

Run from the repo root:  direnv exec . uv run python scripts/contact-sheet.py <slug>
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

from cadgate.paths import renders_dir, valid_slug

ROW_ONE = ("front", "top", "right", "bottom")
ROW_TWO = ("iso-front-right-top", "iso-rear-left-bottom", "section-z-mid")

CELL = 460  # pixels of height per rendered view


def _scaled(path: Path) -> Image.Image:
    im = Image.open(path).convert("RGB")
    factor = CELL / im.height
    return im.resize((max(1, round(im.width * factor)), CELL), Image.LANCZOS)


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: contact-sheet.py <slug>", file=sys.stderr)
        return 2
    slug = valid_slug(argv[1])
    renders = renders_dir(slug)
    report = renders.parent / "report.json"
    if not renders.is_dir():
        print(f"no renders for {slug}; run `just check {slug}` first", file=sys.stderr)
        return 1

    sizes: dict[str, str] = {}
    if report.is_file():
        data = json.loads(report.read_text())
        for r in data.get("renders", []):
            if r.get("ok"):
                sizes[r["name"]] = f'{r["width_mm"]} x {r["height_mm"]} mm'

    rows = [
        [v for v in ROW_ONE if (renders / f"{v}.png").is_file()],
        [v for v in ROW_TWO if (renders / f"{v}.png").is_file()],
    ]
    label_h = 34
    width = max(sum(_scaled(renders / f"{v}.png").width for v in row) for row in rows if row) + 20
    height = sum(CELL + label_h for row in rows if row) + 10
    sheet = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(sheet)
    y = 5
    for row in rows:
        if not row:
            continue
        x = 5
        for view in row:
            im = _scaled(renders / f"{view}.png")
            sheet.paste(im, (x, y))
            draw.text((x + 2, y + CELL + 4), f"{view}   {sizes.get(view, '')}", fill=(20, 20, 20))
            x += im.width + 10
        y += CELL + label_h
    out = renders / "contact-sheet.png"
    sheet.save(out)
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
