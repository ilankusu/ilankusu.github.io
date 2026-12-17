# İlankuşu saatlik güncelleyici: Kariyer Kapısı'ndaki güncel ilan listesini alır (uygulama\veri\canli.js).
# ayarlar.json'da "veriAdresi" doluysa İlankuşu ilan verisini de oradan indirir (ilanlar.json, kadrolar.json, sertifika-rehberi.json).
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$kok = $PSScriptRoot
$veri = Join-Path $kok 'uygulama\veri'
$gunluk = Join-Path $kok 'guncelleme.log'

function Yaz([string]$m) {
    try { Add-Content -LiteralPath $gunluk -Value ((Get-Date -Format 'yyyy-MM-dd HH:mm:ss') + '  ' + $m) -Encoding UTF8 } catch {}
}
function DosyaYaz([string]$ad, [string]$icerik) {
    if (-not (Test-Path -LiteralPath $veri)) { New-Item -ItemType Directory -Path $veri | Out-Null }
    $gecici = Join-Path $veri ($ad + '.tmp')
    [IO.File]::WriteAllText($gecici, $icerik, (New-Object Text.UTF8Encoding $false))
    Move-Item -LiteralPath $gecici -Destination (Join-Path $veri $ad) -Force
}
function Indir([string]$adres, [string]$govde) {
    if ($govde) {
        $y = Invoke-WebRequest -UseBasicParsing -Method Post -Uri $adres -ContentType 'application/json' -Body $govde -TimeoutSec 60 -Headers @{ 'Accept' = 'application/json' }
    } else {
        $y = Invoke-WebRequest -UseBasicParsing -Uri $adres -TimeoutSec 60
    }
    return [Text.Encoding]::UTF8.GetString($y.RawContentStream.ToArray())
}

try { [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12 } catch {}

# 1) Kariyer Kapısı canlı listesi
try {
    $metin = Indir 'https://api.kariyerkapisi.gov.tr/api/ilan/SearchIlanPublic' '{"krM_ID":0,"searchText":"","il":"0","ilanTuru":"0"}'
    if (-not $metin.TrimStart().StartsWith('[')) { throw 'Beklenmeyen yanıt' }
    $zaman = (Get-Date).ToString("yyyy-MM-dd'T'HH:mm:sszzz")
    DosyaYaz 'canli.js' ('window.__KR_CANLI = {"zaman":"' + $zaman + '","ilanlar":' + $metin + '};' + "`n")
    Yaz 'Kariyer Kapısı listesi alındı'
} catch {
    Yaz ('Kariyer Kapısı alınamadı: ' + $_.Exception.Message)
}

# 2) İsteğe bağlı: İlankuşu ilan verisi (ayarlar.json -> veriAdresi)
$veriAdresi = ''
$ayar = Join-Path $kok 'ayarlar.json'
if (Test-Path -LiteralPath $ayar) {
    try { $veriAdresi = [string]((Get-Content -LiteralPath $ayar -Raw -Encoding UTF8 | ConvertFrom-Json).veriAdresi) } catch { $veriAdresi = '' }
}
if ($veriAdresi) {
    $degisken = @{ 'ilanlar' = '__KR_ILANLAR'; 'kadrolar' = '__KR_KADROLAR'; 'sertifika-rehberi' = '__KR_REHBER' }
    foreach ($ad in @('ilanlar', 'kadrolar', 'sertifika-rehberi')) {
        try {
            $m = Indir ($veriAdresi.TrimEnd('/') + '/' + $ad + '.json?t=' + [DateTime]::UtcNow.Ticks) ''
            if (-not $m.TrimStart().StartsWith('{')) { throw 'Beklenmeyen yanıt' }
            DosyaYaz ($ad + '.js') ('window.' + $degisken[$ad] + ' = ' + $m + ';' + "`n")
        } catch {
            Yaz ($ad + ' indirilemedi: ' + $_.Exception.Message)
        }
    }
}

# Günlük dosyası büyümesin
try {
    $satirlar = @(Get-Content -LiteralPath $gunluk -Encoding UTF8)
    if ($satirlar.Count -gt 300) { $satirlar | Select-Object -Last 200 | Set-Content -LiteralPath $gunluk -Encoding UTF8 }
} catch {}
