"""Installs Theophilus on this Mac, as you, from this copy of the
repository, and starts it at login:

  python3 deploy/mac/install.py

Run again from a newer copy, it updates Theophilus and changes none of its
data. --help lists its flags, and --dry-run says every step and every
command without changing anything. deployment.py, beside it, does the
work.

This file is kept to what any Python 3 can read, so that an older Python
is told plainly which Python it needs."""

import sys

# The oldest and the newest Python that Theophilus is installed with. The
# newest is the last that every package of deploy/requirements.txt has a
# wheel for.
NEEDED_PYTHON = (3, 11)
NEWEST_PYTHON = (3, 15)
PYTHONS = "%d.%d to %d.%d" % (NEEDED_PYTHON + NEWEST_PYTHON)


def too_old(version):
    """The line that stops a command run with a Python older than
    NEEDED_PYTHON, or None."""
    if tuple(version[:2]) >= NEEDED_PYTHON:
        return None
    return ("Theophilus needs Python %s, and this is Python %d.%d. Run this "
            "with a newer python3, such as Homebrew's or python.org's."
            % (PYTHONS, version[0], version[1]))


if __name__ == "__main__":
    line = too_old(sys.version_info)
    if line:
        sys.stderr.write(line + "\n")
        sys.exit(1)
    from deployment import install_main
    sys.exit(install_main(sys.argv[1:]))
