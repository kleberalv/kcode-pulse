"""Ponto de entrada do executável (PyInstaller)."""

import sys

from kcode_pulse.__main__ import main

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
