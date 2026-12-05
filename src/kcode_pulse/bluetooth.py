"""Bateria de periféricos Bluetooth de qualquer marca, como o Windows informa.

O Windows guarda a bateria dos aparelhos Bluetooth (fones, controles, mouses, teclados) na
propriedade ``DEVPKEY_Bluetooth_Battery`` dos dispositivos da classe Bluetooth. A leitura é feita
pelo PowerShell (``Get-PnpDeviceProperty``) a cada ``interval`` segundos, numa thread.
"""

from __future__ import annotations

import hashlib
import json
import logging
import subprocess
import sys
import threading

from .models import Device, DeviceKind

log = logging.getLogger(__name__)

SOURCE = "bluetooth"
BATTERY_KEY = "{104EA319-6EE2-4701-BD47-8DDBF425BBE5} 2"
PS_SCRIPT = (
    f"$key = '{BATTERY_KEY}'; "
    "Get-PnpDevice -Class Bluetooth -ErrorAction SilentlyContinue | ForEach-Object { "
    "$p = Get-PnpDeviceProperty -InstanceId $_.InstanceId -KeyName $key -ErrorAction SilentlyContinue; "
    "if ($p -and $null -ne $p.Data) { [pscustomobject]@{ name = $_.FriendlyName; id = $_.InstanceId; "
    "battery = [int]$p.Data; status = [string]$_.Status } } } | ConvertTo-Json -Compress"
)

_HEADSET_WORDS = ("head", "buds", "airpods", "fone", "earbud", "wh-", "wf-", "jbl", "audio", "hands-free", "galaxy bud")
_MOUSE_WORDS = ("mouse", "mx master", "mx anywhere", "trackball")
_KEYBOARD_WORDS = ("keyboard", "teclado", "keys", "mx keys", "k380")


def guess_kind(name: str) -> DeviceKind:
    n = name.lower()
    if any(w in n for w in _MOUSE_WORDS):
        return DeviceKind.MOUSE
    if any(w in n for w in _KEYBOARD_WORDS):
        return DeviceKind.KEYBOARD
    if any(w in n for w in _HEADSET_WORDS):
        return DeviceKind.HEADSET
    return DeviceKind.OTHER


def device_id(instance_id: str) -> str:
    return "bt-" + hashlib.sha1(instance_id.encode()).hexdigest()[:10]


def parse_output(text: str) -> list[Device]:
    """Converte a saída JSON do PowerShell (um objeto ou uma lista) em aparelhos."""
    text = (text or "").strip()
    if not text:
        return []
    try:
        data = json.loads(text)
    except ValueError:
        return []
    if isinstance(data, dict):
        data = [data]
    devices: dict[str, Device] = {}
    for item in data if isinstance(data, list) else []:
        if not isinstance(item, dict) or not item.get("id"):
            continue
        name = str(item.get("name") or "Aparelho Bluetooth")
        try:
            pct = max(0, min(100, int(item.get("battery"))))
        except (TypeError, ValueError):
            continue
        # o mesmo aparelho aparece em vários nós (BTHENUM/BTHLE); fica um por nome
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


class BluetoothSource:
    def __init__(self, registry, interval: float = 120.0) -> None:
        self.registry = registry
        self.interval = max(30.0, float(interval))
        self.enabled = True
        self.count = 0
        self._stop = threading.Event()
        self._wake = threading.Event()

    def start(self) -> None:
        if sys.platform != "win32":
            return
        threading.Thread(target=self._run, name="bluetooth", daemon=True).start()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()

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
            timeout=60,
            creationflags=0x08000000,  # sem janela
        )
        return parse_output(r.stdout)

    def _run(self) -> None:
        while not self._stop.is_set():
            if self.enabled:
                try:
                    devices = self.poll_once()
                    self.count = len(devices)
                    self.registry.set_devices(devices, source=SOURCE)
                    if devices:
                        log.debug("bluetooth: %s", ", ".join(f"{d.name} {d.percentage}%" for d in devices))
                except Exception:
                    log.exception("falha lendo a bateria Bluetooth")
            self._wake.wait(self.interval)
            self._wake.clear()
