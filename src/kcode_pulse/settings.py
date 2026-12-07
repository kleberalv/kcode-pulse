"""Configurações e pastas do app.

As configurações ficam em ``%APPDATA%\\KCodePulse\\config.json`` e o log em
``%LOCALAPPDATA%\\KCodePulse\\kcode-pulse.log``. O arquivo é criado na primeira
execução com os valores padrão e pode ser editado à mão.
"""

from __future__ import annotations

import json
import logging
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path

from . import APP_ID

log = logging.getLogger(__name__)


def config_dir() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home() / ".config")
    return Path(base) / APP_ID


def data_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
    return Path(base) / APP_ID


@dataclass
class Settings:
    #: porcentagem a partir da qual o desenho fica vermelho e chega o aviso
    low_threshold: int = 20
    #: "auto" segue o tema do Windows; "dark" ou "light" fixa a cor do número
    theme: str = "auto"
    #: tema da janela: "auto" (segue o Windows), "dark" ou "light"
    ui_theme: str = "auto"
    #: "canto" (desenho + porcentagem num canto), "aparelho" (desenho no anel) ou "porcentagem" (número no anel)
    icon_style: str = "canto"
    #: círculo de bateria em volta do desenho (verde/amarelo/vermelho; azul carregando)
    show_ring: bool = True
    #: porcentagem pequena num canto do ícone
    show_number: bool = False
    #: canto da porcentagem: "direita" ou "esquerda"
    badge_corner: str = "direita"
    #: desenho escolhido por aparelho (id -> variante de glyphs.VARIANTS)
    glyphs: dict[str, str] = field(default_factory=dict)
    #: avisa (notificação do Windows) quando um aparelho chega no nível baixo
    notify_low: bool = True
    #: avisa quando termina de carregar (98% ou mais carregando)
    notify_full: bool = True
    #: ids do G HUB de aparelhos que não devem aparecer na bandeja
    hidden: list[str] = field(default_factory=list)
    #: nomes escolhidos por aparelho, só no KCode Pulse (ex.: {"dev00000003": "Fone"})
    names: dict[str, str] = field(default_factory=dict)
    #: tipo escolhido por aparelho, quando o automático erra ("keyboard", "mouse", "headset", "other")
    kinds: dict[str, str] = field(default_factory=dict)
    #: bateria cheia (98% ou mais) aparece como 100%; muitos aparelhos nunca informam 100%
    round_full: bool = True
    #: de quantos em quantos segundos pede a bateria de novo ao G HUB
    refresh_seconds: int = 120
    #: sensores do PC fixados na bandeja (ids como "gpu.temp", "cpu.load")
    pinned: list[str] = field(default_factory=list)
    #: de quantos em quantos segundos lê os sensores do PC
    sensor_seconds: float = 2.0
    #: de onde vêm os periféricos: "ghub" (Logitech) e "bluetooth" (qualquer marca, pelo Windows)
    sources: dict[str, bool] = field(default_factory=lambda: {"ghub": True, "bluetooth": True})
    #: aviso quando a CPU ou a placa de vídeo passa desta temperatura (0 desliga)
    temp_alert: int = 85
    #: instala o driver PawnIO sozinho quando o app estiver como administrador e ele faltar
    auto_pawnio: bool = True
    #: sempre abrir como administrador (temperatura da CPU e fans); pede a confirmação do Windows uma vez
    always_admin: bool = True
    #: a inicialização já foi configurada na primeira abertura como administrador
    startup_configured: bool = False
    #: atalho de teclado para abrir a janela ("" desliga)
    hotkey: str = "Ctrl+Alt+K"
    #: procura versão nova no GitHub uma vez por dia
    check_updates: bool = True
    #: repositório das releases ("usuario/kcode-pulse"); vazio usa o padrão do app
    update_repo: str = ""

    @classmethod
    def load(cls, path: Path | None = None) -> Settings:
        path = path or config_dir() / "config.json"
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            legacy = _legacy_config()
            if legacy is not None:
                settings = cls(**{k: v for k, v in legacy.items() if k in cls.__dataclass_fields__})
                settings.save(path)
                log.info("configurações trazidas da versão antiga (Bateria Logitech)")
                return settings
            settings = cls()
            settings.save(path)
            return settings
        except (OSError, ValueError):
            log.warning("config.json ilegível; usando o padrão")
            return cls()
        known = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**known)

    def save(self, path: Path | None = None) -> None:
        path = path or config_dir() / "config.json"
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False), encoding="utf-8")
        except OSError:
            log.warning("não foi possível gravar %s", path)


def _legacy_config() -> dict | None:
    """O app se chamava "Bateria Logitech" (pasta LogiBattery); aproveita a configuração antiga."""
    base = os.environ.get("APPDATA")
    if not base:
        return None
    try:
        data = json.loads((Path(base) / "LogiBattery" / "config.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def windows_dark_taskbar() -> bool:
    """Lê do registro se a barra de tarefas está no tema escuro (padrão: escuro)."""
    try:
        import winreg

        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
        )
        value, _ = winreg.QueryValueEx(key, "SystemUsesLightTheme")
        return int(value) == 0
    except Exception:
        return True
