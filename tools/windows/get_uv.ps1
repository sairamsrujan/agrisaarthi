# Downloads uv (https://github.com/astral-sh/uv), the tool that installs Python 3.11 and the packages,
# into tools\windows\uv.exe. setup.bat runs this once. The download is checked against its published SHA-256.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'   # the progress bar makes downloads very slow in Windows PowerShell
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

$version = '0.11.23'
$sha256 = '02ad29f07e674d68726ba3bb1ff25b335d83515756e2b1a194bb56c3cc30e07c'
$url = "https://github.com/astral-sh/uv/releases/download/$version/uv-x86_64-pc-windows-msvc.zip"

$tmp = Join-Path ([IO.Path]::GetTempPath()) ('uv-' + [guid]::NewGuid())
New-Item -ItemType Directory -Path $tmp | Out-Null
try {
    $zip = Join-Path $tmp 'uv.zip'
    Invoke-WebRequest -Uri $url -OutFile $zip -UseBasicParsing
    if ((Get-FileHash -Path $zip -Algorithm SHA256).Hash -ne $sha256) { throw 'the uv download is damaged' }
    Expand-Archive -Path $zip -DestinationPath $tmp
    Copy-Item -Path (Join-Path $tmp 'uv.exe') -Destination (Join-Path $PSScriptRoot 'uv.exe')
} finally {
    Remove-Item -Path $tmp -Recurse -Force
}
