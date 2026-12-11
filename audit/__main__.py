"""Allow ``python -m audit``."""

import sys

from .cli import main

sys.exit(main())
