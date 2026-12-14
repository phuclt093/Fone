; Kịch bản bộ cài nhấp đúp cho Fone Browser trên Windows (Inno Setup 6+)
; Không cần quyền Admin, siêu nhẹ, dùng nhân Edge WebView2 có sẵn trên Windows 10/11.

#ifndef AppVersion
  #define AppVersion "0.1.11"
#endif

[Setup]
AppId={{6F3A9E2B-54C1-4D87-A219-9E71B4C6D201}
AppName=Fone Browser
AppVersion={#AppVersion}
AppVerName=Fone Browser {#AppVersion} — Trình duyệt siêu nhẹ
AppPublisher=Fone Browser Contributors (MIT License)
AppPublisherURL=https://github.com/phuclt093/Fone
DefaultDirName={autopf}\Fone
DefaultGroupName=Fone Browser
AllowNoIcons=yes
LicenseFile=..\..\LICENSE
OutputDir=..\..\dist
OutputBaseFilename=Fone-Setup-{#AppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
SetupIconFile=..\..\platform\windows\fone.ico
UninstallDisplayName=Fone Browser — Trình duyệt siêu nhẹ
UninstallDisplayIcon={app}\Fone.exe

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[CustomMessages]
english.WelcomeLabel1=Chào mừng bạn đến với trình cài đặt Fone Browser
english.WelcomeLabel2=Fone là trình duyệt web siêu nhẹ, tối ưu RAM và tốc độ cho Windows 10/11.%n%nTự ngủ đông tab nền giải phóng RAM, chặn quảng cáo & tracker gốc, giao diện gọn gàng không rác.%n%nBấm Next để tiếp tục cài đặt.
english.FinishedHeadingLabel=Cài đặt Fone Browser hoàn tất!
english.FinishedLabel=Fone đã sẵn sàng trên máy tính của bạn. Nhấp Finish để mở trình duyệt ngay.
english.TaskDesktop=Tạo biểu tượng Fone Browser ngoài màn hình nền (Desktop)
english.LaunchNow=Mở Fone Browser ngay bây giờ

[Tasks]
Name: "desktopicon"; Description: "{cm:TaskDesktop}"; GroupDescription: "Biểu tượng lối tắt:"; Flags: checkedonce

[Files]
Source: "..\..\build-win\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\README.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Fone Browser"; Filename: "{app}\Fone.exe"
Name: "{group}\Gỡ cài đặt Fone Browser"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Fone Browser"; Filename: "{app}\Fone.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Fone.exe"; Description: "{cm:LaunchNow}"; Flags: nowait postinstall skipifsilent runasoriginaluser
Filename: "{app}\Fone.exe"; Flags: nowait postinstall skipifnotsilent runasoriginaluser
