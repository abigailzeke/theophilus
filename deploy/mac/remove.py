"""Removes Theophilus from this Mac:

  python3 deploy/mac/remove.py

It always removes Theophilus's program and its launch agents. It asks
before it removes what Theophilus keeps, the memory and the conversation,
each with its key, the settings, what its services keep and the log, and
before it signs Theophilus out of Claude Code, each with no as its answer
unless you say yes. Your Workspace is never touched. --help lists its
flags, and --dry-run says every step and every command without changing
anything.

Like install.py, this file is kept to what any Python 3 can read."""

import sys

from install import too_old

if __name__ == "__main__":
    line = too_old(sys.version_info)
    if line:
        sys.stderr.write(line + "\n")
        sys.exit(1)
    from deployment import remove_main
    sys.exit(remove_main(sys.argv[1:]))
