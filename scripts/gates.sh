#!/usr/bin/env bash
# Saqi gates. Run bare and read the last line:
#   bash scripts/gates.sh          G1 to G9, ends "ALL GATES PASS" or "GATES FAILED: <names>"
#   bash scripts/gates.sh --fast   G1 to G4, ends "FAST GATES PASS" or "GATES FAILED: <names>"
# A missing script or suite is a FAIL, never a skip. Exit code 0 only on pass.
set -uo pipefail
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1

cd "$(dirname "$0")/.." || exit 1
mode="${1:-}"
logs="var/gates"
# Use the environment uv sync made, so the gates do not wait on uv's shared cache.
if [ -x .venv/bin/python ]; then PY=(.venv/bin/python); else PY=(uv run --quiet python); fi
mkdir -p "$logs"
failed=()

# run_gate <number> <NAME> <command...>: the command's output goes to var/gates/<NAME>.log
run_gate() {
  local n="$1" name="$2"
  shift 2
  local log="$logs/$name.log"
  if "$@" >"$log" 2>&1; then
    # A gate that is not switched on yet says so instead of PASS (G9 until WP-22).
    if grep -q "^G$n $name: NOT YET ON" "$log"; then
      grep -h "^G$n $name: NOT YET ON" "$log"
    else
      echo "G$n $name: PASS"
    fi
  else
    echo "G$n $name: FAIL (log: $log)"
    sed -e 's/^/    /' "$log" | tail -n 8
    failed+=("$name")
  fi
}

need() {
  # need <file>: fail with a message when a gate's script or suite is missing
  if [ ! -e "$1" ]; then
    echo "missing: $1"
    return 1
  fi
}

g1_guard() { need scripts/guard.py && "${PY[@]}" scripts/guard.py; }

g2_contract() {
  need contract/check.py &&
    "${PY[@]}" contract/check.py data/ &&
    "${PY[@]}" contract/check.py fixtures/bundle/ &&
    "${PY[@]}" contract/check.py cluster/
}

g3_units() {
  # pytest exits 5 when no tests are collected: that is a failure here too.
  "${PY[@]}" -m pytest -q
}

g4_standin() {
  need engine/standin.py || return 1
  local tmp
  tmp="$(mktemp -d "${TMPDIR:-/tmp}/saqi-g4.XXXXXX")"
  "${PY[@]}" -m engine.standin --out "$tmp/bundle" &&
    diff -r "$tmp/bundle" fixtures/bundle && echo "stand-in byte-identical to fixtures/bundle"
  local rc=$?
  rm -rf "$tmp"
  return $rc
}

g5_build() { need scripts/build.py && "${PY[@]}" scripts/build.py; }
g6_smoke() { need scripts/smoke.py && "${PY[@]}" scripts/smoke.py; }
g7_offline() { need scripts/offline_check.py && "${PY[@]}" scripts/offline_check.py; }
g8_claims() { need scripts/claims.py && "${PY[@]}" scripts/claims.py; }
g9_numbers() {
  need scripts/numbers.py || return 1
  "${PY[@]}" scripts/numbers.py
}

run_gate 1 GUARD g1_guard
run_gate 2 CONTRACT g2_contract
run_gate 3 UNITS g3_units
run_gate 4 STANDIN g4_standin

if [ "$mode" = "--fast" ]; then
  if [ ${#failed[@]} -eq 0 ]; then
    echo "FAST GATES PASS"
    exit 0
  fi
  echo "GATES FAILED: ${failed[*]}"
  exit 1
fi

run_gate 5 BUILD g5_build
run_gate 6 SMOKE g6_smoke
run_gate 7 OFFLINE g7_offline
run_gate 8 CLAIMS g8_claims
run_gate 9 NUMBERS g9_numbers

if [ ${#failed[@]} -eq 0 ]; then
  echo "ALL GATES PASS"
  exit 0
fi
echo "GATES FAILED: ${failed[*]}"
exit 1
