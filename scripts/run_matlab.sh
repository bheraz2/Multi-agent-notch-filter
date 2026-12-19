#!/usr/bin/env bash
# Proven script: run ONE MATLAB entry point in batch mode, headless, with a
# timeout, then validate the exported files.
#
#   ./scripts/run_matlab.sh gen_notch_vectors
#
# Only function names found in matlab/ are accepted (no arbitrary code).
set -euo pipefail
cd "$(dirname "$0")/.."

# timeout(1) is GNU coreutils; on macOS use perl, whose alarm survives the exec.
with_timeout() {
  if command -v timeout >/dev/null 2>&1; then timeout "$@"
  else perl -e 'alarm shift; exec @ARGV or die "cannot run $ARGV[0]\n"' "$@"; fi
}

# On the lab server, matlab/xrun come from an environment module; harmless no-op elsewhere.
command -v module >/dev/null 2>&1 && module load cadence_ece >/dev/null 2>&1

# macOS installs do not add matlab to PATH; the glob sorts oldest first, so the newest wins.
if ! command -v matlab >/dev/null 2>&1; then
  for d in /Applications/MATLAB_R*.app/bin; do
    if [[ -x "$d/matlab" ]]; then PATH="$d:$PATH"; fi
  done
fi

FN="${1:?usage: run_matlab.sh <function_name_in_matlab_dir>}"
[[ "$FN" =~ ^[A-Za-z][A-Za-z0-9_]*$ ]] || { echo '{"status":"FAIL","error":"illegal function name"}'; exit 2; }
[[ -f "matlab/$FN.m" ]] || { echo "{\"status\":\"FAIL\",\"error\":\"matlab/$FN.m not found\"}"; exit 2; }

mkdir -p logs data
LOG=logs/matlab.log
CMD="addpath('matlab'); $FN('data');"

set +e
if command -v matlab >/dev/null 2>&1; then
  with_timeout 600 matlab -batch "$CMD" > "$LOG" 2>&1 < /dev/null
elif command -v octave >/dev/null 2>&1; then
  with_timeout 600 octave --no-gui --quiet --eval "$CMD" > "$LOG" 2>&1
else
  echo '{"status":"FAIL","error":"neither matlab nor octave on PATH (module load cadence_ece)"}'; exit 2
fi
RC=$?
set -e

# Pass the tool's own one-line result plus up to 5 error lines -- never the full log.
RESULT=$(grep -m1 '^MATLAB_RESULT:' "$LOG" || true)
ERRS=$(grep -iE '^(error|Error using|\?\?\?)' "$LOG" | head -5 | paste -sd'|' - || true)
python3 -c 'import json,sys; print(json.dumps({"matlab_rc":int(sys.argv[1]),"result_line":sys.argv[2],"errors":sys.argv[3],"log":sys.argv[4]},separators=(",",":")))' "$RC" "$RESULT" "$ERRS" "$LOG"
# A crashed run may leave older exports behind: never let them pass the gates.
if [[ $RC -ne 0 ]]; then
  echo "{\"status\":\"FAIL\",\"gate\":\"matlab_rc\",\"error\":\"MATLAB exited with code $RC; data/ was not refreshed\"}"
  exit 1
fi
python3 scripts/check_matlab_outputs.py
