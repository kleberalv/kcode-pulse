"""Sensores do PC: CPU, placa de vídeo, memória e fans.

Cada fonte ("provider") devolve uma lista de :class:`Reading`; o :class:`SensorHub` lê todas de
tempos em tempos numa thread e avisa quem estiver ouvindo (a janela e os ícones fixados).

Fontes:

- :class:`SystemProvider` usa só a API do Windows (uso da CPU, memória, velocidade da RAM).
- :class:`NvidiaProvider` usa o ``nvml.dll`` que vem com o driver da NVIDIA (temperatura,
  uso, fan, memória de vídeo, clock e consumo da placa de vídeo). Não precisa de administrador.
- :class:`LhmProvider` usa o LibreHardwareMonitor (pacote ``HardwareMonitor``) para a
  temperatura da CPU e as fans da placa-mãe. Precisa do app aberto como administrador e,
  nas versões novas, do driver PawnIO.
"""

from __future__ import annotations

import ctypes
import logging
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass, field

log = logging.getLogger(__name__)

GROUP_ORDER = {"cpu": 0, "gpu": 1, "ram": 2, "fan": 3, "board": 4, "disk": 5, "net": 6, "sys": 7}
# ordem dentro de cada grupo (o que mais interessa primeiro)
METRIC_ORDER = ["temp", "load", "fan", "vram", "used", "speed", "clock", "power", "voltage", "down", "up"]


def sort_key(r: Reading) -> tuple:
    metric = r.id.split(".", 1)[-1]
    pos = METRIC_ORDER.index(metric) if metric in METRIC_ORDER else len(METRIC_ORDER)
    return (GROUP_ORDER.get(r.group, 9), r.id.split(".", 1)[0], pos, r.id)


@dataclass
class Reading:
    id: str  # estável, usado para fixar na bandeja (ex.: "gpu.temp")
    group: str  # cpu, gpu, ram, fan, board
    label: str  # "Temperatura", "Uso", "Fan 1"...
    value: float | None
    unit: str  # "°C", "%", "RPM", "MHz", "GB", "W", "MT/s"
    max: float = 100.0  # fundo de escala do anel
    warn: float | None = None  # a partir daqui o anel fica âmbar
    crit: float | None = None  # a partir daqui fica vermelho
    detail: str = ""  # texto extra (ex.: "6,1 de 16 GB")
    source: str = ""  # nome do hardware (ex.: "NVIDIA GeForce RTX 4070")

    def level(self) -> str:
        if self.value is None:
            return "unknown"
        if self.crit is not None and self.value >= self.crit:
            return "crit"
        if self.warn is not None and self.value >= self.warn:
            return "warn"
        return "ok"

    def short_text(self) -> str:
        """Até 3 caracteres, para caber dentro do anel do ícone (16 px)."""
        v = self.value
        if v is None:
            return "--"
        if self.unit == "RPM" and v >= 1000:
            return f"{v / 1000:.1f}".rstrip("0").rstrip(".") + "k" if v < 10000 else f"{v / 1000:.0f}k"
        if self.unit == "GB":
            return f"{v:.0f}" if v >= 10 else f"{v:.1f}"
        return f"{min(v, 999):.0f}"

    def text(self) -> str:
        if self.value is None:
            return "—"
        v = self.value
        if self.unit == "MB/s":
            if v < 1:
                return f"{v * 1000:.0f} KB/s"
            num = f"{v:.1f}".replace(".", ",") if v < 100 else f"{v:.0f}"
            return f"{num} MB/s"
        if self.unit == "V":
            return f"{v:.3f}".replace(".", ",") + " V"
        if self.unit == "h":
            return format_uptime(v)
        if self.unit in ("GB", "W") and v < 100:
            num = f"{v:.1f}".replace(".", ",")
        else:
            num = f"{v:.0f}"
        sep = "" if self.unit in ("°C", "%") else " "
        return f"{num}{sep}{self.unit}"

    def tooltip(self) -> str:
        group = {
            "cpu": "CPU",
            "gpu": "Placa de vídeo",
            "ram": "Memória",
            "fan": "Fan",
            "board": "Placa-mãe",
            "disk": "Disco",
            "net": "Rede",
            "sys": "",
        }
        if self.group in ("fan", "disk", "board", "sys"):
            head = self.label
        else:
            head = f"{group.get(self.group, '')} {self.label.lower()}"
        tip = f"{head.strip()}: {self.text()}"
        if self.detail:
            tip += f" ({self.detail})"
        return tip[:127]

    def to_dict(self) -> dict:
        d = asdict(self)
        d["level"] = self.level()
        d["text"] = self.text()
        return d


@dataclass
class ProviderStatus:
    name: str
    ok: bool = False
    message: str = ""
    hint: str = ""


class Provider:
    name = "provider"

    def __init__(self) -> None:
        self.status = ProviderStatus(self.name)

    def open(self) -> None:  # pragma: no cover - por plataforma
        pass

    def read(self) -> list[Reading]:  # pragma: no cover - por plataforma
        return []

    def close(self) -> None:  # pragma: no cover - por plataforma
        pass


# ---------------------------------------------------------------------------
# Windows: CPU e memória
# ---------------------------------------------------------------------------


class _FILETIME(ctypes.Structure):
    _fields_ = [("lo", ctypes.c_uint32), ("hi", ctypes.c_uint32)]

    def value(self) -> int:
        return (self.hi << 32) | self.lo


class _MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_uint32),
        ("dwMemoryLoad", ctypes.c_uint32),
        ("ullTotalPhys", ctypes.c_uint64),
        ("ullAvailPhys", ctypes.c_uint64),
        ("ullTotalPageFile", ctypes.c_uint64),
        ("ullAvailPageFile", ctypes.c_uint64),
        ("ullTotalVirtual", ctypes.c_uint64),
        ("ullAvailVirtual", ctypes.c_uint64),
        ("ullAvailExtendedVirtual", ctypes.c_uint64),
    ]


def cpu_load_from_times(prev: tuple[int, int, int], cur: tuple[int, int, int]) -> float | None:
    """Uso da CPU (0-100) entre duas leituras de (ocioso, kernel, usuário). Kernel inclui o ocioso."""
    idle = cur[0] - prev[0]
    total = (cur[1] - prev[1]) + (cur[2] - prev[2])
    if total <= 0:
        return None
    return max(0.0, min(100.0, 100.0 * (total - idle) / total))


def format_uptime(hours: float) -> str:
    total_min = int(hours * 60)
    days, rem = divmod(total_min, 24 * 60)
    h, m = divmod(rem, 60)
    if days:
        return f"{days} d {h} h"
    return f"{h} h {m:02d} min"


def gb(n_bytes: float) -> float:
    return n_bytes / (1024**3)


def _fmt_gb(v: float) -> str:
    return f"{v:.1f}".replace(".", ",")


def _run_hidden(args: list[str], timeout: float = 15) -> str:
    flags = 0x08000000 if sys.platform == "win32" else 0  # CREATE_NO_WINDOW
    out = subprocess.run(args, capture_output=True, text=True, timeout=timeout, creationflags=flags)
    return out.stdout


class SystemProvider(Provider):
    name = "Windows"

    def __init__(self) -> None:
        super().__init__()
        self._prev: tuple[int, int, int] | None = None
        self._cpu_name = ""
        self._ram_speed: float | None = None
        self._ram_modules = 0
        self._net_prev: tuple[float, int, int] | None = None
        self._disk_tick = 0
        self._disks: list[Reading] = []

    def open(self) -> None:
        self._cpu_name = _cpu_name()
        threading.Thread(target=self._read_ram_speed, name="ram-speed", daemon=True).start()
        self.status.ok = True

    def _read_ram_speed(self) -> None:
        try:
            out = _run_hidden(
                [
                    "powershell",
                    "-NoProfile",
                    "-Command",
                    "Get-CimInstance Win32_PhysicalMemory | ForEach-Object { $_.ConfiguredClockSpeed }",
                ]
            )
            speeds = [int(x) for x in out.split() if x.strip().isdigit() and int(x) > 0]
            if speeds:
                self._ram_speed = float(max(speeds))
                self._ram_modules = len(speeds)
        except Exception:
            log.debug("não deu para ler a velocidade da RAM", exc_info=True)

    def _times(self) -> tuple[int, int, int]:
        idle, kernel, user = _FILETIME(), _FILETIME(), _FILETIME()
        ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user))
        return idle.value(), kernel.value(), user.value()

    def read(self) -> list[Reading]:
        out: list[Reading] = []
        cur = self._times()
        load = cpu_load_from_times(self._prev, cur) if self._prev else None
        self._prev = cur
        out.append(Reading("cpu.load", "cpu", "Uso", load, "%", warn=85, crit=95, source=self._cpu_name))

        mem = _MEMORYSTATUSEX()
        mem.dwLength = ctypes.sizeof(_MEMORYSTATUSEX)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem)):
            total = gb(mem.ullTotalPhys)
            used = total - gb(mem.ullAvailPhys)
            detail = f"{_fmt_gb(used)} de {total:.0f} GB"
            out.append(Reading("ram.load", "ram", "Uso", float(mem.dwMemoryLoad), "%", warn=85, crit=95, detail=detail))
            out.append(
                Reading("ram.used", "ram", "Em uso", used, "GB", max=total, warn=total * 0.85, crit=total * 0.95)
            )
        if self._ram_speed:
            mods = f"{self._ram_modules} pente{'s' if self._ram_modules != 1 else ''}" if self._ram_modules else ""
            out.append(Reading("ram.speed", "ram", "Velocidade", self._ram_speed, "MT/s", max=8000, detail=mods))
        out.extend(self._extras())
        return out

    def _extras(self) -> list[Reading]:
        """Rede, discos e tempo ligado (pelo psutil, se instalado)."""
        try:
            import psutil
        except ImportError:
            return []
        out: list[Reading] = []
        now = time.monotonic()
        try:
            io = psutil.net_io_counters()
            if self._net_prev:
                t0, r0, s0 = self._net_prev
                dt = max(now - t0, 0.001)
                down = max(0, io.bytes_recv - r0) / dt / 1e6
                up = max(0, io.bytes_sent - s0) / dt / 1e6
                out.append(Reading("net.down", "net", "Download", down, "MB/s", max=125))
                out.append(Reading("net.up", "net", "Upload", up, "MB/s", max=125))
            self._net_prev = (now, io.bytes_recv, io.bytes_sent)
        except Exception:
            log.debug("rede indisponível", exc_info=True)
        # discos mudam devagar: lê a cada ~30 s
        if self._disk_tick % 15 == 0:
            disks: list[Reading] = []
            try:
                for part in psutil.disk_partitions(all=False):
                    if "fixed" not in (part.opts or "") and sys.platform == "win32":
                        continue
                    try:
                        u = psutil.disk_usage(part.mountpoint)
                    except OSError:
                        continue
                    letter = part.mountpoint.rstrip(":\\/") or part.mountpoint
                    free = gb(u.free)
                    disks.append(
                        Reading(
                            f"disk.{letter.lower()}",
                            "disk",
                            f"Disco {letter}:" if len(letter) == 1 else letter,
                            u.percent,
                            "%",
                            warn=90,
                            crit=97,
                            detail=f"{free:.0f} GB livres de {gb(u.total):.0f} GB",
                        )
                    )
            except Exception:
                log.debug("discos indisponíveis", exc_info=True)
            self._disks = disks
        self._disk_tick += 1
        out.extend(self._disks)
        try:
            up_h = (time.time() - psutil.boot_time()) / 3600
            out.append(Reading("sys.uptime", "sys", "Ligado há", up_h, "h", max=24 * 7))
        except Exception:
            pass
        return out


def _cpu_name() -> str:
    try:
        import winreg

        key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
        return " ".join(str(winreg.QueryValueEx(key, "ProcessorNameString")[0]).split())
    except Exception:
        return ""


# ---------------------------------------------------------------------------
# NVIDIA (nvml.dll)
# ---------------------------------------------------------------------------


class _NvUtil(ctypes.Structure):
    _fields_ = [("gpu", ctypes.c_uint), ("memory", ctypes.c_uint)]


class _NvMem(ctypes.Structure):
    _fields_ = [("total", ctypes.c_ulonglong), ("free", ctypes.c_ulonglong), ("used", ctypes.c_ulonglong)]


_NVML_PATHS = (
    "nvml.dll",
    r"C:\Windows\System32\nvml.dll",
    r"C:\Program Files\NVIDIA Corporation\NVSMI\nvml.dll",
)


class NvidiaProvider(Provider):
    name = "NVIDIA"

    def __init__(self) -> None:
        super().__init__()
        self._nv = None
        self._handles: list[tuple[ctypes.c_void_p, str]] = []

    def open(self) -> None:
        for path in _NVML_PATHS:
            try:
                self._nv = ctypes.WinDLL(path)
                break
            except OSError:
                continue
        if self._nv is None:
            self.status.message = "Sem placa NVIDIA (ou driver sem o nvml.dll)."
            return
        if self._nv.nvmlInit_v2() != 0:
            self.status.message = "O driver da NVIDIA não respondeu."
            self._nv = None
            return
        count = ctypes.c_uint()
        self._nv.nvmlDeviceGetCount_v2(ctypes.byref(count))
        for i in range(count.value):
            handle = ctypes.c_void_p()
            if self._nv.nvmlDeviceGetHandleByIndex_v2(i, ctypes.byref(handle)) != 0:
                continue
            buf = ctypes.create_string_buffer(96)
            self._nv.nvmlDeviceGetName(handle, buf, 96)
            self._handles.append((handle, buf.value.decode(errors="replace")))
        self.status.ok = bool(self._handles)
        if not self._handles:
            self.status.message = "Nenhuma placa NVIDIA encontrada."

    def _uint(self, fn: str, handle, *args) -> int | None:
        v = ctypes.c_uint()
        rc = getattr(self._nv, fn)(handle, *args, ctypes.byref(v))
        return v.value if rc == 0 else None

    def read(self) -> list[Reading]:
        out: list[Reading] = []
        if self._nv is None:
            return out
        multi = len(self._handles) > 1
        for idx, (h, name) in enumerate(self._handles):
            pre = f"gpu{idx}." if multi and idx else "gpu."
            temp = self._uint("nvmlDeviceGetTemperature", h, 0)
            out.append(Reading(pre + "temp", "gpu", "Temperatura", temp, "°C", warn=80, crit=88, source=name))
            util = _NvUtil()
            load = util.gpu if self._nv.nvmlDeviceGetUtilizationRates(h, ctypes.byref(util)) == 0 else None
            out.append(Reading(pre + "load", "gpu", "Uso", load, "%", warn=95, source=name))
            fan = self._uint("nvmlDeviceGetFanSpeed", h)
            if fan is not None:
                out.append(Reading(pre + "fan", "gpu", "Fan", fan, "%", warn=85, source=name))
            mem = _NvMem()
            if self._nv.nvmlDeviceGetMemoryInfo(h, ctypes.byref(mem)) == 0 and mem.total:
                used, total = gb(mem.used), gb(mem.total)
                out.append(
                    Reading(
                        pre + "vram",
                        "gpu",
                        "Memória de vídeo",
                        used,
                        "GB",
                        max=total,
                        warn=total * 0.9,
                        detail=f"{_fmt_gb(used)} de {total:.0f} GB",
                        source=name,
                    )
                )
            clock = self._uint("nvmlDeviceGetClockInfo", h, 0)
            if clock is not None:
                out.append(Reading(pre + "clock", "gpu", "Clock", clock, "MHz", max=3200, source=name))
            power = self._uint("nvmlDeviceGetPowerUsage", h)
            if power is not None:
                out.append(Reading(pre + "power", "gpu", "Consumo", power / 1000, "W", max=450, source=name))
        return out

    def close(self) -> None:
        if self._nv is not None:
            try:
                self._nv.nvmlShutdown()
            except Exception:
                pass


# ---------------------------------------------------------------------------
# LibreHardwareMonitor: temperatura da CPU e fans
# ---------------------------------------------------------------------------

_CPU_TEMP_PREFERENCE = ("cpu package", "core (tctl/tdie)", "tctl/tdie", "tctl", "tdie", "package", "core average")


def pick_cpu_temperature(sensors: Iterable[tuple[str, float | None]]) -> float | None:
    """Escolhe a temperatura que representa a CPU: o "Package" (Intel) ou o Tctl/Tdie (AMD);
    sem eles, a maior entre os núcleos."""
    named = [(n.lower(), v) for n, v in sensors if v is not None and v > 0]
    for wanted in _CPU_TEMP_PREFERENCE:
        for name, value in named:
            if name == wanted:
                return value
    for wanted in _CPU_TEMP_PREFERENCE:
        for name, value in named:
            if wanted in name:
                return value
    cores = [v for n, v in named if "core" in n and "distance" not in n and "tjmax" not in n]
    return max(cores) if cores else None


def is_admin() -> bool:
    if sys.platform != "win32":
        return False
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


class LhmProvider(Provider):
    name = "LibreHardwareMonitor"

    def __init__(self) -> None:
        super().__init__()
        self._computer = None
        self._type_name: Callable[[object], str] = str
        self._reopened = False

    def open(self) -> None:
        if not is_admin():
            self.status.message = "Temperatura da CPU e fans precisam do KCode Pulse aberto como administrador."
            self.status.hint = "admin"
            return
        try:
            from HardwareMonitor import Util  # type: ignore[import-not-found]
        except Exception as exc:
            log.info("HardwareMonitor indisponível: %s", exc)
            self.status.message = "Componente de sensores não instalado (rode o instalar.bat de novo)."
            self.status.hint = "install"
            return
        try:
            self._computer = Util.OpenComputer(cpu=True, motherboard=True, controller=True, storage=True)
        except Exception as exc:
            log.warning("LibreHardwareMonitor não abriu: %s", exc)
            self.status.message = "O LibreHardwareMonitor não conseguiu abrir os sensores."
            return
        names = {**getattr(Util, "SensorTypeString", {}), **getattr(Util, "HardwareTypeString", {})}

        def type_name(t: object) -> str:
            try:
                return str(names.get(t, t))
            except TypeError:
                return str(t)

        self._type_name = type_name
        self.status.ok = True

    def _walk(self):
        for hw in self._computer.Hardware:
            yield hw, hw
            for sub in hw.SubHardware:
                yield hw, sub

    def read(self) -> list[Reading]:
        if self._computer is None:
            return []
        try:
            self._computer.Update()
        except Exception:
            log.debug("falha ao atualizar o LHM", exc_info=True)
        out: list[Reading] = []
        cpu_temps: list[tuple[str, float | None]] = []
        cpu_name = ""
        clocks: list[float] = []
        fans: list[tuple[str, float]] = []
        cpu_power: float | None = None
        cpu_volt: float | None = None
        board_temps: list[tuple[str, float]] = []
        disk_temps: list[tuple[str, float]] = []
        for top, hw in self._walk():
            hw_type = self._type_name(top.HardwareType).lower()
            for s in hw.Sensors:
                kind = self._type_name(s.SensorType).lower()
                value = None if s.Value is None else float(s.Value)
                name = str(s.Name)
                lname = name.lower()
                if hw_type == "cpu":
                    cpu_name = str(top.Name)
                    if kind == "temperature":
                        cpu_temps.append((name, value))
                    elif kind == "clock" and lname.startswith("core #") and value:
                        clocks.append(value)
                    elif kind == "power" and value and ("package" in lname or lname == "cpu"):
                        cpu_power = value
                    elif kind == "voltage" and value and (lname.startswith("core") or "vid" in lname):
                        cpu_volt = cpu_volt or value
                elif kind == "fan" and value and value > 0:
                    fans.append((name, value))
                elif kind == "temperature" and value and 0 < value < 150:
                    if hw_type == "storage":
                        disk_temps.append((str(hw.Name), value))
                    elif hw_type in ("motherboard", "superio"):
                        board_temps.append((name, value))
        temp = pick_cpu_temperature(cpu_temps)
        has_temp_sensors = any(v for _n, v in cpu_temps)
        if has_temp_sensors:
            out.append(Reading("cpu.temp", "cpu", "Temperatura", temp, "°C", warn=80, crit=90, source=cpu_name))
            self.status.message = ""
        else:
            self.status.message = "A CPU não informou a temperatura. Falta o driver PawnIO."
            self.status.hint = "pawnio"
            self._maybe_reopen()
        if clocks:
            out.append(
                Reading("cpu.clock", "cpu", "Clock", sum(clocks) / len(clocks), "MHz", max=6000, source=cpu_name)
            )
        if cpu_power is not None:
            out.append(Reading("cpu.power", "cpu", "Consumo", cpu_power, "W", max=200, source=cpu_name))
        if cpu_volt is not None:
            out.append(Reading("cpu.voltage", "cpu", "Tensão", cpu_volt, "V", max=1.6, source=cpu_name))
        for i, (name, value) in enumerate(board_temps, start=1):
            out.append(Reading(f"board.temp{i}", "board", name, value, "°C", warn=70, crit=85))
        seen_disks: set[str] = set()
        for i, (name, value) in enumerate(disk_temps, start=1):
            if name in seen_disks:
                continue
            seen_disks.add(name)
            out.append(Reading(f"disktemp.{i}", "disk", f"{name} (temperatura)", value, "°C", warn=60, crit=70))
        for i, (name, rpm) in enumerate(sorted(fans), start=1):
            label = name if name and not name.lower().startswith("fan #") else f"Fan {i}"
            out.append(Reading(f"fan.{i}", "fan", label, rpm, "RPM", max=3000, warn=2600))
        return out

    def _maybe_reopen(self) -> None:
        """Depois de instalar o PawnIO, reabre o LibreHardwareMonitor para ele achar os sensores."""
        from .drivers import pawnio_installed

        if self._reopened or not pawnio_installed():
            return
        self._reopened = True
        log.info("PawnIO instalado: reabrindo o LibreHardwareMonitor")
        self.close()
        self._computer = None
        self.status = ProviderStatus(self.name)
        self.open()

    def close(self) -> None:
        if self._computer is not None:
            try:
                self._computer.Close()
            except Exception:
                pass


# ---------------------------------------------------------------------------
# Hub
# ---------------------------------------------------------------------------


@dataclass
class SensorSnapshot:
    readings: list[Reading] = field(default_factory=list)
    status: list[ProviderStatus] = field(default_factory=list)

    def by_id(self) -> dict[str, Reading]:
        return {r.id: r for r in self.readings}


def default_providers() -> list[Provider]:
    if sys.platform != "win32":
        return []
    return [SystemProvider(), NvidiaProvider(), LhmProvider()]


class SensorHub:
    def __init__(self, providers: list[Provider] | None = None, interval: float = 2.0) -> None:
        self.providers = default_providers() if providers is None else providers
        self.interval = max(0.5, float(interval))
        self._snapshot = SensorSnapshot()
        self._lock = threading.Lock()
        self._listeners: list[Callable[[SensorSnapshot], None]] = []
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def subscribe(self, fn: Callable[[SensorSnapshot], None]) -> None:
        self._listeners.append(fn)

    def snapshot(self) -> SensorSnapshot:
        with self._lock:
            return self._snapshot

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name="sensores", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def poll_once(self) -> SensorSnapshot:
        readings: list[Reading] = []
        for p in self.providers:
            try:
                readings.extend(p.read())
            except Exception:
                log.exception("falha lendo %s", p.name)
        readings.sort(key=sort_key)
        snap = SensorSnapshot(readings, [p.status for p in self.providers])
        with self._lock:
            self._snapshot = snap
        for fn in list(self._listeners):
            try:
                fn(snap)
            except Exception:
                log.exception("falha avisando sobre os sensores")
        return snap

    def _run(self) -> None:
        # o LibreHardwareMonitor (pythonnet) fica todo nesta thread
        for p in self.providers:
            try:
                p.open()
                log.info("sensores %s: %s", p.name, "ok" if p.status.ok else p.status.message)
            except Exception:
                log.exception("falha abrindo %s", p.name)
                p.status.message = "Falhou ao abrir (veja o log)."
        while not self._stop.is_set():
            started = time.monotonic()
            self.poll_once()
            self._stop.wait(max(0.2, self.interval - (time.monotonic() - started)))
        for p in self.providers:
            try:
                p.close()
            except Exception:
                pass
