; Instalador de DuckTape. build.ps1 pasa la versión con /DAppVersion=x.y.z

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{6E4D3996-2BA6-4CED-A0FD-6D6465FBA6A3}
AppName=DuckTape
AppVersion={#AppVersion}
AppVerName=DuckTape {#AppVersion}
AppPublisher=ducktectif
AppPublisherURL=https://github.com/patotective43-glitch/ducktape
AppSupportURL=https://github.com/patotective43-glitch/ducktape/issues
VersionInfoCompany=ducktectif
VersionInfoCopyright=ducktectif
VersionInfoVersion={#AppVersion}
; Sin permisos de administrador: se instala solo para su usuario.
PrivilegesRequired=lowest
DefaultDirName={localappdata}\Programs\DuckTape
DisableProgramGroupPage=yes
DisableDirPage=yes
DisableReadyPage=yes
DisableWelcomePage=no
CloseApplications=force
RestartApplications=no
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\DuckTape.exe
UninstallDisplayName=DuckTape
OutputDir=..\dist
OutputBaseFilename=DuckTape-{#AppVersion}-Setup
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "Crear un acceso directo en el escritorio"; Flags: checkedonce

[Files]
Source: "..\dist\DuckTape\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[InstallDelete]
; Quita archivos de la versión anterior que ya no existan en la nueva.
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
Name: "{autoprograms}\DuckTape"; Filename: "{app}\DuckTape.exe"
Name: "{autodesktop}\DuckTape"; Filename: "{app}\DuckTape.exe"; Tasks: desktopicon

[Run]
; Sin skipifsilent: tras una actualización silenciosa la app se vuelve a abrir sola.
Filename: "{app}\DuckTape.exe"; Description: "Abrir DuckTape"; Flags: nowait postinstall

[UninstallDelete]
; Componentes descargados (yt-dlp, ffmpeg, deno), ajustes y registro.
Type: filesandordirs; Name: "{localappdata}\DuckTape"
