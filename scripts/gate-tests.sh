#!/usr/bin/env bash
# Throwaway verification of the Check Gate's decision paths. Creates temporary Parts under
# parts/, runs the gate on each, prints the verdict and exit code, then removes them.
set -u
cd "$(dirname "$0")/.."   # run from the repo root: parts/ and build/ live there

pass=0; fail=0
report() { # name expected_exit
  local name="$1" expected="$2" verdict
  verdict=$(jq -r .gate "build/$name/report.json" 2>/dev/null || echo "NO-REPORT")
  if [ "$code" = "$expected" ] && [ "$verdict" = "$3" ]; then
    printf 'ok    %-16s gate=%-12s exit=%s\n' "$name" "$verdict" "$code"; pass=$((pass+1))
  else
    printf 'WRONG %-16s gate=%-12s exit=%s (expected exit=%s gate=%s)\n' "$name" "$verdict" "$code" "$expected" "$3"; fail=$((fail+1))
  fi
  jq -r '.checks[] | "         \(.name): \(.status)"' "build/$name/report.json" 2>/dev/null
}

# --- 1. thin walls: a closed box with 0.5 mm walls -------------------------------------
mkdir -p parts/t-thin-wall
cat > parts/t-thin-wall/part.py <<'EOF'
from build123d import Box, Pos

def model(dimensions):
    outer = Box(40, 40, 20)
    cavity = Pos(0, 0, 0.5) * Box(39, 39, 19)
    return outer - cavity
EOF
cat > parts/t-thin-wall/spec.toml <<'EOF'
slug = "t-thin-wall"
[orientation]
name = "upright"
[dimensions]
width = 40.0
depth = 40.0
height = 20.0
EOF
just check t-thin-wall >/tmp/t1.log 2>&1; code=$?
report t-thin-wall 1 FAIL
jq -r '.checks[] | select(.name=="minimum-wall") | "         thinnest wall between: \(.detail.thinnest_wall_between_mm)"' build/t-thin-wall/report.json 2>/dev/null

# --- 2. dimension mismatch -------------------------------------------------------------
mkdir -p parts/t-dim-mismatch
cat > parts/t-dim-mismatch/part.py <<'EOF'
from build123d import Box

def model(dimensions):
    return Box(45, dimensions["depth"], dimensions["height"])  # width ignored: 45, not 40
EOF
cat > parts/t-dim-mismatch/spec.toml <<'EOF'
slug = "t-dim-mismatch"
[orientation]
name = "upright"
[dimensions]
width = 40.0
depth = 12.0
height = 20.0
EOF
just check t-dim-mismatch >/tmp/t2.log 2>&1; code=$?
report t-dim-mismatch 1 FAIL

# --- 2b. a shell thick enough to pass --------------------------------------------------
mkdir -p parts/t-shell-ok
cat > parts/t-shell-ok/part.py <<'EOF'
from build123d import Box, Pos

def model(dimensions):
    outer = Box(40, 40, 20)
    cavity = Pos(0, 0, 1.0) * Box(36, 36, 18)  # 2 mm walls
    return outer - cavity
EOF
cat > parts/t-shell-ok/spec.toml <<'EOF'
slug = "t-shell-ok"
[orientation]
name = "upright"
[dimensions]
width = 40.0
depth = 40.0
height = 20.0
EOF
just check t-shell-ok >/tmp/t2b.log 2>&1; code=$?
report t-shell-ok 0 PASS

# --- 2c. a bore diameter: declared, unmeasurable, but not a blocker --------------------
mkdir -p parts/t-bore-declared
cat > parts/t-bore-declared/part.py <<'EOF'
from build123d import Box, Pos, Cylinder

def model(dimensions):
    body = Box(40, 12, 20)
    bore = Cylinder(dimensions["bore_diameter"] / 2.0, 60)
    return body - bore
EOF
cat > parts/t-bore-declared/spec.toml <<'EOF'
slug = "t-bore-declared"
[orientation]
name = "upright"
[dimensions]
width = 40.0
depth = 12.0
height = 20.0
bore_diameter = 8.0
EOF
just check t-bore-declared >/tmp/t2c.log 2>&1; code=$?
report t-bore-declared 0 PASS

# --- 2d. a Part script that raises mid-build -------------------------------------------
mkdir -p parts/t-broken-build
cat > parts/t-broken-build/part.py <<'EOF'
from build123d import Box

def model(dimensions):
    return Box(dimensions["width"], undefined_name, 10)
EOF
cat > parts/t-broken-build/spec.toml <<'EOF'
slug = "t-broken-build"
[orientation]
name = "upright"
[dimensions]
width = 40.0
EOF
just check t-broken-build >/tmp/t2d.log 2>&1; code=$?
report t-broken-build 1 FAIL

# --- 3. does not fit the Build Envelope ------------------------------------------------
mkdir -p parts/t-oversize
cat > parts/t-oversize/part.py <<'EOF'
from build123d import Box

def model(dimensions):
    return Box(300, 10, 10)
EOF
cat > parts/t-oversize/spec.toml <<'EOF'
slug = "t-oversize"
[orientation]
name = "upright"
[dimensions]
EOF
just check t-oversize >/tmp/t3.log 2>&1; code=$?
report t-oversize 1 FAIL

# --- 4. Interface: export from one Part, import into another ---------------------------
mkdir -p parts/t-interface-source parts/t-interface-user
cat > parts/t-interface-source/part.py <<'EOF'
from build123d import Box

def model(dimensions):
    return Box(30, 30, dimensions["plate_thickness"])
EOF
cat > parts/t-interface-source/spec.toml <<'EOF'
slug = "t-interface-source"
[orientation]
name = "upright"
[dimensions]
plate_thickness = 6.0
[interface]
plate_thickness = 6.0
EOF
cat > parts/t-interface-user/part.py <<'EOF'
from build123d import Box

def model(dimensions):
    return Box(40, 12, dimensions["plate_thickness"] * 3)
EOF
cat > parts/t-interface-user/spec.toml <<'EOF'
slug = "t-interface-user"
[orientation]
name = "upright"
[dimensions]
width = 40.0
depth = 12.0
[[import]]
slug = "t-interface-source"
interface = "plate_thickness"
as = "plate_thickness"
EOF
just check t-interface-user >/tmp/t4.log 2>&1; code=$?
report t-interface-user 0 PASS
echo "         imported dimension source: $(jq -r '.spec.dimensions[] | select(.name=="plate_thickness") | .source' build/t-interface-user/report.json)"

# --- 5. Interface cycle ---------------------------------------------------------------
cat > parts/t-interface-source/spec.toml <<'EOF'
slug = "t-interface-source"
[orientation]
name = "upright"
[dimensions]
plate_thickness = 6.0
[interface]
plate_thickness = 6.0
[[import]]
slug = "t-interface-user"
interface = "plate_thickness"
EOF
just check t-interface-source >/tmp/t5.log 2>&1; code=$?
if [ "$code" = 1 ] && grep -q "Interface cycle" /tmp/t5.log; then
  echo 'ok    t-cycle          SpecError raised for a one-way rule'; pass=$((pass+1))
else
  echo 'WRONG t-cycle          exit='"$code"; sed -n '1,6p' /tmp/t5.log; fail=$((fail+1))
fi
cat > parts/t-interface-source/spec.toml <<'EOF'
slug = "t-interface-source"
[orientation]
name = "upright"
[dimensions]
plate_thickness = 6.0
[interface]
plate_thickness = 6.0
EOF
# importing an Interface that is not exported
cat >> parts/t-interface-user/spec.toml <<'EOF'
EOF
sed -i 's/interface = "plate_thickness"/interface = "not_exported"/' parts/t-interface-user/spec.toml
just check t-interface-user >/tmp/t6.log 2>&1; code=$?
if [ "$code" = 1 ] && grep -q "is not exported by" /tmp/t6.log; then
  echo 'ok    t-missing-interface  rejected with the export list'; pass=$((pass+1))
else
  echo 'WRONG t-missing-interface exit='"$code"; sed -n '1,6p' /tmp/t6.log; fail=$((fail+1))
fi

# --- 6. Part script that raises -------------------------------------------------------
mkdir -p parts/t-broken
cat > parts/t-broken/part.py <<'EOF'
from build123d import Box

def model(dimensions):
    return Box(dimensions["width"], dimensions["nope"], 10)
EOF
cat > parts/t-broken/spec.toml <<'EOF'
slug = "t-broken"
[orientation]
name = "upright"
[dimensions]
width = 40.0
EOF
just check t-broken >/tmp/t7.log 2>&1; code=$?
report t-broken 1 FAIL

# --- 7. Spec declares nothing measurable -> gate cannot decide ------------------------
mkdir -p parts/t-unmeasurable
cat > parts/t-unmeasurable/part.py <<'EOF'
from build123d import Box

def model(dimensions):
    return Box(40, 12, 20)
EOF
cat > parts/t-unmeasurable/spec.toml <<'EOF'
slug = "t-unmeasurable"
[orientation]
name = "upright"
[dimensions]
bore_diameter = 8.0
fillet_radius = 3.0
EOF
just check t-unmeasurable >/tmp/t8.log 2>&1; code=$?
report t-unmeasurable 2 INCONCLUSIVE

# --- 8. Print Orientation actually changes the measured box ---------------------------
mkdir -p parts/t-orientation
cat > parts/t-orientation/part.py <<'EOF'
from build123d import Box

def model(dimensions):
    return Box(100, 10, 20)  # long along X
EOF
cat > parts/t-orientation/spec.toml <<'EOF'
slug = "t-orientation"
[orientation]
name = "on-left-side"   # 90 deg about Y: the long axis stands up, so Z becomes 100
[dimensions]
width = 20.0
depth = 10.0
height = 100.0
EOF
just check t-orientation >/tmp/t9.log 2>&1; code=$?
report t-orientation 0 PASS
echo "         measured size with Print Orientation: $(jq -r '.measured.size_mm | @csv' build/t-orientation/report.json)"

# --- 9. Print File refused when the gate failed ---------------------------------------
just print-file t-thin-wall >/tmp/t10.log 2>&1; code=$?
if [ "$code" = 1 ] && grep -q "refusing to emit a Print File" /tmp/t10.log; then
  echo 'ok    t-printfile-refusal  gate failure blocks the Print File'; pass=$((pass+1))
else
  echo 'WRONG t-printfile-refusal exit='"$code"; sed -n '1,8p' /tmp/t10.log; fail=$((fail+1))
fi

# --- 10. Frozen Spec is detected from Print Log ---------------------------------------
echo '2026-01-01 | rev 1 | PLA | upright | broke at the wall | thicken the wall' >> parts/t-orientation/print-log.md
just check t-orientation >/tmp/t11.log 2>&1; code=$?
frozen=$(jq -r .spec.frozen build/t-orientation/report.json)
if [ "$frozen" = "true" ]; then
  echo 'ok    t-frozen         Print Log entry makes the Spec Frozen'; pass=$((pass+1))
else
  echo 'WRONG t-frozen         frozen='"$frozen"; fail=$((fail+1))
fi

# --- 11. gate overrides may tighten only (a loosened number is ignored, loudly) -------
mkdir -p parts/t-loosen
cat > parts/t-loosen/part.py <<'EOF'
from build123d import Box

def model(dimensions):
    return Box(41.0, 12, 20)  # 1 mm off the requested width
EOF
cat > parts/t-loosen/spec.toml <<'EOF'
slug = "t-loosen"
[orientation]
name = "upright"
[dimensions]
width = 40.0
depth = 12.0
height = 20.0
[gate]
spec_tolerance_mm = 5.0
EOF
just check t-loosen >/tmp/t12.log 2>&1; code=$?
if jq -e '.warnings[] | select(test("only tighten"))' build/t-loosen/report.json >/dev/null 2>&1 \
   && [ "$code" = 1 ]; then
  echo 'ok    t-loosen         loosening ignored and said so; gate still failed the 1mm error'; pass=$((pass+1))
else
  echo 'WRONG t-loosen exit='"$code"; tail -12 /tmp/t12.log; fail=$((fail+1))
fi

# --- 11e. Minimum Wall overrides: tightening means DEEPER, and must reach the kernel ----
# A 3 mm thick plate: the kernel erodes it at 1.2 and 1.4 and destroys it at 2.0. Same geometry
# twice — with no override it passes the repo default of 1.2; with a tightened 2.0 it must fail,
# and the Report must say 2.0. Otherwise the override was printed and never used.
mkdir -p parts/t-wall-baseline parts/t-wall-tighten
for slug in t-wall-baseline t-wall-tighten; do
  mkdir -p parts/$slug
  cat > parts/$slug/part.py <<'EOF'
from build123d import Box

def model(dimensions):
    return Box(dimensions["width"], dimensions["depth"], dimensions["height"])
EOF
  cat > parts/$slug/spec.toml <<EOF
slug = "$slug"
[orientation]
name = "upright"
[dimensions]
width = 40.0
depth = 40.0
height = 3.0
EOF
  if [ "$slug" = "t-wall-tighten" ]; then
    printf '[gate]\nminimum_wall_mm = 2.0\n' >> parts/$slug/spec.toml
  fi
done

just check t-wall-baseline >/tmp/t16.log 2>&1; code=$?
if [ "$code" = 0 ] && jq -e '.checks[] | select(.name=="minimum-wall") | select(.detail.minimum_wall_mm == 1.2)' \
   build/t-wall-baseline/report.json >/dev/null 2>&1; then
  echo 'ok    t-wall-baseline    3mm plate passes the repo default of 1.2'; pass=$((pass+1))
else
  echo 'WRONG t-wall-baseline exit='"$code"; tail -12 /tmp/t16.log; fail=$((fail+1))
fi

just check t-wall-tighten >/tmp/t17.log 2>&1; code=$?
if [ "$code" = 1 ] && jq -e '.checks[] | select(.name=="minimum-wall") | select(.detail.minimum_wall_mm == 2.0)' \
   build/t-wall-tighten/report.json >/dev/null 2>&1 \
   && jq -e '.spec.effective_rules.minimum_wall_mm == 2.0' build/t-wall-tighten/report.json >/dev/null 2>&1; then
  echo 'ok    t-wall-tighten     tightened 2.0mm reached the kernel and failed the same Part'; pass=$((pass+1))
else
  echo 'WRONG t-wall-tighten exit='"$code"; tail -12 /tmp/t17.log; fail=$((fail+1))
fi

# --- 11f. a loosened Minimum Wall is ignored, loudly -------------------------------------
mkdir -p parts/t-wall-loosen
cp parts/t-thin-wall/part.py parts/t-wall-loosen/part.py
cat > parts/t-wall-loosen/spec.toml <<'EOF'
slug = "t-wall-loosen"
[orientation]
name = "upright"
[dimensions]
width = 40.0
depth = 40.0
height = 20.0
[gate]
minimum_wall_mm = 0.4
EOF
just check t-wall-loosen >/tmp/t18.log 2>&1; code=$?
if jq -e '.warnings[] | select(test("deeper Minimum Wall"))' build/t-wall-loosen/report.json >/dev/null 2>&1 \
   && jq -e '.spec.effective_rules.minimum_wall_mm == 1.2' build/t-wall-loosen/report.json >/dev/null 2>&1 \
   && [ "$code" = 1 ]; then
  echo 'ok    t-wall-loosen      0.4mm request rejected; tightening means deeper'; pass=$((pass+1))
else
  echo 'WRONG t-wall-loosen exit='"$code"; tail -12 /tmp/t18.log; fail=$((fail+1))
fi

# --- 11g. Named Views are true parallel projections --------------------------------------
# A camera placed off the axis through the Part's centre looks at the Part from one side, and the
# resulting "orthographic" view quietly lies about size in X and Y by different amounts. This test
# measures a known box through the real camera code.
mkdir -p parts/t-view-box
cat > parts/t-view-box/part.py <<'EOF'
from build123d import Box

def model(dimensions):
    return Box(dimensions["width"], dimensions["depth"], dimensions["height"])
EOF
cat > parts/t-view-box/spec.toml <<'EOF'
slug = "t-view-box"
[orientation]
name = "upright"
[dimensions]
width = 70.0
depth = 30.0
height = 15.0
EOF
just check t-view-box >/tmp/t19.log 2>&1; code=$?
uv run python - >/tmp/t20.log 2>&1 <<'PYEOF'
import sys
from build123d import Box
from cadgate.views import _project, _view_up

shape = Box(70.0, 30.0, 15.0)
cameras = {
    "front": ((0, -1, 0), (0, 0, 1), (70.0, 15.0)),
    "top": ((0, 0, 1), (0, 1, 0), (70.0, 30.0)),
    "right": ((1, 0, 0), (0, 0, 1), (30.0, 15.0)),
}
bb = shape.bounding_box()
centre = tuple(float(v) for v in bb.center())
bad = []
for view, (direction, up, expected) in cameras.items():
    visible, hidden = _project(shape, direction, 400.0, centre, _view_up(direction, up))
    xs, ys = [], []
    for edge in list(visible) + list(hidden):
        box = edge.bounding_box()
        xs += [box.min.X, box.max.X]
        ys += [box.min.Y, box.max.Y]
    got = sorted([max(xs) - min(xs), max(ys) - min(ys)])
    want = sorted(expected)
    if any(abs(got_value - want_value) > 0.05 for got_value, want_value in zip(got, want)):
        bad.append(f"{view}: projected {got}mm, expected {want}mm")
print("\n".join(bad) if bad else "projection extents match the box")
sys.exit(1 if bad else 0)
PYEOF
if [ "$?" = 0 ] && [ "$code" = 0 ]; then
  echo 'ok    t-view-box       front/top/right project at true size'; pass=$((pass+1))
else
  echo 'WRONG t-view-box'; cat /tmp/t20.log; tail -8 /tmp/t19.log; fail=$((fail+1))
fi

# --- 11b. unknown slug and bad slug ---------------------------------------------------
just check no-such-part >/tmp/t14.log 2>&1; code=$?
if [ "$code" = 3 ]; then
  echo 'ok    t-unknown-slug     exit 3: nothing to do'; pass=$((pass+1))
else
  echo 'WRONG t-unknown-slug exit='"$code"; fail=$((fail+1))
fi
just check Bad_Slug >/tmp/t15.log 2>&1; code=$?
if [ "$code" != 0 ]; then
  echo 'ok    t-bad-slug         rejected (exit '"$code"')'; pass=$((pass+1))
else
  echo 'WRONG t-bad-slug accepted a non-kebab slug'; fail=$((fail+1))
fi

# --- 11c. interop STL, from a Part never checked: nothing under build/ may be assumed -----------
mkdir -p parts/t-stl && rm -rf build/t-stl
printf 'from build123d import Box\n\ndef model(dimensions):\n    return Box(30, 20, 10)\n' > parts/t-stl/part.py
printf 'slug = "t-stl"\n[orientation]\nname = "upright"\n[dimensions]\nwidth = 30.0\ndepth = 20.0\nheight = 10.0\n' > parts/t-stl/spec.toml
just stl t-stl >/tmp/t16.log 2>&1; code=$?
if [ "$code" = 0 ] && [ -f build/t-stl/t-stl.stl ]; then
  echo 'ok    t-stl              interop mesh written'; pass=$((pass+1))
else
  echo 'WRONG t-stl exit='"$code"; tail -6 /tmp/t16.log; fail=$((fail+1))
fi

# --- 12. 3MF Print File round-trip ----------------------------------------------------
just print-file demo-plate >/tmp/t13.log 2>&1; code=$?
if [ "$code" = 0 ]; then
  echo 'ok    t-3mf            Print File written and self-checked'; pass=$((pass+1))
else
  echo 'WRONG t-3mf exit='"$code"; tail -8 /tmp/t13.log; fail=$((fail+1))
fi

# --- 13. Preview: every check writes a GLB from the shape the gate measured ------------
mkdir -p parts/t-preview
cat > parts/t-preview/part.py <<'EOF'
from build123d import Box

def model(dimensions):
    return Box(dimensions["width"], dimensions["depth"], dimensions["height"])
EOF
cat > parts/t-preview/spec.toml <<'EOF'
slug = "t-preview"
[orientation]
name = "upright"
[dimensions]
width = 30.0
depth = 20.0
height = 10.0
EOF
just check t-preview >/tmp/t21.log 2>&1; code=$?
glb=build/t-preview/t-preview.glb
if [ "$code" = 0 ] && [ "$(head -c 4 "$glb" 2>/dev/null)" = "glTF" ] \
   && jq -e --arg p "$PWD/$glb" '.artifacts.preview == $p and (.preview_note | test("never evidence"))' build/t-preview/report.json >/dev/null 2>&1; then
  echo 'ok    t-preview          binary glTF Preview written and listed in the Report'; pass=$((pass+1))
else
  echo 'WRONG t-preview exit='"$code"; jq -c .artifacts build/t-preview/report.json; tail -6 /tmp/t21.log; fail=$((fail+1))
fi

# --- 13b. a Part whose script now fails leaves no Preview at all, not the stale one ------
cat > parts/t-preview/part.py <<'EOF'
def model(dimensions):
    raise RuntimeError("this Part script fails on purpose")
EOF
just check t-preview >/tmp/t22.log 2>&1; code=$?
if [ "$code" = 1 ] && [ ! -e "$glb" ] \
   && jq -e '.artifacts | has("preview") and .preview == null' build/t-preview/report.json >/dev/null 2>&1; then
  echo 'ok    t-preview-stale    failed script: old GLB deleted, Preview artifact null'; pass=$((pass+1))
else
  echo 'WRONG t-preview-stale exit='"$code"; ls -l "$glb"; jq -c .artifacts build/t-preview/report.json; fail=$((fail+1))
fi

# --- 13b2. a Spec that cannot be read leaves no Preview either -----------------------------
printf 'from build123d import Box\n\ndef model(dimensions):\n    return Box(30, 20, 10)\n' > parts/t-preview/part.py
just check t-preview >/tmp/t22b.log 2>&1
had_glb=$([ -f "$glb" ] && echo yes || echo no)
cp parts/t-preview/spec.toml /tmp/t-preview-spec.toml
echo 'this is = not [ toml' > parts/t-preview/spec.toml
just check t-preview >/tmp/t22c.log 2>&1; code=$?
cp /tmp/t-preview-spec.toml parts/t-preview/spec.toml
if [ "$had_glb" = yes ] && [ "$code" = 1 ] && [ ! -e "$glb" ] \
   && jq -e '.artifacts | has("preview") and .preview == null' build/t-preview/report.json >/dev/null 2>&1; then
  echo 'ok    t-preview-badspec  unreadable Spec: old GLB deleted, Preview artifact null'; pass=$((pass+1))
else
  echo 'WRONG t-preview-badspec had_glb='"$had_glb"' exit='"$code"; ls -l "$glb"; jq -c .artifacts build/t-preview/report.json; tail -4 /tmp/t22c.log; fail=$((fail+1))
fi

# --- 13c. a failed Preview export is a warning, and never moves the verdict --------------
# The same Part twice: once normally, once with a directory squatting on the GLB path so the
# real exporter cannot write it. Gate, exit code and every other Report field must match.
mkdir -p parts/t-preview-blocked
cp parts/t-shell-ok/part.py parts/t-preview-blocked/part.py
sed 's/t-shell-ok/t-preview-blocked/' parts/t-shell-ok/spec.toml > parts/t-preview-blocked/spec.toml
blocked=build/t-preview-blocked
just check t-preview-blocked >/tmp/t23.log 2>&1; code_ok=$?
# The Report with everything a Preview may change taken out: what must not move.
without_preview() { jq -c 'del(.generated_at, .artifacts) | .warnings |= map(select(test("Preview") | not))' "$1" 2>/dev/null; }
without_preview $blocked/report.json >/tmp/t23.verdict
rm -f $blocked/t-preview-blocked.glb && mkdir -p $blocked/t-preview-blocked.glb
just check t-preview-blocked >/tmp/t24.log 2>&1; code=$?
if [ "$code" = "$code_ok" ] && [ "$code" = 0 ] \
   && [ "$(without_preview $blocked/report.json)" = "$(cat /tmp/t23.verdict)" ] \
   && jq -e '.artifacts | has("preview") and .preview == null' $blocked/report.json >/dev/null 2>&1 \
   && jq -e '.warnings[] | select(test("Preview"))' $blocked/report.json >/dev/null 2>&1; then
  echo 'ok    t-preview-blocked  export failure warned; gate, exit code and Report otherwise unchanged'; pass=$((pass+1))
else
  echo 'WRONG t-preview-blocked exit='"$code"' (unblocked exit='"$code_ok"')'
  jq -c '{gate, artifacts, warnings}' $blocked/report.json; tail -6 /tmp/t24.log; fail=$((fail+1))
fi

# --- 14. `cadgate view --no-serve`: the Part listing the Preview page reads ---------------
# Five Parts: one passing, one failing, one never checked, one whose Part script is broken, and one
# whose Report is unreadable. The listing
# must name every one, carry its last Verdict, and say whether a Preview mesh exists.
for slug in t-listing-pass t-listing-fail t-listing-never t-listing-broken t-listing-garbled; do
  mkdir -p parts/$slug
  cat > parts/$slug/spec.toml <<EOF
slug = "$slug"
[orientation]
name = "upright"
[dimensions]
width = 30.0
depth = 20.0
height = 10.0
EOF
done
for slug in t-listing-pass t-listing-never t-listing-garbled; do
  printf 'from build123d import Box\n\ndef model(dimensions):\n    return Box(30, 20, 10)\n' > parts/$slug/part.py
done
printf 'from build123d import Box\n\ndef model(dimensions):\n    return Box(45, 20, 10)\n' > parts/t-listing-fail/part.py
printf 'def model(dimensions):\n    raise RuntimeError("broken on purpose")\n' > parts/t-listing-broken/part.py
rm -rf build/t-listing-never
just check t-listing-pass >/tmp/t25.log 2>&1
just check t-listing-fail >/tmp/t26.log 2>&1
just check t-listing-broken >/tmp/t27.log 2>&1
# A Report that exists but cannot be read: the Part was checked, so it must not pass for "not checked".
rm -rf build/t-listing-garbled && mkdir -p build/t-listing-garbled && echo '{"gate": ' > build/t-listing-garbled/report.json
uv run cadgate view --no-serve >/tmp/t28.log 2>&1; code=$?
listing=build/parts.json
envelope=$(uv run python -c 'import json, tomllib; print(json.dumps([float(v) for v in tomllib.load(open("gate.toml", "rb"))["target"]["build_envelope_mm"]]))')
view_ok() { # slug gate preview-path-or-null
  jq -e --arg s "$1" --arg g "$2" --argjson p "$3" --argjson e "$envelope" \
    '.parts[] | select(.slug == $s)
     | .gate == $g and .preview.exists == ($p != null) and .preview.path == $p
       and .build_envelope_mm == $e' "$listing" >/dev/null 2>&1
}
if [ "$code" = 0 ] \
   && view_ok t-listing-pass PASS '"t-listing-pass/t-listing-pass.glb"' \
   && view_ok t-listing-fail FAIL '"t-listing-fail/t-listing-fail.glb"' \
   && view_ok t-listing-never 'not checked' null \
   && view_ok t-listing-broken FAIL null \
   && view_ok t-listing-garbled 'report unreadable' null \
   && jq -e '(keys == ["parts"]) and all(.parts[]; keys == ["build_envelope_mm", "gate", "preview", "slug"])' "$listing" >/dev/null 2>&1 \
   && [ "$(jq -r '[.parts[].slug] | join(" ")' "$listing")" = "$(ls -d parts/*/ | xargs -n1 basename | while read s; do [ -f parts/$s/spec.toml ] && [ -f parts/$s/part.py ] && echo $s; done | sort | xargs)" ] \
   && [ -f build/index.html ] && [ -f build/part.html ] \
   && [ -f build/_vendor/three-0.170.0/build/three.module.min.js ] \
   && git ls-files --error-unmatch src/cadgate/preview_page/_vendor/three-0.170.0/build/three.module.min.js >/dev/null 2>&1 \
   && [ -f build/_vendor/three-0.170.0/examples/jsm/loaders/GLTFLoader.js ] \
   && [ -f build/_vendor/three-0.170.0/examples/jsm/controls/OrbitControls.js ] \
   && ! grep -qE '(src|href)="https?:|from "https?:|"https?://' build/index.html build/part.html; then
  echo 'ok    t-listing          listing: every Part, its Verdict, Preview presence and envelope; three.js committed'; pass=$((pass+1))
else
  echo 'WRONG t-listing exit='"$code"; jq -c '.parts[] | select(.slug | startswith("t-listing"))' "$listing"; tail -6 /tmp/t28.log; fail=$((fail+1))
fi

# --- 14b. `just check` itself rewrites the listing, so the server can stay plain static -------------
# The never-checked Part is checked now, with no `cadgate view` after it: a hand refresh must already
# see its Verdict and its new Preview.
just check t-listing-never >/tmp/t29.log 2>&1
# Then the server itself: once it is up, it serves parts.json exactly as it is on disk. A sentinel
# written behind its back must come back unchanged, so no request ever rewrites the listing.
port=$(uv run python -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])')
BROWSER=true uv run cadgate view --port "$port" >/tmp/t32.log 2>&1 & server=$!
for _ in $(seq 50); do curl -sf "http://127.0.0.1:$port/" >/dev/null 2>&1 && break; sleep 0.2; done
cp build/parts.json /tmp/t-parts.json
echo '{"sentinel": true, "parts": []}' > build/parts.json
served=$(curl -sf "http://127.0.0.1:$port/parts.json")
kill "$server" 2>/dev/null; wait "$server" 2>/dev/null
cp /tmp/t-parts.json build/parts.json
if jq -e '.parts[] | select(.slug == "t-listing-never")
          | .gate == "PASS" and .preview.path == "t-listing-never/t-listing-never.glb"' build/parts.json >/dev/null 2>&1 \
   && [ "$(echo "$served" | jq -c . 2>/dev/null)" = '{"sentinel":true,"parts":[]}' ]; then
  echo 'ok    t-listing-check    just check rewrote the listing; the server serves it as it is on disk'; pass=$((pass+1))
else
  echo 'WRONG t-listing-check served='"$served"; tail -3 /tmp/t32.log; jq -c '.parts[] | select(.slug == "t-listing-never")' build/parts.json; fail=$((fail+1))
fi

# --- 14c. `just clean` takes the Part out of the listing's past: not checked, no Preview -------
just clean t-listing-never >/tmp/t30.log 2>&1
# Cleaning it again says there was nothing to remove rather than claiming a deletion.
just clean t-listing-never >/tmp/t30b.log 2>&1; again_code=$?
# A Slug that is not one is refused (exit 3) before anything is deleted; `rm` on `build/..` would exit 1.
just clean .. >/tmp/t31.log 2>&1; bad_code=$?
if [ "$bad_code" = 3 ] && [ -d build ] && [ -f build/index.html ] && [ ! -d build/t-listing-never ] \
   && grep -q '^removed ' /tmp/t30.log && [ "$again_code" = 0 ] && grep -q 'nothing to remove' /tmp/t30b.log \
   && jq -e '.parts[] | select(.slug == "t-listing-never")
          | .gate == "not checked" and .preview.exists == false and .preview.path == null' build/parts.json >/dev/null 2>&1; then
  echo 'ok    t-listing-clean    just clean rewrote the listing: not checked, no Preview'; pass=$((pass+1))
else
  echo 'WRONG t-listing-clean bad-slug exit='"$bad_code"; cat /tmp/t30.log /tmp/t30b.log; jq -c '.parts[] | select(.slug == "t-listing-never")' build/parts.json; tail -4 /tmp/t30.log; fail=$((fail+1))
fi

# Every fixture above is a `t-` Slug, and `t-` is reserved for them: remove them all by prefix, so a
# newly added test cannot leave its Part behind (11e-11g once did, because this was a list).
rm -rf parts/t-* build/t-*
rm -f build/demo-plate/demo-plate.stl

echo
echo "gate decision tests: $pass ok, $fail wrong"
[ "$fail" = 0 ]
