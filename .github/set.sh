#!/bin/bash
# Runs one set of the tests for a job of the workflow, and keeps what it said:
#
#   set.sh <name> <command> [argument ...]
#
# In the job's results it leaves <name>.log, what the command printed;
# <name>.exit, its exit code; <name>.count, what passed, as the command itself
# counts it, or, where it counts nothing, its lines that say so; and
# <name>.time, in seconds. A drive's pictures, under pictures/<name>, stay
# where it failed alone. It ends with 0 whatever the command did, so that the
# job goes on to its next set: verdict.sh, run last, fails the job.

set -euo pipefail

name=$1
shift
results=$RUNNER_TEMP/results
mkdir -p "$results"
export E2E_SHOTS=$results/pictures/$name KIT_SHOTS=$results/pictures/$name

echo "::group::$name"
SECONDS=0
code=0
"$@" < /dev/null 2>&1 | tee "$results/$name.log" || code=${PIPESTATUS[0]}
echo "::endgroup::"

count=$(grep -oE '([0-9]+ failed ?[,|] ?)*[0-9]+ (of [0-9]+ )?passed.*|^all passed$' "$results/$name.log" | tail -n 1 || true)
lines=$(grep -cE '^pass(ed)?: ' "$results/$name.log" || true)
if [ -z "$count" ] && [ "$lines" -gt 0 ]; then
  count="$lines passed"
fi
echo "$code" > "$results/$name.exit"
echo "$count" > "$results/$name.count"
echo "$SECONDS" > "$results/$name.time"
if [ "$code" -eq 0 ]; then
  rm -rf "$results/pictures/$name"
fi
