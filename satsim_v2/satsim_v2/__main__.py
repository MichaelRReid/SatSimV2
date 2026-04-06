"""Entry point for python -m satsim_v2."""

import os
import sys

# Ensure the project root is in sys.path to access sibling directories like 'cli'
_base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _base not in sys.path:
    sys.path.insert(0, _base)

from cli.console import main

if __name__ == "__main__":
    main()
