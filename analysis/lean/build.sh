#!/usr/bin/env bash
# Build and audit the AI-detector Lean core against SteinGate's Mathlib.
#
# The Lean sources live here, in the paper project.  The compile environment
# (Lean toolchain + Mathlib oleans) is borrowed from the SteinGate checkout,
# so this script does not create a second Mathlib build.  The toolchain,
# SteinGate commit, and Mathlib revision are pinned below; the build fails on
# drift unless ALLOW_MATHLIB_DRIFT=1 is set.
#
# Usage:
#   ./build.sh
#   STEINGATE_ROOT="/path/to/Project SteinGate" ./build.sh
set -euo pipefail

LEAN_DIR="$(cd "$(dirname "$0")" && pwd)"
STEINGATE_ROOT="${STEINGATE_ROOT:-$(cd "$LEAN_DIR/../../.." && pwd)/Project SteinGate}"
BUILD_DIR="${BUILD_DIR:-$LEAN_DIR/.build}"

# Reproducibility pins.  Keep in sync with analysis/lean/lean-toolchain and
# analysis/lean/README.md.
EXPECTED_TOOLCHAIN="leanprover/lean4:v4.36.0"
EXPECTED_STEINGATE_REV="a80957bc2ee31fc4687393513dfc06767c8e2d6a"
EXPECTED_MATHLIB_REV="fc4f59e577feb1a4956671bc04ac18aaaf8cd842"

if [ ! -f "$STEINGATE_ROOT/lakefile.toml" ]; then
  echo "SteinGate project not found at: $STEINGATE_ROOT" >&2
  echo "Set STEINGATE_ROOT to the Project SteinGate checkout." >&2
  exit 1
fi

if [ ! -f "$LEAN_DIR/lean-toolchain" ]; then
  echo "Missing $LEAN_DIR/lean-toolchain" >&2
  exit 1
fi
PINNED_TOOLCHAIN="$(tr -d '[:space:]' < "$LEAN_DIR/lean-toolchain")"
if [ "$PINNED_TOOLCHAIN" != "$EXPECTED_TOOLCHAIN" ]; then
  echo "lean-toolchain mismatch: $PINNED_TOOLCHAIN != $EXPECTED_TOOLCHAIN" >&2
  exit 1
fi

STEINGATE_TOOLCHAIN="$(tr -d '[:space:]' < "$STEINGATE_ROOT/lean-toolchain")"
if [ "$STEINGATE_TOOLCHAIN" != "$EXPECTED_TOOLCHAIN" ]; then
  echo "SteinGate toolchain mismatch: $STEINGATE_TOOLCHAIN != $EXPECTED_TOOLCHAIN" >&2
  echo "Fix the checkout or set ALLOW_MATHLIB_DRIFT=1 after auditing the change." >&2
  if [ "${ALLOW_MATHLIB_DRIFT:-0}" != "1" ]; then exit 1; fi
fi

MATHLIB_REV="$(python3 - "$STEINGATE_ROOT/lake-manifest.json" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as handle:
    manifest = json.load(handle)
for package in manifest["packages"]:
    if package.get("name") == "mathlib":
        print(package["rev"])
        break
else:
    raise SystemExit("mathlib not found in lake-manifest.json")
PY
)"
if [ "$MATHLIB_REV" != "$EXPECTED_MATHLIB_REV" ]; then
  echo "Mathlib revision mismatch: $MATHLIB_REV != $EXPECTED_MATHLIB_REV" >&2
  if [ "${ALLOW_MATHLIB_DRIFT:-0}" != "1" ]; then
    echo "Set ALLOW_MATHLIB_DRIFT=1 only after auditing the new revision." >&2
    exit 1
  fi
fi

STEINGATE_REV="$(git -C "$STEINGATE_ROOT" rev-parse HEAD 2>/dev/null || echo unknown)"
if [ "$STEINGATE_REV" != "unknown" ] && [ "$STEINGATE_REV" != "$EXPECTED_STEINGATE_REV" ]; then
  echo "SteinGate revision mismatch: $STEINGATE_REV != $EXPECTED_STEINGATE_REV" >&2
  if [ "${ALLOW_MATHLIB_DRIFT:-0}" != "1" ]; then
    exit 1
  fi
fi

# Source hygiene: no admitted goals, no compiler-trust shortcuts, no new axioms.
# (This greps only the three Lean sources, not this script or the README.)
for FILE in Rank.lean Pathwise.lean Main.lean; do
  if grep -nE '(^|[^A-Za-z0-9_])sorry([^A-Za-z0-9_]|$)|(^|[^A-Za-z0-9_])admit([^A-Za-z0-9_]|$)|native_decide|Lean\.trustCompiler|^[[:space:]]*axiom[[:space:]]' \
      "$LEAN_DIR/$FILE"; then
    echo "FAIL: forbidden proof escape in $FILE" >&2
    exit 1
  fi
done

mkdir -p "$BUILD_DIR"
export LEAN_DIR BUILD_DIR
AUDIT_LOG="$BUILD_DIR/audit.log"

echo "SteinGate commit: ${STEINGATE_REV}"
echo "Mathlib revision: ${MATHLIB_REV}"
echo "Lean toolchain:  ${EXPECTED_TOOLCHAIN}"
echo

cd "$STEINGATE_ROOT"
lake env sh -c '
  set -e
  export LEAN_PATH="$BUILD_DIR:$LEAN_DIR:$LEAN_PATH"
  lean -R "$LEAN_DIR" -o "$BUILD_DIR/Rank.olean" "$LEAN_DIR/Rank.lean"
  lean -R "$LEAN_DIR" -o "$BUILD_DIR/Pathwise.olean" "$LEAN_DIR/Pathwise.lean"
  lean -R "$LEAN_DIR" -o "$BUILD_DIR/Main.olean" "$LEAN_DIR/Main.lean"
' 2>&1 | tee "$AUDIT_LOG"

# Flatten wrapped output so a pretty-printed line break cannot hide a mismatch.
AUDIT_FLAT="$(tr '\n' ' ' < "$AUDIT_LOG" | tr -s '[:space:]' ' ')"

FAIL=0
check_axioms () {
  local name="$1"
  local expected="'$name' depends on axioms: [propext, Classical.choice, Quot.sound]"
  if ! printf '%s' "$AUDIT_FLAT" | grep -Fq "$expected"; then
    echo "FAIL: missing or non-standard audit line for $name" >&2
    FAIL=1
  fi
}

# The six headline declarations required by the note.
check_axioms "SteinGate.AIDetector.card_filter_upperRank_le"
check_axioms "SteinGate.AIDetector.rank_superuniform_nat"
check_axioms "SteinGate.AIDetector.rank_superuniform"
check_axioms "SteinGate.AIDetector.pathwise_rank_superuniform"
check_axioms "SteinGate.AIDetector.union_bound_weighted"
check_axioms "SteinGate.AIDetector.constructionA_superuniform"
check_axioms "SteinGate.AIDetector.constructionA_executed_superuniform"

# Every audited declaration must use exactly the standard axioms.
BAD_LINES="$(printf '%s' "$AUDIT_FLAT" \
  | grep -o "'SteinGate\.AIDetector\.[^']*' depends on axioms: \[[^]]*\]" \
  | grep -v "\[propext, Classical.choice, Quot.sound\]" || true)"
if [ -n "$BAD_LINES" ]; then
  echo "FAIL: non-standard axiom sets:" >&2
  echo "$BAD_LINES" >&2
  FAIL=1
fi

AUDITED_COUNT="$(printf '%s' "$AUDIT_FLAT" \
  | grep -o "'SteinGate\.AIDetector\.[^']*' depends on axioms:" | wc -l | tr -d ' ')"
if [ "$AUDITED_COUNT" -lt 14 ]; then
  echo "FAIL: expected at least fourteen audits, found $AUDITED_COUNT" >&2
  FAIL=1
fi

if grep -Fq "sorryAx" "$AUDIT_LOG"; then
  echo "FAIL: sorryAx appears in the audit output" >&2
  FAIL=1
fi
if grep -Fq "Lean.trustCompiler" "$AUDIT_LOG"; then
  echo "FAIL: Lean.trustCompiler appears in the audit output" >&2
  FAIL=1
fi

if [ "$FAIL" -ne 0 ]; then
  echo "Axiom audit FAILED; see $AUDIT_LOG" >&2
  exit 1
fi

echo
echo "Axiom audit passed: $AUDITED_COUNT declarations, all on [propext, Classical.choice, Quot.sound]."
echo "Log: $AUDIT_LOG"
