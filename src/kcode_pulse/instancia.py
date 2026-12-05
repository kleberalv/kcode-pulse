"""Uma cópia só do app, e a conversa entre cópias (Windows).

- ``single_instance``: cria o mutex ``Local\\KCodePulse``; se outra cópia já estiver aberta, pede para ela fechar
  e assume o lugar (abrir uma versão nova substitui a antiga).
- ``ask_running_to_show``: se a cópia aberta é desta mesma versão, só pede para ela mostrar a janela.
- ``watch_quit_request`` / ``watch_show_request``: o outro lado, na cópia aberta.

Os eventos e o mutex usam um descritor de segurança permissivo para que uma cópia normal consiga falar com uma
aberta como administrador (e vice-versa).
"""

from __future__ import annotations

import logging
import os
import sys
import threading

from . import __version__
from .settings import data_dir

log = logging.getLogger("kcode_pulse")

MUTEX_NAME = "Local\\KCodePulse"
QUIT_EVENT_NAME = "Local\\KCodePulse.Quit"
SHOW_EVENT_NAME = "Local\\KCodePulse.Show"
INSTANCE_FILE = "instancia.json"
# qualquer usuário logado pode abrir; rótulo de integridade baixo para que uma cópia normal consiga
# pedir para uma cópia aberta como administrador fechar (e vice-versa)
_SDDL = "D:(A;;GA;;;AU)(A;;GA;;;SY)(A;;GA;;;BA)S:(ML;;NW;;;LW)"


def _security_attributes():
    import ctypes
    import ctypes.wintypes as wt

    class SECURITY_ATTRIBUTES(ctypes.Structure):
        _fields_ = [("nLength", wt.DWORD), ("lpSecurityDescriptor", ctypes.c_void_p), ("bInheritHandle", wt.BOOL)]

    sd = ctypes.c_void_p()
    ok = ctypes.windll.advapi32.ConvertStringSecurityDescriptorToSecurityDescriptorW(_SDDL, 1, ctypes.byref(sd), None)
    if not ok:
        return None
    sa = SECURITY_ATTRIBUTES(ctypes.sizeof(SECURITY_ATTRIBUTES), sd, False)
    return ctypes.byref(sa), sa  # devolve a estrutura junto para ela não ser coletada


def _open_event(name: str = QUIT_EVENT_NAME):
    import ctypes

    k32 = ctypes.windll.kernel32
    sa = _security_attributes()
    handle = k32.CreateEventW(sa[0] if sa else None, False, False, name)
    if not handle:  # existe e foi criado sem a permissão acima: tenta só abrir para sinalizar
        handle = k32.OpenEventW(0x0002 | 0x00100000, False, name)  # EVENT_MODIFY_STATE | SYNCHRONIZE
    return handle


def code_fingerprint() -> str:
    """Identifica esta versão do código (para saber se a cópia aberta é a mesma ou uma antiga)."""
    if getattr(sys, "frozen", False):
        try:
            return f"exe:{os.path.getmtime(sys.executable):.0f}"
        except OSError:
            return f"exe:{__version__}"
    from pathlib import Path

    base = Path(__file__).parent
    newest = 0.0
    for pattern in ("*.py", "ui/*", "ui/js/*", "assets/*"):
        for f in base.glob(pattern):
            try:
                newest = max(newest, f.stat().st_mtime)
            except OSError:
                pass
    return f"src:{__version__}:{newest:.0f}"


def _instance_running() -> bool:
    import ctypes

    handle = ctypes.windll.kernel32.OpenMutexW(0x00100000, False, MUTEX_NAME)  # SYNCHRONIZE
    if handle:
        ctypes.windll.kernel32.CloseHandle(handle)
        return True
    return ctypes.windll.kernel32.GetLastError() == 5  # existe, mas sem acesso: também está aberta


def _running_fingerprint() -> str:
    import json

    try:
        return json.loads((data_dir() / INSTANCE_FILE).read_text(encoding="utf-8")).get("fingerprint", "")
    except (OSError, ValueError):
        return ""


def write_instance_file() -> None:
    import json

    try:
        (data_dir() / INSTANCE_FILE).write_text(
            json.dumps({"fingerprint": code_fingerprint(), "pid": os.getpid(), "version": __version__}),
            encoding="utf-8",
        )
    except OSError:
        pass


def allow_foreground() -> None:
    """Deixa a outra cópia (que vai mostrar a janela) vir para frente; o Windows bloqueia por padrão."""
    try:
        import ctypes

        ctypes.windll.user32.AllowSetForegroundWindow(-1)  # ASFW_ANY
    except Exception:
        pass


def ask_running_to_show(show: bool) -> bool:
    """Se já existe uma cópia igual aberta, pede para ela mostrar a janela e devolve True."""
    if sys.platform != "win32" or not _instance_running():
        return False
    if _running_fingerprint() != code_fingerprint():
        return False  # cópia de outra versão: esta vai substituí-la
    if show:
        import ctypes

        allow_foreground()
        event = _open_event(SHOW_EVENT_NAME)
        if event:
            ctypes.windll.kernel32.SetEvent(event)
            ctypes.windll.kernel32.CloseHandle(event)
    log.info("já existe uma cópia igual aberta; %s", "pedindo para mostrar a janela" if show else "nada a fazer")
    return True


def watch_show_request(on_show) -> None:
    if sys.platform != "win32":
        return
    import ctypes

    event = _open_event(SHOW_EVENT_NAME)

    def wait() -> None:
        while True:
            ctypes.windll.kernel32.WaitForSingleObject(event, 0xFFFFFFFF)
            try:
                on_show()
            except Exception:
                log.exception("falha mostrando a janela")

    threading.Thread(target=wait, name="mostrar-janela", daemon=True).start()


def single_instance(wait_seconds: float = 10.0) -> object | None:
    """Garante uma cópia só. Se já houver outra aberta, pede para ela fechar e assume o lugar.

    Assim, abrir o iniciar.pyw de novo (por exemplo depois de atualizar o app) reinicia o app.
    """
    if sys.platform != "win32":
        return object()
    import ctypes
    import time

    k32 = ctypes.windll.kernel32
    deadline = time.monotonic() + wait_seconds
    asked = False
    while True:
        sa = _security_attributes()
        handle = k32.CreateMutexW(sa[0] if sa else None, False, MUTEX_NAME)
        err = k32.GetLastError()
        if handle and err != 183:  # 183 = ERROR_ALREADY_EXISTS
            return handle
        if handle:
            k32.CloseHandle(handle)  # sem isto o próprio handle manteria o mutex vivo
        # sem handle (acesso negado) também quer dizer que existe outra cópia
        if not asked:
            event = _open_event()
            if event:
                k32.SetEvent(event)
                k32.CloseHandle(event)
            asked = True
            log.info("havia outra cópia aberta; pedindo para ela fechar")
        if time.monotonic() > deadline:
            return None
        time.sleep(0.25)


def watch_quit_request(on_quit) -> None:
    """Fecha esta cópia quando uma nova pedir (veja single_instance)."""
    if sys.platform != "win32":
        return
    import ctypes

    event = _open_event()

    def wait() -> None:
        ctypes.windll.kernel32.WaitForSingleObject(event, 0xFFFFFFFF)
        log.info("outra cópia pediu para assumir")
        on_quit()

    threading.Thread(target=wait, name="quit-request", daemon=True).start()
