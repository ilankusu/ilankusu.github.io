"""
İlan Kuşu (ilankusu.com) — Planlı Otomatik Kamu İlanı Tarayıcı, AI Ayrıştırıcı ve Bildirim Servisi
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
import argparse
import concurrent.futures
import time
import uuid
import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlparse, urldefrag, parse_qs

import httpx
from bs4 import BeautifulSoup

from ai_parser import YapilandirilmisIlan, ilani_ayristir_sureli as ilani_ayristir
from iskur import scan as iskur_acik_scan, verified_education as iskur_verified_education

ISTANBUL_TZ = timezone(timedelta(hours=3))
UA = "Mozilla/5.0 (compatible; IlanKusuBot/1.0; +https://ilankusu.com)"
HEADERS = {"User-Agent": UA, "Accept-Language": "tr-TR,tr;q=0.9"}

KOK_DIZIN = Path(__file__).resolve().parent.parent
DURUM_DOSYASI = KOK_DIZIN / "scraper" / "gorulen-ilanlar.json"
BILDIRIM_DOSYASI = KOK_DIZIN / "scraper" / "bekleyen-bildirimler.json"
DENEME_DOSYASI = KOK_DIZIN / "scraper" / "basarisiz-denemeler.json"
ONESIGNAL_APP_ID = "3585a908-ea11-4c29-809e-ee6643dfc968"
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


def duzeltme_incelemesi_gerekli(parsed: Any) -> bool:
    """Düzeltme/iptal yeni kadro değildir, önce asıl ilanla eşleştirilmeli."""
    return getattr(parsed, "duzeltme_veya_iptal_mi", False) is True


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
    sonuc: set[str] = set()
    for offset in range(0, 100_000, 500):
        res = sb.table("ilanlar").select("benzersiz_anahtar,ilan_linki").order("id").range(offset, offset + 499).execute()
        rows = res.data or []
        for row in rows:
            if row.get("benzersiz_anahtar"):
                sonuc.add(row["benzersiz_anahtar"])
            if row.get("ilan_linki"):
                sonuc.add(row["ilan_linki"])
        if len(rows) < 500:
            break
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
            except (httpx.TimeoutException, httpx.ConnectError, httpx.HTTPStatusError) as exc:
                if deneme or (isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code not in (408, 429, 500, 502, 503, 504)):
                    raise
                time.sleep(1)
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
        if not isinstance(d, dict):
            return ""
        if isinstance(d.get("data"), dict):
            d = d["data"]
        if not d.get("ilanMetni") and not d.get("ilanBaslik"):
            return ""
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
            "gazete_tarih": tarih.strftime("%Y%m%d"),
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
def iskur_duyurulari_tara(client: httpx.Client) -> list[dict[str, Any]]:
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
        kaynak_durumu("iskur_duyurular", "tamam" if adaylar else "eksik", len(adaylar),
                       "" if adaylar else "Uygun bağlantı bulunmadı; ilan yokluğu doğrulanamadı")
    except Exception as exc:
        kaynak_durumu("iskur_duyurular", "hata", len(adaylar), type(exc).__name__)
        print(f"[UYARI] İŞKUR taranamadı: {exc}")
    return adaylar


def iskur_tara(client: httpx.Client) -> list[dict[str, Any]]:
    rows, status, detail = iskur_acik_scan(client)
    kaynak_durumu('iskur', status, len(rows), detail)
    return rows


KURUM_KAYNAKLARI = {
    'turkseker': 'https://www.turkseker.gov.tr/?MenuID=52&ModulID=9',
    'saglik_yhgm': 'https://yhgm.saglik.gov.tr/',
    'osym_duyuru': 'https://www.osym.gov.tr/Home/KarsilamaSonrasiIndex',
    'tarim_orman': 'https://www.tarimorman.gov.tr/',
    'adalet_pgm': 'https://pgm.adalet.gov.tr/',
    'gsb_pgm': 'https://pgm.gsb.gov.tr/',
    'kiyi_emniyeti': 'https://www.kiyiemniyeti.gov.tr/haberler_duyurular',
}


def kurum_tara(client: httpx.Client, ad: str, url: str) -> list[dict[str, Any]]:
    rows = {}
    try:
        response = client.get(url, timeout=httpx.Timeout(25, connect=8))
        response.raise_for_status()
        soup = BeautifulSoup(response.content, 'html.parser')
        for a in soup.find_all('a', href=True):
            title = ' '.join(a.get_text(' ', strip=True).split())
            if ad == 'turkseker':
                block = a.find_parent('div', class_='row')
                if not block:
                    continue
                label = block.select_one('.col-md-6')
                date = block.select_one('.col-md-2')
                if not label or not date:
                    continue
                try:
                    published = datetime.strptime(date.get_text(strip=True), '%d.%m.%Y').replace(tzinfo=ISTANBUL_TZ)
                except ValueError:
                    continue
                if datetime.now(ISTANBUL_TZ) - published > timedelta(days=45):
                    continue
                title = label.get_text(' ', strip=True)
            if not (PERSONEL_ANAHTAR.search(title) or re.search(r'(işçi\s+istihdam|tercih\s+alınması|personel\s+temin|personel\s+al[ıi]m\s+ilan[ıi])',title,re.I)) or HARIC_ANAHTAR.search(title):
                continue
            if re.search(r'(sonu[cç]|sonuc|kura\s+(sonu[cç]|çekimi)|evrak\s+teslim|belge\s+teslim|yedek\s+aday)', title, re.I) and not re.search(r'(ba[şs]vuru.*ba[şs]la|ba[şs]vuru.*al[ıi]n)',title,re.I):
                continue
            link = urldefrag(urljoin(str(response.url),a['href']))[0]
            u = urlparse(link)
            if u.scheme != 'https' or u.hostname != urlparse(str(response.url)).hostname or not u.path or link == str(response.url):
                continue
            row = {'benzersiz_anahtar': f'{ad}:{url_hash(link)}', 'kaynak':ad,'baslik':title,'ilan_linki':link}
            if u.path.lower().endswith('.pdf'):
                row['pdf_url'] = link
            rows[link] = row
        kaynak_durumu(ad,'tamam' if rows else 'eksik',len(rows),'' if rows else 'Alım bağlantısı doğrulanamadı')
    except Exception as exc:
        kaynak_durumu(ad,'hata',len(rows),type(exc).__name__)
    return list(rows.values())


# ---------------------------------------------------------------------------
# 4) EŞLEŞEN KULLANICILARA ANLIK BİLDİRİM (ONESIGNAL)
# ---------------------------------------------------------------------------
def sbb_adaylari(html: bytes, url: str) -> list[dict[str, Any]]:
    soup = BeautifulSoup(html, "html.parser")
    adaylar = {}
    for a in soup.find_all("a", href=True):
        link = urldefrag(urljoin(url, a["href"]))[0]
        u = urlparse(link)
        if u.scheme != "https" or u.hostname != "kamuilan.sbb.gov.tr":
            continue
        if u.path.lower().rstrip("/") != "/ilandetay.aspx" or not parse_qs(u.query).get("kod"):
            continue
        baslik = " ".join(a.get_text(" ", strip=True).split())
        if len(baslik) < 15 or HARIC_ANAHTAR.search(baslik):
            continue
        adaylar[link] = {"benzersiz_anahtar": f"sbb:{url_hash(link)}", "kaynak": "sbb_kamuilan",
                         "baslik": baslik, "ilan_linki": link}
    return list(adaylar.values())


def sbb_tara(client: httpx.Client) -> list[dict[str, Any]]:
    url = "https://kamuilan.sbb.gov.tr/"
    try:
        r = client.get(url, headers=HEADERS, timeout=httpx.Timeout(30.0, connect=10.0))
        r.raise_for_status()
        adaylar = sbb_adaylari(r.content, url)
        kaynak_durumu("sbb_kamuilan", "tamam" if adaylar else "eksik", len(adaylar),
                       "" if adaylar else "Resmî detay bağlantısı yok; boş ilan listesi doğrulanamadı")
        return adaylar
    except httpx.HTTPStatusError as exc:
        kod = exc.response.status_code
        kaynak_durumu("sbb_kamuilan", "hata", 0, f"HTTP {kod}; Resmî Gazete ve Kariyer Kapısı bağımsız taranır")
        print(f"[UYARI] SBB Kamu İlanları erişimi HTTP {kod}. Erişim kısıtı zorlanmayacak.")
    except Exception as exc:
        kaynak_durumu("sbb_kamuilan", "hata", 0, type(exc).__name__)
        print(f"[UYARI] SBB Kamu İlanları taranamadı: {exc}")
    return []


def kaynaklari_tara() -> list[dict[str, Any]]:
    # Dört resmî kaynak birbirini beklemez; bir servis kesilirse diğerleri çalışır.
    def tara(gorev):
        ad, fn = gorev
        try:
            with httpx.Client(follow_redirects=True, headers=HEADERS) as client:
                return fn(client)
        except Exception as exc:
            kaynak_durumu(ad, "hata", 0, type(exc).__name__)
            print(f"[UYARI] {ad} beklenmeyen hata nedeniyle taranamadı: {type(exc).__name__}")
            return []
    funcs = [("iskur", iskur_tara), ("kariyer_kapisi", kariyer_kapisi_tara),
             ("resmi_gazete", resmi_gazete_tara), ("sbb_kamuilan", sbb_tara)] + [
                 (a, lambda c, a=a, u=u: kurum_tara(c, a, u)) for a, u in KURUM_KAYNAKLARI.items()
             ]
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        gruplar = list(pool.map(tara, funcs))
    # Round-robin: a large source cannot starve the other sources.
    from itertools import zip_longest
    return list({a['ilan_linki']: a for grup in zip_longest(*gruplar) for a in grup if a is not None}.values())


def bildirim_api_kontrol() -> bool:
    key = os.getenv("ONESIGNAL_API_KEY")
    app_id = os.getenv("ONESIGNAL_APP_ID") or ONESIGNAL_APP_ID
    if app_id != ONESIGNAL_APP_ID or not key:
        print("[BİLDİRİM] App ID siteyle aynı değil veya API anahtarı eksik.")
        return False
    try:
        # Yalnız okuma: bildirim göndermez ve kullanıcı kimliği/anahtar yazdırmaz.
        r = httpx.get("https://api.onesignal.com/notifications", params={"app_id": app_id, "limit": 1},
                      headers={"Authorization": f"Key {key}"}, timeout=15)
        print(f"[BİLDİRİM] OneSignal API erişim testi: HTTP {r.status_code}")
        return r.status_code == 200
    except httpx.HTTPError as exc:
        print(f"[BİLDİRİM] API bağlantısı kurulamadı: {type(exc).__name__}")
        return False


def kaynak_probu() -> bool:
    KAYNAK_DURUMLARI.clear()
    adaylar = kaynaklari_tara()
    for ad, durum in sorted(KAYNAK_DURUMLARI.items()):
        print(f"[PROBE] {ad}: {durum['durum']} | {durum['aday']} aday | {durum['aciklama']}")
    print(f"[PROBE] {len(adaylar)} benzersiz aday; veritabanı ve bildirim gönderimi yapılmadı.")
    bildirim_ok = bildirim_api_kontrol()
    return bool(adaylar) and all(d["durum"] == "tamam" for d in KAYNAK_DURUMLARI.values()) and bildirim_ok


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.translate(str.maketrans({"Ç":"c","Ğ":"g","İ":"i","I":"i","Ö":"o","Ş":"s","Ü":"u","ç":"c","ğ":"g","ı":"i","ö":"o","ş":"s","ü":"u"})).lower()).strip("-")


def etiket_filtreleri(ilan: dict[str, Any]) -> list[dict[str, str]]:
    duzey = sorted(set(ilan.get("egitim_sartlari") or []) & {"ortaogretim", "onlisans", "lisans"}) + ["hepsi"]
    iller = ilan.get("iller") or ["*"]
    sehir = [None] if "*" in iller else sorted({slug(x) for x in iller if x}) + ["tum"]
    def kur(kentler):
        f = []
        for d in duzey:
            for i in kentler:
                if f: f.append({"operator": "OR"})
                f.append({"field": "tag", "key": "duzey", "relation": "=", "value": d})
                if i: f.append({"field": "tag", "key": "il", "relation": "=", "value": i})
        return f
    f = kur(sehir)
    # Aşırı geniş listeyi şehirsiz genişletmek yerine yalnız tüm illeri seçenleri hedefle.
    return f if len(f) <= 190 else kur(["tum"])


def uyumlu_kullanicilara_bildir(sb, ilan_satiri: dict[str, Any]) -> bool:
    app_id = os.getenv("ONESIGNAL_APP_ID") or ONESIGNAL_APP_ID
    api_key = os.getenv("ONESIGNAL_API_KEY")
    if not sb or not api_key or app_id != ONESIGNAL_APP_ID:
        print("[BİLDİRİM] Siteyle eşleşen OneSignal yapılandırması yok; tekrar denenecek.")
        return False
    ilan_id = ilan_satiri["id"]
    # Web sitesi profilleri cihazda; OneSignal'daki anonim duzey/il etiketleri hedeflenir.
    # Aynı ilana yeniden deneme aynı idempotency anahtarını kullanır.
    try:
        res = httpx.post("https://api.onesignal.com/notifications?c=push",
            headers={"Authorization": f"Key {api_key}", "Content-Type": "application/json"},
            json={"app_id": app_id, "target_channel": "push", "filters": etiket_filtreleri(ilan_satiri),
                  "idempotency_key": str(uuid.uuid3(uuid.NAMESPACE_URL, f"ilankusu:new:{ilan_id}")),
                  "headings": {"tr": "Yeni kamu ilanı", "en": "Yeni kamu ilanı"},
                  "contents": {"tr": f"{ilan_satiri['kurum_adi']} — {ilan_satiri['kadro_unvani']}", "en": f"{ilan_satiri['kurum_adi']} — {ilan_satiri['kadro_unvani']}"},
                  "url": "https://ilankusu.com/", "chrome_web_icon": "https://ilankusu.com/icons/icon-192.png"}, timeout=20)
        print(f"[BİLDİRİM] OneSignal HTTP {res.status_code}")
        if not res.is_success:
            return False
        yanit = res.json()
        if yanit.get("id"):
            sb.table("ilanlar").update({"bildirim_gonderildi": True}).eq("id", ilan_id).execute()
            return True
        # HTTP 200, tek başına gerçekten gönderildi anlamına gelmez.
        print("[BİLDİRİM] Uygun abonelik bulunamadı veya gönderim kimliği dönmedi.")
        errors = yanit.get("errors") or []
        if isinstance(errors, list) and (not errors or all("not subscribed" in str(e).lower() or "no recipients" in str(e).lower() for e in errors)):
            return True  # No eligible recipient; do not pretend delivery occurred.
        return False
    except Exception as exc:
        print(f"[BİLDİRİM] Gönderim tamamlanmadı: {type(exc).__name__}")
        return False


def bekleyen_bildirimleri_yukle() -> dict[str, Any]:
    try:
        return json.loads(BILDIRIM_DOSYASI.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def bekleyen_bildirimleri_kaydet(bekleyen: dict[str, Any]) -> None:
    BILDIRIM_DOSYASI.write_text(json.dumps(bekleyen, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")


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


def aday_onceligi(aday: dict[str, Any], bugun: datetime) -> tuple[int, int, int]:
    """Önce yapılandırılmış iş ilanları, ardından en yeni Gazete sayısı.
    Eski model zaman aşımları yeni resmi ilanları aç bırakmamalı."""
    if aday.get("iskur_liste"):
        return (0, 0, 0)
    if aday.get("kaynak") == "resmi_gazete":
        m = re.search(r"(\d{8})-4-(\d+)\.pdf$", urlparse(aday.get("ilan_linki", "")).path, re.I)
        if m:
            tarih, sira = int(m[1]), int(m[2])
            return (1 if tarih == int(bugun.strftime("%Y%m%d")) else 3, -tarih, sira)
    return (2, 0, 0)


def basarisiz_deneme_yukle() -> dict[str, float]:
    try:
        veri = json.loads(DENEME_DOSYASI.read_text(encoding="utf-8"))
        return {k: float(v) for k, v in veri.items() if isinstance(v, (int, float))}
    except (OSError, ValueError, AttributeError):
        return {}


def basarisiz_deneme_kaydet(denemeler: dict[str, float]) -> None:
    DENEME_DOSYASI.write_text(json.dumps(denemeler, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")


def deneme_onceligi(aday: dict[str, Any], bugun: datetime, denemeler: dict[str, float]) -> tuple:
    """Structured rows first, then untried candidates; retry oldest failures first."""
    if aday.get("iskur_liste"):
        return (0, 0, *aday_onceligi(aday, bugun))
    son = denemeler.get(aday.get("benzersiz_anahtar", ""))
    return (1 if son is None else 2, son or 0, *aday_onceligi(aday, bugun))


def calistir() -> None:
    baslangic = datetime.now(ISTANBUL_TZ)
    deadline = time.monotonic() + 480
    print(f"[BAŞLA] {baslangic:%d.%m.%Y %H:%M:%S} (TSİ)")
    KAYNAK_DURUMLARI.clear()
    sb = supabase_istemci()
    gorulen = gorulenleri_yukle() | mevcut_anahtarlar_db(sb) | yerel_ilan_linkleri()
    iskur_baseline = 'iskur:baseline-v1' in gorulen
    bekleyen = bekleyen_bildirimleri_yukle()
    denemeler = {k: v for k, v in basarisiz_deneme_yukle().items() if k not in gorulen and v >= baslangic.timestamp()-7*86400}
    isleme_hata = 0 if sb else 1
    if not sb:
        print("[UYARI] Supabase bağlantı ayarları eksik; yeni ilan kaydedilemez.")
    yeni_eklenen = 0
    taranan_aday = 0
    arsivlenen = 0

    with httpx.Client(follow_redirects=True, headers=HEADERS) as client:
        tum_adaylar = kaynaklari_tara()
        # Structured İŞKUR rows do not need AI; persist all of them before any
        # slow model calls consume the fixed run budget.
        tum_adaylar.sort(key=lambda a: deneme_onceligi(a, baslangic, denemeler))
        taranan_aday = len(tum_adaylar)
        print(f"[TARAMA] Toplam {taranan_aday} aday ilan bulundu.")

        for aday in tum_adaylar:
            anahtar = aday["benzersiz_anahtar"]
            link = aday["ilan_linki"]
            if anahtar in gorulen or link in gorulen:
                continue

            if time.monotonic() >= deadline:
                isleme_hata += 1
                print("[SCAN] Time budget reached; remaining candidates will be retried.")
                break
            liste_verisi = aday.get('iskur_liste')
            ham_metin = ""
            pdf_bytes = None
            if liste_verisi:
                if iskur_baseline:
                    liste_verisi['egitim_sartlari'] = iskur_verified_education(client, link)
                ham_metin = liste_verisi['ozet']
            elif aday["kaynak"] == "kariyer_kapisi":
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
                        soup = BeautifulSoup(hr.content, "html.parser")
                        if aday["kaynak"] == "sbb_kamuilan":
                            ekler = {urldefrag(urljoin(link, a["href"]))[0] for a in soup.find_all("a", href=True)}
                            ekler = {u for u in ekler if urlparse(u).scheme == "https" and urlparse(u).path.lower().endswith(".pdf") and (urlparse(u).hostname or "").endswith((".gov.tr", ".edu.tr"))}
                            if ekler & gorulen:
                                gorulen.update((anahtar, link))
                                continue
                            if len(ekler) == 1:
                                pr = client.get(next(iter(ekler)), timeout=25)
                                if pr.is_success and pr.content.startswith(b"%PDF-") and len(pr.content) < 15_000_000:
                                    pdf_bytes = pr.content
                        ham_metin = soup.get_text("\n", strip=True)
                except Exception as exc:
                    print(f"[UYARI] Sayfa okunamadı ({link}): {exc}")

            if not ham_metin and not pdf_bytes:
                denemeler[anahtar] = time.time()
                isleme_hata += 1
                print(f"[UYARI] İlan içeriği alınamadı: {link}")
                continue

            if not liste_verisi and not os.getenv("GEMINI_API_KEY"):
                isleme_hata += 1
                print(f"[ATLA] GEMINI_API_KEY yok; yeni aday kaydedilmedi: {aday['baslik']}")
                continue

            try:
                parsed: YapilandirilmisIlan = YapilandirilmisIlan(kamu_personel_ilani_mi=True, ilan_linki=link, **liste_verisi) if liste_verisi else ilani_ayristir(
                    ilan_linki=link,
                    baslik=aday["baslik"],
                    ham_metin=ham_metin,
                    pdf_bytes=pdf_bytes,
                )
            except Exception as exc:
                denemeler[anahtar] = time.time()
                isleme_hata += 1
                print(f"[HATA] AI ayrıştırma başarısız ({link}): {exc}")
                continue

            if duzeltme_incelemesi_gerekli(parsed):
                denemeler[anahtar] = time.time()
                isleme_hata += 1
                print(f"[İNCELEME] Düzeltme/iptal duyurusu; asıl ilanla eşleştirilmeli: {link}")
                continue

            if not parsed.kamu_personel_ilani_mi:
                denemeler.pop(anahtar, None)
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
                denemeler[anahtar] = time.time()
                isleme_hata += 1
                print(f"[HATA] Son başvuru doğrulanamadı: {link}")
                continue
            if bitis <= datetime.now(ISTANBUL_TZ):
                denemeler.pop(anahtar, None)
                gorulen.update((anahtar, link))
                continue
            if not sb:
                continue
            satir = {
                "benzersiz_anahtar": anahtar,
                "ilan_linki": link,
                "kaynak": aday["kaynak"] if aday["kaynak"] in ('kariyer_kapisi','resmi_gazete','iskur','osym','msb','jandarma') else ('osym' if aday["kaynak"] == 'osym_duyuru' else 'kurum'),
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
                try:
                    up = sb.table("ilanlar").upsert(satir, on_conflict="benzersiz_anahtar").execute()
                except Exception as exc:
                    isleme_hata += 1
                    print(f"[DB] Insert error: {type(exc).__name__}")
                    continue
                kaydedilen = (up.data or [None])[0]
                if not kaydedilen:
                    isleme_hata += 1
                    print(f"[HATA] Veritabanı kayıt sonucu boş: {link}")
                    continue
                gorulen.update((anahtar, link))
                # Public listing confirms title/date/count, not full eligibility. Do not
                # send 79 catch-up alerts or claim an unknown profile is eligible.
                if (not liste_verisi or (iskur_baseline and parsed.egitim_sartlari)) and not kaydedilen.get("bildirim_gonderildi"):
                    bekleyen[str(kaydedilen["id"])] = {k: kaydedilen.get(k) for k in ("id", "kurum_adi", "kadro_unvani", "egitim_sartlari", "iller", "son_basvuru_tarihi")}
                    bekleyen_bildirimleri_kaydet(bekleyen)
            yeni_eklenen += 1
            gorulenleri_kaydet(gorulen)
            print(f"[EKLENDİ] {parsed.kurum_adi} — {parsed.kadro_unvani}")

    basarisiz_deneme_kaydet({k: v for k, v in denemeler.items() if k not in gorulen})

    # Only enable future worker notifications after one complete list has been saved.
    if KAYNAK_DURUMLARI.get('iskur',{}).get('durum') == 'tamam' and all(a['benzersiz_anahtar'] in gorulen or a['ilan_linki'] in gorulen for a in tum_adaylar if a.get('iskur_liste')):
        gorulen.add('iskur:baseline-v1')
    gorulenleri_kaydet(gorulen)

    # Yalnız bu tarayıcının yeni kaydettiği ilanlar; geçmiş ilanlara toplu bildirim yok.
    bildirim_deadline = time.monotonic() + 90
    for bid, ilan in list(bekleyen.items()):
        if time.monotonic() >= bildirim_deadline:
            isleme_hata += 1
            print('[BİLDİRİM] Kalan bildirimler sonraki çalışmada denenecek.')
            break
        try:
            bit = datetime.fromisoformat(ilan["son_basvuru_tarihi"])
            if bit <= datetime.now(ISTANBUL_TZ) or uyumlu_kullanicilara_bildir(sb, ilan):
                bekleyen.pop(bid, None)
                bekleyen_bildirimleri_kaydet(bekleyen)
            else:
                isleme_hata += 1
        except (TypeError, ValueError):
            bekleyen.pop(bid, None)
    bekleyen_bildirimleri_kaydet(bekleyen)

    # Süresi geçen ilanları Supabase'te otomatik arşivle
    if sb:
        try:
            arsivlenen = sb.rpc("suresi_gecenleri_arsivle").execute().data
        except Exception as exc:
            isleme_hata += 1
            print(f"[DB] Archive error: {type(exc).__name__}")
        print(f"[ARŞİV] Süresi geçen {arsivlenen} ilan arşivlendi.")

    bitis = datetime.now(ISTANBUL_TZ)
    gorulenleri_kaydet(gorulen)
    son_tarama_kaydet(bitis, taranan_aday, yeni_eklenen, arsivlenen, isleme_hata)
    print(f"[TAMAM] {bitis:%d.%m.%Y %H:%M:%S} (TSİ) — Yeni işlenen kamu ilanı: {yeni_eklenen}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--probe", action="store_true", help="Sadece kaynak ve OneSignal API erişimi; yazma/gönderme yok")
    args = parser.parse_args()
    if args.probe:
        raise SystemExit(0 if kaynak_probu() else 2)
    calistir()
