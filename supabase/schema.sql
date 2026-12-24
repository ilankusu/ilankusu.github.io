-- ============================================================================
-- İlan Kuşu (ilankusu.com) — Merkezi Supabase / PostgreSQL Veritabanı Şeması
-- Özellikler:
--   1. Benzersiz ilan anahtarı + URL koruması (tekrar kayıt engeli)
--   2. Yapay zeka ayrıştırma alanları (KPSS, taban puan, yaş, eğitim, ehliyet)
--   3. Son başvuru tarihi geçen ilanların otomatik arşivlenmesi + aktif görünüm
--   4. Kullanıcı profili eşleştirme RPC'si ve anlık bildirim geçmişi
--   5. Supabase Realtime ve Row Level Security (RLS) kuralları
-- ============================================================================

create extension if not exists pgcrypto;

-- 1. KAMU İLANLARI TABLOSU
create table if not exists public.ilanlar (
  id uuid primary key default gen_random_uuid(),
  benzersiz_anahtar text not null unique,          -- Örn: kk:<guid>, rg:<url-hash>, iskur:<uiID>
  ilan_linki text not null unique,                 -- Resmî ilan adresi (tekrar engeli)
  kaynak text not null check (
    kaynak in ('kariyer_kapisi', 'resmi_gazete', 'iskur', 'osym', 'msb', 'jandarma', 'kurum')
  ),

  -- AI Parsing ile çıkarılan zorunlu yapılandırılmış alanlar
  kurum_adi text not null,
  kadro_unvani text not null,
  kpss_turu text[] not null default '{}',          -- Örn: {'P3','P93','P94'} veya boş (KPSS'siz)
  taban_puan numeric(5,2),                         -- Örn: 60.00, 70.00 (KPSS'siz ise NULL)
  max_yas smallint,                                -- Örn: 35 (yaş sınırı yoksa NULL)
  egitim_sartlari text[] not null default '{}',    -- {'ortaogretim','onlisans','lisans'}
  ehliyet_sarti text[] not null default '{}',      -- {'B','C','CE','D','SRC'}
  son_basvuru_tarihi timestamptz not null,

  -- Ek gösterim ve uygulama uyumluluk alanları
  kadro_sayisi integer,
  iller text[] not null default '{"*"}',
  ozet text,
  ham_veri jsonb not null default '{}'::jsonb,     -- Web/PWA kartlarıyla tam uyumlu JSON payload
  durum text not null default 'aktif' check (durum in ('aktif', 'arsiv', 'iptal')),
  bildirim_gonderildi boolean not null default false,
  olusturulma_tarihi timestamptz not null default now(),
  guncellenme_tarihi timestamptz not null default now()
);

create index if not exists idx_ilanlar_durum_bitis
  on public.ilanlar (durum, son_basvuru_tarihi asc);
create index if not exists idx_ilanlar_kpss_turu
  on public.ilanlar using gin (kpss_turu);
create index if not exists idx_ilanlar_egitim
  on public.ilanlar using gin (egitim_sartlari);
create index if not exists idx_ilanlar_ehliyet
  on public.ilanlar using gin (ehliyet_sarti);

-- 2. YALNIZCA AKTİF (SÜRESİ GEÇMEMİŞ) İLANLAR GÖRÜNÜMÜ
create or replace view public.aktif_ilanlar
with (security_invoker = true) as
select *
from public.ilanlar
where durum = 'aktif'
  and son_basvuru_tarihi >= now()
order by son_basvuru_tarihi asc, olusturulma_tarihi desc;

-- 3. KULLANICI PROFİLLERİ VE BİLDİRİM ABONELİKLERİ
create table if not exists public.kullanici_profilleri (
  id uuid primary key default gen_random_uuid(),
  cihaz_id text not null unique,                   -- OneSignal Subscription ID veya FCM Token
  push_saglayici text not null default 'onesignal' check (push_saglayici in ('onesignal', 'fcm')),
  egitim_duzeyi text not null check (egitim_duzeyi in ('ortaogretim', 'onlisans', 'lisans')),
  kpss_turu text,                                  -- 'P3', 'P93', 'P94' vb.
  kpss_puani numeric(5,2),                         -- Kullanıcının puanı
  dogum_yili smallint,                             -- Yaş hesabı için (ör. 1998)
  ehliyetler text[] not null default '{}',         -- {'B','SRC'} vb.
  tercih_iller text[] not null default '{"*"}',    -- {'*'} = Türkiye geneli
  bildirim_aktif boolean not null default true,
  olusturulma_tarihi timestamptz not null default now(),
  guncellenme_tarihi timestamptz not null default now()
);

create index if not exists idx_profiller_aktif_egitim
  on public.kullanici_profilleri (bildirim_aktif, egitim_duzeyi);

-- 4. BİLDİRİM GEÇMİŞİ (AYNI İLAN İÇİN ÇİFT BİLDİRİM ENGELİ)
create table if not exists public.bildirim_gecmisi (
  id bigserial primary key,
  ilan_id uuid not null references public.ilanlar(id) on delete cascade,
  kullanici_id uuid not null references public.kullanici_profilleri(id) on delete cascade,
  durum text not null default 'gonderildi',
  gonderim_tarihi timestamptz not null default now(),
  unique (ilan_id, kullanici_id)
);

create index if not exists idx_bildirim_gecmisi_kullanici
  on public.bildirim_gecmisi (kullanici_id);

-- 5. SÜRESİ GEÇEN İLANLARI OTOMATİK ARŞİVLEME FONKSİYONU
create or replace function public.suresi_gecenleri_arsivle()
returns integer
language plpgsql
security definer
set search_path = ''
as $$
declare
  etkilenen integer;
begin
  update public.ilanlar
  set durum = 'arsiv',
      guncellenme_tarihi = now()
  where durum = 'aktif'
    and son_basvuru_tarihi < now();
  get diagnostics etkilenen = row_count;
  return etkilenen;
end;
$$;

revoke execute on function public.suresi_gecenleri_arsivle() from public, anon, authenticated;
grant execute on function public.suresi_gecenleri_arsivle() to service_role;

-- 6. YENİ İLANA UYGUN KULLANICILARI EŞLEŞTİREN RPC FONKSİYONU
create or replace function public.eslesen_kullanicilari_bul(p_ilan_id uuid)
returns table (
  kullanici_id uuid,
  cihaz_id text,
  push_saglayici text
)
language sql
security definer
set search_path = ''
as $$
  with hedef as (
    select * from public.ilanlar where id = p_ilan_id and durum = 'aktif'
  )
  select k.id, k.cihaz_id, k.push_saglayici
  from public.kullanici_profilleri k
  cross join hedef i
  where k.bildirim_aktif = true
    -- Daha önce aynı ilan için bildirim gitmemiş olsun
    and not exists (
      select 1 from public.bildirim_gecmisi bg
      where bg.ilan_id = i.id and bg.kullanici_id = k.id
    )
    -- Eğitim düzeyi eşleşmesi (ilanda kısıt yoksa herkes)
    and (
      cardinality(i.egitim_sartlari) = 0
      or k.egitim_duzeyi = any(i.egitim_sartlari)
    )
    -- KPSS puan türü ve taban puan eşleşmesi
    and (
      cardinality(i.kpss_turu) = 0
      or i.taban_puan is null
      or (
        (k.kpss_turu is null or k.kpss_turu = any(i.kpss_turu))
        and (k.kpss_puani is not null and k.kpss_puani >= i.taban_puan)
      )
    )
    -- Üst yaş sınırı eşleşmesi
    and (
      i.max_yas is null
      or k.dogum_yili is null
      or (extract(year from now())::int - k.dogum_yili) <= i.max_yas
    )
    -- Ehliyet şartı eşleşmesi (ilanda ehliyet varsa kullanıcının ehliyetlerinden biri tutmalı)
    and (
      cardinality(i.ehliyet_sarti) = 0
      or k.ehliyetler && i.ehliyet_sarti
    )
    -- İl eşleşmesi
    and (
      '*' = any(i.iller)
      or '*' = any(k.tercih_iller)
      or k.tercih_iller && i.iller
    );
$$;

revoke execute on function public.eslesen_kullanicilari_bul(uuid) from public, anon, authenticated;
grant execute on function public.eslesen_kullanicilari_bul(uuid) to service_role;

-- 7. OTOMATİK GÜNCELLENME TARİHİ TETİKLEYİCİSİ
create or replace function public.set_guncellenme_tarihi()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  new.guncellenme_tarihi = now();
  return new;
end;
$$;

drop trigger if exists trg_ilanlar_guncelle on public.ilanlar;
create trigger trg_ilanlar_guncelle
  before update on public.ilanlar
  for each row execute function public.set_guncellenme_tarihi();

drop trigger if exists trg_profiller_guncelle on public.kullanici_profilleri;
create trigger trg_profiller_guncelle
  before update on public.kullanici_profilleri
  for each row execute function public.set_guncellenme_tarihi();

-- 8. ROW LEVEL SECURITY (RLS) POLİTİKALARI VE YETKİLER
alter table public.ilanlar enable row level security;
alter table public.kullanici_profilleri enable row level security;
alter table public.bildirim_gecmisi enable row level security;

revoke all on public.ilanlar from anon, authenticated;
revoke all on public.aktif_ilanlar from anon, authenticated;
revoke all on public.kullanici_profilleri from anon, authenticated;
revoke all on public.bildirim_gecmisi from anon, authenticated;

grant select on public.ilanlar, public.aktif_ilanlar to anon, authenticated;

-- Herkese açık yalnızca aktif ilan okuma
drop policy if exists "Aktif ilanlar herkese acik" on public.ilanlar;
create policy "Aktif ilanlar herkese acik"
  on public.ilanlar for select
  to anon, authenticated
  using (durum = 'aktif' and son_basvuru_tarihi >= now());

-- Yalnızca service_role yazabilir (scraper & backend)
drop policy if exists "Servis rolu ilan yonetimi" on public.ilanlar;
create policy "Servis rolu ilan yonetimi"
  on public.ilanlar for all
  to service_role
  using (true)
  with check (true);

drop policy if exists "Servis rolu profil yonetimi" on public.kullanici_profilleri;
create policy "Servis rolu profil yonetimi"
  on public.kullanici_profilleri for all
  to service_role
  using (true)
  with check (true);

drop policy if exists "Servis rolu bildirim gecmisi yonetimi" on public.bildirim_gecmisi;
create policy "Servis rolu bildirim gecmisi yonetimi"
  on public.bildirim_gecmisi for all
  to service_role
  using (true)
  with check (true);

-- 9. SUPABASE REALTIME YAYINI
do $$
begin
  if not exists (
    select 1 from pg_publication_tables
    where pubname = 'supabase_realtime' and tablename = 'ilanlar'
  ) then
    alter publication supabase_realtime add table public.ilanlar;
  end if;
end $$;

-- 10. PG_CRON İLE SAATLİK ARŞİVLEME (Supabase Dashboard -> Extensions -> pg_cron açıksa)
-- select cron.schedule('ilankusu-arsivle', '*/30 * * * *', $$select public.suresi_gecenleri_arsivle();$$);
