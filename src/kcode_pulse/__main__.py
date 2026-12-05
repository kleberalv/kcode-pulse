"""Ponto de entrada: ``pythonw -m kcode_pulse`` (ou o atalho ``iniciar.pyw``)."""

from __future__ import annotations

import argparse
import logging
import os
import sys
import threading
from logging.handlers import RotatingFileHandler

from . import APP_NAME, __version__
from .ghub import DeviceRegistry, GHubClient
from .sensors import SensorHub, is_admin
from .settings import Settings, data_dir

log = logging.getLogger("kcode_pulse")


def _setup_logging(verbose: bool) -> None:
    folder = data_dir()
    folder.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(folder / "kcode-pulse.log", maxBytes=512_000, backupCount=2, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger()
    root.setLevel(logging.DEBUG if verbose else logging.INFO)
    root.addHandler(handler)
    if sys.stderr is not None and sys.stderr.isatty():
        root.addHandler(logging.StreamHandler())


MUTEX_NAME = "Local\\KCodePulse"
QUIT_EVENT_NAME = "Local\\KCodePulse.Quit"
SHOW_EVENT_NAME = "Local\\KCodePulse.Show"
INSTANCE_FILE = "instancia.json"
# qualquer usuário logado pode abrir; rótulo de integridade baixo para que uma cópia normal consiga
# pedir para uma cópia aberta como administrador fechar (e vice-versa)
_SDDL = "D:(A;;GA;;;AU)(A;;GA;;;SY)(A;;GA;;;BA)S:(ML;;NW;;;LW)"


def _security_attributes():
    import ctypes
    import ctypes.wintypes as wt

    class SECURITY_ATTRIBUTES(ctypes.Structure):
        _fields_ = [("nLength", wt.DWORD), ("lpSecurityDescriptor", ctypes.c_void_p), ("bInheritHandle", wt.BOOL)]

    sd = ctypes.c_void_p()
    ok = ctypes.windll.advapi32.ConvertStringSecurityDescriptorToSecurityDescriptorW(_SDDL, 1, ctypes.byref(sd), None)
    if not ok:
        return None
    sa = SECURITY_ATTRIBUTES(ctypes.sizeof(SECURITY_ATTRIBUTES), sd, False)
    return ctypes.byref(sa), sa  # devolve a estrutura junto para ela não ser coletada


def _open_event(name: str = QUIT_EVENT_NAME):
    import ctypes

    k32 = ctypes.windll.kernel32
    sa = _security_attributes()
    handle = k32.CreateEventW(sa[0] if sa else None, False, False, name)
    if not handle:  # existe e foi criado sem a permissão acima: tenta só abrir para sinalizar
        handle = k32.OpenEventW(0x0002 | 0x00100000, False, name)  # EVENT_MODIFY_STATE | SYNCHRONIZE
    return handle


def code_fingerprint() -> str:
    """Identifica esta versão do código (para saber se a cópia aberta é a mesma ou uma antiga)."""
    if getattr(sys, "frozen", False):
        try:
            return f"exe:{os.path.getmtime(sys.executable):.0f}"
        except OSError:
            return f"exe:{__version__}"
    from pathlib import Path

    base = Path(__file__).parent
    newest = 0.0
    for pattern in ("*.py", "ui/*", "assets/*"):
        for f in base.glob(pattern):
            try:
                newest = max(newest, f.stat().st_mtime)
            except OSError:
                pass
    return f"src:{__version__}:{newest:.0f}"


def _instance_running() -> bool:
    import ctypes

    handle = ctypes.windll.kernel32.OpenMutexW(0x00100000, False, MUTEX_NAME)  # SYNCHRONIZE
    if handle:
        ctypes.windll.kernel32.CloseHandle(handle)
        return True
    return ctypes.windll.kernel32.GetLastError() == 5  # existe, mas sem acesso: também está aberta


def _running_fingerprint() -> str:
    import json

    try:
        return json.loads((data_dir() / INSTANCE_FILE).read_text(encoding="utf-8")).get("fingerprint", "")
    except (OSError, ValueError):
        return ""


def _write_instance_file() -> None:
    import json

    try:
        (data_dir() / INSTANCE_FILE).write_text(
            json.dumps({"fingerprint": code_fingerprint(), "pid": os.getpid(), "version": __version__}),
            encoding="utf-8",
        )
    except OSError:
        pass


def _allow_foreground() -> None:
    """Deixa a outra cópia (que vai mostrar a janela) vir para frente; o Windows bloqueia por padrão."""
    try:
        import ctypes

        ctypes.windll.user32.AllowSetForegroundWindow(-1)  # ASFW_ANY
    except Exception:
        pass


def _ask_running_to_show(show: bool) -> bool:
    """Se já existe uma cópia igual aberta, pede para ela mostrar a janela e devolve True."""
    if sys.platform != "win32" or not _instance_running():
        return False
    if _running_fingerprint() != code_fingerprint():
        return False  # cópia de outra versão: esta vai substituí-la
    if show:
        import ctypes

        _allow_foreground()
        event = _open_event(SHOW_EVENT_NAME)
        if event:
            ctypes.windll.kernel32.SetEvent(event)
            ctypes.windll.kernel32.CloseHandle(event)
    log.info("já existe uma cópia igual aberta; %s", "pedindo para mostrar a janela" if show else "nada a fazer")
    return True


def _watch_show_request(on_show) -> None:
    if sys.platform != "win32":
        return
    import ctypes

    event = _open_event(SHOW_EVENT_NAME)

    def wait() -> None:
        while True:
            ctypes.windll.kernel32.WaitForSingleObject(event, 0xFFFFFFFF)
            try:
                on_show()
            except Exception:
                log.exception("falha mostrando a janela")

    threading.Thread(target=wait, name="mostrar-janela", daemon=True).start()


def _single_instance(wait_seconds: float = 10.0) -> object | None:
    """Garante uma cópia só. Se já houver outra aberta, pede para ela fechar e assume o lugar.

    Assim, abrir o iniciar.pyw de novo (por exemplo depois de atualizar o app) reinicia o app.
    """
    if sys.platform != "win32":
        return object()
    import ctypes
    import time

    k32 = ctypes.windll.kernel32
    deadline = time.monotonic() + wait_seconds
    asked = False
    while True:
        sa = _security_attributes()
        handle = k32.CreateMutexW(sa[0] if sa else None, False, MUTEX_NAME)
        err = k32.GetLastError()
        if handle and err != 183:  # 183 = ERROR_ALREADY_EXISTS
            return handle
        if handle:
            k32.CloseHandle(handle)  # sem isto o próprio handle manteria o mutex vivo
        # sem handle (acesso negado) também quer dizer que existe outra cópia
        if not asked:
            event = _open_event()
            if event:
                k32.SetEvent(event)
                k32.CloseHandle(event)
            asked = True
            log.info("havia outra cópia aberta; pedindo para ela fechar")
        if time.monotonic() > deadline:
            return None
        time.sleep(0.25)


def _watch_quit_request(on_quit) -> None:
    """Fecha esta cópia quando uma nova pedir (veja _single_instance)."""
    if sys.platform != "win32":
        return
    import ctypes

    event = _open_event()

    def wait() -> None:
        ctypes.windll.kernel32.WaitForSingleObject(event, 0xFFFFFFFF)
        log.info("outra cópia pediu para assumir")
        on_quit()

    threading.Thread(target=wait, name="quit-request", daemon=True).start()


def _dpi_aware() -> None:
    """Sem isto o Windows desenha o ícone em 16 px e estica (fica borrado) em 125%/150%."""
    if sys.platform != "win32":
        return
    import ctypes

    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def _elevate_if_needed(settings: Settings, args) -> bool:
    """Abre como administrador sem perguntar sempre: pela tarefa agendada, se existir; senão pede uma vez.

    Devolve True quando outra cópia (de administrador) foi aberta e esta deve sair.
    """
    if sys.platform != "win32" or is_admin() or args.sem_admin or not settings.always_admin:
        return False
    from . import startup

    if startup.task_exists():
        if not args.bandeja:
            startup.request_open_window()
            _allow_foreground()
        if startup.run_task():
            return True
        startup.take_open_window_request()  # a tarefa não rodou: desfaz o pedido
    if startup.relaunch_as_admin("--bandeja" if args.bandeja else ""):
        log.info("abrindo como administrador")
        return True
    log.info("o Windows não autorizou o modo administrador; seguindo sem ele")
    return False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="kcode_pulse", description=APP_NAME)
    parser.add_argument("--verbose", action="store_true", help="grava as mensagens do G HUB no log")
    parser.add_argument("--bandeja", action="store_true", help="abre só na bandeja (usado ao ligar o PC)")
    parser.add_argument("--preview", metavar="PNG", help="só gera uma imagem de exemplo dos ícones e sai")
    parser.add_argument("--iniciar-com-windows", action="store_true", help="liga a inicialização e sai")
    parser.add_argument("--nao-iniciar-com-windows", action="store_true", help="desliga a inicialização e sai")
    parser.add_argument("--sem-admin", action="store_true", help="não tenta abrir como administrador")
    args = parser.parse_args(argv)

    if args.iniciar_com_windows or args.nao_iniciar_com_windows:
        from . import startup

        ok = startup.enable(elevated=is_admin()) if args.iniciar_com_windows else startup.disable()
        if args.nao_iniciar_com_windows:
            # escolha explícita (ex.: desmarcada no instalador): a primeira abertura não liga a inicialização sozinha
            prefs = Settings.load()
            prefs.startup_configured = True
            prefs.save()
        st = startup.status()
        modo = " (como administrador)" if st["elevated"] else ""
        print(f"Abrir junto com o Windows: {'ligado' + modo if st['enabled'] else 'desligado'}")
        return 0 if ok else 1

    if args.preview:
        from .icons import preview_sheet

        preview_sheet().save(args.preview)
        print(f"exemplo salvo em {args.preview}")
        return 0

    # um arquivo vazio chamado "debug" na pasta do log liga o modo detalhado sem precisar de argumentos
    _setup_logging(args.verbose or (data_dir() / "debug").exists())
    log.info("%s %s iniciando%s", APP_NAME, __version__, " (administrador)" if is_admin() else "")

    settings = Settings.load()
    if _ask_running_to_show(show=not args.bandeja):
        return 0
    if _elevate_if_needed(settings, args):
        return 0

    mutex = _single_instance()
    if mutex is None:
        log.info("a outra cópia não fechou; saindo")
        return 0

    _dpi_aware()
    from .panel import set_app_id

    set_app_id()
    from .tray import TrayManager  # importa o pystray só depois do ajuste de DPI

    registry = DeviceRegistry()
    client = GHubClient(registry, refresh_seconds=settings.refresh_seconds)
    client.probe = (data_dir() / "debug").exists()
    sensors = SensorHub(interval=settings.sensor_seconds)
    done = threading.Event()
    panel = None

    def request_quit() -> None:
        done.set()
        if panel is not None:
            panel.quit()

    def open_panel(tab: str | None = None) -> None:
        if panel is not None:
            panel.show(tab)

    try:
        import webview  # noqa: F401 — só para saber se a janela está disponível

        has_window = True
    except Exception as exc:
        log.warning("janela indisponível (pywebview): %s", exc)
        has_window = False

    from .apple import AppleScanner
    from .bluetooth import BluetoothSource

    bluetooth = BluetoothSource(registry, apple=AppleScanner())
    bluetooth.enabled = settings.sources.get("bluetooth", True)
    client.enabled = settings.sources.get("ghub", True)
    if not client.enabled:
        client.set_enabled(False)

    def bluetooth_status(total: int) -> str:
        text = f"{total} aparelho(s)"
        apple = bluetooth.apple
        if apple is not None and apple.wanted:
            if not apple.available:
                text += " · AirPods: Bluetooth LE indisponível"
            elif apple.reading() is None:
                text += " · AirPods: esperando o anúncio (abra o estojo perto do PC)"
        return text

    def sources_info() -> list[dict]:
        devs = registry.snapshot()
        count = {src: sum(1 for d in devs if d.extra.get("source", "ghub") == src) for src in ("ghub", "bluetooth")}
        return [
            {
                "id": "ghub",
                "name": "Logitech G HUB",
                "desc": "Teclados, mouses e fones Logitech (sem fio ou LIGHTSPEED).",
                "enabled": client.enabled,
                "status": client.status_text if client.enabled else "desligado",
                "ok": client.connected,
                "count": count["ghub"],
            },
            {
                "id": "bluetooth",
                "name": "Bluetooth do Windows",
                "desc": "Fones, controles, mouses e teclados Bluetooth de qualquer marca (AirPods e Beats pelo "
                "anúncio Bluetooth da Apple).",
                "enabled": bluetooth.enabled,
                "status": bluetooth_status(count["bluetooth"]) if bluetooth.enabled else "desligado",
                "ok": bluetooth.enabled,
                "count": count["bluetooth"],
            },
        ]

    def on_source(name: str, enabled: bool) -> None:
        if name == "ghub":
            client.set_enabled(enabled)
        elif name == "bluetooth":
            bluetooth.set_enabled(enabled)

    from .drivers import PawnIOInstaller

    pawnio = PawnIOInstaller()

    def auto_pawnio(snapshot) -> None:
        """Como administrador e sem o PawnIO, instala sozinho (uma vez por execução)."""
        if not settings.auto_pawnio or not is_admin() or pawnio.state != "idle":
            return
        if any(st.hint == "pawnio" for st in snapshot.status):
            log.info("PawnIO faltando: instalando automaticamente")
            pawnio.start()

    sensors.subscribe(auto_pawnio)

    from .history import History
    from .hotkey import Hotkey
    from .updates import UpdateChecker

    history = History(data_dir() / "historico.json")
    registry.subscribe(history.add_devices)

    def record(snapshot) -> None:
        history.add_sensors(snapshot.readings)
        history.add_devices(registry.snapshot())

    sensors.subscribe(record)
    hotkey = Hotkey(lambda: open_panel())
    updater = UpdateChecker(settings.update_repo, on_quit=lambda: request_quit())

    def refresh_all() -> None:
        client.refresh()
        bluetooth.refresh()

    tray = TrayManager(
        settings,
        on_refresh=refresh_all,
        on_quit=request_quit,
        on_open_panel=open_panel if has_window else None,
    )
    client.on_status = tray.set_status
    registry.subscribe(tray.update)
    sensors.subscribe(tray.update_sensors)
    _watch_quit_request(request_quit)
    _watch_show_request(lambda: open_panel())
    _write_instance_file()

    def upgrade_startup() -> None:
        """Como administrador: liga a inicialização como administrador na primeira vez, e troca o atalho
        normal pela tarefa agendada (que abre como administrador sem perguntar)."""
        if not is_admin():
            return
        from . import startup

        try:
            st = startup.status()
            first = not settings.startup_configured
            if (st["enabled"] and not st["elevated"]) or (first and not st["enabled"]):
                ok = startup.enable(elevated=True)
                log.info("inicialização como administrador: %s", "ok" if ok else "falhou")
            if first:
                settings.startup_configured = True
                settings.save()
        except Exception:
            log.exception("falha trocando a inicialização para administrador")

    def boot() -> None:
        threading.Thread(target=upgrade_startup, name="startup", daemon=True).start()
        tray.update([])  # ícone de status enquanto conecta
        client.start()
        bluetooth.start()
        sensors.start()
        if settings.check_updates:
            updater.start()
        if has_window and settings.hotkey:
            if not hotkey.set(settings.hotkey):
                log.warning("atalho %s indisponível", settings.hotkey)
        from . import startup as _startup

        if not args.bandeja or _startup.take_open_window_request():
            open_panel()

    ran_window = False
    if has_window:
        from .panel import Api, Panel

        api = Api(
            settings,
            registry,
            sensors,
            get_ghub_status=lambda: (client.connected, client.status_text),
            get_profile=client.profile,
            on_refresh=refresh_all,
            on_pin=tray.pin,
            on_hide=tray.set_hidden,
            on_settings_changed=tray.redraw,
            on_quit=request_quit,
            sources_info=sources_info,
            on_source=on_source,
            pawnio=pawnio,
            history=history,
            hotkey=hotkey,
            updater=updater,
        )
        try:
            panel = Panel(api)
            panel.run(boot)  # bloqueia até sair
            ran_window = True
        except Exception:
            log.exception("a janela não abriu; seguindo só com a bandeja")
            panel = None
            tray.on_open_panel = None
    if not ran_window:
        if not done.is_set():
            boot()
        try:
            done.wait()
        except KeyboardInterrupt:
            pass
    log.info("saindo")
    sensors.stop()
    bluetooth.stop()
    hotkey.stop()
    updater.stop()
    history.save()
    client.stop()
    tray.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
