"""Abre o KCode Pulse sem janela de console (dê dois cliques neste arquivo)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from kcode_pulse.__main__ import main  # noqa: E402

raise SystemExit(main(sys.argv[1:]))
