# İlankuşu Yayın ve Kontrol Betiği (PowerShell)
param(
    [switch]$Push,
    [string]$Mesaj = "İlan verileri güncellendi"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot

Write-Host "1/3 Veri denetimi çalıştırılıyor..." -ForegroundColor Cyan
& "$PSScriptRoot\veri-denetim.ps1"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "`n2/3 Resmî kaynak kontrolü çalıştırılıyor..." -ForegroundColor Cyan
& "$PSScriptRoot\resmi-kontrol.ps1"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "`n3/3 Git durumu kontrol ediliyor..." -ForegroundColor Cyan
Push-Location $root
try {
    if (-not (Test-Path (Join-Path $root ".git"))) {
        Write-Host "Bu klasörde henüz git deposu başlatılmamış. İsterseniz 'git init' ve uzak depo (remote) ekleyebilirsiniz." -ForegroundColor Yellow
        exit 0
    }
    git status -s
    if ($Push) {
        git add -A
        git commit -m $Mesaj
        git push
    } else {
        Write-Host "`nYayınlamak için: .\tools\yayinla.ps1 -Push -Mesaj 'Güncelleme açıklaması'" -ForegroundColor Green
    }
} finally {
    Pop-Location
}
