#!/usr/bin/env bash
# Proven script: compile + simulate the notch filter, then summarize.
#
#   ./scripts/run_xrun.sh                      # Cadence Xcelium (lab default)
#   env SIM=iverilog ./scripts/run_xrun.sh     # Icarus fallback for home use
#   env WAVES=1 ./scripts/run_xrun.sh          # also dump a waveform database
#   (use `env VAR=value` rather than a bare `VAR=value` prefix: it works whether your
#   login shell is bash or csh/tcsh)
#   ./scripts/run_xrun.sh --compile-only   # RTL only, no testbench or vectors needed
#
# The agent only ever sees the final JSON line (~1 line, not ~5000):
# the full log stays on disk at sim/out/<tool>.log for humans.
set -euo pipefail
cd "$(dirname "$0")/.."

# On the lab server, xrun/matlab come from an environment module; harmless no-op elsewhere.
command -v module >/dev/null 2>&1 && module load cadence_ece >/dev/null 2>&1

# timeout(1) is GNU coreutils; on macOS use perl, whose alarm survives the exec.
with_timeout() {
  if command -v timeout >/dev/null 2>&1; then timeout "$@"
  else perl -e 'alarm shift; exec @ARGV or die "cannot run $ARGV[0]\n"' "$@"; fi
}

SIM="${SIM:-xrun}"
N="${N:-2000}"
OUT=sim/out
MODE="${1:-}"
[[ -z "$MODE" || "$MODE" == --compile-only || "$MODE" == --cascade ]] || { echo "{\"status\":\"NO_RESULT\",\"error\":\"unknown argument $MODE\"}"; exit 2; }
case "$SIM" in
  xrun|iverilog) ;;
  *) echo "{\"status\":\"NO_RESULT\",\"error\":\"unknown SIM=$SIM\"}"; exit 2 ;;
esac
mkdir -p "$OUT"

command -v "$SIM" >/dev/null 2>&1 || {
  rm -f "$OUT/sim_summary.json"     # never leave an older PASS behind a run that did not happen
  echo "{\"status\":\"NO_RESULT\",\"error\":\"$SIM not on PATH: module load cadence_ece, or rerun with env SIM=iverilog ./scripts/run_xrun.sh\"}"; exit 1
}

if [[ "$MODE" == --compile-only ]]; then
  LOG="$OUT/${SIM}_compile.log"
  RTL=(rtl/notch_coeffs_pkg.sv rtl/notch_iir_df1.sv)
  for f in "${RTL[@]}"; do
    [[ -f "$f" ]] || { echo "{\"status\":\"NO_RESULT\",\"missing\":\"$f\"}"; exit 1; }
  done
  set +e
  if [[ "$SIM" == xrun ]]; then
    with_timeout 300 xrun -64bit -sv -compile -xmlibdirpath "$OUT" "${RTL[@]}" -l "$LOG" > /dev/null 2>&1
  else
    with_timeout 120 iverilog -g2012 -t null -s notch_iir_df1 "${RTL[@]}" > "$LOG" 2>&1
  fi
  RC=$?
  set -e
  if [[ $RC -eq 0 ]]; then
    echo "{\"status\":\"COMPILE_OK\",\"log\":\"$LOG\"}"; exit 0
  fi
  python3 scripts/summarize_sim.py "$LOG" "$OUT/compile_summary.json" || true
  exit 1
fi
# Run the 60 Hz + 120 Hz cascade extension
if [[ "$MODE" == --cascade ]]; then
  LOG="$OUT/xrun_cascade.log"
  SUMMARY="$OUT/sim_summary_cascade.json"

  rm -f "$SUMMARY"

  for f in data/stim_noisy.hex data/cascade_golden_out.hex \
           rtl/notch_cascade.sv tb/tb_cascade.sv \
           sim/filelist_cascade.f; do
    [[ -f "$f" ]] || {
      echo "{\"status\":\"NO_RESULT\",\"missing\":\"$f\"}"
      exit 1
    }
  done

  if [[ "$SIM" != xrun ]]; then
    echo '{"status":"NO_RESULT","error":"cascade requires xrun"}'
    exit 1
  fi

  set +e
  with_timeout 600 xrun -64bit -sv -timescale 1ns/1ps \
    -xmlibdirpath "$OUT" \
    -f sim/filelist_cascade.f -top tb_cascade \
    +N="$N" -l "$LOG" > /dev/null 2>&1
  RC=$?
  set -e

  python3 scripts/summarize_sim.py "$LOG" "$SUMMARY"
  [[ $RC -eq 0 ]] || exit 1
  exit 0
fi
rm -f "$OUT/sim_summary.json"
LOG="$OUT/${SIM}.log"
for f in data/stim_noisy.hex data/golden_out.hex rtl/notch_coeffs_pkg.sv rtl/notch_iir_df1.sv tb/tb_top.sv; do
  [[ -f "$f" ]] || { echo "{\"status\":\"NO_RESULT\",\"missing\":\"$f\"}"; exit 1; }
done

set +e
case "$SIM" in
  xrun)
    WAVEOPT=()
    [[ "${WAVES:-0}" == 1 ]] && WAVEOPT=(-access +r -input sim/waves.tcl)
    # The ${x+...} form keeps an empty array legal under set -u on macOS bash 3.2.
    with_timeout 600 xrun -64bit -sv -timescale 1ns/1ps -xmlibdirpath "$OUT" \
      -f sim/filelist.f -top tb_top ${WAVEOPT[@]+"${WAVEOPT[@]}"} \
      +N="$N" -l "$LOG" > /dev/null 2>&1
    ;;
  iverilog)
    { with_timeout 120 iverilog -g2012 -o "$OUT/tb.vvp" -s tb_top -c sim/filelist.f &&
      with_timeout 600 vvp -n "$OUT/tb.vvp" +N="$N"; } > "$LOG" 2>&1
    ;;
esac
set -e

python3 scripts/summarize_sim.py "$LOG" "$OUT/sim_summary.json"
