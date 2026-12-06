; TelaDrop — instalador do Windows (Inno Setup 6.5+). Compilado pelo GitHub Actions.
; Espera: dist\TelaDrop (PyInstaller), build\vlc (libVLC) e build\MicrosoftEdgeWebview2Setup.exe.
#ifndef AppVersion
  #define AppVersion "0.0.0-dev"
#endif

[Setup]
AppId={{6F3D2C1E-8B4A-4E7C-9A51-7D2E0C4B9F13}
AppName=TelaDrop
AppVersion={#AppVersion}
AppVerName=TelaDrop {#AppVersion}
AppPublisher=TelaDrop
AppComments=Arraste. Solte. Assista no PC.
DefaultDirName={autopf}\TelaDrop
DisableProgramGroupPage=yes
DisableWelcomePage=no
DisableReadyPage=no
OutputDir=..\dist
OutputBaseFilename=TelaDrop-Setup-{#AppVersion}
SetupIconFile=..\brand\teladrop.ico
UninstallDisplayIcon={app}\TelaDrop.exe
UninstallDisplayName=TelaDrop
WizardStyle=modern dark includetitlebar hidebevels
WizardImageFile=wizard-202.bmp,wizard-404.bmp
WizardSmallImageFile=small-58.png,small-116.png,small-159.png
WizardSizePercent=110
Compression=lzma2/ultra64
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
; Administrador só para instalar em Arquivos de Programas e liberar o firewall da rede local.
PrivilegesRequired=admin
CloseApplications=force
CloseApplicationsFilter=TelaDrop.exe
RestartApplications=no

[Languages]
Name: "pt"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Messages]
WelcomeLabel1=Bem-vindo ao TelaDrop
WelcomeLabel2=Mande vídeos do celular para qualquer tela do seu PC com um gesto: arraste a bolha e solte.%n%nEste assistente vai instalar o TelaDrop {#AppVersion}. Feche outros programas de vídeo antes de continuar.
SelectDirLabel3=O TelaDrop será instalado nesta pasta.
SelectTasksLabel2=Escolha como o TelaDrop deve funcionar neste PC.
ReadyLabel1=Tudo pronto para instalar o TelaDrop.
FinishedHeadingLabel=O TelaDrop está pronto
FinishedLabelNoIcons=Abra o TelaDrop, instale o app no celular pelo QR Code que aparece na tela e arraste seu primeiro vídeo.
FinishedLabel=Abra o TelaDrop, instale o app no celular pelo QR Code que aparece na tela e arraste seu primeiro vídeo.
ClickFinish=Clique em Concluir para fechar o assistente.

[CustomMessages]
StepOf=Etapa %1 de 5
StepNames=Boas-vindas|Local|Opções|Confirmar|Instalação
WebView2=Instalando o componente de vídeo da Microsoft (WebView2)…
Firewall=Liberando o TelaDrop na rede local…

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na área de trabalho"; GroupDescription: "Atalhos:"
Name: "startup"; Description: "Iniciar o TelaDrop junto com o Windows (recomendado: o celular encontra o PC na hora)"; GroupDescription: "Funcionamento:"
Name: "firewall"; Description: "Permitir que o celular encontre este PC na rede Wi-Fi (recomendado)"; GroupDescription: "Funcionamento:"

[Files]
Source: "..\dist\TelaDrop\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\build\vlc\*"; DestDir: "{app}\vlc"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\build\MicrosoftEdgeWebview2Setup.exe"; DestDir: "{tmp}"; Flags: deleteafterinstall; Check: NeedsWebView2

[Icons]
Name: "{autoprograms}\TelaDrop"; Filename: "{app}\TelaDrop.exe"; Comment: "Arraste. Solte. Assista no PC."
Name: "{autodesktop}\TelaDrop"; Filename: "{app}\TelaDrop.exe"; Tasks: desktopicon

[Registry]
; Mesmo formato que o app grava em Preferências > Iniciar com o Windows.
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "TelaDrop"; ValueData: """{app}\TelaDrop.exe"""; Flags: uninsdeletevalue; Tasks: startup

[Run]
Filename: "{tmp}\MicrosoftEdgeWebview2Setup.exe"; Parameters: "/silent /install"; StatusMsg: "{cm:WebView2}"; Flags: waituntilterminated; Check: NeedsWebView2
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""TelaDrop"""; Flags: runhidden; Tasks: firewall
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall add rule name=""TelaDrop"" dir=in action=allow program=""{app}\TelaDrop.exe"" enable=yes profile=private,domain"; StatusMsg: "{cm:Firewall}"; Flags: runhidden; Tasks: firewall
Filename: "{app}\TelaDrop.exe"; Description: "Abrir o TelaDrop agora"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/f /im TelaDrop.exe"; Flags: runhidden; RunOnceId: "StopApp"
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""TelaDrop"""; Flags: runhidden; RunOnceId: "Firewall"

[Code]
const
  WebView2Key = 'SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}';
  WebView2UserKey = 'Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}';

var
  StepLabel: TNewStaticText;

function NeedsWebView2: Boolean;
var
  Version: String;
begin
  Result := not ((RegQueryStringValue(HKLM, WebView2Key, 'pv', Version) or RegQueryStringValue(HKCU, WebView2UserKey, 'pv', Version))
    and (Version <> '') and (Version <> '0.0.0.0'));
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Code: Integer;
begin
  // The tray app keeps running after its window closes; stop it so files can be replaced.
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/f /im TelaDrop.exe', '', SW_HIDE, ewWaitUntilTerminated, Code);
  Result := '';
end;

procedure InitializeWizard;
begin
  StepLabel := TNewStaticText.Create(WizardForm);
  StepLabel.Parent := WizardForm;
  StepLabel.Left := ScaleX(20);
  StepLabel.Top := WizardForm.NextButton.Top + ScaleY(4);
  StepLabel.Font.Style := [fsBold];
  StepLabel.Font.Color := $4D5CFF; { coral #FF5C4D em BGR }
end;

procedure CurPageChanged(CurPageID: Integer);
var
  Step: Integer;
  Names: String;
  I: Integer;
begin
  case CurPageID of
    wpWelcome: Step := 1;
    wpSelectDir: Step := 2;
    wpSelectTasks: Step := 3;
    wpReady: Step := 4;
    wpInstalling: Step := 5;
  else
    Step := 0;
  end;
  StepLabel.Visible := Step > 0;
  if Step > 0 then
  begin
    Names := CustomMessage('StepNames');
    for I := 2 to Step do
      Delete(Names, 1, Pos('|', Names));
    if Pos('|', Names) > 0 then
      Names := Copy(Names, 1, Pos('|', Names) - 1);
    StepLabel.Caption := FmtMessage(CustomMessage('StepOf'), [IntToStr(Step)]) + '  ·  ' + Names;
  end;
end;
