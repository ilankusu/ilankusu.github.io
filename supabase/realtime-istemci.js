/**
 * İlan Kuşu (ilankusu.com) — Supabase Gerçek Zamanlı (Realtime) Senkronizasyon İstemcisi
 * Web sitesi ve Play Store TWA/Android uygulaması aynı merkezi veritabanından
 * anlık aktif ilanları çeker ve yeni ilan eklendiğinde listeyi canlı günceller.
 */
export class IlanKusuCanliIstemci {
  constructor({ supabaseUrl, supabaseAnonKey, onIlanlarGuncellendi }) {
    this.url = (supabaseUrl || '').replace(/\/$/, '');
    this.key = supabaseAnonKey || '';
    this.onUpdate = onIlanlarGuncellendi || (() => {});
    this.kanal = null;
  }

  /** Süresi geçmemiş aktif ilanları çeker (REST) */
  async aktifIlanlariGetir() {
    const r = await fetch(`${this.url}/rest/v1/aktif_ilanlar?select=*`, {
      headers: {
        apikey: this.key,
        Authorization: `Bearer ${this.key}`,
        Accept: 'application/json',
      },
      cache: 'no-store',
    });
    if (!r.ok) throw new Error(`Supabase REST hata: ${r.status}`);
    return r.json();
  }

  /** Kullanıcının profilini eşleştirme ve bildirim için kaydeder (Edge Function üzerinden) */
  async profiliSenkronizeEt(profil) {
    const r = await fetch(`${this.url}/functions/v1/profil-kaydet`, {
      method: 'POST',
      headers: {
        apikey: this.key,
        Authorization: `Bearer ${this.key}`,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        cihaz_id: profil.cihazId,
        push_saglayici: profil.pushSaglayici || 'onesignal',
        egitim_duzeyi: profil.egitimDuzeyi,
        kpss_turu: profil.kpssTuru || null,
        kpss_puani: profil.kpssPuani ? Number(profil.kpssPuani) : null,
        dogum_yili: profil.dogumYili ? Number(profil.dogumYili) : null,
        ehliyetler: profil.ehliyetler || [],
        tercih_iller: profil.tercihIller?.length ? profil.tercihIller : ['*'],
        bildirim_aktif: profil.bildirimAktif !== false,
      }),
    });
    if (!r.ok) throw new Error(`Profil senkronizasyon hatası: ${r.status}`);
    return r.json();
  }

  /** @supabase/supabase-js yüklüyse yeni ilanlarda anlık Realtime aboneliği açar */
  canliDinlemeyiBaslat(supabaseSdkClient) {
    if (!supabaseSdkClient) return null;
    this.kanal = supabaseSdkClient
      .channel('ilankusu-canli-ilanlar')
      .on(
        'postgres_changes',
        { event: '*', schema: 'public', table: 'ilanlar' },
        async () => {
          const guncel = await this.aktifIlanlariGetir();
          this.onUpdate(guncel);
        }
      )
      .subscribe();
    return this.kanal;
  }
}
