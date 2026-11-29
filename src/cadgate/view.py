"""`cadgate view`: the Part listing, and the local page that shows each Part's Preview.

A Preview is for looking at, never evidence. This module only reads what `cadgate check` already
wrote (each Part's last Report and Preview mesh); it never runs the gate and never decides anything.
"""

from __future__ import annotations

import functools
import json
import os
import shutil
import threading
import webbrowser
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .config import GateConfig
from .paths import BUILD_DIR, all_slugs, preview_path, report_path

PREVIEW_PAGE_DIR = Path(__file__).parent / "preview_page"
LISTING_NAME = "parts.json"
NEVER_CHECKED = "not checked"
# A Report exists but cannot be read: the Part was checked, so this is never shown as "not checked".
REPORT_UNREADABLE = "report unreadable"
GATE_RESULTS = ("PASS", "FAIL", "INCONCLUSIVE")


def _last_gate(slug: str) -> str:
    """The gate result of this Part's last Report, or "not checked" if it has none."""
    report = report_path(slug)
    if not report.is_file():
        return NEVER_CHECKED
    try:
        parsed = json.loads(report.read_text())
    except (OSError, ValueError):
        return REPORT_UNREADABLE
    gate = parsed.get("gate") if isinstance(parsed, dict) else None
    return gate if gate in GATE_RESULTS else REPORT_UNREADABLE


def build_listing(config: GateConfig) -> dict:
    """Per Part: Slug, last gate result, whether a Preview exists and where, and the Build Envelope."""
    envelope = list(config.target.build_envelope_mm)
    parts = []
    for slug in all_slugs():
        mesh = preview_path(slug)
        # Relative to the build directory, which is what the page is served from.
        path = mesh.relative_to(BUILD_DIR).as_posix() if mesh.is_file() else None
        parts.append(
            {
                "slug": slug,
                "gate": _last_gate(slug),
                "preview": {"exists": path is not None, "path": path},
                "build_envelope_mm": envelope,
            }
        )
    return {"generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "parts": parts}


def _write_listing(config: GateConfig) -> Path:
    # Written beside and then swapped in, so a request served mid-write never sees half a file.
    listing_path = BUILD_DIR / LISTING_NAME
    partial = listing_path.with_name(f".{LISTING_NAME}.{os.getpid()}.{threading.get_ident()}")
    partial.write_text(json.dumps(build_listing(config), indent=2) + "\n")
    os.replace(partial, listing_path)
    return listing_path


def write_site(config: GateConfig) -> Path:
    """Write the listing and the page into the build directory. Returns the listing's path."""
    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    # Slugs are kebab-case, so nothing here (files, and the `_vendor` directory) can collide with one.
    for item in PREVIEW_PAGE_DIR.iterdir():
        target = BUILD_DIR / item.name
        if item.is_dir():
            shutil.rmtree(target, ignore_errors=True)
            shutil.copytree(item, target)
        else:
            shutil.copyfile(item, target)
    return _write_listing(config)


class _Handler(SimpleHTTPRequestHandler):
    extensions_map = {
        **SimpleHTTPRequestHandler.extensions_map,
        ".glb": "model/gltf-binary",
        ".js": "text/javascript",
        ".json": "application/json",
    }

    def __init__(self, *args, config: GateConfig, **kwargs) -> None:
        self.config = config  # set before super().__init__, which handles the request
        super().__init__(*args, **kwargs)

    def end_headers(self) -> None:
        # Refresh-by-hand must show the latest check, never a cached mesh or listing.
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_GET(self) -> None:
        # The one non-static touch: the listing is rewritten when asked for, so a hand refresh after
        # `just check` shows that check's gate result beside its new mesh, never a stale badge.
        if self.path.split("?", 1)[0] == "/" + LISTING_NAME:
            _write_listing(self.config)
        super().do_GET()


def serve(config: GateConfig, port: int) -> None:
    """A plain static file server over the build directory, on localhost only. No live reload."""
    handler = functools.partial(_Handler, config=config, directory=str(BUILD_DIR))
    with ThreadingHTTPServer(("127.0.0.1", port), handler) as httpd:
        host, bound_port = httpd.server_address[:2]
        url = f"http://{host}:{bound_port}/"
        print(f"Preview page: {url}  (localhost only; Ctrl-C to stop)")
        print("Refresh by hand after `just check`. A Preview is never evidence.")
        webbrowser.open(url)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print()
