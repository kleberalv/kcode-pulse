<div align="center">

<img src="docs/logo.png" width="88" alt="KCode Pulse">

# KCode Pulse

**A bateria dos periféricos Logitech e os sensores do PC, perto do relógio e numa janela escura.**

![Versão](https://img.shields.io/badge/versão-0.5.0-00c2ff?style=flat-square)
![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat-square&logo=python&logoColor=white)
![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D4?style=flat-square&logo=windows&logoColor=white)
![Testes](https://img.shields.io/badge/testes-148-2be38b?style=flat-square)
![Licença](https://img.shields.io/badge/licença-MIT-6b7280?style=flat-square)
[![Testes](https://github.com/kleberalv/kcode-pulse/actions/workflows/ci.yml/badge.svg)](https://github.com/kleberalv/kcode-pulse/actions/workflows/ci.yml)

![Janela do KCode Pulse](docs/janela.png)

</div>

## O que é

- **Bandeja:** um ícone por periférico (teclado, mouse, fone) com o desenho do aparelho e a **porcentagem no canto**
  (ou, se preferir, o anel de bateria no estilo do Halo). Dá para **escolher o desenho** de cada aparelho. Reconhece sozinho qualquer periférico com bateria que o G HUB mostrar,
  inclusive fones como o G522.
- **Janela:** clique em um ícone para abrir. Mostra os periféricos e o PC: temperatura, uso e clock da CPU;
  temperatura, uso, fan, memória e consumo da placa de vídeo; uso e velocidade da RAM; e as fans.
- **Você escolhe o que vai para a bandeja:** em Configurações → Na bandeja, uma chave para cada periférico e cada
  sensor (ou o alfinete direto no card). Um sensor fixado vira um ícone com o número e o anel enchendo.
- **Periféricos de outras marcas:** fones, controles, mouses e teclados Bluetooth aparecem pela bateria que o
  Windows informa. Razer, Corsair, SteelSeries e HyperX não liberam a bateria dos receptores próprios para outros
  programas.
- **Tempo restante** de bateria (estimativa do G HUB) e **aviso de temperatura alta**.
- **Mais do PC:** consumo e tensão da CPU, temperaturas da placa-mãe e dos discos, espaço livre, rede e tempo ligado.
- **Histórico:** mini gráficos nos cards e uma aba com o gráfico da bateria (até 7 dias) e dos sensores.
- **Atalho de teclado** (Ctrl+Alt+K) para abrir a janela e **aviso de versão nova** pelo GitHub.
- **Avisos** de bateria baixa e de carga completa.
- **Abre junto com o Windows**, só na bandeja.

![Ícones da bandeja](docs/icones-tema-escuro.png)

Círculo de bateria, porcentagem no canto, ou os dois (Configurações → Bandeja):

| Cor | Quando |
|---|---|
| Verde | carregado (50% ou mais) |
| Amarelo | na metade |
| Vermelho | perto de acabar (20% por padrão), com aviso |
| Azul | carregando |
| Apagado | desligado ou dormindo |

### De onde vêm os dados

| O quê | Fonte | Precisa de administrador? |
|---|---|---|
| Bateria dos periféricos | API local do **G HUB** (`ws://localhost:9010`) | não |
| Placa de vídeo NVIDIA | `nvml.dll` do driver da NVIDIA | não |
| Uso da CPU, memória, velocidade da RAM | API do Windows | não |
| Bateria Bluetooth (qualquer marca) | Windows (`DEVPKEY_Bluetooth_Battery`) | não |
| Rede, discos, tempo ligado | psutil | não |
| **Temperatura e tensão da CPU, fans, placa-mãe, SSDs** | **LibreHardwareMonitor** (pacote `HardwareMonitor`) | **sim**, e o driver PawnIO |

O G HUB precisa estar aberto (ele já inicia com o Windows). Se fechar, os ícones ficam apagados e o app reconecta
sozinho.

## Como usar

### 1. Pré-requisitos

| Programa | Observação |
|---|---|
| **Windows 10 ou 11** | com o WebView2 (já vem no Windows 11) |
| **Python 3.10+** | com o `py` (Python Launcher) ou o `python` no PATH |
| **Logitech G HUB** | aberto, com os periféricos aparecendo nele |
| **PawnIO** *(opcional)* | driver gratuito para a temperatura da CPU; o app instala com um clique (ou [pawnio.eu](https://pawnio.eu/)) |

### 2. Instalar

**Pelo instalador:** baixe o `KCodePulse-x.y.z-setup.exe` nas
[Releases](https://github.com/kleberalv/kcode-pulse/releases). Não precisa de Python; ele
oferece abrir junto com o Windows e instalar o PawnIO.

**Pelo código:** dois cliques em **`scripts\instalar.bat`** (uma vez).

### 3. Abrir

Dois cliques em **`iniciar.pyw`**: a janela abre e os ícones aparecem perto do relógio (talvez na setinha `^`;
arraste-os para a barra para ficarem sempre visíveis). Fechar a janela só a esconde; para sair, botão direito em um
ícone → **Sair**.

### 4. Temperatura da CPU e fans

Na janela, **Instalar PawnIO** e **Abrir como administrador** (o Windows pede confirmação). Depois, em
**Configurações → Abrir junto com o Windows**, ligue a chave com o app já como administrador: ele cria uma tarefa
agendada que abre como administrador sem perguntar a cada boot.

### Abrir junto com o Windows

A chave em **Configurações**, ou `scripts\iniciar-com-o-windows.bat` / `scripts\nao-iniciar-com-o-windows.bat`.
Ao ligar o PC ele abre só na bandeja (`--bandeja`).

## Configurações

Quase tudo fica na tela **Configurações**. O arquivo completo está em `%APPDATA%\KCodePulse\config.json`:

| Chave | Padrão | O que faz |
|---|---|---|
| `low_threshold` | `20` | nível baixo (vermelho + aviso) |
| `theme` | `"auto"` | cor dos ícones: segue a barra, `"dark"` ou `"light"` |
| `notify_low` / `notify_full` | `true` | avisos de bateria baixa e de carga completa |
| `hidden` | `[]` | periféricos que não aparecem na bandeja |
| `names` | `{}` | nomes curtos, ex.: `{"dev00000000": "Fone"}` |
| `pinned` | `[]` | sensores fixados na bandeja, ex.: `["cpu.temp", "gpu.temp"]` |
| `refresh_seconds` | `120` | de quanto em quanto tempo pede a bateria de novo |
| `sensor_seconds` | `2` | de quanto em quanto tempo lê os sensores |
| `sources` | `{"ghub": true, "bluetooth": true}` | de onde vêm os periféricos |
| `temp_alert` | `85` | aviso de temperatura da CPU/placa de vídeo (`0` desliga) |
| `show_ring` / `show_number` | `true` / `false` | círculo de bateria e porcentagem no canto |
| `badge_corner` | `"direita"` | canto da porcentagem |
| `glyphs` | `{}` | desenho por aparelho, ex.: `{"dev00000002": "gamer"}` |
| `hotkey` | `"Ctrl+Alt+K"` | atalho para abrir a janela (`""` desliga) |
| `auto_pawnio` | `true` | instala o PawnIO sozinho quando estiver como administrador |
| `check_updates` / `update_repo` | `true` / `""` | procurar versão nova nas Releases (padrão `kleberalv/kcode-pulse`) |

O log fica em `%LOCALAPPDATA%\KCodePulse\kcode-pulse.log`. Um arquivo vazio chamado `debug` nessa pasta liga o log
detalhado.

## Desenvolvimento

| Camada | Tecnologias |
|---|---|
| **App** | Python 3.10+, pystray (bandeja), Pillow (ícones), websocket-client (G HUB), pywebview + WebView2 (janela) |
| **Sensores** | ctypes (Windows e NVML), LibreHardwareMonitor via `HardwareMonitor` / pythonnet |
| **Interface** | HTML, CSS e JavaScript sem framework (`src/kcode_pulse/ui`) |
| **Qualidade** | pytest (com G HUB e pystray de mentira), Ruff |
| **Infraestrutura** | Docker (testes, lint, prévia), GitHub Actions (Ubuntu e Windows) |

```bash
docker compose run --rm testes   # testes
docker compose run --rm lint     # ruff
docker compose run --rm previa   # gera docs/icones-tema-escuro.png
```

Sem Docker: `pip install -r requirements-dev.txt` e `python -m pytest`.

**Executável e instalador (Windows):** `scripts\build.bat` gera `dist\KCode Pulse\KCode Pulse.exe`
(PyInstaller, `packaging/kcode-pulse.spec`) e, se o [Inno Setup](https://jrsoftware.org/isinfo.php) estiver
instalado, o instalador (`packaging/installer.iss`).

### Fluxo do repositório (padrão KCode)

- Branches: `develop` → `staging` → `main`. Trabalho novo em `feat/...` ou `fix/...`, com PR para a `develop`.
- Commits no formato `tipo(escopo): descrição` em português (`feat`, `fix`, `docs`, `chore`, `ci`, `deps`, `style`,
  `perf`).
- **CI:** os testes (Ruff + pytest, no Windows e no Linux) rodam no PR para a `main`; antes dos outros PRs, rode
  `docker compose run --rm testes` na máquina.
- **Versão:** suba a versão em `pyproject.toml`, `src/kcode_pulse/__init__.py` e `packaging/installer.iss`, escreva a
  seção `## [vX.Y.Z]` no CHANGELOG e crie a tag `vX.Y.Z` na `main`. O workflow `versao.yml` confere tudo, testa, gera
  o instalador e o zip portátil e publica a Release com o trecho do CHANGELOG.
- **Dependabot:** mensal, com as atualizações pequenas agrupadas (`.github/scripts/subir-versao.py` sobe a versão de
  correção).

Detalhes em [Arquitetura](docs/ARQUITETURA.md) e o histórico em [CHANGELOG](CHANGELOG.md).

## Créditos e licença

MIT. O estilo dos ícones da bandeja e os desenhos dos aparelhos vêm do
[Halo Battery](https://github.com/HeyOkay/HaloBattery) (MIT), que usa ícones [Lucide](https://lucide.dev) (ISC);
licenças em [`docs/licencas`](docs/licencas). Sensores pelo
[LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor) (MPL 2.0).
Não é um produto da Logitech; "Logitech" e "G HUB" são marcas da Logitech.
