"""
İlan Kuşu (ilankusu.com) — Gemini AI İlan Ayrıştırıcı (google-genai >= 3.8.0)
Ham HTML metinlerini ve Resmî Gazete PDF dosyalarını yapılandırılmış JSON şemasına dönüştürür.
"""
from __future__ import annotations

import base64
import os
import json
import subprocess
import sys
from typing import Literal, Optional

from google import genai
from pydantic import BaseModel, Field


class YapilandirilmisIlan(BaseModel):
    kamu_personel_ilani_mi: bool = Field(
        description="Memur, sözleşmeli personel veya kamu işçisi alımı ise true; akademik/öğretim üyesi, ihale, duyuru veya özel sektör ise false."
    )
    duzeltme_veya_iptal_mi: bool = Field(default=False, description="Daha önce yayımlanmış bir personel veya akademik kadro ilanını değiştiren / iptal eden duyuru ise true; yeni ilan olarak kaydedilmez.")
    ilan_turu: Optional[Literal["memur", "sozlesmeli", "isci", "kit"]] = Field(default=None, description="Resmî statü; daimi işçi ise isci, belirsizse null.")
    basvuru_baslangic_tarihi: Optional[str] = Field(default=None, description="İlanda açıkça belirtilen başlangıç tarihi ISO-8601 +03:00; bilinmiyorsa null.")
    son_basvuru_saati_belirsiz: bool = Field(default=False, description="Kesin son başvuru saati ilanda yoksa true.")
    kurum_adi: str = Field(description="Alımı yapan kamu kurumunun tam resmî adı.")
    kadro_unvani: str = Field(description="Alınacak kadro veya unvanların kısa özeti (ör. 'Büro Personeli, Teknisyen').")
    kpss_turu: list[str] = Field(
        default_factory=list,
        description="Gerekli KPSS puan türleri (ör. ['P3', 'P93', 'P94']). KPSS şartı yoksa boş liste [].",
    )
    taban_puan: Optional[float] = Field(
        default=None,
        description="En düşük KPSS taban puanı (ör. 60.0 veya 70.0). KPSS yoksa null.",
    )
    max_yas: Optional[int] = Field(
        default=None,
        description="Üst yaş sınırı tam sayı (ör. 35). Yaş sınırı yoksa null.",
    )
    egitim_sartlari: list[Literal["ortaogretim", "onlisans", "lisans"]] = Field(
        default_factory=list,
        description="Kabul edilen öğrenim düzeyleri: ortaogretim, onlisans, lisans.",
    )
    ehliyet_sarti: list[str] = Field(
        default_factory=list,
        description="İstenen ehliyet veya sürücü belgeleri (ör. ['B', 'D', 'SRC']). Yoksa [].",
    )
    son_basvuru_tarihi: str = Field(
        description="Son başvuru tarihi ISO-8601 formatında +03:00 saat dilimiyle (ör. '2026-12-31T23:59:00+03:00')."
    )
    ilan_linki: str = Field(description="İlanın resmî kaynak URL adresi.")
    kadro_sayisi: Optional[int] = Field(default=None, description="Toplam alınacak personel sayısı.")
    iller: list[str] = Field(
        default_factory=lambda: ["*"],
        description="Görev yapılacak iller (ör. ['Ankara', 'İstanbul']). Türkiye geneli veya tüm iller ise ['*'].",
    )
    ozet: str = Field(description="Aday için 1-2 cümlelik özgün Türkçe özet.")


SISTEM_TALIMATI = """Sen İlan Kuşu (ilankusu.com) için çalışan kamu personeli ilan analiz uzmanısın.
Verilen resmî ilan metnini veya PDF belgesini dikkatle oku ve yalnızca metinde geçen gerçek bilgilere dayanarak JSON çıktısı üret.
Kurallar:
- Metinde olmayan puan, yaş veya ehliyet şartı UYDURMA; belirtilmemişse null veya [] bırak.
- Sadece devlet kurumlarının memur, sözleşmeli (4/B), KİT, uzman yardımcısı veya kamu işçisi alımları için kamu_personel_ilani_mi=true dön.
- Yalnız akademik, ihale, tebligat ve vakıf üniversitesi ilanlarında kamu_personel_ilani_mi=false dön. Aynı PDF birden fazla ilan içerebilir; akademik bölümleri atla, memur/4B veya daimi kamu işçisi alımını ayrıştır. İlanları birbirine karıştırma.
- Önceki bir personel veya akademik alım ilanını değiştiren veya iptal eden resmî düzeltmelerde duzeltme_veya_iptal_mi=true dön. Bu yeni kadro değildir; kamu_personel_ilani_mi=false dön ve düzeltme/iptal başlığını özette belirt. Bilanço, ihale veya ilgisiz metin için her iki alan false olmalıdır.
- Son başvuru tarihi kılavuzda yoksa boş bırak; sınav tarihi ve sonuç duyurusu son başvuru yerine geçmez.
- Son başvuru günü verilmiş fakat saat verilmemişse 23:59:00+03:00 kullan ve son_basvuru_saati_belirsiz=true yaz. Başlangıç tarihi yoksa uydurma; null bırak.
- Özet cümlesini kendi ifadelerinle yaz, metni kopyalama.
"""


def ilani_ayristir(
    *,
    ilan_linki: str,
    baslik: str,
    ham_metin: str = "",
    pdf_bytes: Optional[bytes] = None,
    model: str = "gemini-helium",
) -> YapilandirilmisIlan:
    """Ham metin veya PDF içeriğini Gemini Interactions API ile yapılandırılmış JSON'a çevirir."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY ortam değişkeni tanımlı değil.")

    client = genai.Client(api_key=api_key)
    girdi: list[dict] = []

    if pdf_bytes:
        girdi.append(
            {
                "type": "document",
                "data": base64.b64encode(pdf_bytes).decode("utf-8"),
                "mime_type": "application/pdf",
            }
        )

    metin_blok = (
        f"Resmî İlan Linki: {ilan_linki}\n"
        f"Başlık: {baslik}\n\n"
        f"İlan Metni:\n{ham_metin[:35000]}"
    )
    girdi.append({"type": "text", "text": metin_blok})

    interaction = client.interactions.create(
        model=model,
        system_instruction=SISTEM_TALIMATI,
        input=girdi,
        store=False,
        response_format={
            "type": "text",
            "mime_type": "application/json",
            "schema": YapilandirilmisIlan.model_json_schema(),
        },
    )

    sonuc = YapilandirilmisIlan.model_validate_json(interaction.output_text)
    if not sonuc.ilan_linki:
        sonuc.ilan_linki = ilan_linki
    return sonuc


def ilani_ayristir_sureli(*, ilan_linki: str, baslik: str, ham_metin: str = "",
                          pdf_bytes: Optional[bytes] = None) -> YapilandirilmisIlan:
    """Keep the scheduled scanner alive even if a remote model call hangs."""
    payload = {"ilan_linki": ilan_linki, "baslik": baslik, "ham_metin": ham_metin[:35000],
               "pdf": base64.b64encode(pdf_bytes).decode("ascii") if pdf_bytes else None}
    try:
        child = subprocess.run([sys.executable, __file__], input=json.dumps(payload),
                               capture_output=True, text=True, encoding="utf-8", timeout=75)
    except subprocess.TimeoutExpired:
        raise TimeoutError("AI ayrıştırma 75 saniyeyi aştı") from None
    if child.returncode:
        raise RuntimeError("AI ayrıştırma alt işlemi başarısız")
    return YapilandirilmisIlan.model_validate_json(child.stdout)


if __name__ == "__main__":
    item = json.load(sys.stdin)
    pdf = item.pop("pdf")
    result = ilani_ayristir(**item, pdf_bytes=base64.b64decode(pdf) if pdf else None)
    sys.stdout.write(result.model_dump_json())
