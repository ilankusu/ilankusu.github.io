# KadroVar — Google Play yayın rehberi

Dec 3, 2026

KadroVar'ı abinin adına Google Play'e koymak için gerekenler: kim ne yapacak, mağaza metinleri, form cevapları. Görseller ayrı bir zip dosyasında.

## 1. Başlamadan önce

- **Hesap abinin adına açılacak.** Google Play Console'da kişisel geliştirici hesabı, abinin kendi Google hesabıyla, kendi kimliği ve banka/kredi kartıyla açılır. Mağazada "geliştirici" olarak onun adı görünür.
- **Ücret:** Bir kerelik 25 ABD doları.
- **Kimlik doğrulama:** Google, hesap sahibinden kimlik ve adres doğrulaması ister; telefon numarası da doğrulanır.
- **12 test kullanıcısı, 14 gün:** 13 Kasım 2023'ten sonra açılan kişisel hesaplarda, uygulama herkese açılmadan önce en az 12 kişinin kapalı teste katılıp 14 gün kesintisiz kalması gerekir. Bu süreyi takvime şimdiden koyun.
- **Not (memurluk):** Hesabın abinde olması, uygulamayı senin geliştirdiğin gerçeğini değiştirmez. Uygulama ücretsiz ve reklamsız olduğu sürece risk düşük; gelir elde edilmeye başlanırsa önce bir hukukçuya danış.

## 2. Kim ne yapacak

| Adım | Kim | Ne zaman |
| --- | --- | --- |
| Play Console hesabı açmak, ücreti ödemek, kimliği doğrulamak | Abin | İlk gün |
| Android paketini oluşturmak (PWABuilder, aşağıda) | Sen ya da abin | Hesap açılınca |
| assetlinks.json dosyasını Claude'a iletmek | Sen | Paket oluşunca |
| Doğrulama dosyasını siteye koymak, gizlilik sayfasını tamamlamak | Claude | Dosya gelince |
| Mağaza kaydını doldurmak (metinler ve cevaplar bu belgede) | Abin | Paketle birlikte |
| 12 test kullanıcısını kapalı teste eklemek | Abin | Hemen ardından |
| 14 gün sonra üretime (herkese açık) başvurmak | Abin | 15. gün |

## 3. Android paketini oluşturma (PWABuilder)

KadroVar bir web uygulaması; Play'e Google'ın "Trusted Web Activity" yöntemiyle girer. Paket, uygulamanın kendisini değil kadrovar-app.github.io adresini açan ince bir kabuktur; uygulamayı güncellediğimde Play'deki sürüm de kendiliğinden güncellenir.

1. Bilgisayarda **pwabuilder.com** adresini aç, kutuya `https://kadrovar-app.github.io` yaz, **Start**'a bas.
2. Puan ekranında **Package For Stores** → **Android** → **Generate Package**'a bas.
3. Seçenekler:
   - **Package ID:** `com.kadrovar.app` (sonradan değiştirilemez)
   - **App name:** KadroVar — Kamu İlanları ve KPSS
   - **Launcher name:** KadroVar
   - **App version:** 1.0.0, **Version code:** 1
   - **Display mode:** Standalone
   - **Notification delegation:** açık (bildirimler için)
   - **Signing key:** Create new; ad ve kuruluş alanlarına abinin adını yaz. Şifreyi bir yere not et.
4. **Download**'a bas. İnen zip'te şunlar olur: `.aab` dosyası (Play'e yüklenecek), `signing.keystore` ile `signing-key-info.txt` (imza anahtarı ve şifresi) ve `assetlinks.json`.
5. **`signing.keystore` ve şifresini kaybetme, kimseyle paylaşma.** Güncelleme gerekirse bu anahtar lazım. Bir USB belleğe ve bulut depolamaya yedekle.
6. **`assetlinks.json` dosyasının içeriğini bana gönder** (yalnızca bu dosyayı; keystore ya da şifreyi değil). Ben onu siteye `/.well-known/assetlinks.json` olarak koyarım; böylece uygulama tarayıcı çubuğu olmadan tam ekran açılır.

## 4. Play Console'da yapılacaklar

1. **Uygulama oluştur:** Ad "KadroVar — Kamu İlanları ve KPSS", varsayılan dil Türkçe, tür **Uygulama**, **Ücretsiz**.
2. **Kapalı test → Yeni sürüm:** PWABuilder'ın `.aab` dosyasını yükle. Play App Signing'i kabul et.
3. **Uygulama bütünlüğü → Uygulama imzalama:** "Uygulama imzalama anahtarı sertifikası"ndaki **SHA-256** değerini kopyalayıp bana gönder; assetlinks dosyasına onu da eklerim. Bunu yapmazsak Play'den inen uygulamanın üstünde adres çubuğu görünür.
4. **Mağaza kaydı:** Aşağıdaki metinleri ve zip'teki görselleri kullan.
5. **Uygulama içeriği** bölümündeki formlar: aşağıdaki cevaplar.
6. **Test kullanıcıları:** 12+ kişinin Gmail adresini kapalı test listesine ekle, katılım bağlantısını onlara gönder. Hepsi bağlantıdan "Test kullanıcısı ol"a basıp uygulamayı yüklemeli ve 14 gün kaldırmamalı. Ayrılan olabileceği için 15–20 kişi eklemek daha güvenli.
7. **14 gün sonra:** Kontrol paneli "Üretime erişim başvurusu"nu açar. Testle ilgili soruları kısaca cevaplayıp başvur; onay genelde birkaç gün sürer.

## 5. Mağaza kaydı metinleri

**Uygulama adı** (en fazla 30 karakter): KadroVar — Kamu İlanları

**Kısa açıklama** (en fazla 80 karakter): Memur ve sözleşmeli kamu ilanları, başvuru takvimi, bildirim ve KPSS robotu

**Tam açıklama:**

KadroVar, memur ve sözleşmeli kamu personeli alım ilanlarını tek yerde toplar. Resmî Gazete, Kariyer Kapısı, ÖSYM ve kurumların resmî sayfaları her gün kontrol edilir; yeni ilanlar şartları, tarihleri ve resmî metnin bağlantısıyla eklenir.

Neler var? • Sana uygun ilanlar: Mezuniyetini ve ilini seç, uygulama başvurabileceğin ilanları ayırsın. Puanını, bölümünü, yaşını ve belgelerini eklersen eşleşme daha isabetli olur. Birden fazla diploman varsa hepsini ekleyebilirsin. • Anında bildirim: Profiline uyan yeni ilan çıkınca telefonuna bildirim gelir. • Son başvuru takvimi: Başvurusu yaklaşan ilanlar, sınav ve sonuç tarihleri tek takvimde; takvimine ekleyebilir, hatırlatma kurabilirsin. • KPSS tercih robotu: Puanına ve başarı sırana göre geçmiş yerleştirme sonuçlarıyla şansını görürsün. • Araçlar: Taban puan atlası, "bu puanla nereye", puan hesaplama, branş sıralaması. • Duyurular: Sonuç, sınav ve düzeltme duyuruları zilde. • Sertifika rehberi: İlanlarda istenen belgelerin nereden ve nasıl alınacağı. • Başvuru hazırlık listesi, ilan karşılaştırma, benzer ilanlar ve WhatsApp'ta paylaşma.

Gizlilik: Hesap açmazsın; profil bilgilerin yalnızca kendi telefonunda saklanır. Reklam yoktur.

Önemli: KadroVar resmî bir devlet uygulaması değildir ve hiçbir kamu kurumuyla bağlantılı değildir. İlan bilgileri resmî kaynaklardan derlenir ve her ilanda resmî metne bağlantı verilir; başvuru şartları ve tarihler için her zaman resmî ilan metni esastır. Başvurular kurumların kendi sistemlerinden ya da e-Devlet'ten yapılır.

**Kategori:** Eğitim · **Etiketler:** Eğitim, Verimlilik **İletişim e-postası:** abinin e-postası (mağazada görünür) **Gizlilik politikası:** https://kadrovar-app.github.io/gizlilik.html

## 6. Uygulama içeriği formları

| Form | Cevap |
| --- | --- |
| Gizlilik politikası | https://kadrovar-app.github.io/gizlilik.html |
| Uygulama erişimi | Tüm işlevler giriş yapmadan kullanılabilir |
| Reklamlar | Uygulamada reklam yok |
| İçerik derecelendirmesi | Kategori: Referans, Haber veya Eğitim; şiddet, cinsellik, kumar vb. sorularının hepsine Hayır |
| Hedef kitle | 18 yaş ve üzeri |
| Haber uygulaması | Hayır |
| Devlet uygulamaları | Uygulama bir devlet kurumu tarafından ya da adına geliştirilmedi; açıklamada "resmî değildir" uyarısı var |
| Finansal özellikler, sağlık, VPN vb. | Hiçbiri |

**Veri güvenliği formu:**

- Veri toplanıyor mu? **Evet.** Paylaşılıyor mu? **Hayır.** Aktarım şifreli mi? **Evet** (HTTPS).
- Kullanıcı veri silme talep edebilir mi? Hesap olmadığı için uygulama verisi cihazdan "Profili sıfırla" ya da uygulamayı kaldırarak silinir.
- **Uygulama etkinliği → Uygulama etkileşimleri:** Toplanıyor; amaç **Analiz**; isteğe bağlı değil; anonim.
- **Cihaz veya diğer kimlikler:** Toplanıyor (bildirim kimliği); amaç **Uygulama işlevleri**; bildirim açılırsa.
- **Konum:** Toplanmıyor (yalnızca istatistikte ülke/şehir düzeyinde, IP saklanmadan; formda "yaklaşık konum: Analiz" olarak işaretlemek daha temkinli).
- **Kişisel bilgiler (ad, e-posta, telefon):** Toplanmıyor.
- Profil bilgileri (puan, doğum tarihi vb.) cihazdan çıkmadığı için "toplanan veri" sayılmaz.

## 7. Benden istenenler

1. Abinin **adı soyadı** ve mağazada görünecek **iletişim e-postası** → gizlilik sayfasındaki boşlukları doldururum.
2. PWABuilder'dan çıkan **assetlinks.json** içeriği.
3. Play Console'daki **uygulama imzalama SHA-256** değeri.
