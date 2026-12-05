"""Procura, baixa e instala versões novas a partir das Releases do GitHub.

- Procura sozinho uma vez por dia (dá para desligar) e pelo botão **Procurar agora**.
- Com versão nova, o botão **Atualizar** baixa o instalador da Release, confere o SHA-256 dele com o
  ``SHA256SUMS.txt`` publicado na mesma Release, roda o instalador em modo silencioso e fecha o app;
  o instalador troca os arquivos e abre o KCode Pulse de novo.
- Na cópia portátil ou rodando pelo código, não há o que instalar: o botão abre a página da Release.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import subprocess
import sys
import threading
import time
import urllib.request
from collections.abc import Callable
from pathlib import Path

from . import __version__

log = logging.getLogger(__name__)

REPO = "kleberalv/kcode-pulse"
CHECK_EVERY = 24 * 3600
SUMS_NAME = "SHA256SUMS.txt"
_HEADERS = {"Accept": "application/vnd.github+json", "User-Agent": "kcode-pulse"}


def parse_version(text: str) -> tuple[int, ...]:
    nums = re.findall(r"\d+", text or "")
    return tuple(int(n) for n in nums[:3]) or (0,)


def is_newer(remote: str, local: str = __version__) -> bool:
    return parse_version(remote) > parse_version(local)


def parse_release(data: dict, repo: str) -> dict:
    """Extrai da resposta da API o que interessa: versão, página, instalador e somas."""
    setup = sums = None
    for asset in data.get("assets") or []:
        name = str(asset.get("name") or "")
        url = str(asset.get("browser_download_url") or "")
        if not url.startswith("https://"):
            continue
        if name.lower().endswith("-setup.exe"):
            setup = {"name": name, "url": url, "size": int(asset.get("size") or 0)}
        elif name == SUMS_NAME:
            sums = url
    return {
        "version": str(data.get("tag_name") or "").lstrip("v"),
        "url": str(data.get("html_url") or f"https://github.com/{repo}/releases"),
        "notes": str(data.get("name") or ""),
        "setup": setup,
        "sums": sums,
    }


def parse_sums(text: str) -> dict[str, str]:
    """``<sha256>  <arquivo>`` por linha (formato do ``sha256sum``) -> {arquivo: sha256}."""
    out: dict[str, str] = {}
    for line in (text or "").splitlines():
        m = re.match(r"^([0-9a-fA-F]{64})\s+\*?(.+?)\s*$", line)
        if m:
            out[m.group(2)] = m.group(1).lower()
    return out


def install_dir() -> Path | None:
    """Pasta do app instalado pelo instalador (tem o desinstalador ao lado do executável)."""
    if not getattr(sys, "frozen", False):
        return None
    folder = Path(sys.executable).resolve().parent
    return folder if any(folder.glob("unins*.exe")) else None


def downloads_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
    return Path(base) / "KCodePulse" / "atualizacao"


def _get(url: str, timeout: float = 20) -> bytes:
    req = urllib.request.Request(url, headers=_HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 — só URLs https do GitHub
        return resp.read()


class UpdateChecker:
    """Estado da atualização para a janela: ``idle``, ``checking``, ``downloading``, ``installing``, ``error``."""

    def __init__(self, repo: str = "", *, on_quit: Callable[[], None] | None = None) -> None:
        self.repo = (repo or REPO).strip().strip("/")
        self.latest: dict | None = None
        self.error = ""
        self.state = "idle"
        self.progress = 0.0
        self.checked_at = 0.0
        self.on_quit = on_quit
        self._stop = threading.Event()
        self._busy = threading.Lock()
        self._fetch: Callable[[str], bytes] = _get

    # --- para a janela -------------------------------------------------------
    def info(self) -> dict:
        if not self.repo:
            return {"enabled": False}
        out = {
            "enabled": True,
            "current": __version__,
            "state": self.state,
            "error": self.error,
            "progress": round(self.progress, 2),
            "checked": bool(self.checked_at),
            "installable": install_dir() is not None,
            "available": False,
        }
        if self.latest and is_newer(self.latest.get("version", "")):
            out.update(
                available=True,
                version=self.latest["version"],
                url=self.latest["url"],
                notes=self.latest["notes"],
                installable=out["installable"] and bool(self.latest.get("setup")) and bool(self.latest.get("sums")),
            )
        return out

    def start(self) -> None:
        if not self.repo:
            return
        threading.Thread(target=self._run, name="atualizacao", daemon=True).start()

    def stop(self) -> None:
        self._stop.set()

    def check_now(self) -> None:
        """Botão "Procurar agora": procura numa thread e a janela acompanha pelo ``state``."""
        threading.Thread(target=self._check_safely, name="atualizacao-agora", daemon=True).start()

    def install(self) -> bool:
        """Botão "Atualizar": baixa, confere e roda o instalador numa thread."""
        info = self.info()
        if not info.get("available") or not info.get("installable"):
            return False
        threading.Thread(target=self._install_safely, name="atualizacao-instalar", daemon=True).start()
        return True

    # --- trabalho ------------------------------------------------------------
    def check_once(self) -> None:
        data = json.loads(self._fetch(f"https://api.github.com/repos/{self.repo}/releases/latest").decode())
        self.latest = parse_release(data, self.repo)
        self.checked_at = time.time()
        if is_newer(self.latest["version"]):
            log.info("versão nova disponível: %s", self.latest["version"])

    def download(self, folder: Path | None = None) -> Path:
        """Baixa o instalador e confere o SHA-256. Devolve o caminho do arquivo conferido."""
        rel = self.latest or {}
        setup, sums_url = rel.get("setup"), rel.get("sums")
        if not setup or not sums_url:
            raise RuntimeError("a Release não tem o instalador ou o SHA256SUMS.txt")
        expected = parse_sums(self._fetch(sums_url).decode(errors="replace")).get(setup["name"])
        if not expected:
            raise RuntimeError(f"{setup['name']} não está no {SUMS_NAME}")
        folder = folder or downloads_dir()
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / setup["name"]
        data = self._fetch(setup["url"])
        self.progress = 1.0
        digest = hashlib.sha256(data).hexdigest()
        if digest != expected:
            raise RuntimeError("o instalador baixado não confere com o SHA-256 da Release")
        target.write_bytes(data)
        return target

    def _check_safely(self) -> None:
        if not self._busy.acquire(blocking=False):
            return
        try:
            self.state, self.error = "checking", ""
            self.check_once()
            self.state = "idle"
        except Exception as exc:
            self.state, self.error = "error", f"não deu para procurar: {exc}"
            log.debug("não deu para procurar atualização: %s", exc)
        finally:
            self._busy.release()

    def _install_safely(self) -> None:
        if not self._busy.acquire(blocking=False):
            return
        try:
            self.state, self.error, self.progress = "downloading", "", 0.0
            path = self.download()
            self.state = "installing"
            log.info("instalando a versão %s", (self.latest or {}).get("version"))
            run_installer(path)
            time.sleep(1.5)
            if self.on_quit:
                self.on_quit()  # o instalador troca os arquivos e abre o app de novo
        except Exception as exc:
            self.state, self.error = "error", f"não deu para atualizar: {exc}"
            log.exception("falha na atualização")
        finally:
            self._busy.release()

    def _run(self) -> None:
        while not self._stop.is_set():
            self._check_safely()
            self._stop.wait(CHECK_EVERY)


def run_installer(path: Path) -> None:
    """Roda o instalador do Inno Setup sem perguntas; ele fecha o app aberto e abre a versão nova."""
    args = [str(path), "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS"]
    flags = 0x00000008 | 0x00000200 if sys.platform == "win32" else 0  # DETACHED_PROCESS | NEW_PROCESS_GROUP
    subprocess.Popen(args, close_fds=True, creationflags=flags)  # noqa: S603 — arquivo conferido pelo SHA-256
