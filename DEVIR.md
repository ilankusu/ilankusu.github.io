# İlankuşu devir ve bakım rehberi

Bu belge İlankuşu'nu devralan kişi için hazırlandı. Uygulama tek bir web sayfasıdır (PWA). Sunucu yoktur, her şey bu GitHub deposunda durur ve GitHub Pages'te yayınlanır.

## 1. Hesaplar ve devir sırası

| Hizmet | Ne işe yarar | Devirde yapılacak |
|---|---|---|
| GitHub (`kadrovar-app` organizasyonu) | Kod, veri, yayın (Pages), otomatik işler (Actions) | Yeni sahibi organizasyona **Owner** olarak ekle, sonra eski sahibi çıkar |
| OneSignal (App ID `45fa98e4-…be55`) | Telefon bildirimleri | Yeni sahibi uygulamaya **Admin** ekle, yeni bir REST API anahtarı üret, GitHub'da `Settings → Secrets → Actions → ONESIGNAL_API_KEY` değerini yenisiyle değiştir, eski anahtarı sil |
| Umami Cloud (website ID `68ce6efb-4edf-4408-942c-70db25730780`) | Anonim ziyaret istatistiği | Siteyi yeni sahibin hesabına aktar (Umami → Settings → Websites → Transfer) ya da yeni hesapta yeni site açıp `index.html` içindeki ID'yi değiştir |
| Alan adı (ilankusu.com) | Kalıcı adres | Yeni sahibin adına kayıt (bkz. bölüm 4) |
| Google Play Console | Android uygulaması | Geliştirici hesabı yeni sahibin adına açılır (bkz. bölüm 5) |

Şifreler ve anahtarlar bu depoya **asla** yazılmaz. Anahtarlar yalnız GitHub Secrets'ta durur.

## 2. Günlük ilan kontrolü (her gün 09.00, 17.00, 21.00)

1. **Resmî Gazete → İlanlar → Çeşitli İlanlar** bölümünde üniversite dışındaki tüm personel alım ilanlarına bak (üniversitelerin sözleşmeli personel ilanları da eklenir, öğretim üyesi ilanları eklenmez).
2. **Kariyer Kapısı** (kariyerkapisi.gov.tr/ilan-ara) yeni kamu işe alım ilanları.
3. **MSB Personel Temin** (personeltemin.msb.gov.tr) ve **ÖSYM** duyuruları. ÖSYM ve MSB duyuruları `oto-guncelle` işiyle `data/duyurular.json` dosyasına otomatik de yazılır.
4. Belediye ilanları için ilan siteleri yalnız **ipucu** olarak kullanılabilir. Kaynak olarak mutlaka belediyenin kendi sitesindeki ya da Resmî Gazete'deki **resmî metin** bağlanır (`tools/resmi-kontrol.mjs` aracı/haber sitesi bağlantısını reddeder).
5. Yeni ilanı `data/ilanlar.json` içine ekle (şema: bölüm 3), `meta.sonKontrol` alanını o anın saatiyle güncelle.
6. Depo kökünde: `bash tools/yayinla.sh "Kısa açıklama"`. Bu komut denetimleri çalıştırır; hata varsa göndermez.
7. Yeni ilan id'leri push edildiğinde **bildirim otomatik gider** (`.github/workflows/bildirim.yml`).

Kontrol 30 saatten uzun süre yapılmazsa `bayat-veri` işi depoda otomatik bir Issue açar.

**Silme kuralı:** Başvurusu 10 günden önce bitmiş ilan silinir. Sınav/sonuç süreci süren ilanlar `"surecDevam": true` ile tutulur, süreç bitince silinir.

## 3. İlan kaydı (data/ilanlar.json) – önemli alanlar

- `id`: benzersiz, küçük harf, tireli (ör. `gerede-bld-zabita-1`). Eklemeden önce aynı id ya da aynı kurum+başlık var mı bak.
- `kurum`, `kurumKisa`, `kurumTuru`, `baslik`, `kadroSayisi`
- `tur`: `kpssli` / `kpsssiz`; `statu`: ör. "657 sayılı Kanun 4/B sözleşmeli personel"
- `ogrenim`: `ortaogretim` / `onlisans` / `lisans` listesi. Başvurabilecek tüm düzeyleri listele; bildirim yalnız bu düzeylere gider. İlan üst düzey mezunlarını da açıkça kabul ediyorsa `"ustDuzeyKabul": true` ekle.
- `kpss`: `puanTurleri` (P3, P93, P94 …), `taban` (en düşük puan), `aciklama`
- `yas`: `aciklama` ve `kurallar` (`ogrenim`, `enErken` doğum tarihi). Yaş sınırı yoksa açıklamada belirt.
- `basvuru`: `baslangic`, `bitis` (ISO tarih-saat, +03:00), `yontem`, `adresUrl`
- `takvim`: `{tarih, olay}` listesi; `iller`: il adları ya da tüm Türkiye için `["*"]`
- `resmi`: `baslik`, `yayin`, `tarih`, `metinUrl` (resmî metin), `kontrol` (son karşılaştırma tarihi)
- `kaynaklar`: ilk kaynak resmî ilan metni olmalı.

`data/kadrolar.json`: tercih robotunun kullandığı ÖSYM merkezi yerleştirme taban/tavan puanları. Yeni yerleştirme sonuçları açıklanınca (ÖSYM "sayısal bilgiler" belgesi) güncellenir.

## 4. Alan adını bağlama (ilankusu.com)

1. Alan adını yeni sahibin adına bir kayıt firmasından al.
2. DNS'te: `A` kayıtları → `185.199.108.153`, `185.199.109.153`, `185.199.110.153`, `185.199.111.153`; `www` için `CNAME` → `ilankusu.github.io`.
3. Depo kökünde tek satırlık `CNAME` dosyası oluştur: `ilankusu.com` (DNS çalışmadan önce ekleme; site açılmaz).
4. GitHub → Settings → Pages → Custom domain: `ilankusu.com`, **Enforce HTTPS** işaretle.
5. GitHub → Settings → Secrets and variables → Actions → **Variables** → `SITE_URL` = `https://ilankusu.com` (bildirim bağlantıları için).
6. `index.html` içindeki `og:url`/`og:image`, `robots.txt` ve `sitemap.xml` adreslerini yeni adresle değiştir.
7. OneSignal → Settings → Web: Site URL'yi yeni adres yap. (Eski adresteki aboneler GitHub'ın otomatik yönlendirmesiyle siteye gelir ama bildirime yeniden izin vermeleri gerekebilir.)

Bu adımlar **Play Store'a çıkmadan önce** yapılmalı; Play uygulaması alan adına bağlanır.

## 5. Google Play (TWA)

1. Play Console'da yeni sahibin adına kişisel geliştirici hesabı (bir kerelik ücret, kimlik doğrulaması).
2. pwabuilder.com → site adresi → Android paketi. Paket adı: `com.ilankusu.app`. İmza anahtarını (keystore) ve şifresini **yalnız yeni sahip** saklar.
3. PWABuilder'ın verdiği `assetlinks.json` dosyasını depoda `.well-known/assetlinks.json` olarak ekle. Play App Signing açıksa Play Console → Uygulama bütünlüğü bölümündeki SHA-256 parmak izini de bu dosyaya ekle.
4. Kişisel hesaplarda üretime çıkmadan önce en az 12 test kullanıcısıyla 14 gün **kapalı test** gerekir.
5. Mağaza açıklamasına "İlankuşu resmî bir kurum uygulaması değildir; ilanlar resmî kaynaklardan derlenir" uyarısını ve gizlilik politikası bağlantısını (`/gizlilik.html`) ekle. Veri güvenliği formunu gizlilik politikasıyla tutarlı doldur (hesap yok, anonim istatistik, bildirim kimliği).

## 6. Dosyalar

| Dosya | İçerik |
|---|---|
| `index.html` | Uygulamanın tamamı (arayüz, tercih robotu, profil) |
| `sw.js` | Çevrimdışı çalışma; `SURUM` her kabuk değişikliğinde artar (`yayinla.sh` otomatik yapar) |
| `data/ilanlar.json`, `data/kadrolar.json`, `data/sertifika-rehberi.json`, `data/duyurular.json` | Veri |
| `kur.html`, `gizlilik.html`, `kullanim.html` | Kurulum rehberi, gizlilik politikası, kullanım koşulları |
| `tools/yayinla.sh`, `tools/veri-denetim.mjs`, `tools/resmi-kontrol.mjs` | Yayın ve denetim |
| `.github/workflows/` | `bildirim` (yeni ilan bildirimi), `oto-guncelle` (ÖSYM/MSB duyuruları), `denetim` (her push'ta veri denetimi), `bayat-veri` (kontrol durursa uyarı) |

Gizlilik sayfasındaki iletişim e-postası ve `index.html` içindeki `ILETISIM_EPOSTA` sabiti yeni sahibin e-postasıyla doldurulmalıdır (ilanlardaki "hata bildir" bağlantısı bu e-postayla açılır).
