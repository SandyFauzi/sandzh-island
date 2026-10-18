#ifndef AppVersion
  #define AppVersion "0.1.0"
#endif
#ifndef PackageDir
  #define PackageDir ".dist\SandzhIsland"
#endif
#ifndef ReleaseDir
  #define ReleaseDir ".release"
#endif

[Setup]
AppId={{5FBEB634-5EF4-49E6-A404-2638497698B3}
AppName=Sandzh Island
AppVersion={#AppVersion}
AppPublisher=SandyFauzi
AppPublisherURL=https://github.com/SandyFauzi
AppSupportURL=https://github.com/SandyFauzi/sandzh-island/issues
AppUpdatesURL=https://github.com/SandyFauzi/sandzh-island/releases
DefaultDirName={localappdata}\Programs\Sandzh Island
DefaultGroupName=Sandzh Island
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.19045
LicenseFile=LICENSE
SetupIconFile=app.ico
UninstallDisplayIcon={app}\SandzhIsland.exe
OutputDir={#ReleaseDir}
OutputBaseFilename=Sandzh-Island-{#AppVersion}-windows-x64-setup
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern
DisableProgramGroupPage=yes
AllowNoIcons=yes
CloseApplications=yes
RestartApplications=no
UninstallDisplayName=Sandzh Island
VersionInfoVersion={#AppVersion}.0

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"; Flags: unchecked

[Files]
Source: "{#PackageDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Sandzh Island"; Filename: "{app}\SandzhIsland.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\Sandzh Island"; Filename: "{app}\SandzhIsland.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\SandzhIsland.exe"; Description: "Launch Sandzh Island"; Flags: nowait postinstall skipifsilent

[Code]
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Command: String;
begin
  if CurUninstallStep = usUninstall then
    if RegQueryStringValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'SandIsland', Command) then
      if Pos(Lowercase(ExpandConstant('{app}\SandzhIsland.exe')), Lowercase(Command)) > 0 then
        RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'SandIsland');
end;
