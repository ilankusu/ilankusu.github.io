# KadroVar (eski adı KamuRadar) otomatik ilan kontrolü (her uyanışta uygulanacak)

Uygulama: https://claude.ai/artifact/W5bqmNxwN67ngj3WaeYQjj
Slug: eb7d77b5-7085-413e-9077-26b1c9754df2 (bu oturumda yapıldı; yalnızca bu oturum güncelleyebilir)
Dosyalar: index.html, manifest.json, icons/, data/ilanlar.json, data/kadrolar.json (yerelde /home/claude/kamuradar/). sw.js yalnızca mobil pakette (Claude içinde çalışmaz).
Mobil uygulama paketi: /home/claude/paket/kamuradar/ ve /home/claude/kamuradar-uygulama.zip (GitHub Pages için; README.md içinde kurulum adımları).
Kontrol saatleri: her gün 09.00, 17.00 ve 21.00 (İstanbul). 09.00'da o günün Resmî Gazete'si + Kariyer Kapısı; 17.00 ve 21.00'de Kariyer Kapısı, ÖSYM, MSB ve haberler. Sıra: 09.00 → 17.00 → 21.00 → ertesi gün 09.00.

## Kaynak ilkesi (kullanıcının isteği, 23 Kasım 2026)
İlanlar YALNIZCA resmî kaynaklardan güncellenir ve her ilan resmî ilan metnine bağlanır:
Resmî Gazete ilan bölümü, Kariyer Kapısı, MSB / Jandarma personel temin siteleri, ÖSYM, İŞKUR ve kurumların kendi siteleri (.gov.tr, .bel.tr, .edu.tr, kalkınma ajanslarının .org.tr siteleri).
Aracı ve haber siteleri (memurlar.net, kadroatlasi vb.) en fazla "ipucu" olabilir: oradan görülen bir ilan resmî kaynakta bulunmadan eklenmez ve hiçbir zaman kaynak olarak gösterilmez.
Resmî metin olduğu gibi kopyalanmaz: kendi cümlelerinle özetle, resmî metnin bağlantısını ver.

## Adımlar
1. Yerel dosya yoksa: mcp__claude-artifacts__read_file ile `paths: ["data/ilanlar.json"]` al, /home/claude/kamuradar/data/ altına kopyala. Değiştirmeden önce yedek al (/home/claude/guncelleme/ilanlar-<tarih>-oncesi.json).
2. Resmî kaynakları tara. resmigazete.gov.tr ve kariyerkapisi.gov.tr WebFetch'e kapalı (robots); yerleşik tarayıcıyı kullan (mcp__remote-devices__Claude_Browser__*; panel gizliyse önce resize_window 1000x1300).
   a. Resmî Gazete: son kontrolden bugüne her gün için https://www.resmigazete.gov.tr/ilanlar/eskiilanlar/YYYY/MM/YYYYMMDD-4.htm (Çeşitli İlanlar).
      Sayfayı javascript_tool içinde fetch ile al; Türkçe harfler bozuksa `new TextDecoder('windows-1254')` ile çöz, eşleştirmede toLocaleLowerCase('tr-TR') kullan.
      Ara: "alım ilanı", "giriş sınavı", "personel alım", "işçi alım", "temin", "sözleşmeli". PDF'ler YYYYMMDD-4-N.pdf.
      PDF okuma: adresi `#view=FitH` ile aç, navigate'ten sonra önce screenshot al, sonra zoom ile bölge bölge oku (PDF içinde tıklama çalışmaz; harici betik yükleme YOK).
      Takip edilen kurumlar için "İptal İlanı" ve "Düzeltme İlanı" da ara: iptal varsa kaydı sil, düzeltme varsa kaydı düzelt ve düzeltme ilanını resmi.ekler'e koy.
   b. Kariyer Kapısı: https://kariyerkapisi.gov.tr/isealim sayfasını aç (kendi sekmende; 4 sn bekle). Sayfadaki liste ilk 20 ilanı gösterir; TAM liste için aynı sayfada:
      `await (await iko.func.getAsyncFetchResult(iko.var.apiURL + "/ilan/SearchIlanPublic", {krM_ID: 0, searchText: "", il: "0", ilanTuru: "0"}, "POST")).json()`
      → [{guid, kurumAdi, ilanBaslik, basTarih, bitTarih, basvuruLinki}]. Yeni ve takip edilen her ilan için:
      `await (await iko.func.getAsyncFetchResult(iko.var.apiURL + "/ilan/GetIlanPreviewPublic", {ilanGuid: "<guid>"}, "POST")).json()`
      → ilanBaslik, kurumAdi, ilN_NO, basTarih, bitTarih, basvuruLinki / eDevletServisURL, ilanMetni (bazen boş: o zaman metni RG'den oku). Tarihler bu kayıttan alınır.
   c. https://personeltemin.msb.gov.tr/Anasayfa/Duyurular (duyuru ayrıntısını önce bu sayfayı açıp sonra aç; doğrudan açılışta bir kez 404 görüldü), https://personeltemin.jandarma.gov.tr,
      ÖSYM ana sayfa duyuruları, İŞKUR e-Şube kamu ilanları (AcikIsIlanDetay.aspx?uiID=…: özel şartlar herkese açık, kadro sayısı/yer/tarih girişle görünür).
      Arama formu doldurup gönderme (İŞKUR araması gibi) yapma; yalnızca bilinen ilan adreslerini oku.
   Tarayıcıda her zaman kendi sekmeni aç (preview_start) ve işin bitince resize_window preset "desktop" yapıp sekmeyi kapat: "seed" sekmesini başka zamanlanmış görevler (Bibi Buzz TV, Buzun Ötesinde) kullanıyor.
   Belediye ve ajans ilanları çoğu zaman bir ay önce yayımlanıp başvuruyu sonraki ay alır: Resmî Gazete'de bu ayı ve önceki ayı da gözden geçir.
3. Sadece kamu: bakanlıklar ve bağlı kuruluşlar, devlet üniversiteleri (idari/sözleşmeli/işçi), belediyeler ve il özel idareleri, KİT'ler, bağımsız kurumlar, kalkınma ajansları, ÖSYM merkezi yerleştirme, İŞKUR kamu işçi ilanları.
   YALNIZ MEMUR VE SÖZLEŞMELİ PERSONEL KADROLARI eklenir (kullanıcı isteği, 29 Kasım): işçi ilanları (sürekli/geçici, İŞKUR dahil), kalkınma ajansı (iş sözleşmesi) ve proje bazlı personel ilanları EKLENMEZ.
   Hariç: vakıf/özel üniversiteler, öğretim üyesi/elemanı ilanları, belediye şirketleri (A.Ş.), özel sektör, görevde yükselme/unvan değişikliği, yurt dışı lisansüstü bursları, yalnız sınav çağrısı (başvurusu kapalı) duyuruları.
4. data/ilanlar.json'da olmayan her yeni ilan için resmî metni okuyup mevcut kayıtlarla aynı şemada kayıt yaz:
   id, kurum, kurumKisa, kurumTuru, ikon (shield/building/graduation/scales/city/anchor/chart/code/hardhat/leaf/cross/calendar/truck),
   baslik, kadroSayisi, posterAlt, tur (kpssli | kpsssiz | isci), statu, ogrenim[] ("ortaogretim" | "onlisans" | "lisans"; boş = öğrenimden eleme yok), kpss{gerekli, puanTurleri, taban, aGrubu, yil, aciklama},
   yas{aciklama, kurallar[{ogrenim, enErken, enGec, metin?, kapsam?}]} (yaş sınırı varsa MUTLAKA kural yaz: uygulama profildeki doğum tarihini buna göre "Yaşın uygun / Yaş sınırını aşıyorsun" diye gösterir;
     enErken = en erken doğum tarihi (üst yaş sınırı), enGec = en geç doğum tarihi (alt sınır, ör. son başvuru gününde 18), metin = sınırın okunur hâli (ör. "son başvuru gününde 18 yaşını doldurmuş olanlar"),
     kapsam = sınır yalnız bir kadro içinse kadro adı (ör. "İnfaz ve koruma memuru"; aşılırsa ilan elenmez, "bazı kadrolara uymuyor" der); sınır yoksa aciklama'ya "İlanda yaş sınırı yok" yaz), bolumTags (null = ilandan kontrol, [] = her bölüm; grup etiketi (iibf, muhendislik, hukuk…) ya da yalnız belli bölümler için "b:<bölüm-id>", ör. "b:isletme", "b:makine-muh"; kimlikler index.html'deki BOLUMLER listesinde), bolumAciklama, sartlar[], dagilim[],
   basvuru{baslangic, bitis (ISO +03:00; saat yoksa 00:00 ya da 23:59), yontem, adres, adresUrl, ucret}, secim, takvim[{tarih, olay}], kisa[4 x {e, d}], eklenme (resmî ilk yayın tarihi),
   iller[] (["*"] = Türkiye geneli; il adları index.html'deki ILLER yazımıyla; ilanda yer yoksa []), cinsiyet (yalnızca tek cinsiyete açıksa "erkek" | "kadin").
   yerNot (iller ['*'] ya da boşsa ZORUNLU, 29 Kasım): alımın nerede yapıldığını tek cümleyle yaz (ör. "81 ilde valilik ve kaymakamlıklar", "görev yerleri ilan ekindeki listede").
   duyurular (isteğe bağlı, 26 Kasım'dan beri): [{tarih: "YYYY-AA-GG", baslik: "Sınava çağrılanlar listesi yayımlandı", url: resmî duyuru adresi}] — takip edilen ilanların sınav listesi, sonuç, itiraz, belge teslimi duyuruları.
     Her kontrolde başvurusu bitmiş ama süreci süren ilanların kurum sitesi / Kariyer Kapısı duyurularına bak; yeni duyuruyu ekle (uygulama takip edenlere bildirir). Duyuru metnini kopyalama, tek cümle başlık yaz.
   belgeler (isteğe bağlı): seçenek grupları, her grup "bunlardan biri yeter"; kimlikler index.html'deki BELGELER kataloğundan (ehliyet-b, src, psikoteknik, bilgisayar, guvenlik-silahsiz / guvenlik-silahli, prog-iki-dil, ustalik …).
   dil (isteğe bağlı; YDS şartı varsa): {"diller": ["İngilizce"], "enAz": 70, "not": "..."}.
   ZORUNLU resmî alanlar:
     resmi: {
       baslik: resmî başlık (Kariyer Kapısı'nda ilanBaslik),
       yayin: "Resmî Gazete" | "Kariyer Kapısı" | "MSB Personel Temin Sistemi" | "ÖSYM" | "İŞKUR" | "Kurum sitesi (Kurum adı)",
       tarih: "YYYY-AA-GG" (resmî yayın), ilanNo (varsa, ör. ILN00003015),
       metinUrl: resmî metnin KENDİSİ (RG PDF'i, Kariyer Kapısı IlanDetay, MSB duyurusu, İŞKUR ilan detayı, kurum PDF'i; ana sayfa değil),
       basvuruUrl: e-Devlet hizmeti ya da başvuru sayfası (varsa),
       ekler: [{ad, url}] (RG PDF'i, kılavuz, düzeltme ilanı, kurum duyurusu),
       kontrol: "YYYY-AA-GG" (YALNIZCA kaydı resmî metinle karşılaştırdıysan; yoksa yazma)
     }
     resmiLink = resmi.metinUrl
     kaynaklar = [{ad: "Resmî ilan metni — <yayin>, <tarih>", url: metinUrl}, {ad: "Başvuru sayfası", url: basvuruUrl}, ...ekler] — yalnız resmî alan adları.
   Bilinmeyeni uydurma; "ilanda" diye yaz. Tarih ve sayıları resmî metinden al.
5. Var olan kayıtları resmî kaynakla eşitle: Kariyer Kapısı tarih değişikliği, RG iptal/düzeltme ilanı, kılavuz yayımı. resmi.kontrol alanı olmayan ve başvurusu açık kayıtları sırayla resmî metinle karşılaştır ve kontrol tarihini yaz
   (23 Kasım 08.47 itibarıyla bekleyenler: msb-astsubay-2026 ve msb-bando-astsubay-2026 (kılavuz okunmadı; 23 Kasım'da kapanıyor), karayollari-9-bolge-isci-1 ve kalecik-ogretmenevi-sofor-1 (İŞKUR ayrıntısı girişle görünüyor; 23–24 Kasım'da kapanıyor)).
   Resmî kaynağı bulunamayan kayıt silinir. Bitişinden 10 günden fazla geçmiş ilanları sil. omu-surekli-isci-21: İŞKUR ilanları yayımlanınca tarihleri ve İŞKUR bağlantılarını ekle.
6. meta.sonKontrol = şimdi, meta.sonrakiKontrol = bir sonraki kontrol saati. JSON'u doğrula (python json.load) ve `node tools/resmi-kontrol.mjs` → "Resmî kaynak denetimi geçti" görmeli.
   Hızlı test: /home/claude/kamuradar içinde `python3 -m http.server 8765 --bind 127.0.0.1` (arka planda) ve
   `PW_PATH=/opt/npm-tools/node_modules/playwright node tools/veri-test.mjs http://127.0.0.1:8765/ <yeni-id,...> <şimdi ISO>` → "hatalar: yok" görmeli.
   index.html değiştiyse ayrıca tools/profil-test.mjs ve tools/mobil-test.mjs çalıştır.
7. Yayınla: get_artifact ile version al; publish_files(slug, base_version, mode "patch", files [{as: "data/ilanlar.json", path: ".../data/ilanlar.json"}]).
   Mobil paket: data/ilanlar.json'u /home/claude/paket/kamuradar/data/ altına da kopyala ve zip'i yeniden oluştur.
   OTOMATİK GÜNCELLEME (30 Kasım): depodaki .github/workflows/oto-guncelle.yml her gün 07.20/13.20/19.20'de .github/oto-guncelle.mjs'i çalıştırır, data/duyurular.json (ÖSYM KPSS duyuruları) ve data/canli.json'u (Kariyer Kapısı) yazıp commit'ler.
   GitHub sunucuları yurt dışında olduğu için Kariyer Kapısı (bağlantı zaman aşımı) ve MSB (bağlantı kapatılıyor) şu an ALINAMIYOR; yalnız ÖSYM çalışıyor. Bu yüzden Kariyer Kapısı ve MSB kontrolü yine bizim kontrollerimizde.
   Depoya göndermeden ÖNCE mutlaka `git -C /home/claude/kadrovar-app.github.io pull --rebase` yap (otomatik commit'ler olabilir).
   TELEFON UYGULAMASI (26 Kasım'dan beri yayında): https://kadrovar-app.github.io — depo kadrovar-app/kadrovar-app.github.io, klon /home/claude/kadrovar-app.github.io
   (klon yoksa önce add_repo(owner kadrovar-app, repo kadrovar-app.github.io, access push), sonra git clone --depth 1). Her kontrolde data/*.json'u klona kopyala,
   `git -c user.name=KadroVar -c user.email=kadrovar-app@users.noreply.github.com commit -am "İlanlar güncellendi (tarih saat)"` ve `git -c push.negotiate=true push`.
   index.html değişirse onu da kopyala ve klondaki sw.js'de SURUM'u yeni tarihle değiştir (yüklü telefonlar yeni sürümü kendiliğinden alır). .github/ ve tools/ klasörlerini oraya koyma.
   Kullanıcı GitHub deposunu bağladıysa (ör. ebrukuskilic/kamuradar, add_repo ile push erişimi): klonda data/ilanlar.json'u güncelle, "İlanlar güncellendi (tarih saat)" mesajıyla commit edip push et; GitHub Pages'teki uygulama böylece güncel kalır.
   Bu push, depoda Telegram kurulumu yapıldıysa .github/workflows/telegram.yml'i tetikler ve yeni ilanlar kanala kendiliğinden gider (bot anahtarı yalnızca GitHub gizli değerlerinde; sen mesaj gönderme).
   Kullanıcı kanal adresini verdiyse meta.telegram = "https://t.me/<kanal>" yaz; uygulamada "Telegram kanalına katıl" düğmesi çıkar.
   index.html değişirse: sw.js içindeki SURUM'u yeni tarihle değiştir, index.html'i hem artifact'e hem pakete/depoya koy.
7b. Site önizlemesini de güncelle: `bash /home/claude/kamuradar/tools/site-kur.sh` (sayfaları /home/claude/site/kadrovar altına yeniden üretir). Sonra get_artifact("975aa2ae-0491-424b-a66b-81b7c16b1f3e") ile version al ve publish_files(mode "patch") ile değişen dosyaları gönder: index.html, ilanlar.html, sertifikalar.html, sitemap.xml, feed.xml, data/ilanlar.json ve yeni ya da değişen her ilan/<id>.html. Veriden silinen ilanların sayfalarını `remove` ile kaldır. (Kullanıcı siteyi GitHub'a taşıdıysa oradaki iş akışı sayfaları kendisi üretir; o durumda yalnızca data/ilanlar.json'u depoya göndermek yeter.)
7c. Masaüstü uygulaması (Windows, kullanıcı 26 Kasım'da istedi): kaynak /home/claude/masaustu/kaynak, paket `bash /home/claude/kamuradar/tools/masaustu-kur.sh` → /home/claude/KadroVar-Masaustu.zip.
    index.html değiştiyse paketi yeniden üret (kullanıcıya yalnız istenince ya da önemli bir değişiklikte gönder).
    Uygulama %LOCALAPPDATA%\KadroVar\uygulama\ altında çalışır ve veriyi uygulama\veri\*.js dosyalarından okur; saat başı kendi güncelleyicisi Kariyer Kapısı listesini (veri\canli.js) alır.
    İncelenmiş ilan verisini oraya yazmak için: get_device_info → connectedFolders içinde ...\AppData\Local\KadroVar varsa paketteki uygulama/veri/ilanlar.js, kadrolar.js, sertifika-rehberi.js dosyalarını /mnt/user-data/outputs/ altına kopyala ve device_commit_files ile ...\AppData\Local\KadroVar\uygulama\veri\ altına yaz (force=true; canli.js'ye dokunma). Klasör bağlı değilse bu adımı atla; izin isteğini yalnız kullanıcı oturumdayken bir kez yap.
8. Yeni ilan varsa SendUserMessage ile kısa liste (kurum, kadro, son başvuru, resmî kaynak) + uygulama linki; ayrıca PushNotification (200 karakteri geçmesin). Yeni yoksa tek satır not yeter, bildirim gönderme.
9. send_later ile bir sonraki kontrolü kur (initiation: human_schedule), mesaj: "KadroVar (eski adı KamuRadar) otomatik ilan kontrolü zamanı. /home/claude/kamuradar/tools/GUNCELLEME.md'deki adımları uygula."
10. KPSS-2026/2 tercih kılavuzu (tercihler 17–24 Aralık) yayımlanırsa kaydı güncelle (resmi.metinUrl = kılavuz) ve kullanıcıya ayrıca haber ver; taban puan verisi çıkarsa data/kadrolar.json'u da güncelle.
    Sağlık Bakanlığı'nın büyük personel alımı için resmî ilan ya da kılavuz yayımlanırsa (23 Kasım'da resmî metin olmadığı için kayıt silindi) yeni kayıt olarak ekle.

TELEFON BİLDİRİMİ (OneSignal): data/ilanlar.json'a yeni ilan id'si eklenip kadrovar-app.github.io'ya push edilince
.github/workflows/bildirim.yml abonelere otomatik bildirim gönderir (1–3 ilan ayrı ayrı, fazlası özet). Ek işlem gerekmez.
Test: gh api -X POST repos/kadrovar-app/kadrovar-app.github.io/actions/workflows/bildirim.yml/dispatches -f ref=main -f 'inputs[test]=evet'
Anahtar GitHub secret ONESIGNAL_API_KEY'de (kullanıcı ekledi); asla koda/sohbete yazma. App ID: 45fa98e4-e855-459f-8f2f-b2826e92be55.
Bildirim hedefleme: ilan.ogrenim'deki en alt düzeyden yukarısı (ortaogretim→onlisans→lisans) bildirim alır. İlan metni yalnızca o düzeyin mezunlarını kabul ediyorsa (ör. "sadece lise mezunu", "üst öğrenim mezunları başvuramaz") ilana "sadeceDuzey": true ekle.

## 4 Aralık 2026 sonrası yayın akışı
- Düzenle: /home/claude/kamuradar/data/ilanlar.json (indent=2) ve index.html → depoya kopyala → depo kökünde `bash tools/yayinla.sh "mesaj + attribution satırları"`.
- yayinla.sh: veri-denetim + resmi-kontrol çalıştırır (hata → durur), kabuk değiştiyse sw.js SURUM'u otomatik artırır, commit/pull/push yapar. Sonra sw.js'yi paket klasörüne geri kopyala.
- Kaynak her zaman resmî metin (RG / kurumun kendi sitesi / Kariyer Kapısı). memurlar.net yalnız ipucu.
- Süresi 10 günden önce biten ilan silinir; sınav süreci sürüyorsa "surecDevam": true.
- Bakım rehberi depoda: DEVIR.md.

## İşçi ve diğer ilanlar (9 Aralık 2026'dan itibaren)
- Dosya: data/diger-ilanlar.json; uygulamada İlanlar sayfasındaki "İşçi ve diğer" sekmesinde gösterilir.
- Kapsam: yalnız DAİMİ kadrolar ve aylık net yaklaşık 65 bin TL ve üstü: kamu sürekli (4/D) işçisi, KİT/kamu şirketi personeli, kalkınma ajansı, devlet üniversitesi akademik kadroları. Geçici, mevsimlik, TYP/İUP, belediye şirketi ve vakıf üniversitesi ilanları ALINMAZ.
- Alanlar: id, kategori (isci|kit|ajans|akademik), kurum, baslik, kadroSayisi, iller, ogrenimMetin, secim, baslangic, bitis (ISO, +03:00), aciklama, kaynakUrl (resmî: İŞKUR e-Şube, Kariyer Kapısı, Resmî Gazete ya da kurum sitesi), eklenme.
- Her kontrolde: yeni ilanları ekle; bitişi 10 günden eski olanları sil; meta.sonKontrol'ü güncelle.

## Uygunluk verisi kuralları (14 Aralık 2026'dan itibaren — Gazi yaş hatasından sonra)
Uygulama, veride olmayan şartı göremez ve "uygun" der. Her yeni ilanda:
- **Yaş:** Metinde yaş ya da doğum tarihi şartı varsa `yas.kurallar` MUTLAKA dolu olmalı (`ogrenim`, `enErken`/`enGec` YYYY-AA-GG). Pozisyona göre değişip girilemiyorsa `"yas": {"metinde": true, ...}` yaz. Tabloyu okuyamadıysan ilanı yayınlama ya da `metinde: true` ile işaretle; asla boş bırakma.
- **Cinsiyet:** Tek cinsiyetse `"cinsiyet": "erkek"|"kadin"`; öğrenim düzeyine göreyse `"cinsiyetDuzey": {"ortaogretim": "erkek"}`; pozisyona göreyse kisa'ya `{"e":"Şart","d":"Bazı pozisyonlar yalnız erkek/kadın"}`.
- **KPSS asgari puanı:** `kpss.taban` (tek) ya da `kpss.tabanlar` ({"P3":70,"P94":60}).
- **Bölüm:** Belirli bölüm varsa `bolumTags` doldur. Bölüm şartı gerçekten yoksa `bolumTags: []` + `"bolumSerbest": true`. Pozisyona göre/tabloda ise `bolumTags: null` (uygulama "Kontrol et" der).
- **Ehliyet:** `"belgeler": [["ehliyet-b"]]`. Deneyim/boy-kilo/lisansüstü şartı: kisa'ya `Deneyim` / `Şart` satırı.
- `tools/veri-denetim.mjs` bu kuralların çoğunu HATA olarak yakalar; hata varken yayın yapılmaz.
