# Arquitetura

```
iniciar.pyw / KCode Pulse.exe
  └─ kcode_pulse.__main__   argumentos, log, administrador
       ├─ instancia.py      uma cópia só (uma nova pede para a antiga fechar; a mesma versão só mostra a janela)
       └─ app.py            App: monta as peças, liga quem avisa a quem escuta e controla o ciclo de vida
            ├─ settings.py    config.json, pastas, tema da barra de tarefas
            ├─ ghub.py        GHubClient (WebSocket do G HUB) ─► DeviceRegistry ──┐
            ├─ bluetooth.py   BluetoothSource (bateria Bluetooth do Windows) ─────┤
            │     └─ apple.py   AirPods/Beats pelo anúncio BLE da Apple            │
            ├─ sensors.py     SensorHub ◄─ Windows · NVIDIA · LibreHardwareMonitor ┤
            ├─ tray.py        TrayManager: periféricos e sensores fixados ◄────────┘
            │     ├─ icons.py   anel + desenho (Pillow), medidor dos sensores
            │     └─ brand.py   logo
            ├─ panel.py       Panel (pywebview, thread principal) + Api (chamada pelo JS)
            │     └─ ui/       index.html · style.css · js/ (base, periféricos, sistema, histórico,
            │                  configurações, principal)
            ├─ history.py · hotkey.py · drivers.py (PawnIO) · updates.py (atualização)
            └─ startup.py     abrir junto com o Windows (atalho ou tarefa agendada)
```
## Threads

| Thread | O que faz |
|---|---|
| principal | laço da janela (o WebView2 exige a thread principal) |
| `ghub` | conexão WebSocket com o G HUB; avisa o `DeviceRegistry` |
| `bluetooth` | lê a bateria Bluetooth a cada 2 min; cada fonte só troca os próprios aparelhos no `DeviceRegistry` |
| `sensores` | abre e lê todas as fontes a cada `sensor_seconds`; o LibreHardwareMonitor fica todo nela |
| uma por ícone | o pystray cria uma janela e um laço de mensagens por ícone |

A janela pede o estado a cada 1,5 s (`window.pywebview.api.state()`).

## Módulos

| Módulo | Responsabilidade | Testes |
|---|---|---|
| `models.py` | `Device` e a faixa da carga | `test_icons.py`, `test_ghub.py` |
| `ghub.py` | pedidos e respostas do G HUB (funções puras), estado dos aparelhos, conexão | `test_ghub.py`, `test_client.py` |
| `sensors.py` | `Reading`, fontes de sensores e o `SensorHub` | `test_sensors.py` |
| `icons.py` | anel de bateria, desenho do aparelho por tamanho, medidor dos sensores | `test_icons.py` |
| `tray.py` | ícones (cada um com GUID fixo, para o Windows mover e lembrar um por um), menus, avisos, fixar/desafixar | `test_tray.py`, `test_v060.py` |
| `panel.py` | janela e ponte com o JavaScript | `test_panel.py` |
| `bluetooth.py` | bateria de aparelhos Bluetooth de qualquer marca (PowerShell / PnP, nós juntados pelo `ContainerId`) | `test_bluetooth.py`, `test_v060.py` |
| `apple.py` | bateria dos AirPods/Beats pelo anúncio BLE da Apple (bleak), só com sinal forte | `test_v060.py` |
| `updates.py` | procura a Release nova, baixa o instalador, confere o SHA-256 e instala em silêncio | `test_extras.py`, `test_v060.py` |
| `drivers.py` | detecta e instala o PawnIO pelo winget | `test_sensors.py` |
| `startup.py` | atalho na pasta Inicializar ou tarefa agendada elevada | — |
| `brand.py` | logo em PNG/ICO e SVG | — |
| `app.py` | `App`: monta e conecta as peças, `boot`, `run` e `stop` | `test_v060.py` |
| `instancia.py` | cópia única e os eventos entre cópias (mostrar a janela, assumir o lugar) | — |
| `arquivos.py` | abre o log e as configurações no programa padrão | — |

## API local do G HUB

O G HUB abre um WebSocket em `ws://localhost:9010`, subprotocolo `json`. O cabeçalho `Origin` precisa ser
exatamente `file://` (um só), senão a resposta é 403. As mensagens são JSON com `msgId`, `verb`, `path` e `payload`:

| Envio | Para quê |
|---|---|
| `SUBSCRIBE /devices/state/changed` | aparelho ligou/desligou (o app pede a lista de novo) |
| `SUBSCRIBE /battery/state/changed` | bateria mudou |
| `GET /devices/list` | `payload.deviceInfos[]` com `id`, `extendedDisplayName`, `deviceType`, `capabilities.hasBatteryStatus` |
| `GET /battery/{id}/state` | `payload` com `deviceId`, `percentage`, `charging`; `NO_SUCH_PATH` quando o aparelho está desligado |

A API não é documentada pela Logitech. Se uma atualização do G HUB mudar algo, o log detalhado mostra as
mensagens recebidas.

## Sensores

- **Windows:** `GetSystemTimes` (uso da CPU), `GlobalMemoryStatusEx` (memória) e `Win32_PhysicalMemory`
  (velocidade da RAM, lida uma vez pelo PowerShell).
- **NVIDIA:** `nvml.dll` por ctypes (temperatura, uso, fan, memória, clock, consumo). Sem administrador.
- **LibreHardwareMonitor:** pelo pacote `HardwareMonitor` (pythonnet). Precisa de administrador e, nas versões
  novas, do driver PawnIO. A temperatura da CPU é o "CPU Package" (Intel) ou o "Tctl/Tdie" (AMD); sem eles, a
  maior entre os núcleos.

Os ids dos sensores (`cpu.temp`, `gpu.load`, `ram.speed`, `fan.1`...) são estáveis e são o que fica salvo em
`pinned`.

## Ícones

Cada tamanho (16 a 64 px) é desenhado à parte. O anel é feito em 256 px e reduzido por média de área, para
manter 1 px de espessura em 16 px. Os desenhos dos aparelhos são máscaras prontas por tamanho (Lucide, recortadas
do atlas do Halo Battery), em `assets/glyphs.png`. O `CrispIcon` entrega ao Windows o .ico com todos os tamanhos e
carrega exatamente o da bandeja (`SM_CXSMICON` no DPI do sistema).
