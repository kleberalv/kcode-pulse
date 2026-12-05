"""Abrir junto com o Windows.

Dois jeitos, conforme o modo:

- **normal:** um atalho na pasta Inicializar do usuário (não pede senha nem confirmação);
- **administrador:** uma tarefa agendada "ao fazer logon" com privilégios mais altos. É o único
  jeito de abrir como administrador sem o Windows perguntar a cada boot; criar ou apagar a tarefa
  pede uma confirmação (UAC) uma vez.

A tarefa é criada sem limite de tempo e também na bateria (o padrão do Windows mata a tarefa
depois de 3 dias e não a inicia na bateria).
"""

from __future__ import annotations

import ctypes
import logging
import os
import subprocess
import sys
from pathlib import Path

from . import APP_NAME
from .brand import write_app_icon
from .settings import data_dir

log = logging.getLogger(__name__)

TASK_NAME = APP_NAME
SHORTCUT_NAME = f"{APP_NAME}.lnk"
ENTRY = Path(__file__).resolve().parents[2] / "iniciar.pyw"
FROZEN = bool(getattr(sys, "frozen", False))  # rodando do .exe (PyInstaller)


def launch(extra: str = "") -> tuple[str, str, str]:
    """(programa, argumentos, pasta) para abrir o app, pelo .exe ou pelo Python."""
    if FROZEN:
        exe = Path(sys.executable)
        return str(exe), extra.strip(), str(exe.parent)
    return pythonw(), f'"{ENTRY}" {extra}'.strip(), str(ENTRY.parent)


_NO_WINDOW = 0x08000000


def pythonw() -> str:
    exe = Path(sys.executable)
    candidate = exe.with_name("pythonw.exe")
    return str(candidate if candidate.exists() else exe)


def startup_folder() -> Path:
    return Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"


def shortcut_path() -> Path:
    return startup_folder() / SHORTCUT_NAME


def _ps_quote(s: str) -> str:
    return "'" + str(s).replace("'", "''") + "'"


def _powershell(script: str, timeout: float = 30) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
        capture_output=True,
        text=True,
        timeout=timeout,
        creationflags=_NO_WINDOW if sys.platform == "win32" else 0,
    )


def task_exists() -> bool:
    if sys.platform != "win32":
        return False
    try:
        r = subprocess.run(
            ["schtasks", "/Query", "/TN", TASK_NAME],
            capture_output=True,
            text=True,
            timeout=15,
            creationflags=_NO_WINDOW,
        )
        return r.returncode == 0
    except Exception:
        return False


def status() -> dict:
    task = task_exists()
    return {"enabled": task or shortcut_path().exists(), "elevated": task}


def shortcut_script(target: str, args: str, workdir: str, icon: Path, link: Path) -> str:
    return (
        "$s = (New-Object -ComObject WScript.Shell).CreateShortcut(" + _ps_quote(link) + "); "
        f"$s.TargetPath = {_ps_quote(target)}; "
        f"$s.Arguments = {_ps_quote(args)}; "
        f"$s.WorkingDirectory = {_ps_quote(workdir)}; "
        f"$s.IconLocation = {_ps_quote(icon)}; "
        f"$s.Description = {_ps_quote(APP_NAME)}; $s.Save()"
    )


def task_script(target: str, args: str, workdir: str, user: str) -> str:
    """PowerShell que registra a tarefa (precisa rodar elevado)."""
    return (
        f"$a = New-ScheduledTaskAction -Execute {_ps_quote(target)} "
        f"-Argument {_ps_quote(args)} "
        f"-WorkingDirectory {_ps_quote(workdir)}; "
        f"$t = New-ScheduledTaskTrigger -AtLogOn -User {_ps_quote(user)}; "
        "$t.Delay = 'PT15S'; "
        f"$p = New-ScheduledTaskPrincipal -UserId {_ps_quote(user)} -LogonType Interactive -RunLevel Highest; "
        "$s = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -AllowStartIfOnBatteries "
        "-DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -StartWhenAvailable; "
        f"Register-ScheduledTask -TaskName {_ps_quote(TASK_NAME)} -Action $a -Trigger $t -Principal $p "
        f"-Settings $s -Description {_ps_quote(APP_NAME + ' — bateria dos periféricos e sensores do PC')} -Force"
    )


def _run_elevated_powershell(script: str) -> bool:
    """Roda um script do PowerShell como administrador (o Windows mostra a confirmação) e espera."""
    import ctypes.wintypes as wt

    class SHELLEXECUTEINFOW(ctypes.Structure):
        _fields_ = [
            ("cbSize", wt.DWORD),
            ("fMask", ctypes.c_ulong),
            ("hwnd", wt.HWND),
            ("lpVerb", wt.LPCWSTR),
            ("lpFile", wt.LPCWSTR),
            ("lpParameters", wt.LPCWSTR),
            ("lpDirectory", wt.LPCWSTR),
            ("nShow", ctypes.c_int),
            ("hInstApp", wt.HINSTANCE),
            ("lpIDList", ctypes.c_void_p),
            ("lpClass", wt.LPCWSTR),
            ("hkeyClass", wt.HKEY),
            ("dwHotKey", wt.DWORD),
            ("hIconOrMonitor", wt.HANDLE),
            ("hProcess", wt.HANDLE),
        ]

    import base64

    encoded = base64.b64encode(script.encode("utf-16-le")).decode()
    info = SHELLEXECUTEINFOW()
    info.cbSize = ctypes.sizeof(info)
    info.fMask = 0x00000040  # SEE_MASK_NOCLOSEPROCESS
    info.lpVerb = "runas"
    info.lpFile = "powershell.exe"
    info.lpParameters = f"-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -EncodedCommand {encoded}"
    info.nShow = 0
    if not ctypes.windll.shell32.ShellExecuteExW(ctypes.byref(info)):
        log.info("confirmação de administrador recusada")
        return False
    ctypes.windll.kernel32.WaitForSingleObject(info.hProcess, 60_000)
    code = wt.DWORD()
    ctypes.windll.kernel32.GetExitCodeProcess(info.hProcess, ctypes.byref(code))
    ctypes.windll.kernel32.CloseHandle(info.hProcess)
    return code.value == 0


def enable(elevated: bool) -> bool:
    """Liga a inicialização no modo pedido e remove o outro modo."""
    target, args, workdir = launch("--bandeja")
    icon = write_app_icon(data_dir() / "kcode-pulse.ico")
    if elevated:
        user = f"{os.environ.get('USERDOMAIN', '')}\\{os.environ.get('USERNAME', '')}".strip("\\")
        ok = _run_elevated_powershell(task_script(target, args, workdir, user))
        if ok:
            _remove_shortcut()
        log.info("inicialização como administrador: %s", "ok" if ok else "falhou")
        return ok
    if task_exists():
        _run_elevated_powershell(f"Unregister-ScheduledTask -TaskName {_ps_quote(TASK_NAME)} -Confirm:$false")
    link = shortcut_path()
    link.parent.mkdir(parents=True, exist_ok=True)
    r = _powershell(shortcut_script(target, args, workdir, icon, link))
    log.info("atalho de inicialização: %s %s", link, r.stderr.strip())
    return link.exists()


def disable() -> bool:
    _remove_shortcut()
    if task_exists():
        _run_elevated_powershell(f"Unregister-ScheduledTask -TaskName {_ps_quote(TASK_NAME)} -Confirm:$false")
    return not status()["enabled"]


def _remove_shortcut() -> None:
    try:
        shortcut_path().unlink()
    except FileNotFoundError:
        pass
    except OSError:
        log.warning("não deu para apagar %s", shortcut_path())


OPEN_WINDOW_FLAG = "abrir-janela"


def run_task() -> bool:
    """Dispara a tarefa agendada (que já roda como administrador) sem pedir confirmação ao Windows."""
    if sys.platform != "win32" or not task_exists():
        return False
    try:
        r = subprocess.run(
            ["schtasks", "/Run", "/TN", TASK_NAME],
            capture_output=True,
            text=True,
            timeout=15,
            creationflags=_NO_WINDOW,
        )
        log.info("tarefa de administrador disparada: %s", r.returncode)
        return r.returncode == 0
    except Exception:
        log.exception("falha disparando a tarefa")
        return False


def request_open_window() -> None:
    """Avisa a cópia que vai abrir pela tarefa (que abre só na bandeja) para mostrar a janela."""
    try:
        data_dir().mkdir(parents=True, exist_ok=True)
        (data_dir() / OPEN_WINDOW_FLAG).write_text("1", encoding="utf-8")
    except OSError:
        pass


def take_open_window_request() -> bool:
    flag = data_dir() / OPEN_WINDOW_FLAG
    try:
        flag.unlink()
        return True
    except OSError:
        return False


def relaunch_as_admin(extra: str = "") -> bool:
    """Abre uma cópia como administrador; ela pede para esta fechar (veja __main__)."""
    if sys.platform != "win32":
        return False
    target, args, workdir = launch(extra)
    rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", target, args or None, workdir, 1)
    return rc > 32
