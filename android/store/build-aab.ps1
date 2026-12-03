# Windows build. macOS/Linux: use build-aab.sh in the same folder.
$ErrorActionPreference = "Stop"
$store = $PSScriptRoot
$project = (Resolve-Path (Join-Path $store "..\..")).Path
$buildDir = Join-Path $project "android\build"
$sdk = "C:\Users\KIIT\AppData\Local\Android\Sdk"
$aapt2 = Join-Path $sdk "build-tools\36.0.0\aapt2.exe"
$androidJar = Join-Path $sdk "platforms\android-36\android.jar"
$bundletool = Join-Path $store "bundletool.jar"
$keystore = Join-Path $store "librolab-release.keystore"
$keystorePass = $env:LIBROLAB_RELEASE_PASSWORD
if (-not $keystorePass) { throw "Set LIBROLAB_RELEASE_PASSWORD environment variable before building release AAB." }
$jarsigner = "C:\Program Files\Java\jdk-24\bin\jarsigner.exe"

Write-Host "Building APK with current web assets..."
& (Join-Path $project "android\build-apk.ps1")

Write-Host "Compiling resources with aapt2..."
$compiled = Join-Path $store "compiled.flata"
& $aapt2 compile --dir (Join-Path $project "android\res") -o $compiled

Write-Host "Linking proto-format manifest..."
$base = Join-Path $store "linked\base"
if (Test-Path (Split-Path $base)) { Remove-Item (Split-Path $base) -Recurse -Force }
New-Item -ItemType Directory -Force -Path (Join-Path $base "res\drawable"), (Join-Path $base "res\xml"), (Join-Path $base "manifest"), (Join-Path $base "dex"), (Join-Path $base "assets") | Out-Null
& $aapt2 link --proto-format --output-to-dir -o $base -I $androidJar `
  --manifest (Join-Path $project "android\AndroidManifest.xml") `
  --min-sdk-version 23 --target-sdk-version 35 --version-code 2 --version-name 1.1 `
  --auto-add-overlay $compiled
Move-Item (Join-Path $base "AndroidManifest.xml") (Join-Path $base "manifest\AndroidManifest.xml") -Force
Copy-Item (Join-Path $buildDir "dex\classes.dex") (Join-Path $base "dex\classes.dex") -Force
Copy-Item (Join-Path $buildDir "assets\*") (Join-Path $base "assets") -Recurse -Force

Write-Host "Zipping base module..."
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
$moduleZip = Join-Path $store "base.aab.zip"
if (Test-Path $moduleZip) { Remove-Item $moduleZip -Force }
$fs = [System.IO.File]::Open($moduleZip, [System.IO.FileMode]::CreateNew)
$zip = [System.IO.Compression.ZipArchive]::new($fs, [System.IO.Compression.ZipArchiveMode]::Create)
Get-ChildItem -LiteralPath $base -Recurse -File | ForEach-Object {
  $rel = $_.FullName.Substring($base.Length + 1).Replace('\', '/')
  $entry = $zip.CreateEntry($rel, [System.IO.Compression.CompressionLevel]::Optimal)
  $stream = $entry.Open()
  $bytes = [System.IO.File]::ReadAllBytes($_.FullName)
  $stream.Write($bytes, 0, $bytes.Length)
  $stream.Dispose()
}
$zip.Dispose(); $fs.Dispose()

Write-Host "Building and signing AAB..."
$aab = Join-Path $store "LibroLab-release.aab"
if (Test-Path $aab) { Remove-Item $aab -Force }
java -jar $bundletool build-bundle --modules=$moduleZip --output=$aab
& $jarsigner -keystore $keystore -storepass $keystorePass -keypass $keystorePass `
  -digestalg SHA-256 -sigalg SHA256withRSA $aab librolab
& $jarsigner -verify $aab | Out-Null
Write-Host "AAB ready: $aab"
