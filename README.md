<div align="center">

<img src="docs/logo.png" width="96" alt="KCode Pulse">

# KCode Pulse

**A bateria do seu teclado, mouse e fone perto do relógio do Windows, e os sensores do PC numa janela escura.**

[![Versão](https://img.shields.io/github/v/release/kleberalv/kcode-pulse?label=vers%C3%A3o&color=00c2ff&style=flat-square)](https://github.com/kleberalv/kcode-pulse/releases/latest)
[![Testes](https://img.shields.io/github/actions/workflow/status/kleberalv/kcode-pulse/ci.yml?label=testes&style=flat-square)](https://github.com/kleberalv/kcode-pulse/actions/workflows/ci.yml)
![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D4?style=flat-square&logo=windows&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat-square&logo=python&logoColor=white)
[![Licença](https://img.shields.io/badge/licen%C3%A7a-MIT-6b7280?style=flat-square)](LICENSE)

[**⬇ Baixar o instalador**](https://github.com/kleberalv/kcode-pulse/releases/latest) ·
[Como instalar](#instalação) · [Dúvidas e problemas](#dúvidas-e-problemas) · [Novidades](CHANGELOG.md)

![Janela do KCode Pulse](docs/janela.png)

</div>

## O que ele faz

- **Bateria na bandeja:** um ícone para cada periférico, com o desenho do aparelho e um círculo que enche conforme a
  carga. Passe o mouse para ver a porcentagem, o tempo restante e o DPI do mouse.
- **Funciona com o fone também:** lê pelo **Logitech G HUB** tudo o que ele mostra, inclusive fones como o G522, que
  outros apps não reconhecem. Aparelhos **Bluetooth de qualquer marca** (fones, controles, mouses) entram pela bateria
  que o Windows informa, e os **AirPods e fones Beats** pelo sinal Bluetooth da Apple (cada fone e o estojo).
- **Sensores do PC:** temperatura, uso, clock, consumo e tensão da CPU; temperatura, uso, fan, memória e consumo da
  placa de vídeo; memória RAM; fans; temperaturas da placa-mãe e dos SSDs; espaço dos discos; rede.
- **Você escolhe o que vai para a bandeja:** periféricos e sensores (por exemplo, a temperatura da CPU como um ícone
  com o número).
- **Histórico:** mini gráficos e uma aba com o gráfico da bateria (até 7 dias) e dos sensores.
- **Avisos** de bateria baixa, carga completa e temperatura alta.
- **Do seu jeito:** nome e tipo de cada periférico, círculo, número ou os dois, vários desenhos para cada aparelho,
  tema claro ou escuro e atalho de teclado (Ctrl+Alt+K).
- **Abre com o Windows**, já como administrador e sem pedir confirmação a cada boot, com cada ícone no lugar onde
  você deixou.
- **Atualiza sozinho:** avisa quando sai versão nova e instala com um clique.

### Os ícones

<img src="docs/icones-tema-escuro.png" width="460" alt="Ícones da bandeja: só o círculo, só o número e os dois">

Em cima, só o círculo (padrão); no meio, só a porcentagem; embaixo, os dois juntos.

| Cor | Quando |
|---|---|
| 🟢 Verde | carregado (50% ou mais) |
| 🟡 Amarelo | na metade |
| 🔴 Vermelho | perto de acabar (20% por padrão), com aviso do Windows |
| 🔵 Azul | carregando |
| Apagado | desligado ou dormindo |

## Instalação

### Do que você precisa

| | |
|---|---|
| **Windows 10 ou 11** (64 bits) | o WebView2 da janela já vem no Windows 11 e no Edge |
| **Logitech G HUB** | instalado e aberto, para os periféricos Logitech (ele já abre com o Windows) |

Não precisa de Python para usar pelo instalador.

### Passo a passo

1. Baixe o **`KCodePulse-x.y.z-setup.exe`** em [Releases](https://github.com/kleberalv/kcode-pulse/releases/latest).
2. Abra o instalador. Se aparecer a tela azul **"O Windows protegeu o computador"**, clique em **Mais informações** →
   **Executar assim mesmo**. Isso acontece com programas novos que ainda não têm assinatura digital paga; o código está
   todo aqui no repositório.
3. Deixe marcadas as opções **Abrir junto com o Windows** e **Instalar o driver PawnIO** (necessário para a
   temperatura da CPU e as fans; o Windows pode pedir confirmação).
4. Ao abrir pela primeira vez, o KCode Pulse pede **uma vez** para rodar como administrador. Aceite: assim ele lê
   todos os sensores e, dali em diante, abre como administrador sozinho, inclusive quando o PC liga.
5. Os ícones aparecem perto do relógio. Se estiverem escondidos na setinha **`^`**, arraste para a barra de tarefas
   os que você quer sempre visíveis; cada um se move sozinho, e o Windows lembra o lugar depois de reiniciar.

Prefere sem instalar? Baixe o **`KCodePulse-x.y.z-portatil.zip`**, extraia numa pasta e abra o `KCode Pulse.exe`.

### Usando

- **Clique em um ícone** (ou aperte **Ctrl+Alt+K**) para abrir a janela. Fechar a janela só a esconde; o app continua
  na bandeja.
- **Configurações** (pela janela ou pelo menu do ícone → **Abrir configurações**): tema, círculo e/ou número, cores,
  nome, tipo e desenho de cada aparelho, o que aparece na bandeja, avisos, atalho, abrir com o Windows e
  atualizações.
- **Renomear um aparelho ou corrigir o tipo:** o lápis no card do aparelho, ou Configurações → **Seus periféricos**.
  Vale só no KCode Pulse; o Windows e o G HUB continuam com o nome deles.
- **Atualizar:** quando sai versão nova, aparece um aviso no topo da janela; clique em **Atualizar agora**. O app
  baixa, confere e instala sozinho, e abre de novo. Para procurar na hora: Configurações → Atualizações →
  **Procurar agora**.
- **Sair:** botão direito em um ícone → **Sair**, ou Configurações → **Fechar**.
- **Desinstalar:** Configurações do Windows → Aplicativos → **KCode Pulse** → Desinstalar.

## Dúvidas e problemas

<details>
<summary><b>O periférico não aparece ou fica apagado</b></summary>

- O **G HUB precisa estar aberto** e mostrando o aparelho. Se o G HUB fechar, o KCode Pulse espera e reconecta sozinho.
- Ícone apagado com "desligado ou dormindo" é normal: o aparelho está desligado ou entrou em economia de energia
  (teclados e mouses sem fio dormem depois de alguns minutos parados). Mexa nele e a bateria volta em segundos.
- Aparelhos Bluetooth conectados aparecem na janela. Se o próprio aparelho não manda a bateria para o Windows, o card
  diz "o aparelho não informa a bateria", e ele não ganha ícone na bandeja. Dá para conferir em Configurações do
  Windows → Bluetooth e dispositivos: se lá também não aparece a porcentagem, nenhum programa consegue lê-la.
</details>

<details>
<summary><b>O aparelho aparece com o desenho errado (ex.: teclado como controle)</b></summary>

Alguns aparelhos Bluetooth não dizem ao Windows o que são, e o KCode Pulse adivinha pelo nome. Se errar, escolha o
tipo certo em Configurações → **Seus periféricos** (ou no lápis do card); os desenhos passam a ser os desse tipo.
</details>

<details>
<summary><b>A bateria carregada mostra 98% ou 99%, nunca 100%</b></summary>

É o próprio aparelho: muitos param em 98% ou 99% mesmo carregados (o G522 em 99%; o G915 X e o G502 X Plus em 98%).
O KCode Pulse mostra 98% ou mais como **100%** e avisa a carga completa. Para ver o número exato, desligue
Configurações → Avisos → **Cheio aparece como 100%**.
</details>

<details>
<summary><b>AirPods ou Beats sem bateria</b></summary>

O Windows não lê a bateria dos AirPods. O KCode Pulse escuta o sinal que eles mesmos transmitem, então:

- Deixe os fones perto do PC (o app ignora sinal fraco, para não pegar os AirPods de outra pessoa).
- Abra o estojo ou use os fones por alguns segundos; a bateria aparece em até um minuto.
- O PC precisa de Bluetooth 4.0 ou mais novo (quase todos os notebooks).
</details>

<details>
<summary><b>A temperatura da CPU ou as fans não aparecem</b></summary>

Elas precisam de duas coisas, e a janela avisa qual falta, com um botão para resolver:

1. O driver gratuito **PawnIO** (botão **Instalar PawnIO**, ou [pawnio.eu](https://pawnio.eu/)).
2. O app **aberto como administrador** (botão **Abrir como administrador**).

Algumas placas-mãe não informam as fans ao Windows; nesse caso elas não aparecem em nenhum programa desse tipo.
</details>

<details>
<summary><b>Os ícones estão na setinha ^ e não perto do relógio</b></summary>

O Windows decide onde ícones novos aparecem. Abra a setinha `^` e arraste para a barra de tarefas os ícones que você
quer sempre visíveis, um por um. O Windows lembra a posição de cada um, inclusive depois de reiniciar. No Windows 11
também dá em Configurações → Personalização → Barra de tarefas → Outros ícones da bandeja do sistema.
</details>

<details>
<summary><b>Tenho Razer, Corsair, SteelSeries ou HyperX</b></summary>

Essas marcas não deixam outros programas lerem a bateria pelos receptores USB próprios. Conectados por
**Bluetooth**, eles aparecem pela bateria que o Windows informa.
</details>

<details>
<summary><b>O antivírus reclamou</b></summary>

Programas novos, sem assinatura digital e empacotados com PyInstaller às vezes são marcados por engano. O código-fonte
está todo aqui e o instalador é gerado pelo GitHub Actions a partir dele ([workflow](.github/workflows/versao.yml)).
</details>

<details>
<summary><b>Onde ficam as configurações e o log?</b></summary>

- Configurações: `%APPDATA%\KCodePulse\config.json` (quase tudo também está na tela de Configurações).
- Log: `%LOCALAPPDATA%\KCodePulse\kcode-pulse.log` (Configurações → **Abrir log**). Ao relatar um problema, anexe-o.
</details>

### Privacidade

O KCode Pulse não envia nada para lugar nenhum. Ele conversa só com o G HUB e com o Windows do seu computador, e uma
vez por dia consulta as [Releases](https://github.com/kleberalv/kcode-pulse/releases) do GitHub para avisar se há
versão nova (dá para desligar em Configurações). Só baixa o instalador quando você clica em **Atualizar agora**, e
confere o SHA-256 dele antes de rodar.

### Encontrou um problema?

Abra uma [issue](https://github.com/kleberalv/kcode-pulse/issues) contando o que aconteceu, o Windows e os
periféricos que você usa, e anexe o log.

## Como funciona

| O quê | De onde vem | Precisa de administrador? |
|---|---|---|
| Bateria dos periféricos Logitech, perfil ativo e DPI | API local do **G HUB** (`ws://localhost:9010`) | não |
| Bateria Bluetooth (qualquer marca) | Windows (`DEVPKEY_Bluetooth_Battery`, no aparelho ou no nó Hands-Free) | não |
| Bateria dos AirPods e Beats | Anúncio Bluetooth LE da Apple, pelo [bleak](https://github.com/hbldh/bleak) | não |
| Placa de vídeo NVIDIA | `nvml.dll` do driver da NVIDIA | não |
| Uso da CPU, memória, rede, discos | API do Windows e psutil | não |
| Temperatura, tensão e consumo da CPU, fans, placa-mãe, SSDs | [LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor) + driver PawnIO | **sim** |

Detalhes em [docs/ARQUITETURA.md](docs/ARQUITETURA.md).

## Desenvolvimento

| Camada | Tecnologias |
|---|---|
| **App** | Python 3.10+, pystray (bandeja), Pillow (ícones), websocket-client (G HUB), pywebview + WebView2 (janela) |
| **Sensores** | ctypes (Windows e NVML), psutil, LibreHardwareMonitor via `HardwareMonitor` / pythonnet, bleak (BLE) |
| **Interface** | HTML, CSS e JavaScript sem framework (`src/kcode_pulse/ui`) |
| **Qualidade** | pytest (com G HUB e pystray de mentira), Ruff |
| **Entrega** | PyInstaller, Inno Setup, Docker (testes), GitHub Actions |

### Rodar pelo código

```bat
git clone https://github.com/kleberalv/kcode-pulse.git
cd kcode-pulse
scripts\instalar.bat
```

Depois, dois cliques em `iniciar.pyw`.

### Testes e lint

```bash
docker compose run --rm testes   # pytest
docker compose run --rm lint     # Ruff
docker compose run --rm previa   # gera docs/icones-tema-escuro.png
```

Sem Docker: `pip install -r requirements-dev.txt`, `python -m pytest` e `python -m ruff check .`.

### Executável e instalador

`scripts\build.bat` gera `dist\KCode Pulse\KCode Pulse.exe` (PyInstaller, `packaging/kcode-pulse.spec`) e, com o
[Inno Setup](https://jrsoftware.org/isinfo.php) instalado, o instalador (`packaging/installer.iss`).

### Fluxo do repositório

- Branches: `develop` → `staging` → `main`. Trabalho novo em `feat/...` ou `fix/...`, com PR para a `develop`.
- Commits no formato `tipo(escopo): descrição`, em português (`feat`, `fix`, `docs`, `chore`, `ci`, `build`, `deps`).
- **CI:** Ruff e pytest, no Windows e no Linux, no PR para a `main`. Antes dos outros PRs, rode os testes na máquina.
- **Versão:** suba a versão em `pyproject.toml`, `src/kcode_pulse/__init__.py` e `packaging/installer.iss`, escreva a
  seção `## [vX.Y.Z]` no [CHANGELOG](CHANGELOG.md) e crie a tag `vX.Y.Z` na `main`. O workflow `versao.yml` confere,
  testa, gera o instalador, o zip portátil e o `SHA256SUMS.txt` (que o app usa para conferir a atualização) e publica
  a Release com o trecho do CHANGELOG.
- **Dependabot:** mensal, com as atualizações pequenas num PR só.

## Créditos e licença

Licença [MIT](LICENSE). O estilo dos ícones e os desenhos dos aparelhos vêm do
[Halo Battery](https://github.com/HeyOkay/HaloBattery) (MIT), que usa ícones [Lucide](https://lucide.dev) (ISC);
licenças em [`docs/licencas`](docs/licencas). Sensores pelo
[LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor) (MPL 2.0) e driver
[PawnIO](https://pawnio.eu/).

Não é um produto da Logitech. "Logitech" e "G HUB" são marcas da Logitech.
