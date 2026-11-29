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
from .paths import BUILD_DIR, all_slugs, build_dir

PREVIEW_PAGE_DIR = Path(__file__).parent / "preview_page"
LISTING_NAME = "parts.json"
NEVER_CHECKED = "not checked"
# A Report exists but cannot be read: the Part was checked, so this is never shown as "not checked".
REPORT_UNREADABLE = "report unreadable"
GATE_RESULTS = ("PASS", "FAIL", "INCONCLUSIVE")


def _last_gate(slug: str) -> tuple[str, str | None]:
    """The gate result and time of this Part's last Report, or "not checked" if it has none."""
    report_path = build_dir(slug) / "report.json"
    if not report_path.is_file():
        return NEVER_CHECKED, None
    try:
        report = json.loads(report_path.read_text())
    except (OSError, ValueError):
        return REPORT_UNREADABLE, None
    gate = report.get("gate") if isinstance(report, dict) else None
    if gate not in GATE_RESULTS:
        return REPORT_UNREADABLE, None
    return gate, report.get("generated_at")


def build_listing(config: GateConfig) -> dict:
    envelope = list(config.target.build_envelope_mm)
    parts = []
    for slug in all_slugs():
        gate, checked_at = _last_gate(slug)
        mesh = build_dir(slug) / f"{slug}.glb"
        # Relative to the build directory, which is what the page is served from.
        preview_path = mesh.relative_to(BUILD_DIR).as_posix() if mesh.is_file() else None
        parts.append(
            {
                "slug": slug,
                "gate": gate,
                "checked_at": checked_at,
                "preview": {"exists": preview_path is not None, "path": preview_path},
                "build_envelope_mm": envelope,
            }
        )
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "printer": config.target.printer,
        "build_envelope_mm": envelope,
        "preview_note": "A Preview is for looking at, never evidence. Only `just check <slug>` decides Print-ready.",
        "parts": parts,
    }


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
    config: GateConfig

    extensions_map = {
        **SimpleHTTPRequestHandler.extensions_map,
        ".glb": "model/gltf-binary",
        ".js": "text/javascript",
        ".json": "application/json",
    }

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
    handler_class = type("Handler", (_Handler,), {"config": config})
    handler = functools.partial(handler_class, directory=str(BUILD_DIR))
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
