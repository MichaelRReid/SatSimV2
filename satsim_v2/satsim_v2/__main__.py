"""Entry point for python -m satsim_v2."""

# Using a relative import is a more robust way to structure code within a package,
# avoiding the need to manipulate sys.path. This assumes 'cli' is a subpackage.
from .cli.console import main

if __name__ == "__main__":
    main()
