"""Bateria de periféricos Bluetooth de qualquer marca, como o Windows informa.

O Windows guarda a bateria dos aparelhos Bluetooth na propriedade ``DEVPKEY_Bluetooth_Battery``.
Ela pode estar no nó principal do aparelho (classe Bluetooth) **ou num nó filho** (por exemplo o
"Hands-Free" de fones como os da JBL, que fica na classe Sistema). Por isso a leitura passa por
todos os nós Bluetooth (``BTHENUM``, ``BTHLE``, ``BTHHFENUM``...) e junta os de um mesmo aparelho
pelo ``ContainerId``. A leitura é feita pelo PowerShell a cada ``interval`` segundos, numa thread.

Aparelhos conectados que não informam a bateria aparecem na janela ("o aparelho não informa a
bateria"), sem ícone na bandeja. Os AirPods (e fones Beats) não mandam a bateria para o Windows;
para eles a bateria vem dos anúncios Bluetooth LE da Apple (``apple.py``).
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import subprocess
import sys
import threading

from .models import Device, DeviceKind

log = logging.getLogger(__name__)

SOURCE = "bluetooth"
BATTERY_KEY = "{104EA319-6EE2-4701-BD47-8DDBF425BBE5} 2"
CONNECTED_KEY = "{83DA6326-97A6-4088-9453-A1923F573B29} 15"
CONTAINER_KEY = "DEVPKEY_Device_ContainerId"

PS_SCRIPT = (
    f"$keys = @('{BATTERY_KEY}', '{CONNECTED_KEY}', '{CONTAINER_KEY}'); "
    "$devs = @(Get-PnpDevice -ErrorAction SilentlyContinue | "
    "Where-Object { $_.InstanceId -match '^(BTHENUM|BTHLE|BTHLEDEVICE|BTHHFENUM)\\\\' }); "
    "$props = @(); "
    "if ($devs.Count) { $props = @($devs | Get-PnpDeviceProperty -KeyName $keys -ErrorAction SilentlyContinue | "
    "Where-Object { $null -ne $_.Data } | ForEach-Object { [pscustomobject]@{ id = $_.InstanceId; "
    "key = [string]$_.KeyName; data = [string]$_.Data } }) }; "
    "[pscustomobject]@{ devices = @($devs | ForEach-Object { [pscustomobject]@{ name = $_.FriendlyName; "
    "id = $_.InstanceId; cls = [string]$_.Class; status = [string]$_.Status } }); props = $props } "
    "| ConvertTo-Json -Compress -Depth 4"
)

_HEADSET_WORDS = (
    "head",
    "buds",
    "airpods",
    "beats",
    "fone",
    "earbud",
    "wh-",
    "wf-",
    "jbl",
    "audio",
    "hands-free",
    "galaxy bud",
    "tune",
    "live",
    "soundcore",
    "qc",
    "quietcomfort",
    "freebuds",
    "redmi buds",
    "speaker",
    "caixa",
    "flip",
    "charge",
)
_MOUSE_WORDS = (
    "mouse",
    "mx master",
    "mx anywhere",
    "trackball",
    "m720",
    "m590",
    "m350",
    "pebble m",
    "lift",
    "mx vertical",
)
_KEYBOARD_WORDS = (
    "keyboard",
    "teclado",
    "keys",
    "mx keys",
    "mx mechanical",
    "k380",
    "k480",
    "k780",
    "k860",
    "keychron",
    "kb",
    "rk61",
    "rk84",
    "magic keyboard",
    "pop keys",
    "craft",
)
_CONTROLLER_WORDS = ("controller", "controle", "gamepad", "dualsense", "dualshock", "xbox")
# nós de serviço/perfil, que não têm o nome do aparelho
_GENERIC = re.compile(
    r"hands-?free|avrcp|a2dp|transport|service|servi[cç]o|gatt|generic|device information|informa[cç][aã]o|"
    r"enumerator|radio|r[aá]dio|adapter|adaptador|serial|le device|dispositivo le|audio gateway|"
    r"stereo|est[eé]reo|^bluetooth$",
    re.I,
)
_MAIN_NODE = re.compile(r"^BTH(ENUM|LE)\\DEV_", re.I)
_NULL_CONTAINERS = {"", "00000000-0000-0000-0000-000000000000", "00000000-0000-0000-ffff-ffffffffffff"}


def guess_kind(name: str) -> DeviceKind:
    n = name.lower()
    if any(w in n for w in _MOUSE_WORDS):
        return DeviceKind.MOUSE
    if any(w in n for w in _KEYBOARD_WORDS):
        return DeviceKind.KEYBOARD
    if any(w in n for w in _CONTROLLER_WORDS):
        return DeviceKind.OTHER
    if any(w in n for w in _HEADSET_WORDS):
        return DeviceKind.HEADSET
    return DeviceKind.OTHER


def is_apple_audio(name: str) -> bool:
    n = name.lower()
    return "airpods" in n or "beats" in n or "powerbeats" in n


def device_id(instance_id: str) -> str:
    return "bt-" + hashlib.sha1(instance_id.upper().encode()).hexdigest()[:10]


def _as_list(value) -> list:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def _truthy(text: str) -> bool | None:
    t = str(text).strip().lower()
    if t in ("true", "1", "yes"):
        return True
    if t in ("false", "0", "no"):
        return False
    return None


def _pick_name(nodes: list[dict]) -> str:
    names = [str(n.get("name") or "").strip() for n in nodes]
    good = [nm for nm in names if nm and not _GENERIC.search(nm)]
    main = [
        str(n.get("name") or "").strip()
        for n in nodes
        if _MAIN_NODE.match(str(n.get("id") or "")) and str(n.get("name") or "").strip() in good
    ]
    if main:
        return main[0]
    if good:
        return min(good, key=len)
    return next((nm for nm in names if nm), "Aparelho Bluetooth")


def parse_output(text: str) -> list[Device]:
    """Converte a saída JSON do PowerShell em aparelhos (um por aparelho físico).

    Aceita também o formato antigo (lista de ``{name, id, battery, status}``) usado nos testes.
    """
    text = (text or "").strip()
    if not text:
        return []
    try:
        data = json.loads(text)
    except ValueError:
        return []
    if isinstance(data, list) or (isinstance(data, dict) and "devices" not in data):
        return _parse_legacy(_as_list(data))
    nodes = [n for n in _as_list(data.get("devices")) if isinstance(n, dict) and n.get("id")]
    props: dict[str, dict[str, str]] = {}
    for p in _as_list(data.get("props")):
        if not isinstance(p, dict) or not p.get("id"):
            continue
        key = str(p.get("key") or "").upper()
        name = (
            "battery"
            if "104EA319" in key
            else "connected"
            if "83DA6326" in key
            else ("container" if "CONTAINER" in key else "")
        )
        if name:
            props.setdefault(str(p["id"]).upper(), {})[name] = str(p.get("data") or "")

    groups: dict[str, list[dict]] = {}
    for n in nodes:
        info = props.get(str(n["id"]).upper(), {})
        n = dict(n, **info)
        container = str(info.get("container") or "").strip().strip("{}").lower()
        key = container if container not in _NULL_CONTAINERS else "name:" + str(n.get("name") or "").lower()
        groups.setdefault(key, []).append(n)

    devices: list[Device] = []
    for members in groups.values():
        main = next((m for m in members if _MAIN_NODE.match(str(m["id"]))), None)
        if main is None:
            continue  # rádio/enumerador do próprio PC, não um aparelho
        name = _pick_name(members)
        battery = None
        for m in members:
            try:
                value = int(float(m["battery"])) if m.get("battery") not in (None, "") else None
            except (TypeError, ValueError):
                value = None
            if value is not None:
                battery = max(battery or 0, max(0, min(100, value)))
        flags = [_truthy(m["connected"]) for m in members if m.get("connected") not in (None, "")]
        flags = [f for f in flags if f is not None]
        if flags:
            online = any(flags)
        else:
            ok_nodes = [m for m in members if m.get("battery") not in (None, "")] or [main]
            online = any(str(m.get("status", "")).upper() == "OK" for m in ok_nodes)
        dev = Device(device_id(str(main["id"])), name, guess_kind(name), percentage=battery, online=online)
        dev.extra["source"] = SOURCE
        dev.extra["connected_known"] = bool(flags)
        if battery is None:
            dev.extra["no_battery"] = True
        devices.append(dev)
    return devices


def _parse_legacy(data: list) -> list[Device]:
    devices: dict[str, Device] = {}
    for item in data:
        if not isinstance(item, dict) or not item.get("id"):
            continue
        name = str(item.get("name") or "Aparelho Bluetooth")
        try:
            pct = max(0, min(100, int(item.get("battery"))))
        except (TypeError, ValueError):
            continue
        dev = Device(
            device_id(str(item["id"])),
            name,
            guess_kind(name),
            percentage=pct,
            online=str(item.get("status", "OK")).upper() == "OK",
        )
        dev.extra["source"] = SOURCE
        key = name.lower()
        if key not in devices or (dev.online and not devices[key].online):
            devices[key] = dev
    return list(devices.values())


def select_devices(devices: list[Device], apple=None) -> list[Device]:
    """O que vai para a lista: aparelhos com bateria, os conectados sem bateria (só na janela)
    e os AirPods/Beats com a bateria lida dos anúncios da Apple."""
    out = []
    pods = apple.reading() if apple is not None else None
    for dev in devices:
        if is_apple_audio(dev.name) and dev.percentage is None and pods is not None:
            dev.percentage = pods.percentage
            dev.charging = pods.charging
            dev.online = True
            dev.extra.pop("no_battery", None)
            dev.extra["detail"] = pods.detail()
            dev.extra["via"] = "anúncio da Apple"
        if dev.percentage is None:
            # sem bateria: só entra se o Windows disser que está conectado e for um periférico
            if not (dev.online and dev.extra.get("connected_known") and dev.kind != DeviceKind.OTHER):
                if not is_apple_audio(dev.name) or not dev.online:
                    continue
        out.append(dev)
    return out


class BluetoothSource:
    def __init__(self, registry, interval: float = 120.0, apple=None) -> None:
        self.registry = registry
        self.interval = max(30.0, float(interval))
        self.enabled = True
        self.count = 0
        self.apple = apple
        self._stop = threading.Event()
        self._wake = threading.Event()

    def start(self) -> None:
        if sys.platform != "win32":
            return
        threading.Thread(target=self._run, name="bluetooth", daemon=True).start()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()
        if self.apple is not None:
            self.apple.stop()

    def refresh(self) -> None:
        self._wake.set()

    def set_enabled(self, enabled: bool) -> None:
        self.enabled = enabled
        if not enabled:
            self.registry.set_devices([], source=SOURCE)
            self.count = 0
        self._wake.set()

    def poll_once(self) -> list[Device]:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command", PS_SCRIPT],
            capture_output=True,
            text=True,
            timeout=90,
            creationflags=0x08000000,  # sem janela
        )
        found = parse_output(r.stdout)
        if self.apple is not None:
            wanted = any(is_apple_audio(d.name) for d in found)
            if wanted and not self.apple.wanted:
                log.info("AirPods/Beats pareados: escutando os anúncios Bluetooth LE da Apple")
            self.apple.wanted = wanted
            if wanted:
                self.apple.start()
        return select_devices(found, self.apple)

    def _run(self) -> None:
        first = True
        while not self._stop.is_set():
            if self.enabled:
                try:
                    devices = self.poll_once()
                    self.count = len([d for d in devices if d.percentage is not None])
                    self.registry.set_devices(devices, source=SOURCE)
                    if devices and (first or log.isEnabledFor(logging.DEBUG)):
                        log.info(
                            "bluetooth: %s",
                            ", ".join(
                                f"{d.name} {'sem bateria' if d.percentage is None else str(d.percentage) + '%'}"
                                for d in devices
                            ),
                        )
                    first = False
                except Exception:
                    log.exception("falha lendo a bateria Bluetooth")
            # com AirPods escutados, relê mais vezes para a bateria acompanhar os anúncios
            wait = 45.0 if self.apple is not None and self.apple.wanted else self.interval
            self._wake.wait(wait)
            self._wake.clear()
