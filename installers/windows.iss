#ifndef HarnessVersion
  #error HarnessVersion must match the release wheel
#endif

[Setup]
AppId=net.codex-harness.setup
AppName=Codex Harness Setup
AppVersion={#HarnessVersion}
AppPublisher=Roman Tatarinov
AppPublisherURL=https://codex-harness.net/
PrivilegesRequired=lowest
CreateAppDir=no
Uninstallable=no
DisableDirPage=yes
DisableProgramGroupPage=yes
OutputBaseFilename=codex-harness-{#HarnessVersion}-setup
Compression=lzma2
SolidCompression=yes
SetupMutex=CodexHarnessDesktopSetup
WizardStyle=modern

[Files]
Source: "setup.pyz"; DestDir: "{tmp}"; Flags: dontcopy
Source: "wsl-setup.ps1"; DestDir: "{tmp}"; Flags: dontcopy

[Code]
var
  PlatformPage: TInputOptionWizardPage;
  WslPage: TInputQueryWizardPage;
  PythonPage: TInputFileWizardPage;
  OptionsPage: TInputOptionWizardPage;
  PortPage: TInputQueryWizardPage;
  PythonExecutable: String;
  PythonPrefix: String;
  PreviewText: String;
  PreviewReady: Boolean;

function SupportedPython(Executable, Prefix: String): Boolean;
var
  Status: Integer;
begin
  if Executable = '' then begin
    Result := False;
    exit;
  end;
  Result := Exec(Executable, Prefix + '-I -c "import sys; raise SystemExit(0 if sys.version_info >= (3,12) else 1)"', '', SW_HIDE, ewWaitUntilTerminated, Status) and (Status = 0);
end;

function FindPython(): Boolean;
begin
  if PlatformPage.Values[1] then begin
    PythonExecutable := ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe');
    Result := FileExists(PythonExecutable);
    exit;
  end;
  PythonPrefix := '';
  PythonExecutable := PythonPage.Values[0];
  if PythonExecutable <> '' then begin
    Result := SupportedPython(PythonExecutable, '');
    exit;
  end;
  PythonExecutable := FileSearch('python.exe', GetEnv('PATH'));
  if Pos('\WindowsApps\', PythonExecutable) > 0 then
    PythonExecutable := '';
  if SupportedPython(PythonExecutable, '') then begin
    Result := True;
    exit;
  end;
  PythonExecutable := FileSearch('py.exe', GetEnv('PATH'));
  PythonPrefix := '-3 ';
  Result := SupportedPython(PythonExecutable, PythonPrefix);
end;

function Arguments(Preview: Boolean): String;
begin
  if PlatformPage.Values[1] then begin
    Result := '-NoProfile -NonInteractive -ExecutionPolicy Bypass -File ' + AddQuotes(ExpandConstant('{tmp}\wsl-setup.ps1')) + ' -Payload ' + AddQuotes(ExpandConstant('{tmp}\setup.pyz')) + ' -Plan ' + AddQuotes(ExpandConstant('{tmp}\harness-install-plan.json'));
    if WslPage.Values[0] <> '' then
      Result := Result + ' -Distribution ' + AddQuotes(WslPage.Values[0]);
    if WslPage.Values[1] <> '' then
      Result := Result + ' -Python ' + AddQuotes(WslPage.Values[1]);
    if OptionsPage.Values[0] then Result := Result + ' -Frontend';
    if PortPage.Values[0] <> '' then Result := Result + ' -Port ' + PortPage.Values[0];
    if Preview then Result := Result + ' -Preview';
    exit;
  end;
  Result := PythonPrefix + '-I ' + AddQuotes(ExpandConstant('{tmp}\setup.pyz'));
  if PythonPage.Values[0] <> '' then
    Result := Result + ' --python ' + AddQuotes(PythonPage.Values[0]);
  if OptionsPage.Values[0] then
    Result := Result + ' --frontend-tools';
  if PortPage.Values[0] <> '' then
    Result := Result + ' --port ' + PortPage.Values[0];
  if Preview then
    Result := Result + ' --preview --plan-output ' + AddQuotes(ExpandConstant('{tmp}\harness-install-plan.json'))
  else
    Result := Result + ' --yes --approve-plan ' + AddQuotes(ExpandConstant('{tmp}\harness-install-plan.json'));
end;

function PreparePreview(): Boolean;
var
  Status: Integer;
  Plan: AnsiString;
begin
  Result := False;
  if not FindPython() then begin
    SuppressibleMsgBox('Select an existing Python 3.12 or newer. Python and Node.js are not installed automatically.', mbError, MB_OK, IDOK);
    exit;
  end;
  ExtractTemporaryFile('setup.pyz');
  ExtractTemporaryFile('wsl-setup.ps1');
  if not Exec(PythonExecutable, Arguments(True), '', SW_HIDE, ewWaitUntilTerminated, Status) or (Status <> 0) then begin
    SuppressibleMsgBox('The update preview failed. Verify the selected Python environment. No update was applied.', mbError, MB_OK, IDOK);
    exit;
  end;
  if not LoadStringFromFile(ExpandConstant('{tmp}\harness-install-plan.json'), Plan) then begin
    SuppressibleMsgBox('The installer did not produce its update plan. No update was applied.', mbError, MB_OK, IDOK);
    exit;
  end;
  PreviewText := UTF8Decode(Plan);
  PreviewReady := True;
  Result := True;
end;

procedure InitializeWizard();
begin
  PlatformPage := CreateInputOptionPage(wpWelcome, 'Harness environment', 'Where are Codex and Harness installed?', 'Choose WSL when Codex runs inside Linux and the PWA runs in your Windows browser.', True, False);
  PlatformPage.Add('Windows');
  PlatformPage.Add('Windows Subsystem for Linux (WSL)');
  PlatformPage.Values[0] := ExpandConstant('{param:WSL|0}') <> '1';
  PlatformPage.Values[1] := not PlatformPage.Values[0];
  PythonPage := CreateInputFilePage(PlatformPage.ID, 'Existing Python environment', 'Select Python or leave blank for automatic discovery.', 'Harness updates the detected installation. It will not modify an OS-managed Python environment.');
  PythonPage.Add('Python interpreter (optional):', 'Python executable|python.exe', '.exe');
  PythonPage.Values[0] := ExpandConstant('{param:PYTHON|}');
  WslPage := CreateInputQueryPage(PythonPage.ID, 'WSL environment', 'Use the distribution where Codex is installed.', 'Leave blank for the default distribution and python3. Existing hook registrations select the Harness environment to update. Windows interoperability must be enabled.');
  WslPage.Add('Distribution (optional):', False);
  WslPage.Add('Linux Python interpreter (optional):', False);
  WslPage.Values[0] := ExpandConstant('{param:DISTRO|}');
  WslPage.Values[1] := ExpandConstant('{param:WSLPYTHON|}');
  OptionsPage := CreateInputOptionPage(WslPage.ID, 'Shared frontend tools', 'Frontend tool downloads require approval.', 'Downloads upstream npm packages under their own licenses, including Sonar Source-Available terms. Existing Node.js and npm are required. Project dependencies remain unchanged.', False, False);
  OptionsPage.Add('Install or update the shared ESLint, SonarJS, Prettier, TypeScript and Vue tools');
  OptionsPage.Values[0] := ExpandConstant('{param:FRONTEND|0}') = '1';
  PortPage := CreateInputQueryPage(OptionsPage.ID, 'Existing PWA origin', 'Preserve the original port.', 'Leave blank to use the registered port. Change only when the old PWA used a different port; no new browser shortcut is created.');
  PortPage.Add('Port (optional):', False);
  PortPage.Values[0] := ExpandConstant('{param:PORT|}');
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := ((PageID = PythonPage.ID) and PlatformPage.Values[1]) or ((PageID = WslPage.ID) and not PlatformPage.Values[1]);
end;

function NextButtonClick(CurPageID: Integer): Boolean;
var
  Port: Integer;
begin
  Result := True;
  if CurPageID = PortPage.ID then begin
    Port := StrToIntDef(PortPage.Values[0], 0);
    if (PortPage.Values[0] <> '') and ((Port < 1) or (Port > 65535)) then begin
      SuppressibleMsgBox('Port must be between 1 and 65535.', mbError, MB_OK, IDOK);
      Result := False;
      exit;
    end;
    Result := PreparePreview();
  end;
end;

function UpdateReadyMemo(Space, NewLine, MemoUserInfoInfo, MemoDirInfo, MemoTypeInfo, MemoComponentsInfo, MemoGroupInfo, MemoTasksInfo: String): String;
begin
  Result := PreviewText;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  if not PreviewReady and not PreparePreview() then
    Result := 'The desktop update preview could not be verified.';
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Status: Integer;
begin
  if CurStep = ssPostInstall then begin
    WizardForm.StatusLabel.Caption := 'Updating Harness and verifying PWA activation...';
    if not Exec(PythonExecutable, Arguments(False), '', SW_SHOW, ewWaitUntilTerminated, Status) or (Status <> 0) then
      RaiseException('The desktop update did not complete successfully. Do not treat this installation as ready. Review the updater output.');
  end;
end;
