[Setup]
AppId={{74B14EF3-AB8F-487B-8115-27F66CE99EB0}
AppName=PDF Signer
AppVersion={#AppVersion}
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=
DefaultDirName={autopf}\PDF Signer
DisableProgramGroupPage=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
ChangesAssociations=yes
SetupIconFile=pdf-signer.ico
UninstallDisplayIcon={app}\pdf-signer.exe
Compression=lzma2
SolidCompression=yes
OutputDir=.
OutputBaseFilename=PDF-Signer-{#AppVersion}-windows-x64-setup

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "ru"; MessagesFile: "compiler:Languages\Russian.isl"

[CustomMessages]
en.DesktopIcon=Create a desktop shortcut
ru.DesktopIcon=Создать ярлык на рабочем столе
en.LaunchApp=Launch PDF Signer
ru.LaunchApp=Запустить PDF Signer

[Tasks]
Name: "desktopicon"; Description: "{cm:DesktopIcon}"; Flags: unchecked

[Icons]
Name: "{autoprograms}\PDF Signer"; Filename: "{app}\pdf-signer.exe"
Name: "{autodesktop}\PDF Signer"; Filename: "{app}\pdf-signer.exe"; Tasks: desktopicon

[Files]
Source: "dist\pdf-signer\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Run]
Filename: "{app}\pdf-signer.exe"; Description: "{cm:LaunchApp}"; Flags: nowait postinstall skipifsilent

[Registry]
#include "associations.iss"
