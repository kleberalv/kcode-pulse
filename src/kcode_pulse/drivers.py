"""PawnIO: o driver que o LibreHardwareMonitor usa para ler a temperatura da CPU e as fans.

O app só instala quando a pessoa clica em "Instalar PawnIO". A instalação usa o winget (o
gerenciador de pacotes do Windows), com o pacote oficial ``namazso.PawnIO``; o próprio instalador
pede a confirmação de administrador do Windows. Sem winget, abre o site do PawnIO.
"""

from __future__ import annotations

import logging
import shutil
import subprocess
import sys
import threading
import webbrowser

log = logging.getLogger(__name__)

WINGET_ID = "namazso.PawnIO"
SITE = "https://pawnio.eu/"
_NO_WINDOW = 0x08000000


def pawnio_installed() -> bool:
    """O driver se registra como serviço do Windows chamado PawnIO."""
    if sys.platform != "win32":
        return False
    try:
        import winreg

        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Services\PawnIO"))
        return True
    except OSError:
        return False


def winget_command() -> list[str]:
    return [
        "winget",
        "install",
        "--id",
        WINGET_ID,
        "--exact",
        "--source",
        "winget",
        "--silent",
        "--accept-package-agreements",
        "--accept-source-agreements",
        "--disable-interactivity",
    ]


class PawnIOInstaller:
    """Instala em segundo plano e guarda o andamento para a janela mostrar."""

    def __init__(self) -> None:
        self.state = "idle"  # idle, installing, done, failed, manual
        self.message = ""
        self._lock = threading.Lock()

    def status(self) -> dict:
        installed = pawnio_installed()
        if installed and self.state in ("idle", "installing"):
            self.state = "done" if self.state == "installing" else self.state
        return {"installed": installed, "state": self.state, "message": self.message}

    def start(self) -> None:
        with self._lock:
            if self.state == "installing":
                return
            if shutil.which("winget") is None:
                self.state, self.message = "manual", "Sem o winget neste Windows: baixe o instalador no site."
                webbrowser.open(SITE)
                return
            self.state, self.message = "installing", "Instalando… confirme a janela do Windows, se aparecer."
        threading.Thread(target=self._run, name="pawnio", daemon=True).start()

    def _run(self) -> None:
        try:
            r = subprocess.run(
                winget_command(),
                capture_output=True,
                text=True,
                timeout=600,
                creationflags=_NO_WINDOW if sys.platform == "win32" else 0,
            )
            log.info("winget PawnIO terminou com %s: %s", r.returncode, (r.stdout or "")[-400:].strip())
            if pawnio_installed():
                self.state, self.message = "done", "PawnIO instalado. Reabra o app como administrador."
            else:
                self.state = "failed"
                self.message = "A instalação não terminou (confirmação recusada?). Tente de novo ou use o site."
        except Exception as exc:
            log.exception("falha instalando o PawnIO")
            self.state, self.message = "failed", f"Falhou: {exc}"
