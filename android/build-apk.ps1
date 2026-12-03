# Windows build. macOS/Linux: use build-apk.sh in the same folder.
$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot
$sdk = Join-Path $env:LOCALAPPDATA "Android\Sdk"
$buildTools = Join-Path $sdk "build-tools\36.0.0"
$platformJar = Join-Path $sdk "platforms\android-36\android.jar"
$jdkBin = Split-Path (Get-Command keytool.exe).Source -Parent
$javac = Join-Path $jdkBin "javac.exe"
$keytool = Join-Path $jdkBin "keytool.exe"
$jar = Join-Path $jdkBin "jar.exe"

foreach ($required in @(
    (Join-Path $buildTools "aapt.exe"),
    (Join-Path $buildTools "d8.bat"),
    (Join-Path $buildTools "zipalign.exe"),
    (Join-Path $buildTools "apksigner.bat"),
    $platformJar,
    $javac,
    $keytool,
    $jar
)) {
    if (-not (Test-Path $required)) {
        throw "Required Android build tool not found: $required"
    }
}

$build = Join-Path $PSScriptRoot "build"
$assets = Join-Path $build "assets"
$classes = Join-Path $build "classes"
$dex = Join-Path $build "dex"
$apkUnsigned = Join-Path $build "LibroLab-unsigned.apk"
$apkAligned = Join-Path $build "LibroLab-aligned.apk"
$apk = Join-Path $build "LibroLab.apk"
$keystore = Join-Path $build "librolab-test.keystore"
$password = $env:LIBROLAB_KEYSTORE_PASSWORD
if (-not $password) {
    Write-Warning "LIBROLAB_KEYSTORE_PASSWORD is not set; using the local test key password."
    $password = "librolab-local-test"
}

New-Item -ItemType Directory -Force -Path $build, $assets, $classes, $dex | Out-Null
foreach ($path in @($assets, $classes, $dex)) {
    Get-ChildItem -LiteralPath $path -Force | Remove-Item -Recurse -Force
}
foreach ($stale in @($apkUnsigned, $apkAligned, $apk, "$apk.idsig")) {
    if (Test-Path -LiteralPath $stale) { Remove-Item -LiteralPath $stale -Force }
}

Copy-Item (Join-Path $projectRoot "index.html") $assets
Copy-Item (Join-Path $projectRoot "app.js") $assets
Copy-Item (Join-Path $projectRoot "api-config.js") $assets
Copy-Item (Join-Path $projectRoot "manifest.webmanifest") $assets
Copy-Item (Join-Path $projectRoot "sw.js") $assets
Copy-Item (Join-Path $projectRoot "icons") $assets -Recurse
Copy-Item (Join-Path $projectRoot "brand") $assets -Recurse
Copy-Item (Join-Path $projectRoot "three.min.js") $assets
Copy-Item (Join-Path $projectRoot "three-scene.js") $assets
Copy-Item (Join-Path $projectRoot "cover-wild.jpg") $assets
Copy-Item (Join-Path $projectRoot "cover-design.jpg") $assets
Copy-Item (Join-Path $projectRoot "cover-algorithms.jpg") $assets
Copy-Item (Join-Path $projectRoot "cover-money.jpg") $assets

& $javac -source 8 -target 8 -classpath $platformJar -d $classes `
    (Join-Path $PSScriptRoot "src\app\librolab\mobile\MainActivity.java")
if ($LASTEXITCODE -ne 0) { throw "Java compilation failed" }

$classFiles = Get-ChildItem -LiteralPath $classes -Filter "*.class" -Recurse | ForEach-Object FullName
& (Join-Path $buildTools "d8.bat") --min-api 23 --lib $platformJar --output $dex $classFiles
if ($LASTEXITCODE -ne 0) { throw "DEX compilation failed" }

& (Join-Path $buildTools "aapt.exe") package -f `
    -M (Join-Path $PSScriptRoot "AndroidManifest.xml") `
    -I $platformJar `
    -S (Join-Path $PSScriptRoot "res") `
    -A $assets `
    -F $apkUnsigned
if ($LASTEXITCODE -ne 0) { throw "Android resource packaging failed" }

& $jar uf $apkUnsigned -C $dex classes.dex
if ($LASTEXITCODE -ne 0) { throw "Could not add DEX file to APK" }

if (-not (Test-Path $keystore)) {
    & $keytool -genkeypair -v -keystore $keystore -storepass $password `
        -alias librolab -keypass $password -keyalg RSA -keysize 2048 `
        -validity 10000 -dname "CN=LibroLab Local Test, OU=Development, O=LibroLab, C=IN"
    if ($LASTEXITCODE -ne 0) { throw "Could not create local test signing key" }
}

& (Join-Path $buildTools "zipalign.exe") -f 4 $apkUnsigned $apkAligned
if ($LASTEXITCODE -ne 0) { throw "APK alignment failed" }
& (Join-Path $buildTools "apksigner.bat") sign --ks $keystore `
    --ks-pass "pass:$password" --key-pass "pass:$password" `
    --out $apk $apkAligned
if ($LASTEXITCODE -ne 0) { throw "APK signing failed" }

& (Join-Path $buildTools "apksigner.bat") verify --verbose $apk
if ($LASTEXITCODE -ne 0) { throw "APK signature verification failed" }

Write-Output "APK created: $apk"
