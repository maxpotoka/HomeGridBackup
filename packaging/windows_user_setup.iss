#ifndef AppVersion
  #define AppVersion "2.99"
#endif

#ifndef OutputBaseFilename
  #define OutputBaseFilename "HomeGridBackup_Setup"
#endif

#ifdef X86
  #define UninstKey 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{6F1B2C3D-4E5F-4A6B-8C7D-9E0F1A2B3C4D}_is1'
#else
  #define UninstKey 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{849CA065-D972-41A1-BA97-1B3858B1CA4B}_is1'
#endif

#ifndef AppDirName
  #define AppDirName "HomeGridBackup"
#endif

[Setup]
#ifdef X86
AppId={{6F1B2C3D-4E5F-4A6B-8C7D-9E0F1A2B3C4D}
#else
AppId={{849CA065-D972-41A1-BA97-1B3858B1CA4B}
#endif
AppName=HomeGrid Backup
AppVersion={#AppVersion}
AppPublisher=HomeGrid
DefaultDirName={localappdata}\Programs\{#AppDirName}
DisableDirPage=no
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
MinVersion=6.1
OutputDir=installer_output
OutputBaseFilename={#OutputBaseFilename}
SetupIconFile=..\icon.ico
UninstallDisplayIcon={app}\HomeGridBackup.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Files]
Source: "installer_payload\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\HomeGrid Backup"; Filename: "{app}\HomeGridBackup.exe"
Name: "{userdesktop}\HomeGrid Backup"; Filename: "{app}\HomeGridBackup.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\HomeGridBackup.exe"; Description: "Launch HomeGrid Backup"; Flags: postinstall nowait skipifsilent

[Code]
var
  ClearOnInstall: Boolean;

function PrevUninstallCmd(): string;
var
  S: string;
begin
  Result := '';
  if RegQueryStringValue(HKCU, '{#UninstKey}', 'UninstallString', S) then
    Result := S
  else if RegQueryStringValue(HKLM, '{#UninstKey}', 'UninstallString', S) then
    Result := S;
end;

function InitializeSetup(): Boolean;
var
  Cmd: string;
  RC: Integer;
begin
  Result := True;
  ClearOnInstall := False;
  Cmd := PrevUninstallCmd();
  if Cmd <> '' then
  begin
    if MsgBox('A previous version of HomeGrid Backup is installed.' + #13#10 +
              'Uninstall it before installing? Settings and logs are kept.',
              mbConfirmation, MB_YESNO) = IDYES then
    begin
      Cmd := RemoveQuotes(Cmd);
      Exec(Cmd, '/SILENT /SUPPRESSMSGBOXES /NORESTART', '', SW_SHOW, ewWaitUntilTerminated, RC);
    end
    else
      ClearOnInstall := True;
  end;
end;

function KeepOnClear(const Name: string): Boolean;
begin
  Result := (CompareText(Name, 'config.json') = 0) or (CompareText(Name, '.env') = 0)
    or (Pos('.log', Name) > 0) or (Pos('.bak', Name) > 0) or (Pos('unins', Name) = 1);
end;

procedure ClearProgramFiles(const Dir: string);
var
  FindRec: TFindRec;
  Path: string;
begin
  if FindFirst(Dir + '\*', FindRec) then
  try
    repeat
      if (FindRec.Name <> '.') and (FindRec.Name <> '..') then
      begin
        Path := Dir + '\' + FindRec.Name;
        if (FindRec.Attributes and FILE_ATTRIBUTE_DIRECTORY) <> 0 then
        begin
          ClearProgramFiles(Path);
          RemoveDir(Path);
        end
        else if not KeepOnClear(FindRec.Name) then
          DeleteFile(Path);
      end;
    until not FindNext(FindRec);
  finally
    FindClose(FindRec);
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if (CurStep = ssInstall) and ClearOnInstall and DirExists(ExpandConstant('{app}')) then
    ClearProgramFiles(ExpandConstant('{app}'));
end;
