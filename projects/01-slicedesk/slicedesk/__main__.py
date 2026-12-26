"""Lets the app be started with ``python -m slicedesk``."""

import sys

from slicedesk.cli import main

if __name__ == "__main__":
    sys.exit(main())
