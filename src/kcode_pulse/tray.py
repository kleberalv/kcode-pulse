"""Ícones na bandeja do Windows: um por aparelho com bateria e um por sensor fixado."""

from __future__ import annotations

import copy
import ctypes
import logging
import os
import sys
import tempfile
import threading
import time
import uuid
from collections.abc import Callable

import pystray

from . import APP_NAME
from .arquivos import open_path
from .brand import app_icon_set
from .icons import render_gauge_set, render_set, save_ico
from .models import Device, DeviceKind, is_full, level_of, shown_percentage
from .sensors import Reading, SensorSnapshot
from .settings import Settings, config_dir, data_dir, windows_dark_taskbar

log = logging.getLogger(__name__)

_KIND_ORDER = {DeviceKind.KEYBOARD: 0, DeviceKind.MOUSE: 1, DeviceKind.HEADSET: 2, DeviceKind.OTHER: 3}


def small_icon_size() -> int:
    """Tamanho real do ícone da bandeja (16 px em 100% de escala, 24 em 150%...)."""
    if sys.platform != "win32":
        return 32
    import ctypes

    user32 = ctypes.windll.user32
    try:
        dpi = user32.GetDpiForSystem()
        return int(user32.GetSystemMetricsForDpi(49, dpi))  # SM_CXSMICON
    except Exception:
        return int(user32.GetSystemMetrics(49)) or 16


def _debug_dump(name: str, images) -> None:
    """Com o modo detalhado ligado, grava o ícone atual em PNG (para conferir como ficou)."""
    folder = data_dir()
    if not (folder / "debug").exists():
        return
    try:
        out = folder / "icones"
        out.mkdir(parents=True, exist_ok=True)
        small = min(images, key=lambda im: im.width)
        big = small.resize((small.width * 8, small.height * 8), 0)
        big.save(out / f"{name}.png")
    except Exception:
        log.debug("não gravou o ícone de diagnóstico", exc_info=True)


def icon_guid(key: str, exe: str | None = None) -> uuid.UUID:
    """Identidade fixa de um ícone da bandeja.

    O Windows lembra a posição de cada ícone (perto do relógio ou na setinha ``^``) pela
    identidade dele. Sem identidade própria, todos os ícones do app parecem um só: arrastar um
    leva os outros junto, e a posição se perde ao reiniciar. O GUID nasce do nome do aparelho
    ou do sensor e do caminho do executável (o Windows recusa o mesmo GUID vindo de outro
    executável).
    """
    exe = (exe if exe is not None else sys.executable).lower()
    return uuid.uuid5(uuid.NAMESPACE_URL, f"kcode-pulse:{exe}:{key}")


def _win_guid(value: uuid.UUID):
    from pystray._util import win32

    g = win32.NOTIFYICONDATAW.GUID()
    g.Data1, g.Data2, g.Data3 = value.fields[0], value.fields[1], value.fields[2]
    for i, b in enumerate(value.bytes[8:]):
        g.Data4[i] = b if b < 128 else b - 256  # o campo é BYTE com sinal no pystray
    return g


class CrispIcon(pystray.Icon):
    """``pystray.Icon`` com o tamanho exato da bandeja e uma identidade fixa.

    O pystray original grava um .ico reduzido de uma imagem só e deixa o Windows
    escolher o tamanho padrão (32 px), que depois é encolhido para 16 px e fica
    borrado. Aqui o .ico leva cada tamanho desenhado à parte e o carregamento pede
    exatamente o tamanho da bandeja. Cada ícone também leva um GUID próprio (``key``),
    para o Windows mover e lembrar a posição de um por um.
    """

    def __init__(self, *args, key: str | None = None, **kwargs):
        self._ico_images = None
        self._gen = 0  # sobe a cada desenho novo
        self._handle_gen = -1  # desenho que está no ícone do Windows
        self._resync = threading.Lock()
        self.guid = icon_guid(key) if key else None
        super().__init__(*args, **kwargs)

    def _message(self, code, flags, **kwargs):  # noqa: D401 — sobrescreve o método interno do pystray
        if sys.platform != "win32" or self.guid is None:
            return super()._message(code, flags, **kwargs)
        from pystray._util import win32

        def send(c, f, **kw):
            data = win32.NOTIFYICONDATAW(
                cbSize=ctypes.sizeof(win32.NOTIFYICONDATAW), hWnd=self._hwnd, uFlags=f | win32.NIF_GUID, **kw
            )
            data.guidItem = _win_guid(self.guid)
            return win32.Shell_NotifyIcon(c, data)

        ok = send(code, flags, **kwargs)
        if not ok and code == win32.NIM_ADD:
            # sobrou um ícone com este GUID de uma execução que fechou de repente: tira e põe de novo
            send(win32.NIM_DELETE, 0)
            ok = send(code, flags, **kwargs)
            if not ok:
                log.warning("o Windows recusou o ícone %s com GUID; usando sem GUID", self.name)
                self.guid = None
                super()._message(code, flags, **kwargs)
        return ok

    def set_images(self, images) -> None:
        self._ico_images = images
        self._gen += 1
        _debug_dump(self.name, images)
        self.icon = images[0]  # dispara a troca do ícone no pystray
        if not getattr(self, "visible", True):
            self._resync_when_visible()

    def _resync_when_visible(self) -> None:
        """Um desenho novo que chega enquanto o ícone ainda está sendo criado se perderia.

        O pystray só aplica a imagem se o ícone já estiver visível; no boot, com o PC lento, a
        bateria chega no meio da criação e o ícone ficava preso no desenho de "lendo". Aqui,
        assim que ele aparece, confere se o desenho é o último e troca se não for.
        """
        if not self._resync.acquire(blocking=False):
            return

        def run():
            try:
                for _ in range(300):  # até 30 s
                    if self.visible:
                        break
                    time.sleep(0.1)
                time.sleep(0.3)
                if self.visible and self._handle_gen != self._gen:
                    self._update_icon()
            except Exception:
                log.debug("não redesenhou o ícone %s", self.name, exc_info=True)
            finally:
                self._resync.release()

        threading.Thread(target=run, name="icone-resync", daemon=True).start()

    def _assert_icon_handle(self):  # noqa: D401 — sobrescreve o método interno do pystray
        if sys.platform != "win32" or not self._ico_images:
            return super()._assert_icon_handle()
        if self._icon_handle:
            return
        from pystray._util import win32

        size = small_icon_size()
        self._handle_gen = self._gen
        fd, path = tempfile.mkstemp(".ico")
        os.close(fd)
        try:
            save_ico(self._ico_images, path)
            self._icon_handle = win32.LoadImage(None, path, win32.IMAGE_ICON, size, size, win32.LR_LOADFROMFILE)
        finally:
            try:
                os.unlink(path)
            except OSError:
                pass


def apply_choices(dev: Device, settings: Settings) -> Device:
    """Aplica o que a pessoa escolheu para o aparelho: nome, tipo e a carga cheia mostrada como 100%.

    Muda a cópia recebida (o registro guarda os dados como o G HUB/Windows informam).
    """
    name = settings.names.get(dev.device_id)
    if name:
        dev.name = name
    kind = settings.kinds.get(dev.device_id)
    if kind:
        try:
            dev.kind = DeviceKind(kind)
        except ValueError:
            pass
    dev.percentage = shown_percentage(dev.percentage, settings.round_full)
    return dev


def tray_key(dev: Device) -> str:
    """Chave estável do aparelho para o GUID do ícone.

    O G HUB numera os aparelhos na ordem em que aparecem (``dev00000000``...), e a ordem muda
    conforme o que liga primeiro; por isso a chave usa o tipo e o nome do modelo. No Bluetooth
    o id já vem do aparelho.
    """
    if dev.extra.get("source", "ghub") == "ghub":
        return f"device:{dev.kind.value}:{dev.name.strip().lower()}"
    return f"device:{dev.device_id}"


class TrayManager:
    """Cria, atualiza e remove os ícones conforme os aparelhos mudam."""

    def __init__(
        self,
        settings: Settings,
        on_refresh: Callable[[], None],
        on_quit: Callable[[], None],
        on_open_panel: Callable[[], None] | None = None,
    ):
        self.settings = settings
        self.on_refresh = on_refresh
        self.on_quit = on_quit
        self.on_open_panel = on_open_panel
        self._sensor_icons: dict[str, CrispIcon] = {}
        self._sensor_state: dict[str, tuple] = {}
        self._readings: dict[str, Reading] = {}
        self._device_state: dict[str, tuple] = {}
        self._all_devices: dict[str, Device] = {}
        self._temp_armed: dict[str, bool] = {}
        self._extra = (small_icon_size(),)  # o tamanho exato da bandeja (28 px em 175%, por exemplo)
        self._lock = threading.Lock()
        self._icons: dict[str, CrispIcon] = {}
        self._devices: dict[str, Device] = {}
        self._last_level: dict[str, str] = {}
        self._status_icon: CrispIcon | None = None
        self._status_text = "conectando ao G HUB..."

    # ------------------------------------------------------------------
    def dark_taskbar(self) -> bool:
        if self.settings.theme == "dark":
            return True
        if self.settings.theme == "light":
            return False
        return windows_dark_taskbar()

    def set_status(self, text: str) -> None:
        self._status_text = text
        with self._lock:
            if self._status_icon is not None:
                self._status_icon.title = f"{APP_NAME} — {text}"[:127]

    def update(self, devices: list[Device]) -> None:
        # guarda como chegou (sem nome/tipo escolhidos) e trabalha em cópias: mudar o nome de volta vale na hora
        self._all_devices = {d.device_id: d for d in devices}
        devices = [copy.copy(d) for d in devices]
        # aparelho que não informa a bateria (ex.: fone Bluetooth sem esse recurso) fica só na janela
        visible = [
            d
            for d in devices
            if d.device_id not in self.settings.hidden and not (d.extra.get("no_battery") and d.percentage is None)
        ]
        for dev in visible:
            dev.extra.setdefault("tray_key", tray_key(dev))  # antes do nome e do tipo escolhidos: o GUID não muda
            apply_choices(dev, self.settings)
        visible.sort(key=lambda d: (_KIND_ORDER.get(d.kind, 9), d.name))
        with self._lock:
            seen = set()
            for dev in visible:
                seen.add(dev.device_id)
                self._devices[dev.device_id] = dev
                self._notify_if_needed(dev)
                icon = self._icons.get(dev.device_id)
                glyph = self.settings.glyphs.get(dev.device_id, "halo")
                state = (
                    dev.kind,
                    dev.percentage,
                    dev.charging,
                    dev.online,
                    self.dark_taskbar(),
                    self.settings.low_threshold,
                    self.settings.show_ring,
                    self.settings.show_number,
                    self.settings.badge_corner,
                    glyph,
                )
                if icon is not None and self._device_state.get(dev.device_id) == state:
                    icon.title = dev.tooltip()
                    continue
                self._device_state[dev.device_id] = state
                images = render_set(
                    dev.kind,
                    dev.percentage,
                    charging=dev.charging,
                    online=dev.online,
                    dark_taskbar=self.dark_taskbar(),
                    low=self.settings.low_threshold,
                    ring=self.settings.show_ring,
                    number=self.settings.show_number,
                    glyph=glyph,
                    corner=self.settings.badge_corner,
                    extra_sizes=self._extra,
                )
                if icon is None:
                    self._create_icon(dev, images)
                else:
                    icon.set_images(images)
                    icon.title = dev.tooltip()
            # aparelho que saiu da lista do G HUB (ou foi ocultado) perde o ícone
            for device_id in [i for i in self._icons if i not in seen]:
                self._icons.pop(device_id).stop()
                self._devices.pop(device_id, None)
                self._device_state.pop(device_id, None)
            self._sync_status_icon()

    def redraw(self) -> None:
        """Redesenha tudo (depois de mudar o estilo, o nível baixo ou o tema)."""
        with self._lock:
            self._device_state.clear()
            self._sensor_state.clear()
        self.update(list(self._all_devices.values()))
        self.update_sensors(None)

    # --- sensores fixados -----------------------------------------------
    def update_sensors(self, snapshot: SensorSnapshot | None) -> None:
        if snapshot is not None:
            self._check_temperature(snapshot)
        with self._lock:
            if snapshot is not None:
                self._readings = snapshot.by_id()
            wanted = [i for i in self.settings.pinned]
            for sensor_id in wanted:
                reading = self._readings.get(sensor_id)
                text = reading.short_text() if reading else "--"
                level = reading.level() if reading and reading.value is not None else "unknown"
                fraction = None
                if reading and reading.value is not None and reading.max:
                    fraction = reading.value / reading.max
                state = (text, level, None if fraction is None else round(fraction, 2), self.dark_taskbar())
                tip = reading.tooltip() if reading else f"{sensor_id}: sem leitura"
                icon = self._sensor_icons.get(sensor_id)
                if icon is not None and self._sensor_state.get(sensor_id) == state:
                    icon.title = tip
                    continue
                self._sensor_state[sensor_id] = state
                images = render_gauge_set(
                    text, fraction, level, dark_taskbar=self.dark_taskbar(), extra_sizes=self._extra
                )
                if icon is None:
                    icon = CrispIcon(
                        f"kcode-pulse-sensor-{sensor_id}",
                        title=tip,
                        menu=self._sensor_menu(sensor_id),
                        key=f"sensor:{sensor_id}",
                    )
                    icon.set_images(images)
                    icon.run_detached()
                    self._sensor_icons[sensor_id] = icon
                else:
                    icon.set_images(images)
                    icon.title = tip
            for sensor_id in [i for i in self._sensor_icons if i not in wanted]:
                self._sensor_icons.pop(sensor_id).stop()
                self._sensor_state.pop(sensor_id, None)

    def _check_temperature(self, snapshot: SensorSnapshot) -> None:
        """Avisa uma vez quando a CPU ou a placa de vídeo passa do limite; rearma 5 °C abaixo."""
        limit = self.settings.temp_alert
        if not limit:
            return
        for r in snapshot.readings:
            if r.id not in ("cpu.temp", "gpu.temp") or r.value is None:
                continue
            armed = self._temp_armed.get(r.id, True)
            if armed and r.value >= limit:
                self._temp_armed[r.id] = False
                part = "CPU" if r.id == "cpu.temp" else "Placa de vídeo"
                self._notify_any(f"{part} a {r.value:.0f} °C (limite {limit} °C).")
            elif not armed and r.value <= limit - 5:
                self._temp_armed[r.id] = True

    def _notify_any(self, message: str) -> None:
        icon = next(iter(self._icons.values()), None) or self._status_icon
        icon = icon or next(iter(self._sensor_icons.values()), None)
        if icon is None:
            return
        try:
            icon.notify(message, APP_NAME)
        except Exception:
            log.debug("notificação não enviada", exc_info=True)

    def pin(self, sensor_id: str, pinned: bool) -> None:
        if pinned and sensor_id not in self.settings.pinned:
            self.settings.pinned.append(sensor_id)
        elif not pinned and sensor_id in self.settings.pinned:
            self.settings.pinned.remove(sensor_id)
        self.settings.save()
        self.update_sensors(None)

    def _sensor_menu(self, sensor_id: str) -> pystray.Menu:
        def header(_item):
            r = self._readings.get(sensor_id)
            return r.tooltip() if r else sensor_id

        items = [pystray.MenuItem(header, None, enabled=False), pystray.Menu.SEPARATOR]
        if self.on_open_panel:
            items.append(pystray.MenuItem(f"Abrir {APP_NAME}", lambda: self.on_open_panel(), default=True))
        items += [
            pystray.MenuItem("Desafixar da bandeja", lambda: self.pin(sensor_id, False)),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Sair", lambda: self.on_quit()),
        ]
        return pystray.Menu(*items)

    def stop(self) -> None:
        with self._lock:
            for icon in list(self._icons.values()) + list(self._sensor_icons.values()):
                icon.stop()
            self._icons.clear()
            self._sensor_icons.clear()
            if self._status_icon is not None:
                self._status_icon.stop()
                self._status_icon = None

    # ------------------------------------------------------------------
    def _create_icon(self, dev: Device, images) -> None:
        device_id = dev.device_id
        icon = CrispIcon(
            f"kcode-pulse-{device_id}",
            title=dev.tooltip(),
            menu=self._menu(device_id),
            key=dev.extra.get("tray_key") or tray_key(dev),
        )
        icon.set_images(images)
        icon.run_detached()  # o pystray mostra o ícone assim que a janela dele fica pronta
        self._icons[device_id] = icon

    def _menu(self, device_id: str | None) -> pystray.Menu:
        def header(_item):
            dev = self._devices.get(device_id) if device_id else None
            return dev.tooltip() if dev else f"{APP_NAME} — {self._status_text}"

        items = [pystray.MenuItem(header, None, enabled=False), pystray.Menu.SEPARATOR]
        if self.on_open_panel:
            items.append(pystray.MenuItem(f"Abrir {APP_NAME}", lambda: self.on_open_panel(), default=True))
        items.append(pystray.MenuItem("Atualizar agora", lambda: self.on_refresh(), default=not self.on_open_panel))
        if device_id:
            items.append(pystray.MenuItem("Ocultar este aparelho", lambda: self._hide(device_id)))
        items += [
            pystray.MenuItem("Abrir configurações", lambda: self._open_settings()),
            pystray.MenuItem("Abrir log", lambda: open_path(data_dir() / "kcode-pulse.log")),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Sair", lambda: self.on_quit()),
        ]
        return pystray.Menu(*items)

    def _open_settings(self) -> None:
        """Abre a janela na aba Configurações (sem janela, cai no config.json)."""
        if self.on_open_panel:
            try:
                self.on_open_panel("settings")
                return
            except TypeError:
                self.on_open_panel()
                return
        open_path(config_dir() / "config.json")

    def _hide(self, device_id: str) -> None:
        self.set_hidden(device_id, True)

    def set_hidden(self, device_id: str, hidden: bool) -> None:
        if hidden and device_id not in self.settings.hidden:
            self.settings.hidden.append(device_id)
        elif not hidden and device_id in self.settings.hidden:
            self.settings.hidden.remove(device_id)
        self.settings.save()
        self.update(list(self._all_devices.values()))

    def _sync_status_icon(self) -> None:
        """Sem nenhum aparelho na bandeja, mostra um ícone de status (para dar para sair)."""
        if self._icons and self._status_icon is not None:
            self._status_icon.stop()
            self._status_icon = None
        elif not self._icons and self._status_icon is None:
            icon = CrispIcon(
                "kcode-pulse-status",
                title=f"{APP_NAME} — {self._status_text}"[:127],
                menu=self._menu(None),
                key="status",
            )
            icon.set_images(app_icon_set())
            icon.run_detached()
            self._status_icon = icon

    def _notify_if_needed(self, dev: Device) -> None:
        if not dev.online or dev.percentage is None:
            return
        level = (
            "full"
            if dev.charging and is_full(dev.percentage)
            else level_of(dev.percentage, self.settings.low_threshold)
        )
        previous = self._last_level.get(dev.device_id)
        self._last_level[dev.device_id] = level
        if previous is None or previous == level:
            return
        icon = self._icons.get(dev.device_id)
        if icon is None:
            return
        try:
            if level == "low" and self.settings.notify_low and not dev.charging:
                icon.notify(f"{dev.name}: {dev.percentage}% de bateria. Hora de carregar.", APP_NAME)
            elif level == "full" and self.settings.notify_full:
                icon.notify(f"{dev.name}: carregado.", APP_NAME)
        except Exception:
            log.debug("notificação não enviada", exc_info=True)
