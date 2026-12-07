"""A janela do KCode Pulse (pywebview + WebView2) e a ponte entre ela e o Python.

A interface fica em ``ui/`` (HTML, CSS e JS) e pede o estado a cada 1,5 s por
``window.pywebview.api.state()``. Fechar a janela só a esconde; o app continua na bandeja.
"""

from __future__ import annotations

import logging
import os
import sys
import threading
import time
import webbrowser
from collections.abc import Callable
from pathlib import Path

from . import APP_NAME, __version__, startup
from .arquivos import open_path
from .brand import LOGO_SVG
from .drivers import PawnIOInstaller
from .ghub import DeviceRegistry
from .models import KIND_LABELS, DeviceKind, shown_percentage
from .sensors import SensorHub, is_admin
from .settings import Settings, config_dir, data_dir

log = logging.getLogger(__name__)

UI_DIR = Path(__file__).with_name("ui")
_EDITABLE = {
    "icon_style": str,
    "theme": str,
    "ui_theme": str,
    "low_threshold": int,
    "notify_low": bool,
    "notify_full": bool,
    "temp_alert": int,
    "badge_corner": str,
    "show_ring": bool,
    "show_number": bool,
    "hotkey": str,
    "auto_pawnio": bool,
    "always_admin": bool,
    "check_updates": bool,
    "round_full": bool,
}


class Api:
    """Métodos chamados pelo JavaScript. Só atributos com "_" para o pywebview não expô-los."""

    def __init__(
        self,
        settings: Settings,
        registry: DeviceRegistry,
        sensors: SensorHub,
        *,
        get_ghub_status: Callable[[], tuple[bool, str]],
        get_profile: Callable[[], dict] | None = None,
        on_refresh: Callable[[], None],
        on_pin: Callable[[str, bool], None],
        on_hide: Callable[[str, bool], None],
        on_settings_changed: Callable[[], None],
        on_quit: Callable[[], None],
        sources_info: Callable[[], list[dict]] | None = None,
        on_source: Callable[[str, bool], None] | None = None,
        pawnio: PawnIOInstaller | None = None,
        history=None,
        hotkey=None,
        updater=None,
    ):
        self._settings = settings
        self._registry = registry
        self._sensors = sensors
        self._ghub = get_ghub_status
        self._profile = get_profile or (lambda: {})
        self._refresh = on_refresh
        self._pin = on_pin
        self._hide = on_hide
        self._changed = on_settings_changed
        self._quit = on_quit
        self._sources_info = sources_info or (lambda: [])
        self._on_source = on_source or (lambda _n, _e: None)
        self._startup_cache: dict | None = None
        self._startup_at = 0.0
        self._catalog: dict | None = None
        self._lock = threading.Lock()
        self._pawnio = pawnio or PawnIOInstaller()
        self._history = history
        self._hotkey = hotkey
        self._updater = updater

    # chamado pelo JS -------------------------------------------------------
    def state(self) -> dict:
        connected, status = self._ghub()
        snap = self._sensors.snapshot()
        names = self._settings.names
        kinds = self._settings.kinds
        devices = []
        for d in self._registry.snapshot():
            devices.append(
                {
                    "id": d.device_id,
                    "name": names.get(d.device_id) or d.name,
                    "original_name": d.name,  # como o G HUB/Windows chama (aparece quando o nome volta ao padrão)
                    "kind": kinds.get(d.device_id) or d.kind.value,
                    "kind_auto": d.kind.value,
                    "percentage": shown_percentage(d.percentage, self._settings.round_full),
                    "charging": d.charging,
                    "online": d.online,
                    "hours_left": d.hours_left,
                    "source": d.extra.get("source", "ghub"),
                    "glyph": self._settings.glyphs.get(d.device_id, "halo"),
                    "dpi": (d.extra.get("dpi") or {}).get("dpi"),
                    "hidden": d.device_id in self._settings.hidden,
                    "no_battery": bool(d.extra.get("no_battery")),
                    "detail": str(d.extra.get("detail") or ""),
                }
            )
        order = {"keyboard": 0, "mouse": 1, "headset": 2}
        devices.sort(key=lambda d: (order.get(d["kind"], 9), d["name"]))
        pinned = set(self._settings.pinned)
        sensors = [dict(r.to_dict(), pinned=r.id in pinned) for r in snap.readings]
        now = time.monotonic()
        if self._startup_cache is None or now - self._startup_at > 20:
            self._startup_cache = startup.status() if sys.platform == "win32" else {"enabled": False, "elevated": False}
            self._startup_at = now
        return {
            "kinds": [{"id": k.value, "name": label} for k, label in KIND_LABELS.items()],
            "app": {"name": APP_NAME, "version": __version__, "logo": LOGO_SVG},
            "ghub": {"connected": connected, "status": status, "profile": self._profile()},
            "devices": devices,
            "sensors": sensors,
            "providers": [vars(p) for p in snap.status],
            "settings": {k: getattr(self._settings, k) for k in _EDITABLE},
            "sources": self._sources_info(),
            "startup": self._startup_cache,
            "admin": is_admin(),
            "pawnio": self._pawnio.status() if sys.platform == "win32" else {"installed": False, "state": "idle"},
            "sparks": self._history.sparks() if self._history else {},
            "hotkey": {
                "value": self._settings.hotkey,
                "ok": bool(self._hotkey and self._hotkey.ok),
                "choices": list(_hotkey_choices()),
            },
            "update": self._updater.info() if self._updater else {"enabled": False},
        }

    def refresh(self) -> dict:
        self._refresh()
        return self.state()

    def pin(self, sensor_id: str, pinned: bool) -> dict:
        self._pin(str(sensor_id), bool(pinned))
        return self.state()

    def hide_device(self, device_id: str, hidden: bool) -> dict:
        self._hide(str(device_id), bool(hidden))
        return self.state()

    def set_setting(self, key: str, value) -> dict:
        if key in _EDITABLE:
            caster = _EDITABLE[key]
            try:
                value = caster(value)
            except (TypeError, ValueError):
                return self.state()
            if key == "low_threshold":
                value = max(5, min(50, value))
            if key == "temp_alert":
                value = 0 if value <= 0 else max(60, min(100, value))
            if key == "icon_style" and value not in ("canto", "aparelho", "porcentagem"):
                return self.state()
            if key == "badge_corner" and value not in ("direita", "esquerda"):
                return self.state()
            if key == "hotkey":
                from .hotkey import CHOICES

                if value not in CHOICES:
                    return self.state()
            if key in ("theme", "ui_theme") and value not in ("auto", "dark", "light"):
                return self.state()
            setattr(self._settings, key, value)
            if key in ("show_ring", "show_number") and not (self._settings.show_ring or self._settings.show_number):
                # sem nenhum dos dois o ícone não diria nada: mantém o outro ligado
                other = "show_number" if key == "show_ring" else "show_ring"
                setattr(self._settings, other, True)
            self._settings.save()
            if key == "hotkey" and self._hotkey is not None:
                self._hotkey.set(value)
            self._changed()
        return self.state()

    def set_startup(self, enabled: bool) -> dict:
        with self._lock:
            try:
                if enabled:
                    # como administrador quando o app está como administrador (lê todos os sensores)
                    startup.enable(elevated=is_admin())
                else:
                    startup.disable()
            except Exception:
                log.exception("falha mudando a inicialização")
            self._startup_cache = startup.status()
        return self.state()

    def history(self, key: str, seconds: float) -> dict:
        """Pontos de uma série para o gráfico grande (aba Histórico)."""
        if not self._history:
            return {"points": []}
        seconds = max(60.0, min(float(seconds), 7 * 24 * 3600.0))
        return {"points": self._history.series(str(key), seconds)}

    def _kind_of(self, device_id: str) -> DeviceKind | None:
        dev = next((d for d in self._registry.snapshot() if d.device_id == device_id), None)
        if dev is None:
            return None
        try:
            return DeviceKind(self._settings.kinds.get(device_id) or dev.kind.value)
        except ValueError:
            return dev.kind

    def set_glyph(self, device_id: str, variant: str) -> dict:
        from . import glyphs

        kind = self._kind_of(device_id)
        if kind is not None:
            self._settings.glyphs[device_id] = glyphs.normalize(kind, str(variant))
            self._settings.save()
            self._changed()
        return self.state()

    def set_name(self, device_id: str, name: str) -> dict:
        """Nome só no KCode Pulse; vazio volta ao nome que o G HUB/Windows informa."""
        device_id = str(device_id)
        name = " ".join(str(name or "").split())[:40]
        if self._kind_of(device_id) is not None:
            if name:
                self._settings.names[device_id] = name
            else:
                self._settings.names.pop(device_id, None)
            self._settings.save()
            self._changed()
        return self.state()

    def set_kind(self, device_id: str, kind: str) -> dict:
        """Tipo escolhido (muda os desenhos); "auto" volta ao que o G HUB/Windows informa."""
        device_id = str(device_id)
        kind = str(kind or "auto")
        valid = {k.value for k in DeviceKind}
        if self._kind_of(device_id) is not None and (kind == "auto" or kind in valid):
            if kind == "auto":
                self._settings.kinds.pop(device_id, None)
            else:
                self._settings.kinds[device_id] = kind
            self._settings.glyphs.pop(device_id, None)  # o desenho do tipo antigo não serve mais
            self._settings.save()
            self._changed()
        return self.state()

    def glyph_catalog(self) -> dict:
        """Prévia (PNG em base64) de cada desenho, por tipo de aparelho, para o seletor."""
        if self._catalog is None:
            import base64
            import io

            from PIL import Image

            from . import glyphs
            from .icons import _glyph_layer

            out: dict = {}
            for kind, variants in glyphs.VARIANTS.items():
                items = []
                for vid, name in variants:
                    mask = _glyph_layer(kind, vid, 28)
                    img = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
                    layer = Image.new("RGBA", (28, 28), (235, 238, 242, 0))
                    layer.putalpha(mask)
                    img.alpha_composite(layer, (2, 2))
                    buf = io.BytesIO()
                    img.save(buf, format="PNG")
                    items.append({"id": vid, "name": name, "png": base64.b64encode(buf.getvalue()).decode()})
                out[kind.value] = items
            self._catalog = out
        return self._catalog

    def set_source(self, name: str, enabled: bool) -> dict:
        name = str(name)
        if name in self._settings.sources:
            self._settings.sources[name] = bool(enabled)
            self._settings.save()
            self._on_source(name, bool(enabled))
        return self.state()

    def check_updates(self) -> dict:
        if self._updater:
            self._updater.check_now()
        return self.state()

    def install_update(self) -> dict:
        if self._updater:
            self._updater.install()
        return self.state()

    def install_pawnio(self) -> dict:
        self._pawnio.start()
        return self.state()

    def restart_as_admin(self) -> dict:
        if startup.relaunch_as_admin():
            log.info("abrindo como administrador")
        return self.state()

    def open_log(self) -> None:
        open_path(data_dir() / "kcode-pulse.log")

    def open_config(self) -> None:
        open_path(config_dir() / "config.json")

    def open_url(self, url: str) -> None:
        if str(url).startswith("https://"):
            webbrowser.open(url)

    def quit(self) -> None:
        self._quit()


def _hotkey_choices() -> tuple[str, ...]:
    from .hotkey import CHOICES

    return CHOICES


def work_area_logical() -> tuple[int, int] | None:
    """Largura e altura da área útil da tela principal em pixels lógicos (como o pywebview mede).

    O app é "DPI aware", então o Windows devolve pixels físicos; em 175% de escala uma tela de
    2560 x 1440 tem 1463 x 823 lógicos.
    """
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        import ctypes.wintypes as wt

        rect = wt.RECT()
        ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0)  # SPI_GETWORKAREA
        scale = ctypes.windll.user32.GetDpiForSystem() / 96 or 1
        return int((rect.right - rect.left) / scale), int((rect.bottom - rect.top) / scale)
    except Exception:
        return None


def apply_window_icon(title: str, ico_path: Path, bring_front: bool = False) -> bool:
    """Troca o ícone do Python pelo do KCode Pulse na janela (barra de título e barra de tarefas)."""
    if sys.platform != "win32":
        return False
    import ctypes
    import ctypes.wintypes as wt

    user32 = ctypes.windll.user32
    pid = os.getpid()
    found: list[int] = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def each(hwnd, _lparam):
        owner = wt.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid:
            buf = ctypes.create_unicode_buffer(256)
            user32.GetWindowTextW(hwnd, buf, 256)
            if buf.value == title:
                found.append(hwnd)
        return True

    user32.EnumWindows(each, 0)
    if not found:
        return False
    user32.LoadImageW.restype = wt.HANDLE
    user32.SendMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
    big = user32.GetSystemMetrics(11)  # SM_CXICON
    small = user32.GetSystemMetrics(49)  # SM_CXSMICON
    h_big = user32.LoadImageW(None, str(ico_path), 1, big, big, 0x10)  # IMAGE_ICON, LR_LOADFROMFILE
    h_small = user32.LoadImageW(None, str(ico_path), 1, small, small, 0x10)
    for hwnd in found:
        if bring_front and user32.IsWindowVisible(hwnd):
            user32.ShowWindow(hwnd, 9)  # SW_RESTORE
            user32.SetForegroundWindow(hwnd)
        if h_big:
            user32.SendMessageW(hwnd, 0x0080, 1, h_big)  # WM_SETICON, ICON_BIG
        if h_small:
            user32.SendMessageW(hwnd, 0x0080, 0, h_small)  # ICON_SMALL
    return True


def set_app_id() -> None:
    """Um AppUserModelID próprio faz o Windows agrupar a janela como "KCode Pulse", não como Python."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("KCode.Pulse")
    except Exception:
        pass


def _window_background(api) -> str:
    settings = getattr(api, "_settings", None)
    return "#f3f5f8" if settings is not None and settings.ui_theme == "light" else "#0b0d10"


class Panel:
    """Cuida da janela: cria escondida, mostra pelo ícone, esconde ao fechar."""

    def __init__(self, api: Api):
        import webview  # pywebview

        self._webview = webview
        self._quitting = False
        width, height = 1180, 860
        area = work_area_logical()
        if area:  # não passar da área útil da tela (descontando a barra de tarefas)
            width = min(width, int(area[0] * 0.85))
            height = min(height, int(area[1] * 0.9))
        self.window = webview.create_window(
            APP_NAME,
            url=str(UI_DIR / "index.html"),
            js_api=api,
            width=width,
            height=height,
            min_size=(780, 540),
            hidden=True,
            background_color=_window_background(api),
            text_select=False,
        )
        self.window.events.closing += self._on_closing
        self.window.events.shown += self._on_shown
        from .brand import write_app_icon

        self._ico = write_app_icon(data_dir() / "kcode-pulse.ico")

    def _on_shown(self):
        try:
            apply_window_icon(APP_NAME, self._ico)
        except Exception:
            log.debug("não trocou o ícone da janela", exc_info=True)

    def _on_closing(self):
        if self._quitting:
            return True
        self.window.hide()
        return False  # cancela o fechamento: só esconde

    def show(self, tab: str | None = None) -> None:
        try:
            self.window.show()
            apply_window_icon(APP_NAME, self._ico, bring_front=True)
            if tab in ("overview", "history", "settings"):
                self.window.evaluate_js(f"window.kpShowTab && window.kpShowTab('{tab}')")
        except Exception:
            log.exception("não deu para mostrar a janela")

    def run(self, on_ready: Callable[[], None]) -> None:
        """Bloqueia a thread principal até sair (exigência do WebView2)."""
        storage = data_dir() / "webview"
        self._webview.start(on_ready, private_mode=False, storage_path=str(storage))

    def quit(self) -> None:
        self._quitting = True
        try:
            self.window.destroy()
        except Exception:
            log.debug("janela já fechada", exc_info=True)
