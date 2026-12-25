#!/bin/bash
# The runner's Chrome, for the drives. A runner has no mouse, and Chrome then
# matches no page's rule for a fine pointer or for one that hovers, which is
# how the App tells a desktop from a phone: this one has both, as a person's
# computer has. A drive that emulates a phone turns them off by itself.

exec /usr/bin/google-chrome "$@" --blink-settings=primaryPointerType=4,availablePointerTypes=4,primaryHoverType=2,availableHoverTypes=2
