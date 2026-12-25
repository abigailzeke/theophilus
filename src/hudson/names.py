"""What the service is called.

PRODUCT is the product's name, which the user and the agent read, in this
one place. CODE is the code's own name: the package's, its variables', its
file's and its server's, which stays whatever the product is called."""

from importlib import metadata

PRODUCT = "Hudson"
CODE = "hudson"

# The distribution this service is installed from, with those beside it.
_DISTRIBUTION = "theophilus"


def release() -> str:
    """The version of the release this service was installed from, or
    "unreleased" when it runs from a source that was never installed."""
    try:
        return metadata.version(_DISTRIBUTION)
    except metadata.PackageNotFoundError:
        return "unreleased"
