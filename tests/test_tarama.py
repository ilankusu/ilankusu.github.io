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
sys.modules['ai_parser'] = types.SimpleNamespace(YapilandirilmisIlan=object, ilani_ayristir=None)
import tarama

class ScanTests(unittest.TestCase):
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
