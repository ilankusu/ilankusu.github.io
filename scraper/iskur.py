"""Read-only public İŞKUR list scanner; do not log in or bypass access restrictions."""
from datetime import datetime, timedelta, timezone
import re
import time
from urllib.parse import urljoin, urlparse, urlunparse

from bs4 import BeautifulSoup

URL = 'https://esube.iskur.gov.tr/Istihdam/AcikIsIlanAra.aspx'
TZ = timezone(timedelta(hours=3))


def post_fields(soup, target):
    form = soup.select_one('form#form1')
    if not form or not form.select_one('input[name="__VIEWSTATE"]'):
        raise ValueError('İŞKUR arama formu bulunamadı')
    data = {}
    for el in form.select('input[name],select[name],textarea[name]'):
        if el.has_attr('disabled'):
            continue
        name = el['name']
        kind = el.get('type', '').lower()
        if kind in ('submit', 'button', 'image', 'reset', 'file') or (kind in ('radio','checkbox') and not el.has_attr('checked')):
            continue
        if el.name == 'select':
            opt = el.select_one('option[selected]') or el.select_one('option')
            data[name] = opt.get('value', opt.get_text(strip=True)) if opt else ''
        else:
            data[name] = el.get('value', el.get_text() if el.name == 'textarea' else '')
    data['ctl04$IsyeriTuruRadios'] = 'kamuRadio'
    data['__EVENTTARGET'] = target
    data['__EVENTARGUMENT'] = ''
    return data


def parse_rows(soup):
    rows = []
    for share in soup.select('a[data-ilanno][data-url]'):
        tr = share.find_parent('tr')
        num = share['data-ilanno'].strip()
        if share.get('data-isverentur') != 'Kamu' or not re.fullmatch(r'\d{8,12}', num) or not tr:
            raise ValueError('Beklenmeyen kamu ilanı satırı')
        u = urlparse(urljoin(URL, share['data-url']))
        if u.hostname != 'esube.iskur.gov.tr' or u.path.lower() != '/istihdam/acikisilandetay.aspx' or not u.query.startswith('uiID='):
            raise ValueError('Beklenmeyen ilan bağlantısı')
        link = urlunparse(('https',u.netloc,u.path,'',u.query,''))
        def field(suffix):
            el = tr.select_one(f'[id$="{suffix}"]')
            return el.get_text(' ', strip=True) if el else ''
        kurum = field('_ctlIsverenDL')
        periyot = field('_ctlCalismaPeriyotDL')
        meslek = share.get('data-meslekler','').strip()
        konum = share.get('data-il','').strip()
        sehir = re.search(r'\(([^()/]+)\s*/', konum)
        if not sehir:
            sehir = re.search(r'Çalışma Yeri:\s*([^()/]+)\s*/', field('_ctlCalismaYeriDL'))
        if not kurum or not meslek or not sehir or periyot not in ('Daimi','Geçici'):
            raise ValueError('İlanın zorunlu alanı eksik')
        count = int(share['data-acikissayi'])
        if count < 1:
            raise ValueError('Geçersiz kontenjan')
        end = datetime.strptime(share['data-sontarih'].strip(), '%d.%m.%Y').replace(hour=23, minute=59, second=59, tzinfo=TZ)
        city = sehir.group(1).strip().removeprefix('Çalışma Yeri: ').strip()
        rows.append({'benzersiz_anahtar': 'iskur:'+num, 'kaynak':'iskur', 'baslik': kurum+' – '+meslek,
                     'ilan_linki':link, 'iskur_liste': {'kurum_adi':kurum, 'kadro_unvani':meslek+' ('+('sürekli işçi' if periyot=='Daimi' else 'geçici işçi')+')',
                     'kadro_sayisi':count, 'iller':[city], 'son_basvuru_tarihi':end.isoformat(), 'son_basvuru_saati_belirsiz':True,
                     'ilan_turu':'isci','ozet':f'İŞKUR ilan no {num}. {periyot} kamu işçisi, {share.get("data-calismasekli", "")}. {konum}. Öğrenim, ikamet ve diğer şartları resmî ilandan kontrol edin.'}})
    return rows


def scan(client):
    """Return rows only after pagination matches the advertised count; partial data is reported."""
    rows = {}
    try:
        response = client.get(URL, timeout=25)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, 'html.parser')
        target = 'ctl04$ctlAcikIsPageCommand$CommandItem_Search'
        total = None
        for page in range(1, 101):
            response = client.post(URL, data=post_fields(soup,target), headers={'Referer':URL}, timeout=25)
            response.raise_for_status()
            soup = BeautifulSoup(response.content, 'html.parser')
            text = soup.get_text(' ', strip=True)
            if page == 1 and 'Aradığınız kriterlere uygun kayıt bulunamadı.' in text:
                return [], 'eksik', 'Kamu araması boş; başka kaynaklarla kontrol gerekli'
            match = re.search(r'Toplam\s+Kayıt\s*:\s*([\d.]+)',text)
            if not match:
                raise ValueError('Toplam kayıt sayısı bulunamadı')
            n = int(match.group(1).replace('.',''))
            if total is not None and n != total:
                raise ValueError('Tarama sırasında kayıt sayısı değişti')
            total = n
            batch = parse_rows(soup)
            if not batch or any(r['benzersiz_anahtar'] in rows for r in batch):
                raise ValueError('Boş veya tekrarlanan sayfa')
            rows.update((r['benzersiz_anahtar'],r) for r in batch)
            next_link = soup.select_one('a[id$="_btnNext"][href*="__doPostBack"]')
            if len(rows) == total and not next_link:
                return list(rows.values()), 'tamam', f'{page} sayfa / {total} ilan doğrulandı'
            if len(rows) >= total or not next_link:
                raise ValueError('Sayfalama ve kayıt sayısı uyuşmuyor')
            target = 'ctl04$ctlDataPagerDetay$btnNext'
            time.sleep(0.6)
        raise ValueError('Sayfa güvenlik sınırı aşıldı')
    except Exception as exc:
        return list(rows.values()), 'eksik' if rows else 'hata', f'{type(exc).__name__}: {str(exc)[:180]}'


def verified_education(client, link):
    """Only an explicit equal minimum/maximum level is used for notification targeting."""
    try:
        response = client.get(link, timeout=12)
        response.raise_for_status()
        soup = BeautifulSoup(response.content,'html.parser')
        levels = []
        for suffix in ('ctlRowOgrenimBilgileriAsgariOgrenimSeviye','ctlRowOgrenimBilgileriAzamiOgrenimSeviye'):
            tr = soup.select_one(f'tr[id$="{suffix}"]')
            cells = tr.find_all('td') if tr else []
            levels.append(cells[-1].get_text(' ',strip=True) if cells else '')
        mapping = {'Ortaöğretim (Lise ve Dengi)':'ortaogretim','Önlisans':'onlisans','Ön Lisans':'onlisans','Lisans':'lisans'}
        if levels[0] == levels[1] and levels[0] in mapping:
            return [mapping[levels[0]]]
    except Exception:
        pass
    return []
