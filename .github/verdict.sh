#!/bin/bash
# The end of a job of the workflow: writes the count, the exit code and the
# time of each set that set.sh ran to the run's summary, and fails the job
# where one failed or was cut off before its end, as at the job's limit of
# time, or where none ran. Of each such set it prints the lines that say what
# failed, and only after them all the end of its log.

set -euo pipefail

# How pytest, a drive and Vitest each begin a line that names what failed, and
# how the type check, Vite and Node say an error.
FAILING='^ *(FAIL|FAILED|ERROR)[ :]|^[A-Za-z]*Error( \[[A-Z_]+\])?:|: error TS[0-9]+:|^error during build'

# set.sh makes the folder, so there is none where an install failed before it.
mkdir -p "$RESULTS"
cd "$RESULTS"
{
  echo "### $JOB"
  echo
  echo '| Set | Count | Exit | Seconds |'
  echo '|---|---|---|---|'
} >> "$GITHUB_STEP_SUMMARY"
ran=0
failed=()
for log in *.log; do
  [ -f "$log" ] || break
  ran=1
  name=${log%.log}
  code='cut off' count='' time=''
  if [ -f "$name.exit" ]; then
    code=$(cat "$name.exit") count=$(cat "$name.count") time=$(cat "$name.time")
  fi
  echo "| $name | $count | $code | $time |" | tee -a "$GITHUB_STEP_SUMMARY"
  if [ "$code" != 0 ]; then
    failed+=("$name")
  fi
done

if [ "$ran" -eq 0 ]; then
  echo '::error::no set ran'
  exit 1
fi
if [ "${#failed[@]}" -eq 0 ]; then
  exit 0
fi
for name in "${failed[@]}"; do
  if [ -f "$name.exit" ]; then
    echo "::error::$name failed"
  else
    echo "::error::$name was cut off before its end"
  fi
  grep -E "$FAILING" "$name.log" | head -n 100 || true
done
for name in "${failed[@]}"; do
  echo "::group::The end of $name.log"
  tail -n 60 "$name.log"
  echo '::endgroup::'
done
exit 1
