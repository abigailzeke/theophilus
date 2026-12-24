"""The entry point: `python -m palace <command>`. It is the one module that
imports the composition root."""

import sys

from palace.composition import main

if __name__ == "__main__":
    sys.exit(main())
