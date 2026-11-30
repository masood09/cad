"""Repo layout. One place knows where things live."""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PARTS_DIR = REPO_ROOT / "parts"
BUILD_DIR = REPO_ROOT / "build"
GATE_TOML = REPO_ROOT / "gate.toml"

# Slug: kebab-case, stable, and the stem of every Derived Artifact. Renaming a slug
# renames its artifacts, so it is a deliberate act, not a rename.
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def valid_slug(slug: str) -> str:
    if not SLUG_RE.match(slug):
        raise ValueError(
            f"slug {slug!r} must be kebab-case: lowercase letters, digits and single hyphens"
        )
    return slug


def part_dir(slug: str) -> Path:
    return PARTS_DIR / valid_slug(slug)


def build_dir(slug: str) -> Path:
    return BUILD_DIR / valid_slug(slug)


def report_path(slug: str) -> Path:
    return build_dir(slug) / "report.json"


def preview_path(slug: str) -> Path:
    """The Preview mesh (GLB). For looking at, never evidence."""
    return build_dir(slug) / f"{slug}.glb"


def renders_dir(slug: str) -> Path:
    return build_dir(slug) / "renders"


def part_script(slug: str) -> Path:
    return part_dir(slug) / "part.py"


def spec_path(slug: str) -> Path:
    return part_dir(slug) / "spec.toml"


def print_log_path(slug: str) -> Path:
    return part_dir(slug) / "print-log.md"


def all_slugs() -> list[str]:
    if not PARTS_DIR.exists():
        return []
    return sorted(
        p.name for p in PARTS_DIR.iterdir() if (p / "spec.toml").exists() and (p / "part.py").exists()
    )
