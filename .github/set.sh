#!/bin/bash
# Runs one set of the tests for a job of the workflow, and keeps what it said:
#
#   set.sh <name> <command> [argument ...]
#
# In the folder RESULTS it leaves <name>.log, what the command printed;
# <name>.exit, its exit code; <name>.count, what passed, as the command itself
# counts it, or, where it counts nothing, its lines that say so, and the checks
# that a drive skipped or expected to fail; and <name>.time, in seconds. A
# drive's pictures, under pictures/<name>, stay where it failed alone. It ends
# with 0 whatever the command did, so that the job goes on to its next set:
# verdict.sh, run last, fails the job, and so it does where a set has a log and
# no exit code, having been cut off.

set -euo pipefail

name=$1
shift
pictures=$RESULTS/pictures/$name
mkdir -p "$pictures"
export E2E_SHOTS=$pictures

echo "::group::$name"
SECONDS=0
code=0
"$@" < /dev/null 2>&1 | tee "$RESULTS/$name.log" || code=${PIPESTATUS[0]}
echo "::endgroup::"

count=$(grep -oE '([0-9]+ failed ?[,|] ?)*[0-9]+ (of [0-9]+ )?passed.*|^all passed$' "$RESULTS/$name.log" | tail -n 1 || true)
passed=$(grep -cE '^pass(ed)?: ' "$RESULTS/$name.log" || true)
if [ -z "$count" ] && [ "$passed" -gt 0 ]; then
  count="$passed passed"
fi
for word in skipped xfailed; do
  lines=$(grep -c "^$word: " "$RESULTS/$name.log" || true)
  if [ "$lines" -gt 0 ]; then
    count="$count, $lines $word"
  fi
done
echo "$code" > "$RESULTS/$name.exit"
echo "$count" > "$RESULTS/$name.count"
echo "$SECONDS" > "$RESULTS/$name.time"
if [ "$code" -eq 0 ]; then
  rm -rf "$pictures"
fi
