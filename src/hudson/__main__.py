"""The entry point: `python -m hudson <command>`. It is the one module that
imports the composition root."""

import sys

from hudson.composition import main

if __name__ == "__main__":
    sys.exit(main())
