/**
 * İlan Kuşu (ilankusu.com) — Supabase İstemci Yapılandırması
 * YALNIZCA herkese açık (publishable) anahtar içerir; RLS tüm yazma işlemlerini korur.
 * service_role anahtarı ASLA istemci tarafına eklenmez (yalnızca GitHub Actions secrets içindedir).
 */
export const SUPABASE_CONFIG = {
  url: 'https://yyilycktkutnnlioeppx.supabase.co',
  publishableKey: 'sb_publishable_oefAcUyiGUofiRLViRiyXA_qYiE2nVQ',
};
