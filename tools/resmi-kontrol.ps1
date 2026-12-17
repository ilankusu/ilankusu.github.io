# İlankuşu Resmî Kaynak Kontrolü (PowerShell)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$files = @(
    @{ Path = Join-Path $root "data\ilanlar.json"; Name = "ilanlar.json" },
    @{ Path = Join-Path $root "data\diger-ilanlar.json"; Name = "diger-ilanlar.json" }
)

$yasakliAlanAdlari = @(
    "memurlar.net",
    "kamupersoneli.net",
    "isinolsa.com",
    "kpsscafe.com.tr",
    "ilan365.net",
    "mymemur.com.tr"
)

$resmiSonEkler = @(".gov.tr", ".bel.tr", ".edu.tr", ".tsk.tr", ".pol.tr", ".istanbul")

function Test-ResmiUrl {
    param([string]$Url)
    if ([string]::IsNullOrWhiteSpace($Url)) { return $false }
    try {
        $uri = [System.Uri]$Url
        $hostLower = $uri.Host.ToLowerInvariant()
        foreach ($yasak in $yasakliAlanAdlari) {
            if ($hostLower -eq $yasak -or $hostLower.EndsWith(".$yasak")) {
                return $false
            }
        }
        foreach ($ek in $resmiSonEkler) {
            if ($hostLower.EndsWith($ek)) {
                return $true
            }
        }
        return $false
    } catch {
        return $false
    }
}

$hatalar = New-Object System.Collections.Generic.List[string]
$uyarilar = New-Object System.Collections.Generic.List[string]
$toplam = 0
$dogrulanmis = 0

foreach ($f in $files) {
    if (-not (Test-Path $f.Path)) { continue }
    $json = (Get-Content $f.Path -Raw -Encoding UTF8) | ConvertFrom-Json

    foreach ($ilan in $json.ilanlar) {
        $toplam++
        $id = $ilan.id

        if ($f.Name -eq "diger-ilanlar.json") {
            if ([string]::IsNullOrWhiteSpace($ilan.kaynakUrl)) {
                $hatalar.Add("[$($f.Name)] [$id] kaynakUrl eksik.")
            } elseif (-not (Test-ResmiUrl -Url $ilan.kaynakUrl)) {
                $hatalar.Add("[$($f.Name)] [$id] kaynakUrl resmî alan adı değil veya yasaklı: $($ilan.kaynakUrl)")
            } else {
                $dogrulanmis++
            }
            continue
        }

        $resmi = $ilan.resmi

        if ($null -eq $resmi) {
            $hatalar.Add("[$($f.Name)] [$id] 'resmi' nesnesi eksik.")
            continue
        }

        if ([string]::IsNullOrWhiteSpace($resmi.baslik)) {
            $hatalar.Add("[$($f.Name)] [$id] resmi.baslik eksik.")
        }
        if ([string]::IsNullOrWhiteSpace($resmi.yayin)) {
            $hatalar.Add("[$($f.Name)] [$id] resmi.yayin eksik.")
        }
        if ([string]::IsNullOrWhiteSpace($resmi.tarih) -or $resmi.tarih -notmatch '^\d{4}-\d{2}-\d{2}$') {
            $hatalar.Add("[$($f.Name)] [$id] resmi.tarih YYYY-MM-DD biçiminde değil: '$($resmi.tarih)'")
        }
        if ([string]::IsNullOrWhiteSpace($resmi.metinUrl)) {
            $hatalar.Add("[$($f.Name)] [$id] resmi.metinUrl eksik.")
        } elseif (-not (Test-ResmiUrl -Url $resmi.metinUrl)) {
            $hatalar.Add("[$($f.Name)] [$id] resmi.metinUrl resmî alan adı değil veya yasaklı: $($resmi.metinUrl)")
        }

        if (-not [string]::IsNullOrWhiteSpace($resmi.kontrol)) {
            $dogrulanmis++
        } else {
            $uyarilar.Add("[$($f.Name)] [$id] resmi.kontrol tarihi belirtilmemiş.")
        }

        if ($ilan.kaynaklar) {
            foreach ($k in $ilan.kaynaklar) {
                if ($k.url) {
                    foreach ($yasak in $yasakliAlanAdlari) {
                        if ($k.url -match [regex]::Escape($yasak)) {
                            $hatalar.Add("[$($f.Name)] [$id] kaynaklar içinde yasaklı aracı site: $($k.url)")
                        }
                    }
                }
            }
        }
    }
}

Write-Host "=== İlankuşu Resmî Kaynak Kontrolü ===" -ForegroundColor Cyan
Write-Host "Toplam ilan: $toplam"
Write-Host "resmi.kontrol işaretli: $dogrulanmis / $toplam"
Write-Host "Hata sayısı: $($hatalar.Count)"
Write-Host "Uyarı sayısı: $($uyarilar.Count)"

if ($uyarilar.Count -gt 0) {
    Write-Host "`n--- Uyarılar ---" -ForegroundColor Yellow
    $uyarilar | Select-Object -First 20 | ForEach-Object { Write-Host "  [UYARI] $_" -ForegroundColor Yellow }
    if ($uyarilar.Count -gt 20) {
        Write-Host "  ... ve $($uyarilar.Count - 20) ek uyarı." -ForegroundColor Yellow
    }
}

if ($hatalar.Count -gt 0) {
    Write-Host "`n--- Hatalar ---" -ForegroundColor Red
    $hatalar | ForEach-Object { Write-Host "  [HATA] $_" -ForegroundColor Red }
    exit 1
}

Write-Host "`nResmî kaynak kontrolü başarıyla geçti." -ForegroundColor Green
exit 0
