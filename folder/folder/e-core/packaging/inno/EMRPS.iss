#define AppName "EMRPS"
#define AppVersion "0.1.0-beta.1"
#define AppExeName "EMRPS.exe"

[Setup]
AppId={{32AB84B7-C038-4A96-9D1F-EC789E7D2B53}
AppName={#AppName}
AppVersion={#AppVersion}
DefaultDirName={autopf}\EMRPS
DefaultGroupName=EMRPS
PrivilegesRequired=lowest
ArchitecturesInstallIn64BitMode=x64
OutputDir=..\..\dist\installer
OutputBaseFilename=EMRPS-Setup-{#AppVersion}
SetupIconFile=..\..\assets\EMRPS.ico
UninstallDisplayIcon={app}\{#AppExeName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: unchecked

[Files]
Source: "..\..\dist\EMRPS\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\EMRPS"; Filename: "{app}\{#AppExeName}"; WorkingDir: "{app}"
Name: "{autodesktop}\EMRPS"; Filename: "{app}\{#AppExeName}"; WorkingDir: "{app}"; Tasks: desktopicon
