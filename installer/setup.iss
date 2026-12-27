#define MyAppName "PyVoyager"
#define MyAppVersion "0.3.0"
#define MyAppNumericVersion "0.3.0.0"
#define MyAppPublisher "HMZSTUDIOS98"
#define MyAppExeName "PyVoyager.exe"
#define MyAppId "{{C9D53D08-5171-4E9F-88AC-9309A8C5931E}"
#ifndef MyAppSourceDir
  #define MyAppSourceDir "..\dist\PyVoyager"
#endif

[Setup]
AppId={#MyAppId}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
VersionInfoVersion={#MyAppNumericVersion}
VersionInfoProductVersion={#MyAppNumericVersion}
VersionInfoDescription=PyVoyager Web Browser Installer
AppPublisher={#MyAppPublisher}
AppPublisherURL=https://github.com/HMZSTUDIOS98
AppSupportURL=https://github.com/HMZSTUDIOS98/PyVoyager/issues
AppUpdatesURL=https://github.com/HMZSTUDIOS98/PyVoyager/releases
VersionInfoCompany={#MyAppPublisher}
DefaultDirName={autopf}\PyVoyager
UsePreviousAppDir=yes
DefaultGroupName={#MyAppName}
OutputDir=..\installer-output
OutputBaseFilename=PyVoyager-Setup-{#MyAppVersion}
SetupIconFile=..\pyvoyager\assets\brand\PyVoyager-Logo.ico
WizardImageFile=..\pyvoyager\assets\installer\InstallerWelcome.png
WizardSmallImageFile=..\pyvoyager\assets\installer\InstallerSmall.png
WizardStyle=modern dynamic
Compression=lzma2
SolidCompression=yes
CloseApplications=yes
RestartApplications=no
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}

[Languages]
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Messages]
turkish.WelcomeLabel1=PyVoyager Kurulum Sihirbazına Hoş Geldiniz
english.WelcomeLabel2=This wizard installs, updates, or repairs PyVoyager. If Cloudflare WARP is not installed, Setup will download and install the latest stable version from Cloudflare.%n%nClick Next to continue.
turkish.WelcomeLabel2=Bu sihirbaz PyVoyager'ı bilgisayarınıza kurar, günceller veya onarır. Cloudflare WARP yüklü değilse en son kararlı sürümü Cloudflare'dan indirip kurar.%n%nDevam etmek için İleri'ye tıklayın.
turkish.FinishedHeadingLabel=PyVoyager kurulumu tamamlandı
turkish.FinishedLabel=PyVoyager kullanıma hazır.

[Types]
Name: "full"; Description: "Tam kurulum"
Name: "compact"; Description: "Temel kurulum"
Name: "custom"; Description: "Özel kurulum"; Flags: iscustom

[Components]
Name: "application"; Description: "PyVoyager uygulaması"; Types: full compact custom; Flags: fixed

[Tasks]
Name: "desktopicon"; Description: "Masaüstü kısayolu oluştur"; Flags: unchecked

[Files]
Source: "{#MyAppSourceDir}\*"; DestDir: "{app}"; Components: application; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\PyVoyager"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\PyVoyager"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Registry]
Root: HKLM; Subkey: "Software\Classes\PyVoyagerURL"; ValueType: string; ValueName: ""; ValueData: "PyVoyager HTML Document"; Flags: uninsdeletekey
Root: HKLM; Subkey: "Software\Classes\PyVoyagerURL"; ValueType: string; ValueName: "URL Protocol"; ValueData: ""
Root: HKLM; Subkey: "Software\Classes\PyVoyagerURL\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExeName}"",0"
Root: HKLM; Subkey: "Software\Classes\PyVoyagerURL\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExeName}"" ""%1"""

Root: HKLM; Subkey: "Software\Clients\StartMenuInternet\PyVoyager"; ValueType: string; ValueName: ""; ValueData: "PyVoyager"; Flags: uninsdeletekey
Root: HKLM; Subkey: "Software\Clients\StartMenuInternet\PyVoyager\Capabilities"; ValueType: string; ValueName: "ApplicationName"; ValueData: "PyVoyager"
Root: HKLM; Subkey: "Software\Clients\StartMenuInternet\PyVoyager\Capabilities"; ValueType: string; ValueName: "ApplicationDescription"; ValueData: "PyVoyager Web Tarayıcısı"
Root: HKLM; Subkey: "Software\Clients\StartMenuInternet\PyVoyager\Capabilities"; ValueType: string; ValueName: "ApplicationIcon"; ValueData: """{app}\{#MyAppExeName}"",0"
Root: HKLM; Subkey: "Software\Clients\StartMenuInternet\PyVoyager\Capabilities\Startmenu"; ValueType: string; ValueName: "StartMenuInternet"; ValueData: "PyVoyager"
Root: HKLM; Subkey: "Software\Clients\StartMenuInternet\PyVoyager\Capabilities\URLAssociations"; ValueType: string; ValueName: "http"; ValueData: "PyVoyagerURL"
Root: HKLM; Subkey: "Software\Clients\StartMenuInternet\PyVoyager\Capabilities\URLAssociations"; ValueType: string; ValueName: "https"; ValueData: "PyVoyagerURL"
Root: HKLM; Subkey: "Software\Clients\StartMenuInternet\PyVoyager\Capabilities\FileAssociations"; ValueType: string; ValueName: ".html"; ValueData: "PyVoyagerURL"
Root: HKLM; Subkey: "Software\Clients\StartMenuInternet\PyVoyager\Capabilities\FileAssociations"; ValueType: string; ValueName: ".htm"; ValueData: "PyVoyagerURL"
Root: HKLM; Subkey: "Software\Clients\StartMenuInternet\PyVoyager\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExeName}"",0"
Root: HKLM; Subkey: "Software\Clients\StartMenuInternet\PyVoyager\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExeName}"""
Root: HKLM; Subkey: "Software\RegisteredApplications"; ValueType: string; ValueName: "PyVoyager"; ValueData: "Software\Clients\StartMenuInternet\PyVoyager\Capabilities"; Flags: uninsdeletevalue

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "PyVoyager'ı başlat"; Flags: nowait postinstall skipifsilent
Filename: "{app}\{#MyAppExeName}"; Flags: nowait; Check: IsAutoUpdateMode

[Code]
var
  MaintPage: TWizardPage;
  MaintInfoLbl: TNewStaticText;
  RadioUpdate: TNewRadioButton;
  RadioRepair: TNewRadioButton;
  RadioUninstall: TNewRadioButton;
  ExistingFound: Boolean;
  CanUpdate: Boolean;
  AutoUpdateMode: Boolean;
  InstalledVer: String;
  InstalledDir: String;
  UninstallCmd: String;
  WarpDownloadPage: TDownloadWizardPage;

function UninstallKeyPath(): String;
begin
  Result := 'SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\{#MyAppId}_is1';
end;

function IsAutoUpdateMode(): Boolean;
begin
  Result := ExpandConstant('{param:PVUPDATE|0}') = '1';
end;

procedure DetectExistingInstallation();
var
  CurrentVersion, PreviousVersion: Int64;
begin
  ExistingFound := RegKeyExists(HKLM, UninstallKeyPath());
  InstalledVer := '';
  InstalledDir := '';
  UninstallCmd := '';
  CanUpdate := False;

  if ExistingFound then
  begin
    RegQueryStringValue(HKLM, UninstallKeyPath(), 'DisplayVersion', InstalledVer);
    RegQueryStringValue(HKLM, UninstallKeyPath(), 'InstallLocation', InstalledDir);
    RegQueryStringValue(HKLM, UninstallKeyPath(), 'UninstallString', UninstallCmd);

    if (InstalledVer <> '') and
       StrToVersion('{#MyAppNumericVersion}', CurrentVersion) and
       StrToVersion(InstalledVer, PreviousVersion) then
      CanUpdate := CurrentVersion > PreviousVersion
    else
      CanUpdate := InstalledVer <> '{#MyAppVersion}';
  end;
end;

procedure InitializeWizard();
var
  TopY: Integer;
begin
  DetectExistingInstallation();
  AutoUpdateMode := ExpandConstant('{param:PVUPDATE|0}') = '1';
  WarpDownloadPage := CreateDownloadPage(
    'Cloudflare WARP',
    'WARP bulunamadı. Cloudflare''dan en son kararlı sürüm indiriliyor.',
    nil
  );

  MaintPage := CreateCustomPage(
    wpWelcome,
    'Mevcut Kurulum Algılandı — İşlem Seçin',
    'PyVoyager zaten kurulu. Nasıl devam etmek istersiniz?'
  );

  MaintInfoLbl := TNewStaticText.Create(MaintPage);
  MaintInfoLbl.Parent := MaintPage.Surface;
  MaintInfoLbl.Left := 0;
  MaintInfoLbl.Top := 0;
  MaintInfoLbl.Width := MaintPage.SurfaceWidth;
  MaintInfoLbl.Height := ScaleY(48);
  MaintInfoLbl.WordWrap := True;
  MaintInfoLbl.Caption :=
    'Kurulu sürüm: ' + InstalledVer + #13#10 +
    'Paket sürümü: {#MyAppVersion}' + #13#10 +
    'Kurulum klasörü: ' + InstalledDir;

  TopY := ScaleY(62);
  RadioUpdate := TNewRadioButton.Create(MaintPage);
  RadioUpdate.Parent := MaintPage.Surface;
  RadioUpdate.Left := 0;
  RadioUpdate.Top := TopY;
  RadioUpdate.Width := MaintPage.SurfaceWidth;
  RadioUpdate.Enabled := CanUpdate;
  RadioUpdate.Checked := CanUpdate;
  if CanUpdate then
    RadioUpdate.Caption := '1) Güncelle — PyVoyager''ı {#MyAppVersion} sürümüne yükselt (Önerilen)'
  else
    RadioUpdate.Caption := '1) Güncelle — Daha yeni sürüm bulunmuyor';

  RadioRepair := TNewRadioButton.Create(MaintPage);
  RadioRepair.Parent := MaintPage.Surface;
  RadioRepair.Left := 0;
  RadioRepair.Top := TopY + ScaleY(36);
  RadioRepair.Width := MaintPage.SurfaceWidth;
  RadioRepair.Caption := '2) Onar — Uygulama ve DLL dosyalarını yeniden yükle';
  RadioRepair.Checked := not CanUpdate;

  RadioUninstall := TNewRadioButton.Create(MaintPage);
  RadioUninstall.Parent := MaintPage.Surface;
  RadioUninstall.Left := 0;
  RadioUninstall.Top := TopY + ScaleY(72);
  RadioUninstall.Width := MaintPage.SurfaceWidth;
  RadioUninstall.Caption := '3) Kaldır — PyVoyager''ı bilgisayardan kaldır';
end;

function WarpInstalled(): Boolean;
begin
  Result :=
    FileExists(ExpandConstant('{autopf}\Cloudflare\Cloudflare WARP\Cloudflare WARP.exe')) or
    FileExists(ExpandConstant('{autopf32}\Cloudflare\Cloudflare WARP\Cloudflare WARP.exe')) or
    FileExists(ExpandConstant('{autopf}\Cloudflare\Cloudflare WARP\Cloudflare One Client.exe')) or
    FileExists(ExpandConstant('{autopf32}\Cloudflare\Cloudflare WARP\Cloudflare One Client.exe'));
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  WarpMsi, ErrorMessage: String;
  ResultCode: Integer;
begin
  Result := '';
  if WarpInstalled() then
    Exit;

  WarpMsi := ExpandConstant('{tmp}\Cloudflare_WARP_latest.msi');
  try
    WarpDownloadPage.Clear;
    WarpDownloadPage.Add(
      'https://downloads.cloudflareclient.com/v1/download/windows/ga',
      'Cloudflare_WARP_latest.msi',
      ''
    );
    WarpDownloadPage.Show;
    try
      WarpDownloadPage.Download;
    finally
      WarpDownloadPage.Hide;
    end;
  except
    Result := 'Cloudflare WARP indirilemedi. İnternet bağlantınızı kontrol edip kurulumu yeniden deneyin.';
    Exit;
  end;

  if not FileExists(WarpMsi) then
  begin
    Result := 'Cloudflare WARP kurulum dosyası indirilmedi.';
    Exit;
  end;

  if not Exec(
    ExpandConstant('{sys}\msiexec.exe'),
    '/i "' + WarpMsi + '" /qn /norestart',
    '',
    SW_HIDE,
    ewWaitUntilTerminated,
    ResultCode
  ) then
  begin
    Result := 'Cloudflare WARP kurulum aracı başlatılamadı.';
    Exit;
  end;

  if (ResultCode <> 0) and (ResultCode <> 3010) then
  begin
    ErrorMessage := 'Cloudflare WARP kurulumu başarısız oldu. MSI hata kodu: ' + IntToStr(ResultCode);
    Result := ErrorMessage;
  end;
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := False;
  if (PageID = MaintPage.ID) and not ExistingFound then
    Result := True;

  if (PageID = MaintPage.ID) and AutoUpdateMode and ExistingFound and CanUpdate then
    Result := True;

  if ExistingFound and (RadioUpdate.Checked or RadioRepair.Checked) then
  begin
    if (PageID = wpWelcome) or
       (PageID = wpLicense) or
       (PageID = wpInfoBefore) or
       (PageID = wpUserInfo) or
       (PageID = wpSelectDir) or
       (PageID = wpSelectComponents) or
       (PageID = wpSelectProgramGroup) or
       (PageID = wpSelectTasks) or
       (PageID = wpReady) then
      Result := True;
  end;
end;

function NextButtonClick(CurPageID: Integer): Boolean;
var
  ExePath: String;
  ResultCode: Integer;
begin
  Result := True;
  if (CurPageID = MaintPage.ID) and ExistingFound and RadioUninstall.Checked then
  begin
    if (UninstallCmd <> '') and
       Exec(RemoveQuotes(UninstallCmd), '', '', SW_SHOW, ewWaitUntilTerminated, ResultCode) then
    begin
      WizardForm.Close;
      Result := False;
      Exit;
    end;
    ExePath := UninstallCmd;
    MsgBox('PyVoyager kaldırma aracı başlatılamadı: ' + ExePath, mbError, MB_OK);
    Result := False;
  end;
end;
