param(
  [string]$Version = ""
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
if (-not $Version) {
  $VerFile = Join-Path $Root "VERSION"
  if (Test-Path $VerFile) { $Version = (Get-Content $VerFile -TotalCount 1).Trim() } else { $Version = "0.1.0" }
}

$Proj = Join-Path $Root "platform\windows\Fone.csproj"
$BuildOut = Join-Path $Root "build-win"
$Dist = Join-Path $Root "dist"
New-Item -ItemType Directory -Force -Path $Dist | Out-Null
if (Test-Path $BuildOut) { Remove-Item -Recurse -Force $BuildOut }

Write-Host "==> 1. Đang build Fone Browser v$Version (Win32/.NET 4.8 + WebView2, không cần Electron)..."
dotnet build $Proj -c Release "-p:Version=$Version" -o $BuildOut

# Xóa file debug .pdb cho nhẹ
Get-ChildItem -Path $BuildOut -Filter "*.pdb" -Recurse | Remove-Item -Force -ErrorAction SilentlyContinue

# Tạo bản Portable (.zip)
$ZipPath = Join-Path $Dist "Fone-Portable-$Version-win64.zip"
if (Test-Path $ZipPath) { Remove-Item -Force $ZipPath }
Compress-Archive -Path "$BuildOut\*" -DestinationPath $ZipPath -CompressionLevel Optimal
Write-Host "    [OK] Bản Portable: $ZipPath"

# 2. Tạo bộ cài nhấp đúp GUI bằng Inno Setup
$Iscc = Get-Command iscc -ErrorAction SilentlyContinue
if (-not $Iscc) {
  $Candidates = @(
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "${env:ProgramFiles}\Inno Setup 6\ISCC.exe",
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
  )
  foreach ($c in $Candidates) {
    if (Test-Path $c) { $Iscc = $c; break }
  }
} else {
  $Iscc = $Iscc.Source
}

if ($Iscc) {
  Write-Host "==> 2. Đang đóng gói bộ cài nhấp đúp Windows (Inno Setup)..."
  $Iss = Join-Path $Root "packaging\windows\Fone.iss"
  & $Iscc "/DAppVersion=$Version" $Iss
  Write-Host "    [OK] Bộ cài nhấp đúp: $Dist\Fone-Setup-$Version.exe"
} else {
  Write-Host "==> Lưu ý: Chưa cài Inno Setup 6 nên chỉ tạo bản Portable (.zip)."
}
