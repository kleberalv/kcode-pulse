"""Abrir arquivos do app (log, configurações) no programa padrão do sistema."""

from __future__ import annotations

import logging
import os
import subprocess
import sys
from pathlib import Path

log = logging.getLogger(__name__)


def open_path(path: Path) -> None:
    """Abre ``path`` no programa padrão (cria o arquivo vazio se ainda não existir)."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            path.touch()
        if sys.platform == "win32":
            os.startfile(str(path))  # noqa: S606 — abre no programa padrão do Windows
        else:
            subprocess.Popen(["xdg-open", str(path)])
    except Exception:
        log.exception("não abriu %s", path)
