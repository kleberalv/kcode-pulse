# Histórico de versões

O formato segue o [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e as versões seguem o [SemVer](https://semver.org/lang/pt-BR/).

## [v0.7.0] — 2026-12-07

### Adicionado

- **Nome de cada periférico**, só no KCode Pulse (o Windows e o G HUB não mudam): Configurações → Seus
  periféricos, ou o lápis no card. Nome vazio volta ao original.
- **Tipo de cada periférico** (teclado, mouse, fone ou outro) para quando o automático errar; os desenhos seguem o
  tipo escolhido. O reconhecimento de teclados e mouses Bluetooth também melhorou (Keychron, POP Keys, MX
  Mechanical, Magic Keyboard, MX Vertical...).

### Corrigido

- **Bateria cheia nunca chegava a 100%:** o G522 para em 99% e o G915 X e o G502 X Plus em 98%. Agora 98% ou mais
  conta como cheio: aparece como 100% (dá para desligar em Configurações → Avisos) e o aviso de carga completa
  dispara, o que nunca acontecia com esses aparelhos.

## [v0.6.2] — 2026-12-05

### Corrigido

- **Instalar por cima com o app aberto dava "Acesso negado"** (DeleteFile falhou; código 5): o app roda como
  administrador e o instalador não conseguia fechá-lo. Agora o instalador (e o desinstalador) pede para o próprio
  app fechar antes de trocar os arquivos, e só avisa se ele não fechar em 15 s.
- Acentos do instalador: o script agora é salvo em UTF-8 com BOM, que o Inno Setup lê sem erro.

## [v0.6.1] — 2026-12-05

### Mudou

- **Instalador sem a pergunta da pasta:** instala direto em `%LOCALAPPDATA%\Programs\KCode Pulse`.
- **Código reorganizado** (sem mudança para quem usa): o app montado virou a classe `App` (`app.py`), a cópia única
  foi para `instancia.py`, a função de abrir arquivos deixou de estar repetida (`arquivos.py`) e a interface foi
  dividida em partes (`ui/js/`).

## [v0.6.0] — 2026-12-05

### Adicionado

- **Atualizar pelo próprio app:** em Configurações → Atualizações, **Procurar agora** e, com versão nova,
  **Atualizar agora**: baixa o instalador da Release, confere o SHA-256 (publicado na Release), instala em silêncio
  e abre de novo. Na cópia portátil, o botão abre a página para baixar.
- **AirPods e fones Beats:** a bateria (de cada fone e do estojo) vem dos anúncios Bluetooth da Apple, já que o
  Windows não a lê. Só vale sinal forte, para não pegar os AirPods de outra pessoa por perto.
- **Tema claro e escuro** na janela: automático (segue o Windows), escuro ou claro.
- Aparelho Bluetooth conectado que não informa a bateria aparece na janela com esse aviso, em vez de sumir.

### Corrigido

- **Ícones da bandeja se moviam todos juntos** ao arrastar um para perto do relógio, e a posição se perdia ao
  reiniciar. Agora cada ícone tem identidade própria no Windows: move um por um e volta ao mesmo lugar no boot.
- **Bateria presa em "lendo" depois de ligar o PC:** a leitura que chegava enquanto o ícone ainda era criado se
  perdia; agora o ícone confere e troca para o desenho certo assim que aparece.
- **Fones Bluetooth como os da JBL** não apareciam: a bateria deles fica num nó filho do Windows ("Hands-Free"),
  que agora também é lido.
- **"Abrir configurações"** no menu do ícone abria o arquivo `config.json`; agora abre a janela na aba
  Configurações.

## [v0.5.0] — 2026-12-04

### Adicionado

- **Sempre como administrador:** pede a confirmação do Windows uma vez; depois cria a tarefa agendada e passa a
  abrir como administrador direto (ao ligar o PC e ao abrir pelo ícone, que dispara a tarefa sem perguntar).
  Chave em Configurações → Sensores avançados.
- **Abrir de novo mostra a janela:** com o app já aberto, abrir o atalho/executável só traz a janela para frente
  (uma versão diferente ainda substitui a aberta).
- **Círculo e número como opções:** escolha o círculo de bateria, a porcentagem no canto, ou os dois. Cores:
  verde carregado (50%+), amarelo na metade, vermelho perto de acabar, azul carregando. Números da porcentagem
  em fonte de pixels, nítidos no tamanho real da bandeja.
- **Resumo no topo** da visão geral (CPU, placa de vídeo, memória, rede, disco) e botão **Fechar** nas
  configurações.

### Mudou

- **Layout reorganizado:** cards do sistema e das configurações em colunas sem espaços vazios; periféricos ocupam a
  linha toda.
- **Nomes curtos** dos periféricos ("G915 X Lightspeed TKL" em vez do nome completo do G HUB).

## [v0.4.0] — 2026-12-04

### Adicionado

- **Ícone com porcentagem no canto** (novo padrão): o desenho do aparelho grande e o número pequeno no canto
  inferior direito ou esquerdo, colorido pela carga (vermelho baixo, âmbar perto, verde carregando).
- **Desenhos customizáveis por aparelho:** 5 a 6 opções para fone, mouse, teclado e outros (controle, bateria,
  caixa de som), escolhidas em Configurações → Desenhos dos periféricos.
- **Histórico:** mini gráficos nos cards e aba **Histórico** com gráfico grande (bateria das últimas 24 h / 7 dias,
  salva em disco; sensores dos últimos 15 min a 2 h).
- **Atalho de teclado** para abrir a janela (padrão Ctrl+Alt+K, configurável).
- **Atualização automática:** procura versão nova nas releases do GitHub uma vez por dia e avisa na janela.
- **PawnIO automático:** com o app como administrador, instala sozinho se faltar (dá para desligar).
- **Inicialização como administrador automática:** aberto como administrador, troca o atalho de inicialização pela
  tarefa agendada, para a temperatura da CPU aparecer desde o boot.
- **Executável e instalador:** `scripts\build.bat` gera `dist\KCode Pulse\KCode Pulse.exe` (PyInstaller) e, com o
  Inno Setup, o instalador, que oferece abrir com o Windows e instalar o PawnIO. Workflow de versão publica
  o instalador e um zip portátil a cada tag `v*`.

## [v0.3.0] — 2026-12-04

### Adicionado

- **Na bandeja:** lista em Configurações com uma chave para cada periférico e cada sensor, escolhendo o que aparece
  perto do relógio.
- **Fontes de periféricos:** além do G HUB, a bateria de aparelhos **Bluetooth de qualquer marca** (fones,
  controles, mouses, teclados), lida do Windows. Cada fonte liga e desliga nas Configurações.
- **Tempo restante de bateria** (estimativa do próprio G HUB), na janela e na dica do ícone.
- **Instalar PawnIO com um clique** (pelo winget); depois de instalado, o LibreHardwareMonitor reabre sozinho.
- **Mais sensores:** consumo e tensão da CPU, temperaturas da placa-mãe e dos SSDs/HDs, espaço dos discos,
  download/upload e há quanto tempo o PC está ligado (psutil).
- **Aviso de temperatura alta** da CPU e da placa de vídeo (padrão 85 °C).
- **Ícone próprio** na janela e na barra de tarefas (antes aparecia o do Python).

## [v0.2.0] — 2026-12-04 — KCode Pulse

### Adicionado

- **Janela escura** (pywebview + WebView2) com os periféricos e o PC; abre ao clicar em um ícone da bandeja e
  fechar só esconde.
- **Sensores do PC:** uso e clock da CPU; temperatura, uso, fan, memória de vídeo, clock e consumo da placa NVIDIA
  (`nvml.dll`); uso e velocidade da RAM; e, com o app como administrador, temperatura da CPU e fans
  (LibreHardwareMonitor).
- **Fixar sensores na bandeja:** ícone com o valor no meio e o anel enchendo conforme o valor.
- **Tela de Configurações:** estilo do ícone, nível baixo, cor, avisos, periféricos ocultos, abrir junto com o
  Windows e diagnóstico.
- **Abrir junto com o Windows** pela própria janela: atalho na pasta Inicializar ou, como administrador, tarefa
  agendada sem limite de tempo. Ao ligar o PC abre só na bandeja (`--bandeja`).
- **Abrir como administrador** pela janela, trocando a cópia aberta.
- Logo do KCode Pulse (ícone de status, atalho e janela).

### Mudou

- **Nome:** "Bateria Logitech" virou **KCode Pulse** (pasta `kcode-pulse`, pacote `kcode_pulse`). As configurações
  antigas são trazidas automaticamente.
- **Ícones da bandeja no estilo do Halo Battery:** anel de bateria em volta do desenho do aparelho (ícones Lucide
  desenhados para cada tamanho). A porcentagem fica na dica do mouse, ou no anel com `icon_style = "porcentagem"`.
- Clique no ícone abre a janela (antes atualizava a bateria; continua no menu).
- Abrir o `iniciar.pyw` com o app aberto troca a cópia antiga pela nova, inclusive entre cópia normal e de
  administrador.

### Corrigido

- O G HUB recusava a conexão (erro 403) porque o cabeçalho `Origin` ia duplicado.
- Periférico desligado ou dormindo (o G HUB responde `NO_SUCH_PATH`) agora aparece como desligado.

## [v0.1.0] — 2026-12-04 — Primeira versão (Bateria Logitech)

### Adicionado

- Um ícone por aparelho na bandeja (teclado, mouse e fone), com o desenho do aparelho e a porcentagem.
- Leitura pelo G HUB (`ws://localhost:9010`), com reconexão automática.
- Avisos do Windows de bateria baixa e de carga completa; menu; `config.json`; log.
- Testes, Ruff, Docker e GitHub Actions.
