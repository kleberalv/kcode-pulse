"""Histórico para os gráficos.

- **Sensores:** um ponto a cada 10 s, só na memória, últimas 2 horas.
- **Bateria:** um ponto a cada 5 min (ou quando muda), últimos 7 dias, salvo em
  ``%LOCALAPPDATA%\\KCodePulse\\historico.json`` para sobreviver a reinícios.
"""

from __future__ import annotations

import json
import logging
import threading
import time
from collections import deque
from pathlib import Path

log = logging.getLogger(__name__)

SENSOR_STEP = 10.0
SENSOR_KEEP = 2 * 3600
BATTERY_STEP = 300.0
BATTERY_KEEP = 7 * 24 * 3600
SPARK_POINTS = 60


class History:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path
        self._lock = threading.Lock()
        self._sensors: dict[str, deque] = {}
        self._battery: dict[str, deque] = {}
        self._names: dict[str, str] = {}
        self._last_sensor = 0.0
        self._last_save = time.time()
        self.load()

    # gravação ---------------------------------------------------------------
    def add_sensors(self, readings, now: float | None = None) -> None:
        now = time.time() if now is None else now
        if now - self._last_sensor < SENSOR_STEP:
            return
        self._last_sensor = now
        with self._lock:
            for r in readings:
                if r.value is None:
                    continue
                q = self._sensors.setdefault(r.id, deque(maxlen=int(SENSOR_KEEP / SENSOR_STEP)))
                q.append((now, round(float(r.value), 3)))

    def add_devices(self, devices, now: float | None = None) -> None:
        now = time.time() if now is None else now
        with self._lock:
            for d in devices:
                if not d.online or d.percentage is None:
                    continue
                self._names[d.device_id] = d.name
                q = self._battery.setdefault(d.device_id, deque(maxlen=int(BATTERY_KEEP / BATTERY_STEP) + 50))
                if q and q[-1][1] == d.percentage and now - q[-1][0] < BATTERY_STEP:
                    continue
                q.append((now, d.percentage, 1 if d.charging else 0))
            self._trim(now)
        if now - self._last_save > 600:
            self.save()

    def _trim(self, now: float) -> None:
        for q in self._battery.values():
            while q and now - q[0][0] > BATTERY_KEEP:
                q.popleft()

    # leitura ----------------------------------------------------------------
    def sparks(self) -> dict[str, list[float]]:
        """Os últimos pontos de cada série (sensores e bateria), para os mini gráficos."""
        with self._lock:
            out = {k: [v for _t, v in list(q)[-SPARK_POINTS:]] for k, q in self._sensors.items()}
            for k, q in self._battery.items():
                out[f"bat:{k}"] = [p[1] for p in list(q)[-SPARK_POINTS:]]
            return out

    def series(self, key: str, seconds: float, now: float | None = None) -> list[list[float]]:
        """Pontos ``[tempo, valor]`` da série nos últimos ``seconds`` segundos."""
        now = time.time() if now is None else now
        with self._lock:
            if key.startswith("bat:"):
                q = self._battery.get(key[4:], ())
                return [[t, v] for t, v, *_ in q if now - t <= seconds]
            q = self._sensors.get(key, ())
            return [[t, v] for t, v in q if now - t <= seconds]

    # disco ------------------------------------------------------------------
    def load(self) -> None:
        if not self.path:
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        now = time.time()
        for k, pts in (data.get("battery") or {}).items():
            q = deque(maxlen=int(BATTERY_KEEP / BATTERY_STEP) + 50)
            for p in pts:
                if isinstance(p, list) and len(p) >= 2 and now - p[0] <= BATTERY_KEEP:
                    q.append((float(p[0]), int(p[1]), int(p[2]) if len(p) > 2 else 0))
            self._battery[k] = q
        self._names.update(data.get("names") or {})

    def save(self) -> None:
        if not self.path:
            return
        with self._lock:
            data = {
                "battery": {k: [list(p) for p in q] for k, q in self._battery.items()},
                "names": dict(self._names),
            }
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
            tmp.replace(self.path)
            self._last_save = time.time()
        except OSError:
            log.warning("não deu para salvar o histórico")
