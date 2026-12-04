#define MyAppName "PyVoyager"
#define MyAppVersion "0.1.0-alpha.1"
#define MyAppPublisher "PyVoyager"
#define MyAppExeName "PyVoyager.exe"
#define MyAppId "{{C9D53D08-5171-4E9F-88AC-9309A8C5931E}"

[Setup]
AppId={#MyAppId}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\PyVoyager
UsePreviousAppDir=yes
DefaultGroupName={#MyAppName}
OutputDir=..\installer-output
OutputBaseFilename=PyVoyager-Setup-{#MyAppVersion}
SetupIconFile=..\pyvoyager\assets\brand\PyVoyager-Logo.ico
WizardImageFile=..\pyvoyager\assets\installer\InstallerWelcome.png
WizardSmallImageFile=..\pyvoyager\assets\installer\InstallerSmall.png
WizardStyle=modern
Compression=lzma2
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64
PrivilegesRequired=admin
UninstallDisplayIcon={app}\{#MyAppExeName}

[Languages]
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Messages]
turkish.WelcomeLabel1=PyVoyager Kurulum Sihirbazına Hoş Geldiniz
turkish.WelcomeLabel2=Bu sihirbaz PyVoyager'ı bilgisayarınıza kurar veya mevcut kurulumu günceller ve onarır.%n%nDevam etmek için İleri'ye tıklayın.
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
Source: "..\dist\PyVoyager\*"; DestDir: "{app}"; Components: application; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\PyVoyager"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\PyVoyager"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "PyVoyager'ı başlat"; Flags: nowait postinstall skipifsilent
