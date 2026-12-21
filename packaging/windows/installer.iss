#if VER < 0x06030000
  #error Inno Setup 6.3 or later is required for x64os
#endif
#if VER >= 0x07000000
  #error Review the license and build options before changing Inno Setup major versions
#endif
#define KitName "Local Readings Kit"
#define KitVersion GetEnv("LRK_VERSION")
#define KitExe KitName + ".exe"

[Setup]
AppId=LocalReadingsKit
AppName={#KitName}
AppVersion={#KitVersion}
VersionInfoVersion={#KitVersion}.0
AppPublisher=Local Readings Kit contributors
AppPublisherURL=https://github.com/vandervan0001/local-readings-kit
SourceDir={#GetEnv("LRK_ROOT")}
OutputDir=dist
OutputBaseFilename=Local-Readings-Kit-{#KitVersion}-windows-x64-setup
ArchitecturesAllowed=x64os
ArchitecturesInstallIn64BitMode=x64os
PrivilegesRequired=lowest
DefaultDirName={localappdata}\Programs\{#KitName}
DisableDirPage=yes
DisableProgramGroupPage=yes
UninstallDisplayIcon={app}\{#KitExe}
WizardStyle=modern
ShowLanguageDialog=yes
Compression=lzma2
SolidCompression=yes
#if FileExists(AddBackslash(GetEnv("LRK_ROOT")) + "packaging\app.ico")
SetupIconFile=packaging\app.ico
#endif

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "french"; MessagesFile: "compiler:Languages\French.isl"

[Files]
Source: "dist\{#KitName}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#AddBackslash(CompilerPath)}license.txt"; DestDir: "{app}"; DestName: "Inno-Setup-License.txt"; Flags: ignoreversion

[Icons]
Name: "{userdesktop}\{#KitName}"; Filename: "{app}\{#KitExe}"; WorkingDir: "{app}"
Name: "{userprograms}\{#KitName}"; Filename: "{app}\{#KitExe}"; WorkingDir: "{app}"

[Run]
Filename: "{app}\{#KitExe}"; Description: "{cm:LaunchProgram,{#KitName}}"; WorkingDir: "{app}"; Flags: nowait postinstall skipifsilent
