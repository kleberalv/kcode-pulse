"""Conversa com o G HUB pela API local (WebSocket em ``ws://localhost:9010``).

O G HUB já lê a bateria de todos os periféricos (inclusive fones), então este módulo
só pede a lista de aparelhos e acompanha as mudanças de bateria. Nada aqui fala
direto com o receptor USB, por isso não há disputa com o G HUB.

Mensagens (JSON):

* pedido:   ``{"msgId": "", "verb": "GET", "path": "/devices/list"}``
* inscrição: ``{"msgId": "", "verb": "SUBSCRIBE", "path": "/battery/state/changed"}``
* resposta: ``{"msgId": ..., "verb": ..., "path": ..., "result": {...}, "payload": {...}}``
"""

from __future__ import annotations

import json
import logging
import re
import threading
import time
from collections.abc import Callable, Iterable

from .models import Device, DeviceKind, short_name

log = logging.getLogger(__name__)

GHUB_URL = "ws://localhost:9010"
_BATTERY_PATH = re.compile(r"^/battery/(?P<id>[^/]+)/state$")
_DPI_PATH = re.compile(r"^/mouse/(?P<id>[^/]+)/dpi$")
PATH_PROFILE_ACTIVE = "/profile/active"
PATH_PROFILES = "/profiles"
PATH_APPLICATIONS = "/applications"
APP_NAMES = {"APPLICATION_NAME_DESKTOP": "Área de trabalho"}


def parse_profiles(payload: object) -> dict[str, tuple[str, str]]:
    """``/profiles`` -> {id do perfil: (nome, id do aplicativo)}."""
    out: dict[str, tuple[str, str]] = {}
    if isinstance(payload, dict):
        for p in payload.get("profiles") or []:
            if isinstance(p, dict) and p.get("id"):
                out[str(p["id"])] = (str(p.get("name") or ""), str(p.get("applicationId") or ""))
    return out


def parse_applications(payload: object) -> dict[str, str]:
    """``/applications`` -> {id do aplicativo: nome}."""
    out: dict[str, str] = {}
    if isinstance(payload, dict):
        for a in payload.get("applications") or []:
            if isinstance(a, dict):
                app_id = str(a.get("applicationId") or a.get("databaseId") or "")
                name = str(a.get("name") or "")
                if app_id:
                    out[app_id] = APP_NAMES.get(name, name)
    return out


def parse_dpi(payload: object) -> dict | None:
    if not isinstance(payload, dict) or payload.get("dpi") is None:
        return None
    try:
        return {
            "dpi": int(payload["dpi"]),
            "index": int(payload.get("dpiIndex") or 0),
            "shifted": bool(payload.get("shifted")),
        }
    except (TypeError, ValueError):
        return None


# Caminhos que interessam
PATH_DEVICES = "/devices/list"
PATH_DEVICES_CHANGED = "/devices/state/changed"
PATH_BATTERY_CHANGED = "/battery/state/changed"


# ---------------------------------------------------------------------------
# Funções puras (testáveis sem G HUB)
# ---------------------------------------------------------------------------


def request(verb: str, path: str) -> str:
    return json.dumps({"msgId": "", "verb": verb, "path": path})


def battery_path(device_id: str) -> str:
    return f"/battery/{device_id}/state"


def parse_message(text: str) -> dict | None:
    try:
        data = json.loads(text)
    except (TypeError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def parse_device_list(payload: object) -> list[Device]:
    """Extrai os aparelhos **com bateria** da resposta de ``/devices/list``."""
    if not isinstance(payload, dict):
        return []
    devices: list[Device] = []
    for info in payload.get("deviceInfos") or []:
        if not isinstance(info, dict):
            continue
        caps = info.get("capabilities") or {}
        if not caps.get("hasBatteryStatus"):
            continue
        device_id = str(info.get("id") or "").strip()
        if not device_id:
            continue
        name = info.get("extendedDisplayName") or info.get("displayName") or info.get("name") or device_id
        name = short_name(str(name))
        devices.append(
            Device(
                device_id=device_id,
                name=str(name).strip(),
                kind=DeviceKind.from_ghub(info.get("deviceType")),
            )
        )
    return devices


def parse_battery(payload: object, path: str = "") -> tuple[str, int, bool] | None:
    """Extrai ``(id, porcentagem, carregando)`` de uma mensagem de bateria."""
    if not isinstance(payload, dict):
        return None
    device_id = payload.get("deviceId")
    if not device_id:
        match = _BATTERY_PATH.match(path or "")
        device_id = match.group("id") if match else None
    if not device_id:
        return None
    pct = payload.get("percentage")
    if pct is None:
        return None
    try:
        pct_int = max(0, min(100, int(round(float(pct)))))
    except (TypeError, ValueError):
        return None
    charging = bool(payload.get("charging"))
    return str(device_id), pct_int, charging


def is_battery_message(path: str) -> bool:
    return path == PATH_BATTERY_CHANGED or bool(_BATTERY_PATH.match(path or ""))


# ---------------------------------------------------------------------------
# Estado dos aparelhos
# ---------------------------------------------------------------------------


class DeviceRegistry:
    """Guarda os aparelhos e avisa quem estiver ouvindo quando algo muda."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._devices: dict[str, Device] = {}
        self._listeners: list[Callable[[list[Device]], None]] = []

    def subscribe(self, listener: Callable[[list[Device]], None]) -> None:
        self._listeners.append(listener)

    def snapshot(self) -> list[Device]:
        with self._lock:
            return [Device(**vars(d)) for d in self._devices.values()]

    def ids(self) -> list[str]:
        with self._lock:
            return list(self._devices)

    def set_devices(self, devices: Iterable[Device], source: str = "ghub") -> None:
        """Troca os aparelhos de uma fonte (G HUB, Bluetooth...) sem mexer nos das outras."""
        with self._lock:
            fresh: dict[str, Device] = {
                i: d for i, d in self._devices.items() if d.extra.get("source", "ghub") != source
            }
            for dev in devices:
                dev.extra.setdefault("source", source)
                old = self._devices.get(dev.device_id)
                if old is not None:
                    for k, v in old.extra.items():
                        dev.extra.setdefault(k, v)
                if old is not None and dev.percentage is None:  # mantém a última leitura conhecida
                    dev.percentage = old.percentage
                    dev.charging = old.charging
                    dev.hours_left = old.hours_left
                    dev.online = old.online
                fresh[dev.device_id] = dev
            self._devices = fresh
        self._emit()

    def update_battery(self, device_id: str, percentage: int, charging: bool, hours_left: float | None = None) -> bool:
        with self._lock:
            dev = self._devices.get(device_id)
            if dev is None:
                return False
            hours = round(hours_left, 1) if hours_left and hours_left > 0 else None
            old_h = None if dev.hours_left is None else int(dev.hours_left)
            new_h = None if hours is None else int(hours)
            changed = (dev.percentage, dev.charging, dev.online, old_h) != (percentage, charging, True, new_h)
            dev.percentage, dev.charging, dev.online, dev.hours_left = percentage, charging, True, hours
        if changed:
            self._emit()
        return changed

    def set_extra(self, device_id: str, key: str, value) -> None:
        """Informação extra de um aparelho (ex.: DPI); avisa só se mudou."""
        with self._lock:
            dev = self._devices.get(device_id)
            if dev is None or dev.extra.get(key) == value:
                return
            dev.extra[key] = value
        self._emit()

    def mark_offline(self, device_id: str) -> None:
        with self._lock:
            dev = self._devices.get(device_id)
            if dev is None or not dev.online:
                return
            dev.online = False
        self._emit()

    def mark_all_offline(self, source: str = "ghub") -> None:
        with self._lock:
            for dev in self._devices.values():
                if dev.extra.get("source", "ghub") == source:
                    dev.online = False
        self._emit()

    def _emit(self) -> None:
        snap = self.snapshot()
        for listener in list(self._listeners):
            try:
                listener(snap)
            except Exception:  # um ouvinte com erro não derruba os outros
                log.exception("erro ao avisar sobre mudança nos aparelhos")


# ---------------------------------------------------------------------------
# Cliente WebSocket
# ---------------------------------------------------------------------------


PROBE_PATHS = (
    "/profiles",
    "/profiles/active",
    "/profile/active",
    "/applications",
    "/applications/active",
    "/application/active",
    "/settings",
    "/devices/{id}/info",
    "/devices/{id}/state",
    "/devices/{id}/dpi",
    "/devices/{id}/profiles",
    "/dpi/{id}",
    "/dpi/{id}/state",
    "/mouse/{id}/dpi",
    "/sensitivity/{id}",
    "/onboard/{id}/state",
    "/configuration/{id}",
)


class GHubClient:
    """Mantém a conexão com o G HUB, reconectando sozinho se ele fechar ou reiniciar."""

    def __init__(
        self,
        registry: DeviceRegistry,
        url: str = GHUB_URL,
        refresh_seconds: int = 120,
        on_status: Callable[[str], None] | None = None,
    ) -> None:
        self.registry = registry
        self.url = url
        self.refresh_seconds = refresh_seconds
        self.on_status = on_status or (lambda _s: None)
        self._ws = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._logged_raw = 0
        self.connected = False
        self.status_text = "conectando ao G HUB..."
        self.enabled = True
        self.probe = False  # modo detalhado: sonda caminhos da API para descobrir perfil/DPI
        self.profile_id = ""
        self._profiles: dict[str, tuple[str, str]] = {}
        self._apps: dict[str, str] = {}
        self._mice: list[str] = []
        self._probed: set[str] = set()
        self._resume = threading.Event()
        self._resume.set()

    # ciclo de vida -------------------------------------------------------
    def start(self) -> None:
        self._thread = threading.Thread(target=self._loop, name="ghub", daemon=True)
        self._thread.start()
        threading.Thread(target=self._refresher, name="ghub-refresh", daemon=True).start()
        threading.Thread(target=self._live, name="ghub-perfil-dpi", daemon=True).start()

    def profile(self) -> dict:
        """Perfil ativo do G HUB: {"name": "Arco-íris", "app": "Área de trabalho"} (vazio se ainda não leu)."""
        name, app_id = self._profiles.get(self.profile_id, ("", ""))
        return {"id": self.profile_id, "name": name, "app": self._apps.get(app_id, "")}

    def _live(self) -> None:
        """Perfil ativo e DPI mudam com o jogo/botão: pergunta a cada 3 s (mensagens pequenas)."""
        tick = 0
        while not self._stop.wait(3.0):
            if not self.connected:
                continue
            self._send(request("GET", PATH_PROFILE_ACTIVE))
            for mouse in list(self._mice):
                self._send(request("GET", f"/mouse/{mouse}/dpi"))
            tick += 1
            if tick % 20 == 0:  # nomes de perfis e aplicativos: a cada minuto
                self._send(request("GET", PATH_PROFILES))
                self._send(request("GET", PATH_APPLICATIONS))

    def stop(self) -> None:
        self._stop.set()
        ws = self._ws
        if ws is not None:
            try:
                ws.close()
            except Exception:
                pass

    def set_enabled(self, enabled: bool) -> None:
        """Liga/desliga a leitura do G HUB sem fechar o app."""
        self.enabled = enabled
        if enabled:
            self._resume.set()
            return
        self._resume.clear()
        ws = self._ws
        if ws is not None:
            try:
                ws.close()
            except Exception:
                pass
        self.registry.set_devices([], source="ghub")
        self._status("G HUB desligado nas configurações")

    def refresh(self) -> None:
        """Pede de novo a lista de aparelhos e a bateria de cada um."""
        self._send(request("GET", PATH_DEVICES))
        for device_id in self.registry.ids():
            self._send(request("GET", battery_path(device_id)))

    # internos ------------------------------------------------------------
    def _loop(self) -> None:
        import websocket  # websocket-client

        delay = 2.0
        while not self._stop.is_set():
            if not self._resume.is_set():
                self._resume.wait(1.0)
                continue
            self._status("conectando ao G HUB...")
            self._ws = websocket.WebSocketApp(
                self.url,
                header=["Pragma: no-cache", "Cache-Control: no-cache"],
                subprotocols=["json"],
                on_open=self._on_open,
                on_message=self._on_message,
                on_error=lambda _ws, err: log.warning("G HUB: %s", err),
                on_close=lambda _ws, code, msg: log.info("G HUB fechou (%s %s)", code, msg),
            )
            started = time.monotonic()
            try:
                # o G HUB recusa (403) qualquer Origin que não seja file://; passar no header duplicaria o Origin
                self._ws.run_forever(origin="file://", ping_interval=30, ping_timeout=10)
            except Exception:
                log.exception("falha na conexão com o G HUB")
            self._ws = None
            self.connected = False
            if self._stop.is_set():
                break
            if not self.enabled:
                continue
            self.registry.mark_all_offline()
            self._status("G HUB fechado — tentando de novo...")
            # se a conexão durou, recomeça rápido; se não, espera cada vez mais (até 30 s)
            delay = 2.0 if time.monotonic() - started > 60 else min(delay * 2, 30.0)
            self._stop.wait(delay)

    def _run_probe(self, ids: list[str]) -> None:
        for template in PROBE_PATHS:
            targets = [template.format(id=i) for i in ids] if "{id}" in template else [template]
            for path in targets:
                if path not in self._probed:
                    self._probed.add(path)
                    self._send(request("GET", path))

    def _status(self, text: str) -> None:
        self.status_text = text
        self.on_status(text)

    def _refresher(self) -> None:
        while not self._stop.wait(self.refresh_seconds):
            self.refresh()

    def _send(self, text: str) -> None:
        ws = self._ws
        if ws is None:
            return
        try:
            ws.send(text)
        except Exception as exc:
            log.debug("não enviou %s: %s", text, exc)

    def _on_open(self, _ws) -> None:
        log.info("conectado ao G HUB em %s", self.url)
        self.connected = True
        self._status("conectado ao G HUB")
        self._send(request("SUBSCRIBE", PATH_DEVICES_CHANGED))
        self._send(request("SUBSCRIBE", PATH_BATTERY_CHANGED))
        self._send(request("GET", PATH_DEVICES))
        self._send(request("GET", PATH_PROFILES))
        self._send(request("GET", PATH_APPLICATIONS))
        self._send(request("GET", PATH_PROFILE_ACTIVE))

    def _on_message(self, _ws, text) -> None:
        if self._logged_raw < 40:  # as primeiras mensagens vão para o log, para diagnóstico
            self._logged_raw += 1
            log.debug("G HUB <- %s", str(text)[:2000])
        msg = parse_message(text)
        if not msg:
            return
        path = str(msg.get("path") or "")
        payload = msg.get("payload")

        if path == PATH_DEVICES:
            devices = parse_device_list(payload)
            if devices:
                log.info(
                    "aparelhos com bateria: %s",
                    ", ".join(f"{d.name} [{d.kind.value}]" for d in devices),
                )
                self.registry.set_devices(devices)
                self._mice = [d.device_id for d in devices if d.kind.value == "mouse"]
                for dev in devices:
                    self._send(request("GET", battery_path(dev.device_id)))
                for mouse in self._mice:
                    self._send(request("GET", f"/mouse/{mouse}/dpi"))
                if self.probe:
                    self._run_probe([d.device_id for d in devices])
        elif path == PATH_PROFILE_ACTIVE and isinstance(payload, dict):
            new = str(payload.get("id") or "")
            if new and new != self.profile_id:
                self.profile_id = new
                log.info("perfil ativo do G HUB: %s", self.profile().get("name") or new)
        elif path == PATH_PROFILES and payload is not None:
            self._profiles = parse_profiles(payload) or self._profiles
        elif path == PATH_APPLICATIONS and payload is not None:
            self._apps = parse_applications(payload) or self._apps
        elif _DPI_PATH.match(path):
            dpi = parse_dpi(payload)
            if dpi:
                self.registry.set_extra(_DPI_PATH.match(path).group("id"), "dpi", dpi)
        elif path in self._probed:
            result = msg.get("result") if isinstance(msg.get("result"), dict) else {}
            body = json.dumps(payload, ensure_ascii=False)[:1500] if payload is not None else ""
            log.info("sondagem %s -> %s %s", path, result.get("code"), body)
        elif path == PATH_DEVICES_CHANGED:
            self._send(request("GET", PATH_DEVICES))
        elif is_battery_message(path):
            parsed = parse_battery(payload, path)
            if not parsed:
                code = (msg.get("result") or {}).get("code") if isinstance(msg.get("result"), dict) else None
                match = _BATTERY_PATH.match(path)
                if code == "NO_SUCH_PATH" and match:
                    # o G HUB conhece o aparelho, mas ele está desligado ou dormindo
                    self.registry.mark_offline(match.group("id"))
                else:
                    log.info("resposta de bateria sem porcentagem (%s): %s", path, str(text)[:600])
            if parsed:
                device_id, pct, charging = parsed
                hours = payload.get("mileage") if isinstance(payload, dict) else None
                try:
                    hours = float(hours) if hours is not None else None
                except (TypeError, ValueError):
                    hours = None
                if self.registry.update_battery(device_id, pct, charging, hours):
                    log.info("bateria %s: %s%%%s", device_id, pct, " (carregando)" if charging else "")
