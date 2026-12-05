; Instalador do KCode Pulse (Inno Setup 6).  iscc packaging\installer.iss
; Instala para o usuário (sem administrador) em %LOCALAPPDATA%\Programs\KCode Pulse.

#ifndef AppVersion
  #define AppVersion "0.6.1"
#endif

[Setup]
AppId={{6F1F3C2A-8C1B-4D59-9C0E-4B5C6B1E2A71}
AppName=KCode Pulse
AppVersion={#AppVersion}
AppPublisher=KCode
DefaultDirName={localappdata}\Programs\KCode Pulse
DefaultGroupName=KCode Pulse
DisableProgramGroupPage=yes
; a pasta é sempre a mesma (por usuário, sem administrador): não pergunta onde instalar
DisableDirPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=KCodePulse-{#AppVersion}-setup
SetupIconFile=kcode-pulse.ico
UninstallDisplayIcon={app}\KCode Pulse.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
; atualização pelo próprio app (/SILENT): fecha a cópia aberta antes de trocar os arquivos
CloseApplications=force
RestartApplications=no

[Languages]
Name: "ptbr"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "startup"; Description: "Abrir junto com o Windows"; GroupDescription: "Opções:"
Name: "pawnio"; Description: "Instalar o driver PawnIO (temperatura da CPU, tensões e fans)"; GroupDescription: "Opções:"
Name: "desktopicon"; Description: "Criar atalho na área de trabalho"; GroupDescription: "Opções:"; Flags: unchecked

[Files]
Source: "..\dist\KCode Pulse\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{group}\KCode Pulse"; Filename: "{app}\KCode Pulse.exe"
Name: "{userdesktop}\KCode Pulse"; Filename: "{app}\KCode Pulse.exe"; Tasks: desktopicon

[Run]
; o PawnIO vem do pacote oficial do winget; o próprio instalador dele pede a confirmação do Windows
Filename: "winget"; Parameters: "install --id namazso.PawnIO --exact --source winget --silent --accept-package-agreements --accept-source-agreements"; StatusMsg: "Instalando o PawnIO..."; Flags: runhidden waituntilterminated skipifsilent; Tasks: pawnio
Filename: "{app}\KCode Pulse.exe"; Parameters: "--iniciar-com-windows"; Flags: runhidden waituntilterminated skipifsilent; Tasks: startup
Filename: "{app}\KCode Pulse.exe"; Parameters: "--nao-iniciar-com-windows"; Flags: runhidden waituntilterminated skipifsilent; Tasks: not startup
Filename: "{app}\KCode Pulse.exe"; Description: "Abrir o KCode Pulse"; Flags: nowait postinstall skipifsilent
; depois de uma atualização pelo app (silenciosa), abre de novo só na bandeja
Filename: "{app}\KCode Pulse.exe"; Parameters: "--bandeja"; Flags: nowait skipifnotsilent

[UninstallRun]
Filename: "{app}\KCode Pulse.exe"; Parameters: "--nao-iniciar-com-windows"; Flags: runhidden waituntilterminated; RunOnceId: "startup"

[UninstallDelete]
Type: filesandordirs; Name: "{localappdata}\KCodePulse\webview"
