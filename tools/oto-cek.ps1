# İlankuşu Türkiye IP'li Otomatik Veri Çekme Betiği (Windows PowerShell)
# ÖSYM KPSS duyurularını ve Kariyer Kapısı güncel ilan listesini çeker.

$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $PSScriptRoot
$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
$simdiIso = (Get-Date).ToString("yyyy-MM-ddTHH:mm:sszzz")
$headers = @{ "User-Agent" = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36" }

Write-Host "=== İlankuşu Otomatik Tarama ($simdiIso) ===" -ForegroundColor Cyan

# 1. ÖSYM Ana Sayfa & Duyurular (KPSS-2026/2 kontrolü)
foreach ($osymUrl in @("https://www.osym.gov.tr/", "https://www.osym.gov.tr/TR,8797/duyurular.html")) {
    try {
        $osym = Invoke-WebRequest -Uri $osymUrl -Headers $headers -TimeoutSec 15 -UseBasicParsing
        $kpss20262 = [regex]::Matches($osym.Content, '<a[^>]+href="([^"]+)"[^>]*>([^<]*KPSS-2026/2[^<]*)</a>', [System.Text.RegularExpressions.RegexOptions]::IgnoreCase)
        Write-Host "ÖSYM ($osymUrl) KPSS-2026/2 eşleşmesi: $($kpss20262.Count)" -ForegroundColor Green
        foreach ($m in $kpss20262) {
            Write-Host "  - $($m.Groups[2].Value.Trim()) -> $($m.Groups[1].Value)"
        }
        if ($kpss20262.Count -gt 0) { break }
    } catch {
        Write-Host "ÖSYM ($osymUrl) erişilemedi: $($_.Exception.Message)" -ForegroundColor Yellow
    }
}

# 2. Kariyer Kapısı Güncel İlanlar
try {
    $kkHeaders = @{
        "User-Agent" = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        "Accept" = "application/json, text/plain, */*"
        "Origin" = "https://kariyerkapisi.gov.tr"
        "Referer" = "https://kariyerkapisi.gov.tr/isealim"
    }
    $body = '{"krM_ID":0,"searchText":"","il":"0","ilanTuru":"0"}'
    $kk = Invoke-RestMethod -Uri "https://kariyerkapisi.gov.tr/api/ilan/SearchIlanPublic" -Method Post -Headers $kkHeaders -ContentType "application/json; charset=utf-8" -Body $body -TimeoutSec 20
    if ($kk) {
        $canli = @{
            guncelleme = $simdiIso
            sayi = $kk.Count
            ilanlar = $kk | Select-Object -First 30 guid, kurumAdi, ilanBaslik, basTarih, bitTarih
        }
        [System.IO.File]::WriteAllText((Join-Path $root "data\canli.json"), ($canli | ConvertTo-Json -Depth 5), $utf8NoBom)
        Write-Host "Kariyer Kapısı güncellendi: $($kk.Count) ilan -> data/canli.json" -ForegroundColor Green
    }
} catch {
    Write-Host "Kariyer Kapısı erişilemedi: $($_.Exception.Message)" -ForegroundColor Yellow
}
