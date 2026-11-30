#!/usr/bin/env python3
"""Flag words GLOSSARY.md says to avoid, in lines a change adds.

    scripts/glossary-lint.py --base origin/main   lines added since the merge-base with a ref (CI)
    scripts/glossary-lint.py --staged             lines staged for commit (the pre-commit hook)
    scripts/glossary-lint.py --diff FILE          lines added by a unified diff in FILE (its tests)
    scripts/glossary-lint.py --stdin              each stdin line, as if added (its tests)

Enforced mechanically: every multi-word or hyphenated _Avoid_ term (a phrase means the concept,
never ordinary English), plus the distinctive single words in DISTINCTIVE. Everyday words on the Avoid lists
("result", "run", "model", "size") are ordinary in code, so the reviewer judges those by meaning,
see CODING_STANDARDS.md; that is also why "plate" and the JSON key `gate` need no allowlist. A line
containing `glossary-ok` is skipped. Exit 0 clean, 1 findings, 2 usage or git error.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path
from typing import NamedTuple

REPO_ROOT = Path(__file__).resolve().parents[1]
GLOSSARY = REPO_ROOT / "GLOSSARY.md"

# Single Avoid words that, in this repo, only ever mean the concept the glossary renamed.
DISTINCTIVE = {"visualisation", "gcode", "infill", "catalogue", "notebook"}

# The glossary defines these words and this lint and its tests quote them; vendored and generated
# files are not ours to word.
EXEMPT = (
    "GLOSSARY.md",
    "scripts/glossary-lint.py",
    "scripts/lint-tests.sh",
    "uv.lock",
    "flake.lock",
    "src/cadgate/preview_page/_vendor/",
)

# Single words usually written with a hyphen in the wild.
WRITTEN_HYPHENATED = {"gcode": r"g[\s-]?code"}

TERM = re.compile(r"^\*\*(?P<term>[^*]+)\*\*:$")
AVOID = re.compile(r"^_Avoid_:\s*(?P<words>.+)$")
HUNK = re.compile(r"^@@ -\d+(?:,(?P<old>\d+))? \+(?P<start>\d+)(?:,(?P<new>\d+))? @@")


class AddedLine(NamedTuple):
    path: str
    number: int
    text: str


def enforced_terms() -> dict[str, str]:
    """Each enforced Avoid word or phrase, mapped to the glossary term to use instead."""
    terms: dict[str, str] = {}
    current = None
    for line in GLOSSARY.read_text().splitlines():
        if match := TERM.match(line.strip()):
            current = match["term"]
        elif (match := AVOID.match(line.strip())) and current:
            for word in (w.strip() for w in match["words"].split(",")):
                if " " in word or "-" in word or word.lower() in DISTINCTIVE:
                    terms[word.lower()] = current
    return terms


def pattern_for(word: str) -> re.Pattern[str]:
    """A whole-word, case-insensitive match. A space or hyphen in the term matches any run of spaces
    or hyphens ("build-plate", "sign off"), a hyphenated compound still counts ("notebook-style"),
    British and American spellings both match ("visualisation", "visualization"; "catalogue",
    "catalog"), and a word written with a hyphen in common use matches it too ("G-code")."""
    if word in WRITTEN_HYPHENATED:
        return re.compile(r"(?<!\w)" + WRITTEN_HYPHENATED[word] + r"(?!\w)", re.IGNORECASE)
    parts = []
    for piece in re.split(r"[\s-]+", word):
        piece = re.escape(piece)
        piece = re.sub(r"is(ation|e|ed|ing)\b", r"i[sz]\1", piece)
        piece = re.sub(r"logue\b", "log(?:ue)?", piece)
        parts.append(piece)
    return re.compile(r"(?<!\w)" + r"[\s-]+".join(parts) + r"(?!\w)", re.IGNORECASE)


def parse_diff(diff: str) -> list[AddedLine]:
    """Every added line of a unified diff, outside EXEMPT. Hunk headers say how many lines follow,
    so an added line whose own text begins "++ " is still content, never a file header."""
    lines: list[AddedLine] = []
    path, number, old_left, new_left = None, 0, 0, 0
    for raw in diff.splitlines():
        if old_left or new_left:
            if raw.startswith("+"):
                if path and not path.startswith(EXEMPT):
                    lines.append(AddedLine(path, number, raw[1:]))
                number += 1
                new_left -= 1
            elif raw.startswith("-"):
                old_left -= 1
            elif raw.startswith(" "):
                number += 1
                old_left -= 1
                new_left -= 1
            continue  # "\ No newline at end of file" and anything else inside a hunk
        if raw.startswith("+++ "):
            path = None if raw == "+++ /dev/null" else raw[6:] if raw.startswith("+++ b/") else raw[4:]
        elif match := HUNK.match(raw):
            number = int(match["start"])
            old_left = int(match["old"] or 1)
            new_left = int(match["new"] or 1)
    return lines


def git_diff(args: list[str]) -> str:
    try:
        return subprocess.run(
            ["git", "diff", "--unified=0", "--no-color", "--no-ext-diff", *args],
            cwd=REPO_ROOT, check=True, capture_output=True, text=True,
        ).stdout
    except subprocess.CalledProcessError as exc:
        print(f"glossary-lint: `git diff {' '.join(args)}` failed: {exc.stderr.strip()}", file=sys.stderr)
        sys.exit(2)


def added_lines(args: argparse.Namespace) -> list[AddedLine]:
    if args.stdin:
        return [AddedLine("<stdin>", n, line.rstrip("\n")) for n, line in enumerate(sys.stdin, 1)]
    if args.diff:
        return parse_diff(Path(args.diff).read_text())
    return parse_diff(git_diff(["--cached"] if args.staged else [f"{args.base}...HEAD"]))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument("--base", help="check lines added since the merge-base with this ref")
    scope.add_argument("--staged", action="store_true", help="check lines staged for commit")
    scope.add_argument("--diff", metavar="FILE", help="check lines added by the unified diff in FILE")
    scope.add_argument("--stdin", action="store_true", help="check each stdin line, as if added")
    args = parser.parse_args()

    terms = enforced_terms()
    patterns = {word: pattern_for(word) for word in terms}
    findings = 0
    for line in added_lines(args):
        if "glossary-ok" in line.text:
            continue
        for word, pattern in patterns.items():
            if pattern.search(line.text):
                print(f"{line.path}:{line.number}: '{word}' is on the Avoid list for **{terms[word]}** (GLOSSARY.md)")
                findings += 1
    if findings:
        print(f"\n{findings} glossary finding(s). Use the glossary term, or mark a deliberate use with `glossary-ok`.")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
