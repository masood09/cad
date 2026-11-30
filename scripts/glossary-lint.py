#!/usr/bin/env python3
"""Flag words GLOSSARY.md says to avoid, in lines a change adds.

    scripts/glossary-lint.py --base origin/main   lines added since the merge-base with a ref (CI)
    scripts/glossary-lint.py --staged             lines staged for commit (the pre-commit hook)
    scripts/glossary-lint.py --stdin              lines read from stdin (its own tests)

Enforced mechanically: every multi-word _Avoid_ term (a phrase means the concept, never ordinary
English), plus the distinctive single words in DISTINCTIVE. Everyday words on the Avoid lists
("result", "run", "model", "size") are ordinary in code; the reviewer judges those, see
CODING_STANDARDS.md. A line containing `glossary-ok` is skipped. Exit 0 clean, 1 findings, 2 usage.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
GLOSSARY = REPO_ROOT / "GLOSSARY.md"

# Single Avoid words that, in this repo, only ever mean the concept the glossary renamed.
DISTINCTIVE = {"visualisation", "gcode", "infill", "catalogue", "notebook"}

# The glossary defines these words and this lint and its tests quote them; vendored and generated
# files are not ours to word.
EXEMPT = (
    "GLOSSARY.md",
    "scripts/glossary-lint.py",
    "scripts/glossary-lint-tests.sh",
    "uv.lock",
    "flake.lock",
    "src/cadgate/preview_page/_vendor/",
)

TERM = re.compile(r"^\*\*(?P<term>[^*]+)\*\*:$")
AVOID = re.compile(r"^_Avoid_:\s*(?P<words>.+)$")


def enforced_terms() -> dict[str, str]:
    """Each enforced Avoid word or phrase, mapped to the glossary term to use instead."""
    terms: dict[str, str] = {}
    current = None
    for line in GLOSSARY.read_text().splitlines():
        if match := TERM.match(line.strip()):
            current = match["term"]
        elif (match := AVOID.match(line.strip())) and current:
            for word in (w.strip() for w in match["words"].split(",")):
                if " " in word or word.lower() in DISTINCTIVE:
                    terms[word.lower()] = current
    return terms


def added_lines(args: argparse.Namespace) -> list[tuple[str, int, str]]:
    """(file, line number, text) for every added line in scope."""
    if args.stdin:
        return [("<stdin>", n, line.rstrip("\n")) for n, line in enumerate(sys.stdin, 1)]
    diff_args = ["--cached"] if args.staged else [f"{args.base}...HEAD"]
    diff = subprocess.run(
        ["git", "diff", "--unified=0", "--no-color", *diff_args],
        cwd=REPO_ROOT, check=True, capture_output=True, text=True,
    ).stdout
    lines, path, number = [], None, 0
    for raw in diff.splitlines():
        if raw.startswith("+++ "):
            path = None if raw == "+++ /dev/null" else raw[6:]
        elif raw.startswith("@@"):
            number = int(re.search(r"\+(\d+)", raw)[1])
        elif raw.startswith("+") and path and not path.startswith(EXEMPT):
            lines.append((path, number, raw[1:]))
            number += 1
    return lines


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument("--base", help="check lines added since the merge-base with this ref")
    scope.add_argument("--staged", action="store_true", help="check lines staged for commit")
    scope.add_argument("--stdin", action="store_true", help="check lines read from stdin")
    args = parser.parse_args()

    terms = enforced_terms()
    # Whole words or phrases only, case-insensitive; a hyphen counts as a space ("build-plate").
    patterns = {
        word: re.compile(r"(?<![\w-])" + r"[\s-]+".join(map(re.escape, word.split())) + r"(?![\w-])", re.I)
        for word in terms
    }
    findings = 0
    for path, number, text in added_lines(args):
        if "glossary-ok" in text:
            continue
        for word, pattern in patterns.items():
            if pattern.search(text):
                print(f"{path}:{number}: '{word}' is on the Avoid list for **{terms[word]}** (GLOSSARY.md)")
                findings += 1
    if findings:
        print(f"\n{findings} glossary finding(s). Use the glossary term, or mark a deliberate use with `glossary-ok`.")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
