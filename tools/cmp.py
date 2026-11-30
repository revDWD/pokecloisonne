#!/usr/bin/env python3
"""cmp.py - Cloisonne Master Pattern tool (command-line entry point).

The code lives in the `cloisonne` package next to this folder; this file only puts the
install folder on the import path and calls cloisonne.cli.main(), so every existing command
(trace | from-svg | demo) keeps working, plus build | make | doctor.  Run with -h for options.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cloisonne.cli import main  # noqa: E402

if __name__ == '__main__':
    sys.exit(main())
