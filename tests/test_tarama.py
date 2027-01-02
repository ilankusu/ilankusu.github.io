"""No credentials, database mutation, AI calls or push messages are used."""
import datetime
import json
import pathlib
import sys
import tempfile
import types
import unittest
from unittest.mock import patch
import httpx
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scraper'))
sys.modules['ai_parser'] = types.SimpleNamespace(YapilandirilmisIlan=object, ilani_ayristir=None, ilani_ayristir_sureli=None)
import tarama

class ScanTests(unittest.TestCase):
    def test_corrections_are_pending_not_new_vacancies(self):
        # 02.01.2027: original Mardin and Hacettepe notices reconciled with corrections.
        for flag in (True, False):
            parsed = types.SimpleNamespace(duzeltme_veya_iptal_mi=True, kamu_personel_ilani_mi=flag)
            self.assertTrue(tarama.duzeltme_incelemesi_gerekli(parsed))
        self.assertFalse(tarama.duzeltme_incelemesi_gerekli(types.SimpleNamespace(duzeltme_veya_iptal_mi=False)))
        self.assertFalse(tarama.duzeltme_incelemesi_gerekli(types.SimpleNamespace()))
        links = tarama.yerel_ilan_linkleri()
        for n in (1, 2):
            self.assertIn(f'https://www.resmigazete.gov.tr/ilanlar/eskiilanlar/2027/01/20270102-4-{n}.pdf', links)
        balance = 'https://www.resmigazete.gov.tr/ilanlar/eskiilanlar/2027/01/20270102-4-9.pdf'
        self.assertIn(balance, tarama.gorulenleri_yukle())
        # Only the exact verified balance-sheet PDF is cached; no institution-wide exclusion.
        self.assertNotIn(balance.replace('-9.pdf', '-99.pdf'), tarama.gorulenleri_yukle())

    def test_iskur_public_pages_and_verified_fields(self):
        import iskur
        form = '<form id="form1"><input type="hidden" name="__VIEWSTATE" value="fresh"><input type="hidden" name="__EVENTVALIDATION" value="token"></form>'
        def page(no, more):
            return form + f'''<table><tr><td><span id="x_ctlIsverenDL">KAMU KURUMU</span><span id="x_ctlCalismaPeriyotDL">Daimi</span></td><td><a data-ilanno="{no}" data-url="http://esube.iskur.gov.tr/Istihdam/AcikIsIlanDetay.aspx?uiID={no}" data-isverentur="Kamu" data-sontarih="04.01.2027" data-acikissayi="3" data-il="İl Geneli Başvuru (ANKARA / MERKEZ)" data-calismasekli="Tam Zamanlı" data-meslekler="Büro İşçisi"></a></td></tr></table>Toplam Kayıt: 2''' + ('<a id="x_btnNext" href="javascript:__doPostBack(1)">Sonraki</a>' if more else '')
        calls=[]
        def handler(req):
            calls.append(req)
            if req.method=='GET': return httpx.Response(200,text=form)
            from urllib.parse import parse_qs
            data=parse_qs(req.content.decode())
            self.assertEqual(data['ctl04$IsyeriTuruRadios'],['kamuRadio'])
            self.assertEqual(data['__VIEWSTATE'],['fresh'])
            self.assertEqual(data['__EVENTTARGET'],['ctl04$ctlAcikIsPageCommand$CommandItem_Search' if len(calls)==2 else 'ctl04$ctlDataPagerDetay$btnNext'])
            return httpx.Response(200,text=page('000000000'+str(len(calls)),len(calls)==2))
        with httpx.Client(transport=httpx.MockTransport(handler)) as c, patch.object(iskur.time,'sleep'):
            rows,status,detail=iskur.scan(c)
        self.assertEqual(status,'tamam',detail)
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[0]['iskur_liste']['kadro_sayisi'],3)
        self.assertEqual(rows[0]['iskur_liste']['ilan_turu'],'isci')
        self.assertEqual(rows[0]['iskur_liste']['iller'],['ANKARA'])
        self.assertTrue(rows[0]['ilan_linki'].startswith('https://'))

    def test_iskur_access_error_is_not_empty_success(self):
        import iskur
        with httpx.Client(transport=httpx.MockTransport(lambda req:httpx.Response(403))) as c:
            rows,status,_=iskur.scan(c)
        self.assertEqual((rows,status),([], 'hata'))

    def test_iskur_notifications_only_for_explicit_education(self):
        import iskur
        def html(max_level):
            return f'<table><tr id="x_ctlRowOgrenimBilgileriAsgariOgrenimSeviye"><td>En az</td><td>Önlisans</td></tr><tr id="x_ctlRowOgrenimBilgileriAzamiOgrenimSeviye"><td>En fazla</td><td>{max_level}</td></tr></table>'
        for level,expected in [('Önlisans',['onlisans']),('Lisans',[])]:
            with httpx.Client(transport=httpx.MockTransport(lambda req:httpx.Response(200,text=html(level)))) as c:
                self.assertEqual(iskur.verified_education(c,iskur.URL),expected)

    def test_official_index_institution_labels(self):
        base = 'https://www.resmigazete.gov.tr/ilanlar/eskiilanlar/2026/12/20261228-4.htm'
        html = '''<a href="20261228-4-1.pdf">Cumhurbaşkanlığı Strateji ve Bütçe Başkanlığından:</a>
        <a href="20261228-4-3.pdf">Uşak Üniversitesi Rektörlüğünden:</a>
        <a href="20261228-4-6.pdf">Gebze Teknik Üniversitesi Rektörlüğünden:</a>
        <a href="20261228-4-6.pdf#page=2">Tekrar</a>
        <a href="https://example.com/20261228-4-5.pdf">Harici link</a>
        <a href="20261227-4-2.pdf">Başka gün</a>'''.encode()
        rows=tarama.resmi_gazete_adaylari(html,base,datetime.datetime(2026,12,28))
        self.assertEqual(len(rows),3)
        self.assertTrue(all(r['pdf_url'].startswith('https://www.resmigazete.gov.tr/') for r in rows))

    def test_fresh_gazette_before_old_model_timeouts(self):
        bugun=datetime.datetime(2026,12,30)
        def pdf(date, number):
            return {"kaynak":"resmi_gazete", "ilan_linki":f"https://www.resmigazete.gov.tr/ilanlar/{date}-4-{number}.pdf"}
        old=pdf("20261229",1); fresh=pdf("20261230",5); early=pdf("20261230",3)
        other={"kaynak":"kariyer_kapisi","ilan_linki":"https://kariyerkapisi.gov.tr/isealim"}
        structured={"iskur_liste":{"kadro_sayisi":2}}
        self.assertEqual(sorted([old,other,fresh,structured,early],key=lambda a:tarama.aday_onceligi(a,bugun)),[structured,early,fresh,other,old])

    def test_retry_prioritizes_untried_and_rotates_failures(self):
        now=datetime.datetime(2026,12,31)
        def pdf(n):
            return {"benzersiz_anahtar":str(n),"kaynak":"resmi_gazete","ilan_linki":f"https://www.resmigazete.gov.tr/ilanlar/20261231-4-{n}.pdf"}
        early,late,fresh=pdf(1),pdf(7),pdf(105)
        structured={"iskur_liste":{"kadro_sayisi":2}}
        retries={"1":100,"7":50}
        self.assertEqual(sorted([early,late,fresh,structured],key=lambda a:tarama.deneme_onceligi(a,now,retries)),[structured,fresh,late,early])
        with tempfile.TemporaryDirectory() as td:
            path=pathlib.Path(td)/'denemeler.json'
            with patch.object(tarama,'DENEME_DOSYASI',path):
                tarama.basarisiz_deneme_kaydet(retries)
                self.assertEqual(tarama.basarisiz_deneme_yukle(),retries)

    def test_established_static_pdf_dedup(self):
        links=tarama.yerel_ilan_linkleri()
        self.assertIn('https://www.resmigazete.gov.tr/ilanlar/eskiilanlar/2026/12/20261228-4-3.pdf',links)
        self.assertNotIn('https://kariyerkapisi.gov.tr/isealim',links)

    def test_kk_timeout_marks_incomplete_and_retries_once(self):
        calls=[]
        def handler(req):
            calls.append(req)
            raise httpx.ReadTimeout('test timeout',request=req)
        with httpx.Client(transport=httpx.MockTransport(handler)) as c:
            self.assertEqual(tarama.kariyer_kapisi_tara(c),[])
        self.assertEqual(len(calls),2)
        self.assertEqual(tarama.KAYNAK_DURUMLARI['kariyer_kapisi']['durum'],'hata')
        with tempfile.TemporaryDirectory() as td:
            p=pathlib.Path(td)/'durum.json'
            with patch.object(tarama,'SON_TARAMA_DOSYASI',p):
                tarama.son_tarama_kaydet(datetime.datetime.now(tarama.ISTANBUL_TZ),0,0,0)
            self.assertEqual(json.loads(p.read_text())['durum'],'eksik')
    def test_kk_recovers_after_one_timeout(self):
        calls=[]
        def handler(req):
            calls.append(req)
            if len(calls)==1: raise httpx.ReadTimeout('timeout',request=req)
            return httpx.Response(200,json={'data':[{'guid':'synthetic','kurumAdi':'Kurum','ilanBaslik':'Memur alımı'}]})
        with httpx.Client(transport=httpx.MockTransport(handler)) as c:
            self.assertEqual(len(tarama.kariyer_kapisi_tara(c)),1)
        self.assertEqual(len(calls),2)
        self.assertEqual(tarama.KAYNAK_DURUMLARI['kariyer_kapisi']['durum'],'tamam')
    def test_sbb_deduplicates_and_restricts_official_detail_links(self):
        html = b'<a href="ilanDetay.aspx?kod=123">Kamu personeli alimi ilanidir</a><a href="ilanDetay.aspx?kod=123#x">Kamu personeli alimi ilanidir</a><a href="https://example.org/ilanDetay.aspx?kod=5">Kamu personeli alimi ilanidir</a>'
        rows = tarama.sbb_adaylari(html, 'https://kamuilan.sbb.gov.tr/')
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['ilan_linki'], 'https://kamuilan.sbb.gov.tr/ilanDetay.aspx?kod=123')

    def test_sbb_block_is_reported_not_bypassed(self):
        calls = []
        def handler(req):
            calls.append(req)
            return httpx.Response(403)
        with httpx.Client(transport=httpx.MockTransport(handler)) as c:
            self.assertEqual(tarama.sbb_tara(c), [])
        self.assertEqual(len(calls), 1)
        self.assertEqual(tarama.KAYNAK_DURUMLARI['sbb_kamuilan']['durum'], 'hata')

    def test_notification_filters_never_send_to_untagged_devices(self):
        filters = tarama.etiket_filtreleri({'egitim_sartlari':['lisans'], 'iller':['Ankara']})
        self.assertIn({'field':'tag','key':'il','relation':'=','value':'ankara'}, filters)
        self.assertNotIn('not_exists', str(filters))
        self.assertNotIn('onlisans', str(filters))

    def test_notification_probe_is_read_only(self):
        with patch.dict(tarama.os.environ, {'ONESIGNAL_API_KEY':'test-key','ONESIGNAL_APP_ID':tarama.ONESIGNAL_APP_ID}):
            with patch.object(tarama.httpx, 'get', return_value=httpx.Response(200)) as get, patch.object(tarama.httpx, 'post') as post:
                self.assertTrue(tarama.bildirim_api_kontrol())
                get.assert_called_once()
                post.assert_not_called()

if __name__=='__main__': unittest.main()
