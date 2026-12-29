"""
İlan Kuşu (ilankusu.com) — 30 Dakikada Bir Otomatik Kamu İlanı Tarayıcı, AI Ayrıştırıcı ve Bildirim Servisi
Kaynaklar:
  1) Kariyer Kapısı Kamu İşe Alım API (SearchIlanPublic + GetIlanPreviewPublic)
  2) Resmî Gazete Çeşitli İlanlar (HTML + PDF)
  3) İŞKUR Kamu İlanları
Akış:
  Tara -> Unique (benzersiz_anahtar / ilan_linki) kontrolü -> Gemini AI ile JSON'a çevir
  -> Supabase upsert -> Süresi geçenleri arşivle -> Profile uygun kullanıcılara Push Notification gönder.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlparse, urldefrag

import httpx
from bs4 import BeautifulSoup

from ai_parser import YapilandirilmisIlan, ilani_ayristir

ISTANBUL_TZ = timezone(timedelta(hours=3))
UA = "Mozilla/5.0 (compatible; IlanKusuBot/1.0; +https://ilankusu.com)"
HEADERS = {"User-Agent": UA, "Accept-Language": "tr-TR,tr;q=0.9"}

KOK_DIZIN = Path(__file__).resolve().parent.parent
DURUM_DOSYASI = KOK_DIZIN / "scraper" / "gorulen-ilanlar.json"
SON_TARAMA_DOSYASI = KOK_DIZIN / "data" / "son-tarama.json"
KAYNAK_DURUMLARI: dict[str, dict[str, Any]] = {}


def kaynak_durumu(ad: str, durum: str, aday: int = 0, aciklama: str = "") -> None:
    KAYNAK_DURUMLARI[ad] = {"durum": durum, "aday": aday, "aciklama": aciklama}


def yerel_ilan_linkleri() -> set[str]:
    # Sadece ilanı tanımlayan resmî dosyaları / detay URL'lerini tekilleştir;
    # ortak başvuru sayfasını (ör. Kariyer Kapısı ana sayfa) asla işaretleme.
    links = set()
    for ad in ("ilanlar.json", "diger-ilanlar.json"):
        try:
            rows = json.loads((KOK_DIZIN / "data" / ad).read_text(encoding="utf-8")).get("ilanlar", [])
        except (OSError, ValueError):
            continue
        for row in rows:
            for link in [row.get("resmiLink"), row.get("kaynakUrl")] + [k.get("url") for k in row.get("kaynaklar", [])]:
                if not isinstance(link, str):
                    continue
                u = urlparse(link)
                if u.scheme == "https" and (u.path.lower().endswith(".pdf") or ("ilandetay" in u.path.lower() and u.query)):
                    links.add(urldefrag(link)[0])
    return links


PERSONEL_ANAHTAR = re.compile(
    r"(personel\s+al[ıi]m|sözleşmeli\s+personel|giriş\s+s[ıi]nav[ıi]|memur\s+al[ıi]m|işçi\s+al[ıi]m|daimi\s+işçi|sürekli\s+işçi|uzman\s+yard[ıi]mc[ıi]|müfettiş\s+yard[ıi]mc[ıi]|denetçi\s+yard[ıi]mc[ıi]|zabıta|itfaiye|temin\s+ilan|kadrolu)",
    re.IGNORECASE,
)
HARIC_ANAHTAR = re.compile(
    r"(öğretim\s+üyesi|öğretim\s+elemanı|araştırma\s+görevlisi|profesör|doçent|ihale\s+ilan|tebligat|vakıf\s+üniversitesi)",
    re.IGNORECASE,
)


def url_hash(url: str) -> str:
    return hashlib.sha256(url.strip().encode("utf-8")).hexdigest()[:24]


def gorulenleri_yukle() -> set[str]:
    if not DURUM_DOSYASI.exists():
        return set()
    try:
        return set(json.loads(DURUM_DOSYASI.read_text(encoding="utf-8")))
    except Exception:
        return set()


def gorulenleri_kaydet(anahtarlar: set[str]) -> None:
    DURUM_DOSYASI.parent.mkdir(parents=True, exist_ok=True)
    DURUM_DOSYASI.write_text(
        json.dumps(sorted(anahtarlar), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def supabase_istemci():
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    if not url or not key:
        return None
    from supabase import create_client

    return create_client(url, key)


def mevcut_anahtarlar_db(sb) -> set[str]:
    if not sb:
        return set()
    res = sb.table("ilanlar").select("benzersiz_anahtar,ilan_linki").execute()
    sonuc: set[str] = set()
    for row in res.data or []:
        if row.get("benzersiz_anahtar"):
            sonuc.add(row["benzersiz_anahtar"])
        if row.get("ilan_linki"):
            sonuc.add(row["ilan_linki"])
    return sonuc


# ---------------------------------------------------------------------------
# 1) KARİYER KAPISI TARAYICI
# ---------------------------------------------------------------------------
def kariyer_kapisi_tara(client: httpx.Client) -> list[dict[str, Any]]:
    adaylar: list[dict[str, Any]] = []
    try:
        for deneme in range(2):
            try:
                r = client.post(
                    "https://api.kariyerkapisi.gov.tr/api/ilan/SearchIlanPublic",
                    json={"krM_ID": 0, "searchText": "", "il": "0", "ilanTuru": "0"},
                    headers={**HEADERS, "Origin": "https://kariyerkapisi.gov.tr",
                             "Referer": "https://kariyerkapisi.gov.tr/isealim"},
                    timeout=httpx.Timeout(30.0, connect=10.0),
                )
                r.raise_for_status()
                break
            except (httpx.TimeoutException, httpx.ConnectError):
                if deneme:
                    raise
                print("[UYARI] Kariyer Kapısı bağlantısı kesildi; bir kez daha denenecek.")
        veri = r.json()
        liste = veri if isinstance(veri, list) else next(
            (v for k in ("data", "result", "items") if isinstance((v := veri.get(k)), list)), None
        ) if isinstance(veri, dict) else None
        if liste is None or (liste and not any(isinstance(x, dict) and x.get("guid") for x in liste)):
            raise ValueError("Kariyer Kapısı yanıt biçimi beklenenden farklı")
        for x in liste:
            if not isinstance(x, dict):
                continue
            guid = x.get("guid")
            if not guid:
                continue
            baslik = f"{x.get('kurumAdi', '')} - {x.get('ilanBaslik', '')}".strip(" -")
            if HARIC_ANAHTAR.search(baslik):
                continue
            ilan_url = f"https://kariyerkapisi.gov.tr/isealim/IlanDetay?ilanGuid={guid}"
            adaylar.append(
                {
                    "benzersiz_anahtar": f"kk:{guid}",
                    "kaynak": "kariyer_kapisi",
                    "baslik": baslik,
                    "ilan_linki": ilan_url,
                    "guid": guid,
                    "bas_tarih": x.get("basTarih"),
                    "bit_tarih": x.get("bitTarih"),
                }
            )
        kaynak_durumu("kariyer_kapisi", "tamam" if liste else "eksik", len(adaylar),
                       "" if liste else "API boş liste döndürdü; yokluğu doğrulanamadı")
    except Exception as exc:
        kaynak_durumu("kariyer_kapisi", "hata", len(adaylar), type(exc).__name__)
        print(f"[UYARI] Kariyer Kapısı taranamadı: {exc}")
    return adaylar


def kariyer_kapisi_detay(client: httpx.Client, guid: str) -> str:
    try:
        r = client.post(
            "https://api.kariyerkapisi.gov.tr/api/ilan/GetIlanPreviewPublic",
            json={"ilanGuid": guid},
            headers={
                **HEADERS,
                "Origin": "https://kariyerkapisi.gov.tr",
                "Referer": "https://kariyerkapisi.gov.tr/isealim",
            },
            timeout=30,
        )
        r.raise_for_status()
        d = r.json()
        metin = BeautifulSoup(str(d.get("ilanMetni") or ""), "html.parser").get_text("\n", strip=True)
        ust = (
            f"Kurum: {d.get('kurumAdi', '')}\n"
            f"Başlık: {d.get('ilanBaslik', '')}\n"
            f"İlan No: {d.get('ilN_NO', '')}\n"
            f"Başlangıç: {d.get('basTarih', '')}\n"
            f"Bitiş: {d.get('bitTarih', '')}\n"
        )
        return ust + "\n" + metin
    except Exception as exc:
        print(f"[UYARI] Kariyer Kapısı detay alınamadı ({guid}): {exc}")
        return ""


# ---------------------------------------------------------------------------
# 2) RESMÎ GAZETE ÇEŞİTLİ İLANLAR TARAYICI
# ---------------------------------------------------------------------------
def resmi_gazete_adaylari(html: bytes, url: str, tarih: datetime) -> list[dict[str, Any]]:
    """Kurum adıyla verilen tarihli PDF'leri başlıktaki alım kelimesine bağlı kalmadan seç."""
    soup = BeautifulSoup(html, "html.parser")
    sonuc = {}
    for a in soup.find_all("a", href=True):
        baslik = " ".join(a.get_text(" ", strip=True).split())
        tam_url = urldefrag(urljoin(url, a["href"]))[0]
        parsed = urlparse(tam_url)
        if parsed.hostname not in ("www.resmigazete.gov.tr", "resmigazete.gov.tr"):
            continue
        dosya = parsed.path.rsplit("/", 1)[-1]
        if not re.fullmatch(rf"{tarih:%Y%m%d}-4-\d+\.pdf", dosya, re.IGNORECASE):
            continue
        # PDF başlığı çoğunlukla yalnız kurum adıdır; akademik ve karışık
        # dokümanları metne bakmadan elemek gerçek personel ilanlarını kaçırır.
        sonuc[tam_url] = {
            "benzersiz_anahtar": f"rg:{url_hash(tam_url)}",
            "kaynak": "resmi_gazete",
            "baslik": baslik or dosya,
            "ilan_linki": tam_url,
            "pdf_url": tam_url,
        }
    return list(sonuc.values())


def resmi_gazete_tara(client: httpx.Client) -> list[dict[str, Any]]:
    adaylar = []
    bugun = datetime.now(ISTANBUL_TZ)
    hatalar = []
    # Hafta sonu veya geçici API kesintisi sırasında kaçan ilanlar yeniden denenir.
    for gun_fark in range(4):
        tarih = bugun - timedelta(days=gun_fark)
        url = (
            f"https://www.resmigazete.gov.tr/ilanlar/eskiilanlar/"
            f"{tarih:%Y}/{tarih:%m}/{tarih:%Y%m%d}-4.htm"
        )
        try:
            r = client.get(url, headers=HEADERS, timeout=25)
            r.raise_for_status()
            bulunan = resmi_gazete_adaylari(r.content, url, tarih)
            if not bulunan:
                hatalar.append(f"{tarih:%Y-%m-%d}: PDF bağlantısı yok")
            adaylar.extend(bulunan)
        except Exception as exc:
            hatalar.append(f"{tarih:%Y-%m-%d}: {type(exc).__name__}")
            print(f"[UYARI] Resmî Gazete taranamadı ({url}): {exc}")
    kaynak_durumu("resmi_gazete", "eksik" if hatalar else "tamam", len(adaylar), "; ".join(hatalar))
    return adaylar


# ---------------------------------------------------------------------------
# 3) İŞKUR KAMU İLANLARI TARAYICI
# ---------------------------------------------------------------------------
def iskur_tara(client: httpx.Client) -> list[dict[str, Any]]:
    adaylar: list[dict[str, Any]] = []
    url = "https://www.iskur.gov.tr/duyurular/"
    try:
        r = client.get(url, headers=HEADERS, timeout=25)
        r.raise_for_status()
        soup = BeautifulSoup(r.content, "html.parser")
        for a in soup.find_all("a", href=True):
            baslik = " ".join(a.get_text(" ", strip=True).split())
            if len(baslik) < 18:
                continue
            if not PERSONEL_ANAHTAR.search(baslik) or HARIC_ANAHTAR.search(baslik):
                continue
            tam_url = urljoin(url, a["href"])
            adaylar.append(
                {
                    "benzersiz_anahtar": f"iskur:{url_hash(tam_url)}",
                    "kaynak": "iskur",
                    "baslik": baslik,
                    "ilan_linki": tam_url,
                }
            )
        kaynak_durumu("iskur", "tamam" if adaylar else "eksik", len(adaylar),
                       "" if adaylar else "Uygun bağlantı bulunmadı; ilan yokluğu doğrulanamadı")
    except Exception as exc:
        kaynak_durumu("iskur", "hata", len(adaylar), type(exc).__name__)
        print(f"[UYARI] İŞKUR taranamadı: {exc}")
    return adaylar


# ---------------------------------------------------------------------------
# 4) EŞLEŞEN KULLANICILARA ANLIK BİLDİRİM (ONESIGNAL)
# ---------------------------------------------------------------------------
def sbb_tara(client: httpx.Client) -> list[dict[str, Any]]:
    adaylar: list[dict[str, Any]] = []
    url = "https://kamuilan.sbb.gov.tr/"
    try:
        r = client.get(url, headers=HEADERS, timeout=30)
        r.raise_for_status()
        soup = BeautifulSoup(r.content, "html.parser")
        for a in soup.find_all("a", href=True):
            baslik = " ".join(a.get_text(" ", strip=True).split())
            if len(baslik) < 15:
                continue
            if not PERSONEL_ANAHTAR.search(baslik) or HARIC_ANAHTAR.search(baslik):
                continue
            tam_url = urljoin(url, a["href"])
            adaylar.append(
                {
                    "benzersiz_anahtar": f"sbb:{url_hash(tam_url)}",
                    "kaynak": "sbb_kamuilan",
                    "baslik": baslik,
                    "ilan_linki": tam_url,
                    "pdf_url": tam_url if tam_url.lower().endswith(".pdf") else None,
                }
            )
        kaynak_durumu("sbb_kamuilan", "tamam" if adaylar else "eksik", len(adaylar), "" if adaylar else "Uygun bağlantı bulunmadı")
    except Exception as exc:
        kaynak_durumu("sbb_kamuilan", "hata", len(adaylar), type(exc).__name__)
        print(f"[UYARI] SBB Kamu İlanları taranamadı: {exc}")
    return adaylar



def uyumlu_kullanicilara_bildir(sb, ilan_satiri: dict[str, Any]) -> None:
    app_id = os.getenv("ONESIGNAL_APP_ID", "3585a908-ea11-4c29-809e-ee6643dfc968")
    api_key = os.getenv("ONESIGNAL_API_KEY")
    if not sb or not api_key:
        return

    ilan_id = ilan_satiri["id"]
    eslesenler = sb.rpc("eslesen_kullanicilari_bul", {"p_ilan_id": ilan_id}).execute().data or []
    onesignal_ids = [
        k["cihaz_id"] for k in eslesenler if k.get("push_saglayici") == "onesignal" and k.get("cihaz_id")
    ]
    if not onesignal_ids:
        return

    baslik = f"Sana Uygun Yeni İlan: {ilan_satiri['kurum_adi']}"
    icerik = f"{ilan_satiri['kadro_unvani']} — Son başvuru: {ilan_satiri['son_basvuru_tarihi'][:10]}"

    # OneSignal tek istekte en fazla 2.000 subscription ID destekler
    with httpx.Client(timeout=20) as http:
        for i in range(0, len(onesignal_ids), 2000):
            paket = onesignal_ids[i : i + 2000]
            resp = http.post(
                "https://api.onesignal.com/notifications?c=push",
                headers={
                    "Authorization": f"Key {api_key}",
                    "Content-Type": "application/json; charset=utf-8",
                },
                json={
                    "app_id": app_id,
                    "target_channel": "push",
                    "include_subscription_ids": paket,
                    "headings": {"tr": baslik, "en": baslik},
                    "contents": {"tr": icerik, "en": icerik},
                    "url": "https://ilankusu.com/",
                    "chrome_web_icon": "https://ilankusu.com/icons/icon-192.png",
                },
            )
            print(f"[BİLDİRİM] {ilan_satiri['kurum_adi']} -> {len(paket)} kişi (HTTP {resp.status_code})")

    kayitlar = [{"ilan_id": ilan_id, "kullanici_id": k["kullanici_id"]} for k in eslesenler]
    sb.table("bildirim_gecmisi").upsert(kayitlar, on_conflict="ilan_id,kullanici_id").execute()
    sb.table("ilanlar").update({"bildirim_gonderildi": True}).eq("id", ilan_id).execute()


def son_tarama_kaydet(zaman: datetime, taranan_aday: int, yeni_eklenen: int, arsivlenen: int | None, isleme_hata: int = 0) -> None:
    SON_TARAMA_DOSYASI.parent.mkdir(parents=True, exist_ok=True)
    veri = {
        "son_kontrol": zaman.isoformat(timespec="seconds"),
        "son_kontrol_metin": zaman.strftime("%d.%m.%Y %H:%M"),
        "saat_dilimi": "Europe/Istanbul (UTC+3)",
        "taranan_aday": taranan_aday,
        "yeni_eklenen": yeni_eklenen,
        "arsivlenen": arsivlenen if isinstance(arsivlenen, int) else 0,
        "durum": "tamam" if KAYNAK_DURUMLARI and all(v["durum"] == "tamam" for v in KAYNAK_DURUMLARI.values()) and not isleme_hata else "eksik",
        "kaynaklar": KAYNAK_DURUMLARI,
        "isleme_hata": isleme_hata,
    }
    SON_TARAMA_DOSYASI.write_text(
        json.dumps(veri, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def calistir() -> None:
    baslangic = datetime.now(ISTANBUL_TZ)
    print(f"[BAŞLA] {baslangic:%d.%m.%Y %H:%M:%S} (TSİ)")
    KAYNAK_DURUMLARI.clear()
    sb = supabase_istemci()
    gorulen = gorulenleri_yukle() | mevcut_anahtarlar_db(sb) | yerel_ilan_linkleri()
    isleme_hata = 0 if sb else 1
    if not sb:
        print("[UYARI] Supabase bağlantı ayarları eksik; yeni ilan kaydedilemez.")
    yeni_eklenen = 0
    taranan_aday = 0
    arsivlenen = 0

    with httpx.Client(follow_redirects=True, headers=HEADERS) as client:
        tum_adaylar = (
            kariyer_kapisi_tara(client)
            + resmi_gazete_tara(client)
            + iskur_tara(client)
            + sbb_tara(client)
        )
        tum_adaylar = list({a["ilan_linki"]: a for a in tum_adaylar}.values())
        taranan_aday = len(tum_adaylar)
        print(f"[TARAMA] Toplam {taranan_aday} aday ilan bulundu.")

        for aday in tum_adaylar:
            anahtar = aday["benzersiz_anahtar"]
            link = aday["ilan_linki"]
            if anahtar in gorulen or link in gorulen:
                continue

            ham_metin = ""
            pdf_bytes = None
            if aday["kaynak"] == "kariyer_kapisi":
                ham_metin = kariyer_kapisi_detay(client, aday["guid"])
            elif aday.get("pdf_url"):
                try:
                    pr = client.get(aday["pdf_url"], timeout=30)
                    if pr.status_code == 200 and len(pr.content) < 15_000_000:
                        pdf_bytes = pr.content
                except Exception as exc:
                    print(f"[UYARI] PDF indirilemedi ({aday['pdf_url']}): {exc}")
            else:
                try:
                    hr = client.get(link, timeout=25)
                    if hr.status_code == 200:
                        ham_metin = BeautifulSoup(hr.text, "html.parser").get_text("\n", strip=True)
                except Exception as exc:
                    print(f"[UYARI] Sayfa okunamadı ({link}): {exc}")

            if not ham_metin and not pdf_bytes:
                isleme_hata += 1
                print(f"[UYARI] İlan içeriği alınamadı: {link}")
                continue

            if not os.getenv("GEMINI_API_KEY"):
                isleme_hata += 1
                print(f"[ATLA] GEMINI_API_KEY yok; yeni aday kaydedilmedi: {aday['baslik']}")
                continue

            try:
                parsed: YapilandirilmisIlan = ilani_ayristir(
                    ilan_linki=link,
                    baslik=aday["baslik"],
                    ham_metin=ham_metin,
                    pdf_bytes=pdf_bytes,
                )
            except Exception as exc:
                isleme_hata += 1
                print(f"[HATA] AI ayrıştırma başarısız ({link}): {exc}")
                continue

            if not parsed.kamu_personel_ilani_mi:
                gorulen.update((anahtar, link))
                print(f"[HARİÇ] Kamu personel alımı değil: {aday['baslik']}")
                continue

            # Sınav tarihiyle son başvuru tarihini karıştıran / geçersiz
            # yanıtlar yayımlanmamalı; tekrar işlemeye bırakılır.
            try:
                bitis = datetime.fromisoformat(parsed.son_basvuru_tarihi)
                if bitis.tzinfo is None:
                    raise ValueError("Saat dilimi yok")
            except (TypeError, ValueError):
                isleme_hata += 1
                print(f"[HATA] Son başvuru doğrulanamadı: {link}")
                continue
            if bitis <= datetime.now(ISTANBUL_TZ):
                gorulen.update((anahtar, link))
                continue
            if not sb:
                continue
            satir = {
                "benzersiz_anahtar": anahtar,
                "ilan_linki": link,
                "kaynak": aday["kaynak"],
                "kurum_adi": parsed.kurum_adi,
                "kadro_unvani": parsed.kadro_unvani,
                "kpss_turu": parsed.kpss_turu,
                "taban_puan": parsed.taban_puan,
                "max_yas": parsed.max_yas,
                "egitim_sartlari": parsed.egitim_sartlari,
                "ehliyet_sarti": parsed.ehliyet_sarti,
                "son_basvuru_tarihi": parsed.son_basvuru_tarihi,
                "kadro_sayisi": parsed.kadro_sayisi,
                "iller": parsed.iller,
                "ozet": parsed.ozet,
                "ham_veri": parsed.model_dump(),
                "durum": "aktif",
            }

            if sb:
                up = (
                    sb.table("ilanlar")
                    .upsert(satir, on_conflict="benzersiz_anahtar")
                    .execute()
                )
                kaydedilen = (up.data or [None])[0]
                if not kaydedilen:
                    isleme_hata += 1
                    print(f"[HATA] Veritabanı kayıt sonucu boş: {link}")
                    continue
                gorulen.update((anahtar, link))
                if not kaydedilen.get("bildirim_gonderildi"):
                    uyumlu_kullanicilara_bildir(sb, kaydedilen)
            yeni_eklenen += 1
            print(f"[EKLENDİ] {parsed.kurum_adi} — {parsed.kadro_unvani}")

    # Süresi geçen ilanları Supabase'te otomatik arşivle
    if sb:
        arsivlenen = sb.rpc("suresi_gecenleri_arsivle").execute().data
        print(f"[ARŞİV] Süresi geçen {arsivlenen} ilan arşivlendi.")

    bitis = datetime.now(ISTANBUL_TZ)
    gorulenleri_kaydet(gorulen)
    son_tarama_kaydet(bitis, taranan_aday, yeni_eklenen, arsivlenen, isleme_hata)
    print(f"[TAMAM] {bitis:%d.%m.%Y %H:%M:%S} (TSİ) — Yeni işlenen kamu ilanı: {yeni_eklenen}")


if __name__ == "__main__":
    calistir()
