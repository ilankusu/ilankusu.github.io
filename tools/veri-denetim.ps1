# İlankuşu Veri Denetimi (PowerShell)
param(
    [switch]$StrictDate
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$files = @(
    @{ Path = Join-Path $root "data\ilanlar.json"; Name = "ilanlar.json"; CheckHtml = $true },
    @{ Path = Join-Path $root "data\diger-ilanlar.json"; Name = "diger-ilanlar.json"; CheckHtml = $false }
)

$hatalar = New-Object System.Collections.Generic.List[string]
$uyarilar = New-Object System.Collections.Generic.List[string]
$toplamIlan = 0
$now = Get-Date

foreach ($f in $files) {
    if (-not (Test-Path $f.Path)) {
        $hatalar.Add("[$($f.Name)] Dosya bulunamadı: $($f.Path)")
        continue
    }

    try {
        $raw = Get-Content $f.Path -Raw -Encoding UTF8
        $json = $raw | ConvertFrom-Json
    } catch {
        $hatalar.Add("[$($f.Name)] Geçersiz JSON: $($_.Exception.Message)")
        continue
    }

    if ($null -eq $json.meta -or [string]::IsNullOrWhiteSpace($json.meta.sonKontrol)) {
        $hatalar.Add("[$($f.Name)] meta.sonKontrol eksik.")
    } else {
        try {
            $sonKontrol = [DateTimeOffset]::Parse($json.meta.sonKontrol)
            $farkSaat = ($now - $sonKontrol.LocalDateTime).TotalHours
            if ($StrictDate -and $farkSaat -gt 2) {
                $hatalar.Add("[$($f.Name)] meta.sonKontrol 2 saatten eski ($([math]::Round($farkSaat, 1)) saat).")
            } elseif ($farkSaat -gt 24) {
                $uyarilar.Add("[$($f.Name)] meta.sonKontrol güncel değil: $($json.meta.sonKontrol)")
            }
        } catch {
            $hatalar.Add("[$($f.Name)] meta.sonKontrol tarih formatı geçersiz: $($json.meta.sonKontrol)")
        }
    }

    if ($null -eq $json.ilanlar) {
        $hatalar.Add("[$($f.Name)] 'ilanlar' dizisi eksik.")
        continue
    }

    $idSet = New-Object System.Collections.Generic.HashSet[string]
    $isAnaDosya = ($f.Name -eq "ilanlar.json")
    $zorunluAlanlar = if ($isAnaDosya) {
        @("id", "kurum", "baslik", "tur", "ogrenim", "iller", "basvuru", "resmi", "eklenme")
    } else {
        @("id", "kategori", "kurum", "baslik", "iller", "bitis", "kaynakUrl", "eklenme")
    }

    foreach ($ilan in $json.ilanlar) {
        $toplamIlan++
        $id = if ($ilan.id) { [string]$ilan.id } else { "(id-yok-#$toplamIlan)" }

        if (-not [string]::IsNullOrWhiteSpace($ilan.id)) {
            if (-not $idSet.Add($ilan.id)) {
                $hatalar.Add("[$($f.Name)] Yinelenen ilan ID: $id")
            }
        }

        foreach ($alan in $zorunluAlanlar) {
            $deger = $ilan.$alan
            if ($null -eq $deger -or ($deger -is [string] -and [string]::IsNullOrWhiteSpace($deger))) {
                $hatalar.Add("[$($f.Name)] [$id] Zorunlu alan eksik: $alan")
            }
        }

        if ($isAnaDosya -and $ilan.ogrenim -and $ilan.ogrenim.Count -eq 0) {
            $hatalar.Add("[$($f.Name)] [$id] ogrenim dizisi boş olamaz.")
        }
        if ($ilan.iller -and $ilan.iller.Count -eq 0) {
            $hatalar.Add("[$($f.Name)] [$id] iller dizisi boş olamaz.")
        }

        $b1Str = if ($isAnaDosya -and $ilan.basvuru) { $ilan.basvuru.baslangic } else { $ilan.baslangic }
        $b2Str = if ($isAnaDosya -and $ilan.basvuru) { $ilan.basvuru.bitis } else { $ilan.bitis }
        if ($b1Str -and $b2Str) {
            try {
                $b1 = [DateTimeOffset]::Parse($b1Str)
                $b2 = [DateTimeOffset]::Parse($b2Str)
                if ($b2 -lt $b1) {
                    $hatalar.Add("[$($f.Name)] [$id] bitiş tarihi başlangıç tarihinden önce.")
                }
                $gecenGun = ($now - $b2.LocalDateTime).TotalDays
                if ($gecenGun -gt 10 -and -not $ilan.surecDevam) {
                    $uyarilar.Add("[$($f.Name)] [$id] Son başvuru 10 günden fazla geçmiş ($([math]::Floor($gecenGun)) gün) ve surecDevam işaretli değil.")
                }
            } catch {
                $hatalar.Add("[$($f.Name)] [$id] tarih formatı geçersiz.")
            }
        }

        if ($ilan.kpss -and $ilan.kpss.gerekli -eq $true -and -not $ilan.kpss.aGrubu) {
            if (-not $ilan.kpss.puanTurleri -or $ilan.kpss.puanTurleri.Count -eq 0) {
                $uyarilar.Add("[$($f.Name)] [$id] KPSS gerekli ancak puanTurleri boş.")
            }
        }

        if ($f.CheckHtml -and -not [string]::IsNullOrWhiteSpace($ilan.id)) {
            $htmlYol = Join-Path $root "ilan\$($ilan.id).html"
            if (-not (Test-Path $htmlYol)) {
                $uyarilar.Add("[$($f.Name)] [$id] Detay HTML sayfası eksik: ilan/$($ilan.id).html")
            }
        }
    }
}

Write-Host "=== İlankuşu Veri Denetimi ===" -ForegroundColor Cyan
Write-Host "Toplam incelenen ilan: $toplamIlan"
Write-Host "Hata sayısı: $($hatalar.Count)"
Write-Host "Uyarı sayısı: $($uyarilar.Count)"

if ($uyarilar.Count -gt 0) {
    Write-Host "`n--- Uyarılar ---" -ForegroundColor Yellow
    $uyarilar | ForEach-Object { Write-Host "  [UYARI] $_" -ForegroundColor Yellow }
}

if ($hatalar.Count -gt 0) {
    Write-Host "`n--- Hatalar ---" -ForegroundColor Red
    $hatalar | ForEach-Object { Write-Host "  [HATA] $_" -ForegroundColor Red }
    exit 1
}

Write-Host "`nVeri denetimi başarıyla geçti." -ForegroundColor Green
exit 0
