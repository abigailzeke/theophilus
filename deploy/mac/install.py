"""Installs Theophilus on this Mac, as you, from this copy of the
repository, and starts it at login (docs/theophilus.md, 7.1):

  python3 deploy/mac/install.py

Run again from a newer copy, it updates Theophilus and changes none of its
data. --help lists its flags, and --dry-run says every step and every
command without changing anything. deployment.py, beside it, does the
work.

This file is kept to what any Python 3 can read, so that an older Python
is told plainly which Python it needs."""

import sys

NEEDED = (3, 11)


def too_old(version):
    """The line that stops a command run with a Python older than NEEDED,
    or None."""
    if tuple(version[:2]) >= NEEDED:
        return None
    return ("Theophilus needs Python 3.11 or later, and this is Python "
            "%d.%d. Run this with a newer python3, such as Homebrew's or "
            "python.org's." % (version[0], version[1]))


if __name__ == "__main__":
    line = too_old(sys.version_info)
    if line:
        sys.stderr.write(line + "\n")
        sys.exit(1)
    from deployment import install_main
    sys.exit(install_main(sys.argv[1:]))
