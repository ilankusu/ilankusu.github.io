# İlankuşu kurulumu (yönetici izni gerekmez). Kur.cmd tarafından çalıştırılır.
# Dosyaları %LOCALAPPDATA%\Ilankusu klasörüne kopyalar, Ilankusu.exe'yi derler,
# masaüstü ve Başlat menüsü kısayolu ile saat başı güncelleme görevini kurar.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
$kaynak = Split-Path -Parent $PSScriptRoot
$hedef = Join-Path $env:LOCALAPPDATA 'Ilankusu'
$gorevAdi = 'Ilankusu Guncelleme'

function TarayiciBul {
    foreach ($ad in @('chrome.exe', 'msedge.exe', 'brave.exe', 'vivaldi.exe')) {
        foreach ($kok in @('HKCU:', 'HKLM:')) {
            $yol = $null
            try { $yol = (Get-ItemProperty -LiteralPath ($kok + '\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\' + $ad) -ErrorAction Stop).'(default)' } catch {}
            if ($yol) { $yol = $yol.Trim('"'); if (Test-Path -LiteralPath $yol) { return $yol } }
        }
    }
    $pf = [string]$env:ProgramFiles; $pf86 = [string]${env:ProgramFiles(x86)}; $yerel = [string]$env:LOCALAPPDATA
    $adaylar = @(
        ($pf + '\Google\Chrome\Application\chrome.exe'),
        ($pf86 + '\Google\Chrome\Application\chrome.exe'),
        ($yerel + '\Google\Chrome\Application\chrome.exe'),
        ($pf86 + '\Microsoft\Edge\Application\msedge.exe'),
        ($pf + '\Microsoft\Edge\Application\msedge.exe'),
        ($pf + '\BraveSoftware\Brave-Browser\Application\brave.exe'),
        ($yerel + '\BraveSoftware\Brave-Browser\Application\brave.exe'),
        ($yerel + '\Vivaldi\Application\vivaldi.exe')
    )
    foreach ($a in $adaylar) { if ($a -and (Test-Path -LiteralPath $a)) { return $a } }
    return $null
}

try {
    Write-Host 'İlankuşu kuruluyor, lütfen bekleyin...'
    if (-not (Test-Path -LiteralPath (Join-Path $kaynak 'uygulama\index.html'))) { throw 'Kurulum dosyaları eksik. Zip dosyasını klasöre çıkarıp Kur.cmd dosyasını oradan çalıştırın.' }
    New-Item -ItemType Directory -Force -Path $hedef | Out-Null

    # Eski kurulumdaki veri daha yeniyse korunur (saatlik güncelleme ve Claude'un yazdığı ilanlar)
    $uygHedef = Join-Path $hedef 'uygulama'
    $saklanan = Join-Path $env:TEMP ('ilankusu-veri-' + [guid]::NewGuid().ToString('N'))
    if (Test-Path -LiteralPath (Join-Path $uygHedef 'veri')) {
        New-Item -ItemType Directory -Force -Path $saklanan | Out-Null
        Copy-Item -Path (Join-Path $uygHedef 'veri\*') -Destination $saklanan -Force
    }
    if (Test-Path -LiteralPath $uygHedef) { Remove-Item -LiteralPath $uygHedef -Recurse -Force }
    Copy-Item -LiteralPath (Join-Path $kaynak 'uygulama') -Destination $hedef -Recurse -Force
    if (Test-Path -LiteralPath $saklanan) {
        foreach ($f in Get-ChildItem -LiteralPath $saklanan -File) {
            $yeni = Join-Path $uygHedef ('veri\' + $f.Name)
            if (-not (Test-Path -LiteralPath $yeni) -or ($f.LastWriteTimeUtc -gt (Get-Item -LiteralPath $yeni).LastWriteTimeUtc)) {
                Copy-Item -LiteralPath $f.FullName -Destination $yeni -Force
            }
        }
        Remove-Item -LiteralPath $saklanan -Recurse -Force
    }
    foreach ($ad in @('guncelle.ps1', 'kaldir.ps1', 'ilankusu.ico')) {
        Copy-Item -LiteralPath (Join-Path $PSScriptRoot $ad) -Destination $hedef -Force
    }
    Copy-Item -LiteralPath (Join-Path $kaynak 'Kaldir.cmd') -Destination $hedef -Force
    if (-not (Test-Path -LiteralPath (Join-Path $hedef 'ayarlar.json'))) {
        Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'ayarlar.json') -Destination $hedef -Force
    }
    Get-ChildItem -LiteralPath $hedef -Recurse -File -ErrorAction SilentlyContinue |
        Where-Object { $_.FullName -notlike (Join-Path $hedef 'tarayici') + '*' } |
        Unblock-File -ErrorAction SilentlyContinue

    # Ilankusu.exe: Windows ile gelen .NET Framework derleyicisiyle
    $exe = Join-Path $hedef 'Ilankusu.exe'
    $derlendi = $false
    $csc = @(
        (Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'),
        (Join-Path $env:WINDIR 'Microsoft.NET\Framework\v4.0.30319\csc.exe')
    ) | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    if ($csc) {
        Write-Host 'Ilankusu.exe hazırlanıyor...'
        $eskiTercih = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
        $cikti = & $csc /nologo /target:winexe /optimize+ ('/out:' + $exe) ('/win32icon:' + (Join-Path $hedef 'ilankusu.ico')) /reference:System.Windows.Forms.dll (Join-Path $PSScriptRoot 'Ilankusu.cs') 2>&1
        $kod = $LASTEXITCODE
        $ErrorActionPreference = $eskiTercih
        $derlendi = ($kod -eq 0) -and (Test-Path -LiteralPath $exe)
        if (-not $derlendi) { Write-Host ($cikti | Out-String) }
    }

    # Kısayollar (masaüstü ve Başlat menüsü)
    $sayfa = Join-Path $hedef 'uygulama\index.html'
    $adres = ([Uri]$sayfa).AbsoluteUri
    $kabuk = New-Object -ComObject WScript.Shell
    $tarayici = $null
    if (-not $derlendi) { $tarayici = TarayiciBul }
    foreach ($klasor in @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs'))) {
        if (-not $klasor) { continue }
        $k = $kabuk.CreateShortcut((Join-Path $klasor 'İlankuşu.lnk'))
        if ($derlendi) {
            $k.TargetPath = $exe
            $k.Arguments = ''
        } elseif ($tarayici) {
            $k.TargetPath = $tarayici
            $k.Arguments = '--app="' + $adres + '" --user-data-dir="' + (Join-Path $hedef 'tarayici') + '" --window-size=1280,860 --no-first-run --no-default-browser-check'
        } else {
            $k.TargetPath = $sayfa
            $k.Arguments = ''
        }
        $k.WorkingDirectory = $hedef
        $k.IconLocation = (Join-Path $hedef 'ilankusu.ico') + ',0'
        $k.Description = 'İlankuşu: kamu ilanları ve KPSS tercih robotu'
        $k.Save()
    }

    # Saat başı güncelleme görevi (yalnız bu kullanıcı için)
    $saat = (Get-Date).AddHours(1).ToString('HH') + ':00'
    if ($derlendi) {
        $komut = '\"' + $exe + '\" --guncelle'
    } else {
        $komut = 'powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File \"' + (Join-Path $hedef 'guncelle.ps1') + '\"'
    }
    $gorevArg = '/Create /F /TN "' + $gorevAdi + '" /SC HOURLY /MO 1 /ST ' + $saat + ' /TR "' + $komut + '"'
    $schtasks = Join-Path $env:WINDIR 'System32\schtasks.exe'
    $p = Start-Process -FilePath $schtasks -ArgumentList $gorevArg -WindowStyle Hidden -Wait -PassThru
    $gorevTamam = ($p.ExitCode -eq 0)

    # İlk güncellemeyi hemen başlat
    try {
        if ($derlendi) { Start-Process -FilePath $exe -ArgumentList '--guncelle' -WorkingDirectory $hedef }
        else { Start-Process -FilePath 'powershell.exe' -ArgumentList ('-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "' + (Join-Path $hedef 'guncelle.ps1') + '"') -WindowStyle Hidden }
    } catch {}

    $metin = 'İlankuşu kuruldu. Masaüstündeki İlankuşu simgesiyle açabilirsin.'
    if ($gorevTamam) { $metin += "`n`nUygulama her saat başı Kariyer Kapısı'ndaki yeni ilanları kendiliğinden alır." }
    else { $metin += "`n`nSaatlik güncelleme görevi kurulamadı; uygulama her açılışta güncellenir." }
    if (-not $derlendi -and -not $tarayici) { $metin += "`n`nChrome ya da Edge bulunamadı; İlankuşu varsayılan tarayıcında açılacak." }
    $metin += "`n`nŞimdi açılsın mı?"
    $cevap = [System.Windows.Forms.MessageBox]::Show($metin, 'İlankuşu', 'YesNo', 'Information')
    if ($cevap -eq 'Yes') { Start-Process -FilePath (Join-Path ([Environment]::GetFolderPath('Desktop')) 'İlankuşu.lnk') }
    exit 0
} catch {
    [System.Windows.Forms.MessageBox]::Show('İlankuşu kurulamadı: ' + $_.Exception.Message, 'İlankuşu', 'OK', 'Error') | Out-Null
    exit 1
}
