"""Procura uma versão nova nas releases do GitHub (uma vez por dia) e avisa na janela.

O repositório vem de ``REPO`` (ou da configuração ``update_repo``). Sem repositório, não procura.
Nada é baixado sozinho: a janela mostra o aviso e o botão abre a página da release.
"""

from __future__ import annotations

import json
import logging
import re
import threading
import urllib.request

from . import __version__

log = logging.getLogger(__name__)

REPO = "kleberalv/kcode-pulse"
CHECK_EVERY = 24 * 3600


def parse_version(text: str) -> tuple[int, ...]:
    nums = re.findall(r"\d+", text or "")
    return tuple(int(n) for n in nums[:3]) or (0,)


def is_newer(remote: str, local: str = __version__) -> bool:
    return parse_version(remote) > parse_version(local)


class UpdateChecker:
    def __init__(self, repo: str = "") -> None:
        self.repo = (repo or REPO).strip().strip("/")
        self.latest: dict | None = None
        self.error = ""
        self._stop = threading.Event()

    def info(self) -> dict:
        if not self.repo:
            return {"enabled": False}
        if self.latest and is_newer(self.latest.get("version", "")):
            return {"enabled": True, "available": True, **self.latest}
        return {"enabled": True, "available": False, "current": __version__}

    def start(self) -> None:
        if not self.repo:
            return
        threading.Thread(target=self._run, name="atualizacao", daemon=True).start()

    def stop(self) -> None:
        self._stop.set()

    def check_once(self) -> None:
        url = f"https://api.github.com/repos/{self.repo}/releases/latest"
        req = urllib.request.Request(
            url, headers={"Accept": "application/vnd.github+json", "User-Agent": "kcode-pulse"}
        )
        with urllib.request.urlopen(req, timeout=15) as resp:  # noqa: S310 — URL fixa do GitHub
            data = json.loads(resp.read().decode())
        self.latest = {
            "version": str(data.get("tag_name") or "").lstrip("v"),
            "url": str(data.get("html_url") or f"https://github.com/{self.repo}/releases"),
            "notes": str(data.get("name") or ""),
        }
        if is_newer(self.latest["version"]):
            log.info("versão nova disponível: %s", self.latest["version"])

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                self.check_once()
                self.error = ""
            except Exception as exc:
                self.error = str(exc)
                log.debug("não deu para procurar atualização: %s", exc)
            self._stop.wait(CHECK_EVERY)
