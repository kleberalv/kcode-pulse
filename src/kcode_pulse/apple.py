"""Bateria dos AirPods (e fones Beats) pelos anúncios Bluetooth LE da Apple.

O Windows não lê a bateria dos AirPods: a Apple não usa o perfil padrão para isso. Mas os
AirPods anunciam a bateria o tempo todo (de cada fone e do estojo) num anúncio BLE da Apple,
o "proximity pairing" (fabricante ``0x004C``, tipo ``0x07``). Este módulo escuta esses anúncios
com o ``bleak`` e guarda a última leitura. Para não pegar os AirPods de outra pessoa por perto,
só vale anúncio com sinal forte, e só é usado quando há AirPods pareados no Windows (quem decide
isso é o ``bluetooth.py``).
"""

from __future__ import annotations

import asyncio
import logging
import threading
import time
from dataclasses import dataclass

log = logging.getLogger(__name__)

APPLE_ID = 0x004C
PROXIMITY_PAIRING = 0x07
MIN_RSSI = -70  # mais fraco que isso é longe demais (provavelmente de outra pessoa)
FRESH_SECONDS = 180

MODELS = {
    0x0220: "AirPods",
    0x0F20: "AirPods (2ª geração)",
    0x1320: "AirPods (3ª geração)",
    0x1920: "AirPods 4",
    0x1B20: "AirPods 4",
    0x0E20: "AirPods Pro",
    0x1420: "AirPods Pro (2ª geração)",
    0x2420: "AirPods Pro (2ª geração)",
    0x0A20: "AirPods Max",
    0x1F20: "AirPods Max",
    0x0320: "Powerbeats3",
    0x0B20: "Powerbeats Pro",
    0x0520: "Beats X",
    0x1020: "Beats Flex",
    0x0620: "Beats Solo3",
    0x0920: "Beats Studio3",
    0x1120: "Beats Studio Buds",
    0x1720: "Beats Studio Pro",
}


@dataclass
class ApplePods:
    model: str
    left: int | None  # porcentagem (passos de 10) ou None quando o fone está fora/desconhecido
    right: int | None
    case: int | None
    charging_left: bool
    charging_right: bool
    charging_case: bool
    rssi: int = -100
    seen: float = 0.0

    @property
    def percentage(self) -> int | None:
        """Bateria que importa: a do fone mais descarregado (ou a única conhecida)."""
        buds = [v for v in (self.left, self.right) if v is not None]
        if buds:
            return min(buds)
        return self.case

    @property
    def charging(self) -> bool:
        return self.charging_left or self.charging_right

    def detail(self) -> str:
        parts = []
        for label, value, chg in (
            ("E", self.left, self.charging_left),
            ("D", self.right, self.charging_right),
            ("estojo", self.case, self.charging_case),
        ):
            if value is not None:
                parts.append(f"{label} {value}%{'⚡' if chg else ''}")
        return " · ".join(parts)


def _level(nibble: int) -> int | None:
    """0–10 = 0–100%; 15 = fone fora do estojo/sem informação."""
    return nibble * 10 if 0 <= nibble <= 10 else None


def parse_proximity(data: bytes) -> ApplePods | None:
    """Interpreta o anúncio da Apple (os bytes depois do id do fabricante).

    Formato (o mesmo usado por OpenPods e AirPodsDesktop):
    ``[0]`` tipo 0x07, ``[1]`` tamanho, ``[3..4]`` modelo, ``[5]`` estado,
    ``[6]`` bateria dos fones (um em cada metade), ``[7]`` carregando (metade alta) e estojo
    (metade baixa). Quando o fone esquerdo é o "principal", as metades vêm trocadas.
    """
    if not data or len(data) < 8 or data[0] != PROXIMITY_PAIRING:
        return None
    model_id = (data[3] << 8) | data[4]
    status = data[5]
    flipped = ((status >> 4) & 0x02) == 0
    hi, lo = data[6] >> 4, data[6] & 0x0F
    left_n, right_n = (hi, lo) if flipped else (lo, hi)
    chg = data[7] >> 4
    case_n = data[7] & 0x0F
    pods = ApplePods(
        model=MODELS.get(model_id, "AirPods"),
        left=_level(left_n),
        right=_level(right_n),
        case=_level(case_n),
        charging_left=bool(chg & (0b0010 if flipped else 0b0001)),
        charging_right=bool(chg & (0b0001 if flipped else 0b0010)),
        charging_case=bool(chg & 0b0100),
    )
    if pods.left is None and pods.right is None and pods.case is None:
        return None
    return pods


class AppleScanner:
    """Escuta anúncios BLE numa thread própria (asyncio + bleak) e guarda o mais forte e recente."""

    def __init__(self) -> None:
        self.latest: ApplePods | None = None
        self.available = True
        self.error = ""
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.wanted = False  # só escuta quando há AirPods/Beats pareados

    def start(self) -> None:
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, name="airpods", daemon=True)
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def reading(self) -> ApplePods | None:
        pods = self.latest
        if pods is None or time.monotonic() - pods.seen > FRESH_SECONDS:
            return None
        return pods

    def feed(self, data: bytes, rssi: int) -> None:
        """Um anúncio recebido; testável sem Bluetooth."""
        if rssi < MIN_RSSI:
            return
        pods = parse_proximity(data)
        if pods is None:
            return
        pods.rssi, pods.seen = rssi, time.monotonic()
        cur = self.latest
        # outro par por perto: fica com o de sinal mais forte, a não ser que o atual esteja velho
        if cur is None or rssi >= cur.rssi - 6 or pods.seen - cur.seen > 30:
            self.latest = pods

    def _run(self) -> None:
        try:
            from bleak import BleakScanner  # noqa: F401
        except Exception as exc:
            self.available = False
            self.error = f"bleak indisponível: {exc}"
            log.info("AirPods: %s", self.error)
            return
        try:
            asyncio.run(self._scan_forever())
        except Exception as exc:
            self.available = False
            self.error = str(exc)
            log.warning("AirPods: escuta Bluetooth LE parou: %s", exc)

    async def _scan_forever(self) -> None:
        from bleak import BleakScanner

        def on_adv(_device, adv) -> None:
            data = (adv.manufacturer_data or {}).get(APPLE_ID)
            if data:
                self.feed(bytes(data), int(adv.rssi if adv.rssi is not None else -100))

        while not self._stop.is_set():
            if not self.wanted:
                await asyncio.sleep(5)
                continue
            scanner = BleakScanner(detection_callback=on_adv)
            await scanner.start()
            await asyncio.sleep(12)  # escuta um pouco e descansa, para gastar pouco
            await scanner.stop()
            for _ in range(48):
                if self._stop.is_set():
                    break
                await asyncio.sleep(1)
