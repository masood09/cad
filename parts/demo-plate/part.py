"""Part script for demo-plate.

The geometry. Numbers arrive from spec.toml as `dimensions` (width -> X, depth -> Y,
height -> Z, plus any imported Interface Dimension).

`just check demo-plate` is the only judge. Its exit code is the definition of Print-ready.
"""

from build123d import Box


def model(dimensions):
    """Replace this with the real Part. Keep the Spec's numbers load-bearing: use them."""
    return Box(dimensions["width"], dimensions["depth"], dimensions["height"])
