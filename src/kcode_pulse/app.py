"""O app montado: liga as fontes de dados (G HUB, Bluetooth, sensores) à bandeja e à janela.

``App`` cria cada peça, conecta quem avisa a quem escuta e controla o ciclo de vida:
``run()`` abre a janela (que precisa da thread principal) ou, sem ela, espera só com a bandeja;
``stop()`` fecha tudo na ordem certa.
"""

from __future__ import annotations

import logging
import threading

from . import instancia
from .apple import AppleScanner
from .bluetooth import BluetoothSource
from .drivers import PawnIOInstaller
from .ghub import DeviceRegistry, GHubClient
from .history import History
from .hotkey import Hotkey
from .sensors import SensorHub, SensorSnapshot, is_admin
from .settings import Settings, data_dir
from .updates import UpdateChecker

log = logging.getLogger("kcode_pulse")


def window_available() -> bool:
    try:
        import webview  # noqa: F401 — só para saber se a janela está disponível

        return True
    except Exception as exc:
        log.warning("janela indisponível (pywebview): %s", exc)
        return False


class App:
    def __init__(self, settings: Settings, *, tray_only: bool = False) -> None:
        from .tray import TrayManager  # importa o pystray só depois do ajuste de DPI

        self.settings = settings
        self.tray_only = tray_only  # aberto ao ligar o PC: não mostra a janela
        self.has_window = window_available()
        self.panel = None
        self._done = threading.Event()

        # fontes de dados
        self.registry = DeviceRegistry()
        self.client = GHubClient(self.registry, refresh_seconds=settings.refresh_seconds)
        self.client.probe = (data_dir() / "debug").exists()
        self.client.enabled = settings.sources.get("ghub", True)
        if not self.client.enabled:
            self.client.set_enabled(False)
        self.bluetooth = BluetoothSource(self.registry, apple=AppleScanner())
        self.bluetooth.enabled = settings.sources.get("bluetooth", True)
        self.sensors = SensorHub(interval=settings.sensor_seconds)

        # serviços
        self.pawnio = PawnIOInstaller()
        self.history = History(data_dir() / "historico.json")
        self.hotkey = Hotkey(lambda: self.open_panel())
        self.updater = UpdateChecker(settings.update_repo, on_quit=self.request_quit)
        self.tray = TrayManager(
            settings,
            on_refresh=self.refresh_all,
            on_quit=self.request_quit,
            on_open_panel=self.open_panel if self.has_window else None,
        )

        # quem avisa quem
        self.client.on_status = self.tray.set_status
        self.registry.subscribe(self.history.add_devices)
        self.registry.subscribe(self.tray.update)
        self.sensors.subscribe(self._auto_pawnio)
        self.sensors.subscribe(self._record)
        self.sensors.subscribe(self.tray.update_sensors)

    # --- ações ---------------------------------------------------------------
    def request_quit(self) -> None:
        self._done.set()
        if self.panel is not None:
            self.panel.quit()

    def open_panel(self, tab: str | None = None) -> None:
        if self.panel is not None:
            self.panel.show(tab)

    def refresh_all(self) -> None:
        self.client.refresh()
        self.bluetooth.refresh()

    def set_source(self, name: str, enabled: bool) -> None:
        if name == "ghub":
            self.client.set_enabled(enabled)
        elif name == "bluetooth":
            self.bluetooth.set_enabled(enabled)

    # --- para a janela -------------------------------------------------------
    def sources_info(self) -> list[dict]:
        devs = self.registry.snapshot()
        count = {src: sum(1 for d in devs if d.extra.get("source", "ghub") == src) for src in ("ghub", "bluetooth")}
        return [
            {
                "id": "ghub",
                "name": "Logitech G HUB",
                "desc": "Teclados, mouses e fones Logitech (sem fio ou LIGHTSPEED).",
                "enabled": self.client.enabled,
                "status": self.client.status_text if self.client.enabled else "desligado",
                "ok": self.client.connected,
                "count": count["ghub"],
            },
            {
                "id": "bluetooth",
                "name": "Bluetooth do Windows",
                "desc": "Fones, controles, mouses e teclados Bluetooth de qualquer marca (AirPods e Beats pelo "
                "anúncio Bluetooth da Apple).",
                "enabled": self.bluetooth.enabled,
                "status": self._bluetooth_status(count["bluetooth"]) if self.bluetooth.enabled else "desligado",
                "ok": self.bluetooth.enabled,
                "count": count["bluetooth"],
            },
        ]

    def _bluetooth_status(self, total: int) -> str:
        text = f"{total} aparelho(s)"
        apple = self.bluetooth.apple
        if apple is not None and apple.wanted:
            if not apple.available:
                text += " · AirPods: Bluetooth LE indisponível"
            elif apple.reading() is None:
                text += " · AirPods: esperando o anúncio (abra o estojo perto do PC)"
        return text

    # --- ouvintes ------------------------------------------------------------
    def _auto_pawnio(self, snapshot: SensorSnapshot) -> None:
        """Como administrador e sem o PawnIO, instala sozinho (uma vez por execução)."""
        if not self.settings.auto_pawnio or not is_admin() or self.pawnio.state != "idle":
            return
        if any(st.hint == "pawnio" for st in snapshot.status):
            log.info("PawnIO faltando: instalando automaticamente")
            self.pawnio.start()

    def _record(self, snapshot: SensorSnapshot) -> None:
        self.history.add_sensors(snapshot.readings)
        self.history.add_devices(self.registry.snapshot())

    def _upgrade_startup(self) -> None:
        """Como administrador: liga a inicialização como administrador na primeira vez, e troca o atalho
        normal pela tarefa agendada (que abre como administrador sem perguntar)."""
        if not is_admin():
            return
        from . import startup

        try:
            st = startup.status()
            first = not self.settings.startup_configured
            if (st["enabled"] and not st["elevated"]) or (first and not st["enabled"]):
                ok = startup.enable(elevated=True)
                log.info("inicialização como administrador: %s", "ok" if ok else "falhou")
            if first:
                self.settings.startup_configured = True
                self.settings.save()
        except Exception:
            log.exception("falha trocando a inicialização para administrador")

    # --- ciclo de vida -------------------------------------------------------
    def boot(self) -> None:
        """Liga as fontes e serviços (chamado quando a janela fica pronta, ou direto sem ela)."""
        threading.Thread(target=self._upgrade_startup, name="startup", daemon=True).start()
        self.tray.update([])  # ícone de status enquanto conecta
        self.client.start()
        self.bluetooth.start()
        self.sensors.start()
        if self.settings.check_updates:
            self.updater.start()
        if self.has_window and self.settings.hotkey and not self.hotkey.set(self.settings.hotkey):
            log.warning("atalho %s indisponível", self.settings.hotkey)
        from . import startup

        if not self.tray_only or startup.take_open_window_request():
            self.open_panel()

    def run(self) -> int:
        """Bloqueia até sair."""
        instancia.watch_quit_request(self.request_quit)
        instancia.watch_show_request(lambda: self.open_panel())
        instancia.write_instance_file()
        if not (self.has_window and self._run_window()):
            if not self._done.is_set():
                self.boot()
            try:
                self._done.wait()
            except KeyboardInterrupt:
                pass
        self.stop()
        return 0

    def _run_window(self) -> bool:
        from .panel import Api, Panel

        api = Api(
            self.settings,
            self.registry,
            self.sensors,
            get_ghub_status=lambda: (self.client.connected, self.client.status_text),
            get_profile=self.client.profile,
            on_refresh=self.refresh_all,
            on_pin=self.tray.pin,
            on_hide=self.tray.set_hidden,
            on_settings_changed=self.tray.redraw,
            on_quit=self.request_quit,
            sources_info=self.sources_info,
            on_source=self.set_source,
            pawnio=self.pawnio,
            history=self.history,
            hotkey=self.hotkey,
            updater=self.updater,
        )
        try:
            self.panel = Panel(api)
            self.panel.run(self.boot)  # bloqueia até sair (o WebView2 exige a thread principal)
            return True
        except Exception:
            log.exception("a janela não abriu; seguindo só com a bandeja")
            self.panel = None
            self.tray.on_open_panel = None
            return False

    def stop(self) -> None:
        log.info("saindo")
        self.sensors.stop()
        self.bluetooth.stop()
        self.hotkey.stop()
        self.updater.stop()
        self.history.save()
        self.client.stop()
        self.tray.stop()
