# İlankuşu özel bildirim sesi

Özgün 1,5 saniyelik WAV: [ilankusu_bildirim.wav](../ses/ilankusu_bildirim.wav). Mono PCM 16 bit, 24 kHz. Web ve yüklü PWA aynı dosyayı kullanır.

- Bildirim ve duyurular > Bildirim tercihleri: Sesi dinle, indir, uygulama açıkken özel sesi kullan. Varsayılan olarak kapalıdır; kullanıcı açıkça etkinleştirir ve kendi bildirim izni gerekir. Odakta olmayan sekmede ses çalmaz, 8 saniye içinde tekrar çalmaz. Web tarayıcısının ses izni gerekir.
- OneSignal Web Push arka planda işletim sistemi sesini kullanır; web SDK özel arka plan ses dosyası atayamaz. Standart bildirim teslimatı korunur. Cihaz destekliyorsa kullanıcı Android bildirim kanalı ayarlarında indirdiği WAV dosyasını seçebilir.
- Android yerel push'a geçişte: kaynak dosyayı Android uygulamasının `app/src/main/res/raw/ilankusu_bildirim.wav` konumuna ekle; Android OneSignal SDK ve platform kimlik bilgileri yapılandırıldığında yeni bir Android bildirim kanalı oluştur (eski kanalların sesini zorla değiştirme). OneSignal kategori ses kaynağı `ilankusu_bildirim` olmalı. Android tarafında kanalın sesini bildirimin kullanıcı ayarları yönetir. Yeni AAB, kapalı test ve gerçek cihaz arka plan testi gereklidir. Mevcut web aboneliklerini taşımadan silme veya kapatma.

Resmî kaynak: https://documentation.onesignal.com/docs/en/android-notification-categories
