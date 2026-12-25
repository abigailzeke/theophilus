#!/bin/bash
# The end of a job of the workflow: writes the count, the exit code and the
# time of each set that set.sh ran to the run's summary, prints the end of the
# log of each that failed, and fails the job where one did, or where none ran.

set -euo pipefail

cd "$RUNNER_TEMP/results"
failed=0
{
  echo "### $RESULTS"
  echo
  echo '| Set | Count | Exit | Seconds |'
  echo '|---|---|---|---|'
} >> "$GITHUB_STEP_SUMMARY"
for exit in *.exit; do
  name=${exit%.exit}
  code=$(cat "$exit")
  echo "| $name | $(cat "$name.count") | $code | $(cat "$name.time") |" | tee -a "$GITHUB_STEP_SUMMARY"
  if [ "$code" -ne 0 ]; then
    failed=1
    echo "::error::$name failed"
    tail -n 60 "$name.log"
  fi
done
exit "$failed"
