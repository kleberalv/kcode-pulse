"""Modelos de dados: o periférico e o estado da bateria."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class DeviceKind(str, Enum):
    """Tipo do periférico, como o G HUB informa em ``deviceType``."""

    KEYBOARD = "keyboard"
    MOUSE = "mouse"
    HEADSET = "headset"
    OTHER = "other"

    @classmethod
    def from_ghub(cls, value: object) -> DeviceKind:
        text = str(value or "").strip().lower()
        for kind in cls:
            if kind.value == text:
                return kind
        if "key" in text:
            return cls.KEYBOARD
        if "head" in text or "audio" in text:
            return cls.HEADSET
        if "mouse" in text:
            return cls.MOUSE
        return cls.OTHER


@dataclass
class Device:
    """Um periférico com bateria, visto pelo G HUB."""

    device_id: str
    name: str
    kind: DeviceKind
    percentage: int | None = None
    charging: bool = False
    online: bool = True
    extra: dict = field(default_factory=dict)
    #: estimativa do G HUB de horas de uso que restam ("mileage")
    hours_left: float | None = None

    @property
    def has_reading(self) -> bool:
        return self.percentage is not None

    def tooltip(self) -> str:
        """Texto ao passar o mouse sobre o ícone (máximo de 127 caracteres no Windows)."""
        if not self.online:
            status = "desligado ou dormindo"
        elif self.percentage is None:
            status = "lendo a bateria..."
        else:
            status = f"{self.percentage}%"
            if self.charging:
                status += " (carregando)"
            elif self.hours_left:
                status += f" (≈ {format_hours(self.hours_left)})"
        dpi = self.extra.get("dpi") if self.online else None
        if isinstance(dpi, dict) and dpi.get("dpi"):
            status += f" · {dpi['dpi']} DPI"
        return f"{self.name} — {status}"[:127]


def level_of(percentage: int | None, low: int = 20) -> str:
    """Classifica a carga em ``ok`` (50% ou mais), ``mid``, ``low`` ou ``unknown``."""
    if percentage is None:
        return "unknown"
    if percentage <= low:
        return "low"
    if percentage < 50:
        return "mid"
    return "ok"


def format_hours(hours: float) -> str:
    """82.7 -> "82 h"; 0.75 -> "45 min"; 30 dias ou mais -> "30+ dias"."""
    if hours >= 24 * 30:
        return "30+ dias"
    if hours >= 48:
        return f"{hours / 24:.0f} dias"
    if hours >= 1:
        return f"{hours:.0f} h"
    return f"{max(1, round(hours * 60))} min"


_NOISE = {"wireless", "gaming", "mechanical", "rgb", "keyboard", "mouse", "headset", "lightsync", "teclado", "fone"}


def short_name(name: str) -> str:
    """ "G915 X Lightspeed TKL Wireless RGB Mechanical Gaming Keyboard" -> "G915 X Lightspeed TKL"."""
    words = name.split()
    kept = [w for w in words if w.lower().strip("()-") not in _NOISE]
    out = " ".join(kept).strip()
    return out or name
