﻿// İlankuşu masaüstü başlatıcısı. Kurulumda Windows'un .NET Framework derleyicisiyle (csc.exe) derlenir.
//   Ilankusu.exe              -> güncelleyiciyi arka planda çalıştırır, uygulamayı kendi penceresinde açar
//   Ilankusu.exe --guncelle   -> yalnızca güncelleyiciyi pencere açmadan çalıştırır (saatlik görev bunu kullanır)
using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;
using Microsoft.Win32;

[assembly: System.Reflection.AssemblyTitle("İlankuşu")]
[assembly: System.Reflection.AssemblyProduct("İlankuşu")]
[assembly: System.Reflection.AssemblyDescription("Kamu ilanları ve KPSS tercih robotu")]
[assembly: System.Reflection.AssemblyVersion("1.0.0.0")]

static class Program
{
    [STAThread]
    static int Main(string[] args)
    {
        string kok = AppDomain.CurrentDomain.BaseDirectory;
        string sayfa = Path.Combine(Path.Combine(kok, "uygulama"), "index.html");
        bool yalnizGuncelle = args.Length > 0 && args[0] == "--guncelle";

        GuncelleyiciCalistir(kok, yalnizGuncelle);
        if (yalnizGuncelle) return 0;

        if (!File.Exists(sayfa))
        {
            MessageBox.Show("İlankuşu dosyaları bulunamadı. Kur.cmd ile yeniden kurun.", "İlankuşu", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
        // Önce çevrim içi sürüm açılır (her zaman güncel); internet yoksa bilgisayardaki kopya açılır.
        string adres = new Uri(sayfa).AbsoluteUri;
        string site = SiteAdresi(kok);
        if (site != null && Erisilebilir(site)) adres = site;
        string tarayici = TarayiciBul();
        try
        {
            if (tarayici != null)
            {
                string profil = Path.Combine(kok, "tarayici");
                ProcessStartInfo psi = new ProcessStartInfo(tarayici,
                    "--app=\"" + adres + "\" --user-data-dir=\"" + profil + "\" --window-size=1280,860 --no-first-run --no-default-browser-check");
                psi.UseShellExecute = false;
                Process.Start(psi);
            }
            else
            {
                ProcessStartInfo psi = new ProcessStartInfo(sayfa);
                psi.UseShellExecute = true;
                Process.Start(psi);
            }
        }
        catch (Exception e)
        {
            MessageBox.Show("İlankuşu açılamadı: " + e.Message, "İlankuşu", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
        return 0;
    }

    static string SiteAdresi(string kok)
    {
        try
        {
            string metin = File.ReadAllText(Path.Combine(kok, "ayarlar.json"));
            System.Text.RegularExpressions.Match m = System.Text.RegularExpressions.Regex.Match(metin, "\"siteAdresi\"\\s*:\\s*\"([^\"]+)\"");
            if (m.Success && m.Groups[1].Value.StartsWith("https://")) return m.Groups[1].Value;
        }
        catch { }
        return "https://kadrovar-app.github.io/";
    }

    static bool Erisilebilir(string adres)
    {
        try
        {
            System.Net.ServicePointManager.SecurityProtocol = (System.Net.SecurityProtocolType)3072;
            System.Net.HttpWebRequest r = (System.Net.HttpWebRequest)System.Net.WebRequest.Create(adres + "manifest.json");
            r.Method = "GET"; r.Timeout = 4000;
            using (System.Net.HttpWebResponse y = (System.Net.HttpWebResponse)r.GetResponse()) return (int)y.StatusCode == 200;
        }
        catch { return false; }
    }

    static void GuncelleyiciCalistir(string kok, bool bekle)
    {
        string betik = Path.Combine(kok, "guncelle.ps1");
        if (!File.Exists(betik)) return;
        string ps = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.System), "WindowsPowerShell\\v1.0\\powershell.exe");
        if (!File.Exists(ps)) ps = "powershell.exe";
        ProcessStartInfo psi = new ProcessStartInfo(ps,
            "-NoProfile -NonInteractive -ExecutionPolicy Bypass -WindowStyle Hidden -File \"" + betik + "\"");
        psi.UseShellExecute = false;
        psi.CreateNoWindow = true;
        psi.WindowStyle = ProcessWindowStyle.Hidden;
        psi.WorkingDirectory = kok;
        try
        {
            Process p = Process.Start(psi);
            if (bekle && p != null) p.WaitForExit(180000);
        }
        catch
        {
            // Güncelleme yapılamazsa uygulama eldeki veriyle açılır.
        }
    }

    static string TarayiciBul()
    {
        string[] adlar = { "chrome.exe", "msedge.exe", "brave.exe", "vivaldi.exe" };
        foreach (string ad in adlar)
        {
            string yol = AppPathsBul(ad);
            if (yol != null) return yol;
        }
        string pf = Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles);
        string pf86 = Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86);
        string yerel = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
        string[] adaylar = {
            Path.Combine(pf, "Google\\Chrome\\Application\\chrome.exe"),
            Path.Combine(pf86, "Google\\Chrome\\Application\\chrome.exe"),
            Path.Combine(yerel, "Google\\Chrome\\Application\\chrome.exe"),
            Path.Combine(pf86, "Microsoft\\Edge\\Application\\msedge.exe"),
            Path.Combine(pf, "Microsoft\\Edge\\Application\\msedge.exe"),
            Path.Combine(pf, "BraveSoftware\\Brave-Browser\\Application\\brave.exe"),
            Path.Combine(yerel, "BraveSoftware\\Brave-Browser\\Application\\brave.exe"),
            Path.Combine(yerel, "Vivaldi\\Application\\vivaldi.exe")
        };
        foreach (string a in adaylar)
        {
            try { if (File.Exists(a)) return a; } catch { }
        }
        return null;
    }

    static string AppPathsBul(string exe)
    {
        string anahtar = "SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\App Paths\\" + exe;
        RegistryKey[] kokler = { Registry.CurrentUser, Registry.LocalMachine };
        foreach (RegistryKey kok in kokler)
        {
            try
            {
                using (RegistryKey k = kok.OpenSubKey(anahtar))
                {
                    if (k == null) continue;
                    string yol = k.GetValue("") as string;
                    if (!string.IsNullOrEmpty(yol))
                    {
                        yol = yol.Trim('"');
                        if (File.Exists(yol)) return yol;
                    }
                }
            }
            catch { }
        }
        return null;
    }
}
