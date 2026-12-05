"""Atalho de teclado global (ex.: Ctrl+Alt+K) para abrir a janela de qualquer lugar.

Usa ``RegisterHotKey`` do Windows numa thread com laço de mensagens próprio.
"""

from __future__ import annotations

import logging
import sys
import threading
from collections.abc import Callable

log = logging.getLogger(__name__)

CHOICES = ("", "Ctrl+Alt+K", "Ctrl+Shift+K", "Ctrl+Alt+P", "Win+Alt+K")
_MODS = {"alt": 0x0001, "ctrl": 0x0002, "shift": 0x0004, "win": 0x0008}
_NOREPEAT = 0x4000
_WM_HOTKEY = 0x0312
_WM_APP_STOP = 0x8001


def parse(combo: str) -> tuple[int, int] | None:
    """ "Ctrl+Alt+K" -> (modificadores, código da tecla). Precisa de pelo menos um modificador."""
    parts = [p.strip().lower() for p in (combo or "").split("+") if p.strip()]
    if len(parts) < 2:
        return None
    mods = 0
    for p in parts[:-1]:
        if p not in _MODS:
            return None
        mods |= _MODS[p]
    key = parts[-1]
    if len(key) == 1 and key.isalnum():
        return mods, ord(key.upper())
    if key.startswith("f") and key[1:].isdigit() and 1 <= int(key[1:]) <= 12:
        return mods, 0x6F + int(key[1:])  # VK_F1 = 0x70
    return None


class Hotkey:
    def __init__(self, on_press: Callable[[], None]) -> None:
        self.on_press = on_press
        self.combo = ""
        self.ok = False
        self._thread: threading.Thread | None = None
        self._thread_id = 0

    def set(self, combo: str) -> bool:
        """Troca o atalho (string vazia desliga). Devolve se o Windows aceitou."""
        self.stop()
        self.combo = combo
        self.ok = False
        parsed = parse(combo)
        if sys.platform != "win32" or parsed is None:
            return False
        ready = threading.Event()
        self._thread = threading.Thread(target=self._run, args=(parsed, ready), name="atalho", daemon=True)
        self._thread.start()
        ready.wait(2)
        return self.ok

    def stop(self) -> None:
        if self._thread and self._thread_id:
            import ctypes

            ctypes.windll.user32.PostThreadMessageW(self._thread_id, _WM_APP_STOP, 0, 0)
            self._thread.join(2)
        self._thread = None
        self._thread_id = 0

    def _run(self, parsed: tuple[int, int], ready: threading.Event) -> None:
        import ctypes
        import ctypes.wintypes as wt

        user32 = ctypes.windll.user32
        self._thread_id = ctypes.windll.kernel32.GetCurrentThreadId()
        mods, vk = parsed
        self.ok = bool(user32.RegisterHotKey(None, 1, mods | _NOREPEAT, vk))
        if not self.ok:
            log.warning("atalho %s já está em uso por outro programa", self.combo)
        ready.set()
        if not self.ok:
            return
        msg = wt.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == _WM_HOTKEY:
                try:
                    self.on_press()
                except Exception:
                    log.exception("falha no atalho")
            elif msg.message == _WM_APP_STOP:
                break
        user32.UnregisterHotKey(None, 1)
