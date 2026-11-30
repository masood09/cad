#!/usr/bin/env bash
# The glossary lint's own tests: single lines through --stdin, a unified diff through --diff (the
# parser `--base` and `--staged` use), and a git failure.
set -u
cd "$(dirname "$0")/.."
pass=0; fail=0
lint() { uv run python scripts/glossary-lint.py "$@"; }
ok() { pass=$((pass+1)); }
wrong() { echo "WRONG $*"; fail=$((fail+1)); }
expect() { # exit-code line
  printf '%s\n' "$2" | lint --stdin >/dev/null; local code=$?
  if [ "$code" = "$1" ]; then ok; else wrong "exit=$code (want $1): $2"; fi
}

# Avoided phrases, in any case, spacing or hyphenation
expect 1 'plate.name = "build-plate";'
expect 1 'The Build Plate holds it'
expect 1 'a 3D view of the Part'
expect 1 'too thin   wall here'
# A distinctive single word, British or American, alone or in a hyphenated compound
expect 1 'colour visualisation'
expect 1 'colour visualization'
expect 1 'a notebook-style script'
# Ordinary English, the kept word "plate", a marked deliberate use, and a near miss
expect 0 'the plate grid'
expect 0 'run the gate; the result; the size'
expect 0 'build plate, quoted on purpose  # glossary-ok'
expect 0 'rebuild platesetting'

# A diff: only added lines count, at their new line numbers; "++ " text inside a hunk is content,
# not a file header; exempt files are skipped.
diff=$(mktemp)
cat > "$diff" <<'DIFF'
diff --git a/docs/a.md b/docs/a.md
--- a/docs/a.md
+++ b/docs/a.md
@@ -3,2 +3,3 @@
-the old build plate line
+++ the Build Envelope is fine
+the build plate is not
+a third line
diff --git a/GLOSSARY.md b/GLOSSARY.md
--- a/GLOSSARY.md
+++ b/GLOSSARY.md
@@ -1 +1 @@
-x
+_Avoid_: print bed, build plate
DIFF
out=$(lint --diff "$diff"); code=$?
if [ "$code" = 1 ] && [ "$out" = "$(printf '%s\n\n%s' \
     "docs/a.md:4: 'build plate' is on the Avoid list for **Build Envelope** (GLOSSARY.md)" \
     "1 glossary finding(s). Use the glossary term, or mark a deliberate use with \`glossary-ok\`.")" ]; then ok
else wrong "diff: exit=$code"; echo "$out"; fi
rm -f "$diff"

# A base git cannot diff against is a clear usage error (exit 2), not a traceback.
out=$(lint --base no-such-ref-anywhere 2>&1); code=$?
if [ "$code" = 2 ] && echo "$out" | grep -q '^glossary-lint: `git diff' && ! echo "$out" | grep -q Traceback; then ok
else wrong "bad base: exit=$code"; echo "$out"; fi

echo "glossary lint tests: $pass ok, $fail wrong"
[ "$fail" = 0 ]
