# Windows helper. macOS/Linux: use run-backend.sh in the same folder.
param(
    [switch]$LAN
)

$ErrorActionPreference = "Stop"

$python = Get-Command python.exe -ErrorAction Stop

if ($LAN) {
    $addresses = @(
        Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
            Where-Object {
                $_.IPAddress -ne "127.0.0.1" -and
                $_.IPAddress -notlike "169.254.*" -and
                $_.AddressState -eq "Preferred"
            } |
            Select-Object -ExpandProperty IPAddress -Unique
    )
    Write-Output "LibroLab API will listen on all interfaces (LAN mode)."
    foreach ($address in $addresses) {
        Write-Output "For a phone on this private Wi-Fi: http://$address`:8765/api"
    }
    Write-Warning "LAN mode uses unencrypted HTTP. Use only on a trusted private network."
    $hostAddress = "0.0.0.0"
} else {
    Write-Output "LibroLab API will listen on loopback only."
    Write-Output "On this computer: http://127.0.0.1:8765/api"
    Write-Output "Start with -LAN to expose it on the local network."
    $hostAddress = "127.0.0.1"
}

Write-Output "Keep this terminal open. Stop the server with Ctrl+C."
Set-Location $PSScriptRoot
& $python.Source "server.py" --host $hostAddress --port 8765
if ($LASTEXITCODE -ne 0) {
    throw "LibroLab API exited with code $LASTEXITCODE"
}
