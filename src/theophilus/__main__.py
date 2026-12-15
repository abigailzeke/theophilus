"""The entry point: `python -m theophilus` starts Theophilus where the
environment's THEOPHILUS_ variables place it, and serves until SIGINT or
SIGTERM (composition.py). It is the one module that imports the
composition root."""

import sys

from theophilus.composition import main

if __name__ == "__main__":
    sys.exit(main())
