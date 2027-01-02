; Inno Setup 6 installer script for Fotoalbum (onedir PyInstaller bundle).
; Compile after running:
;   .\.venv\Scripts\python.exe scripts\build_exe.py --mode onedir
; Override version if needed:
;   iscc /DAppVersion=2.15.2 packaging\fotoalbum.iss

#ifndef AppVersion
  #define AppVersion "2.15.2"
#endif

#define AppName "Fotoalbum"
#define AppPublisher "Thomas Engleder"
#define AppURL "https://github.com/tengleder/Fotoalbum"
#define AppExeName "Fotoalbum.exe"

[Setup]
AppId={{7B2E7A2D-5C8C-4D9A-9D8C-6B2F7E9A1D4C}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
AppPublisherURL={#AppURL}
AppSupportURL={#AppURL}
AppUpdatesURL={#AppURL}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
LicenseFile=..\LICENSE
OutputDir=..\dist\installer
OutputBaseFilename=Fotoalbum-{#AppVersion}-Setup
SetupIconFile=..\assets\fotoalbum.ico
UninstallDisplayIcon={app}\{#AppExeName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog

[Languages]
Name: "german"; MessagesFile: "compiler:Languages\German.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\dist\Fotoalbum\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExeName}"
Name: "{group}\{cm:UninstallProgram,{#AppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(AppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent
