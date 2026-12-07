; Instalador do KCode Pulse (Inno Setup 6).  iscc packaging\installer.iss
; Instala para o usuário (sem administrador) em %LOCALAPPDATA%\Programs\KCode Pulse.

#ifndef AppVersion
  #define AppVersion "0.7.0"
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

[Code]
{ O KCode Pulse costuma estar aberto como administrador. Um instalador normal não consegue fechá-lo (o Windows
  não deixa um processo comum fechar um de administrador), e a troca dos arquivos falhava com "Acesso negado".
  Por isso o instalador pede para o próprio app fechar, pelo mesmo evento que uma cópia nova usa
  ("Local\KCodePulse.Quit", criado com permissão para qualquer usuário sinalizar), e espera o mutex sumir. }

const
  EVENT_MODIFY_STATE = $0002;
  SYNCHRONIZE = $00100000;
  ERROR_ACCESS_DENIED = 5;
  APP_MUTEX = 'Local\KCodePulse';
  APP_QUIT_EVENT = 'Local\KCodePulse.Quit';

function OpenEvent(dwDesiredAccess: DWORD; bInheritHandle: BOOL; lpName: String): THandle;
  external 'OpenEventW@kernel32.dll stdcall';
function SetEvent(hEvent: THandle): BOOL;
  external 'SetEvent@kernel32.dll stdcall';
function OpenMutex(dwDesiredAccess: DWORD; bInheritHandle: BOOL; lpName: String): THandle;
  external 'OpenMutexW@kernel32.dll stdcall';
function CloseHandle(hObject: THandle): BOOL;
  external 'CloseHandle@kernel32.dll stdcall';

function KCodePulseRunning: Boolean;
var
  H: THandle;
begin
  H := OpenMutex(SYNCHRONIZE, False, APP_MUTEX);
  if H <> 0 then
  begin
    CloseHandle(H);
    Result := True;
  end
  else
    Result := DLLGetLastError = ERROR_ACCESS_DENIED; { existe, mas sem acesso: também está aberto }
end;

{ Pede para o app fechar e espera até 15 s. Devolve True se ele fechou (ou já estava fechado). }
function CloseKCodePulse: Boolean;
var
  H: THandle;
  I: Integer;
begin
  Result := True;
  if not KCodePulseRunning then
    Exit;
  Log('KCode Pulse aberto: pedindo para fechar');
  H := OpenEvent(EVENT_MODIFY_STATE, False, APP_QUIT_EVENT);
  if H <> 0 then
  begin
    SetEvent(H);
    CloseHandle(H);
  end;
  for I := 1 to 60 do
  begin
    if not KCodePulseRunning then
      Break;
    Sleep(250);
  end;
  Result := not KCodePulseRunning;
  if Result then
    Sleep(1500); { o mutex some um pouco antes do processo terminar de soltar os arquivos }
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  if not CloseKCodePulse then
    Result := 'O KCode Pulse ainda está aberto. Feche-o (botão direito no ícone perto do relógio → Sair) ' +
      'e clique em Voltar e depois em Instalar.';
end;

function InitializeUninstall: Boolean;
begin
  Result := True;
  if not CloseKCodePulse then
  begin
    MsgBox('O KCode Pulse ainda está aberto. Feche-o (botão direito no ícone perto do relógio → Sair) e ' +
      'rode a desinstalação de novo.', mbError, MB_OK);
    Result := False;
  end;
end;
