"""Ponto de entrada: ``pythonw -m kcode_pulse`` (ou o atalho ``iniciar.pyw`` / o executável).

Aqui ficam só os argumentos da linha de comando, o log, o pedido de administrador e a cópia única; o app
montado está em ``app.py``.
"""

from __future__ import annotations

import argparse
import logging
import sys
from logging.handlers import RotatingFileHandler

from . import APP_NAME, __version__, instancia
from .sensors import is_admin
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
            instancia.allow_foreground()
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
    if instancia.ask_running_to_show(show=not args.bandeja):
        return 0
    if _elevate_if_needed(settings, args):
        return 0

    mutex = instancia.single_instance()
    if mutex is None:
        log.info("a outra cópia não fechou; saindo")
        return 0

    _dpi_aware()
    from .panel import set_app_id

    set_app_id()
    from .app import App

    return App(settings, tray_only=args.bandeja).run()


if __name__ == "__main__":
    raise SystemExit(main())
