
#ifndef Version
#define Version "1.0.0"
#endif
[Setup]
AppId={{0A76F547-A754-4D44-AF06-BF5D2141642A}
AppName=TWENTY: Vice Edition
AppVersion={#Version}
DefaultDirName={localappdata}\Programs\TWENTY-Vice
DefaultGroupName=TWENTY Vice Edition
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist\release
OutputBaseFilename=TWENTY-Vice-Setup-{#Version}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\TWENTY-Vice.exe

[Files]
Source: "..\dist\TWENTY-Vice\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\TWENTY Vice Edition"; Filename: "{app}\TWENTY-Vice.exe"; WorkingDir: "{app}"
Name: "{userdesktop}\TWENTY Vice Edition"; Filename: "{app}\TWENTY-Vice.exe"; WorkingDir: "{app}"

[Run]
Filename: "{app}\TWENTY-Vice.exe"; Description: "Open TWENTY: Vice Edition"; Flags: nowait postinstall skipifsilent

[Code]
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  ExitCode: Integer;
begin
  if (CurUninstallStep = usUninstall) and not UninstallSilent() then
    Exec(ExpandConstant('{app}\TWENTY-Vice.exe'), '--remove-data',
         ExpandConstant('{app}'), SW_HIDE, ewWaitUntilTerminated, ExitCode);
end;
