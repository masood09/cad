#!/usr/bin/env bash
# The glossary lint's own tests: each line is fed to it alone, with the exit code it must give.
set -u
cd "$(dirname "$0")/.."
pass=0; fail=0
expect() { # exit-code line
  printf '%s\n' "$2" | uv run python scripts/glossary-lint.py --stdin >/dev/null; local code=$?
  if [ "$code" = "$1" ]; then pass=$((pass+1)); else echo "WRONG exit=$code (want $1): $2"; fail=$((fail+1)); fi
}
# Avoided phrases, in any case, spacing or hyphenation
expect 1 'plate.name = "build-plate";'
expect 1 'The Build Plate holds it'
expect 1 'a 3D view of the Part'
expect 1 'too thin   wall here'
# A distinctive single word
expect 1 'colour visualisation'
# Ordinary English, the kept word "plate", a marked deliberate use, and a near miss
expect 0 'the plate grid'
expect 0 'run the gate; the result; the size'
expect 0 'build plate, quoted on purpose  # glossary-ok'
expect 0 'rebuild platesetting'
echo "glossary lint tests: $pass ok, $fail wrong"
[ "$fail" = 0 ]
