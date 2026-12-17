# İlankuşu'nu kaldırır: saatlik görev, kısayollar ve %LOCALAPPDATA%\Ilankusu klasörü.
$ErrorActionPreference = 'SilentlyContinue'
Add-Type -AssemblyName System.Windows.Forms
$hedef = Join-Path $env:LOCALAPPDATA 'Ilankusu'
$cevap = [System.Windows.Forms.MessageBox]::Show("İlankuşu bilgisayardan kaldırılsın mı?`n`nUygulamadaki profilin ve takip listen de silinir.", 'İlankuşu', 'YesNo', 'Question')
if ($cevap -ne 'Yes') { exit 0 }
Start-Process -FilePath (Join-Path $env:WINDIR 'System32\schtasks.exe') -ArgumentList '/Delete /F /TN "Ilankusu Guncelleme"' -WindowStyle Hidden -Wait
foreach ($klasor in @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs'))) {
    if ($klasor) { Remove-Item -LiteralPath (Join-Path $klasor 'İlankuşu.lnk') -Force }
}
# Açık İlankuşu penceresini kapat (yalnız İlankuşu'nun kendi tarayıcı profilini kullanan pencereler)
$profil = Join-Path $hedef 'tarayici'
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -and $_.CommandLine.Contains($profil) } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
# Klasör, bu pencere kapandıktan birkaç saniye sonra arka planda silinir
Start-Process -FilePath $env:ComSpec -ArgumentList ('/c timeout /t 3 /nobreak >nul & rmdir /s /q "' + $hedef + '"') -WindowStyle Hidden
[System.Windows.Forms.MessageBox]::Show('İlankuşu kaldırıldı.', 'İlankuşu', 'OK', 'Information') | Out-Null
