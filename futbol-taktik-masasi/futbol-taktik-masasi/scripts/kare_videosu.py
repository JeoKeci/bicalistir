"""Tek komutla maç karesinden 3D: fotoğraf → kamera ve oyuncular → stadyum sahnesi → film ya da canlı oda.

Kullanım (sırayla; her adım öncekinin bulduğunu kullanır):
  python kare_videosu.py mac.png -o is                          # kamera ve oyuncular bulunur, kontrol görselleri yazılır, durur
  python kare_videosu.py mac.png -o is --duzeltme duzeltme.json --plan plan.json     # düzeltip sahneyi kurar, kontrol kareleri çıkarır
  python kare_videosu.py mac.png -o is --duzeltme duzeltme.json --plan plan.json --render     # sesli film
  python kare_videosu.py mac.png -o is --duzeltme duzeltme.json --plan plan.json --canli      # sahnenin içinde konuşarak gezin
Verilen düzeltme ve plan is/ klasöründe hatırlanır: sonraki komutta yazılmazsa yine kullanılır, istenmezse "yok" yazılır (--duzeltme yok).

Seçenekler:
  --duzeltme d.json      kamera ipucu, oyuncu, takım ve top düzeltmeleri (references/kareden3d.md)
  --plan p.json          olay, adlar, renkler, künye, çekimler (yoksa oyuncular durur, kamera gezer)
  --cekim "foto tara acil ser yorunge:kaleci goz:kaleci top don"     çekim sırası
  --konusma kayit.m4a    kamera sözle yönetilir: film süresi konuşmanın süresidir (ses_coz.py çıktısı .json da olur)
  --isimler "Ad1, Ad2"   konuşmadaki özel adlar (ses_coz.py'ye ipucu)
  --dikey                1080x1920 (Short)
  --sessiz               tribün, vuruş ve file sesi üretilmez
  --taslak               hızlı, düşük kaliteli render
  --yine-de              kamera güveni düşükken de devam et
  --saha 105x68          saha ölçüsü biliniyorsa (bir kez verilir, hatırlanır; verilmezse çizgilerden ölçülür)
  --port 8123 · --tarayici yok · --mikrofon yok · --hafif     canlı odaya aynen geçer (canli.py)

is/ klasörü: kare/ (kare.json, kontrol.png, parca_*.png, kusbakisi.png), hf/, sahne.json, work/kontrol_ozet.jpg,
work/foto_3d.jpg (fotoğraf ve aynı kameradan 3D), ses.wav, kare3d.mp4
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

BURASI = Path(__file__).resolve().parent
sys.path.insert(0, str(BURASI))
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    except Exception:
        pass


def calistir(betik, *arg, izin=(0,)):
    k = subprocess.run([sys.executable, str(BURASI / betik), *map(str, arg)]).returncode
    if k not in izin:
        sys.exit(f"HATA: {betik} {k} koduyla durdu.")
    return k


def oda_ac(*arg):
    """Canlı oda Ctrl+C ile kapanır: tuş odaya da gider; oturum kaydını bitirmesi beklenir."""
    p = subprocess.Popen([sys.executable, str(BURASI / "canli.py"), *map(str, arg)])
    while True:
        try:
            return p.wait()
        except KeyboardInterrupt:
            continue


def yeni_mi(hedef, *kaynaklar):
    """Hedef dosya bütün kaynaklardan yeniyse True."""
    return hedef.is_file() and all(k is None or hedef.stat().st_mtime >= Path(k).stat().st_mtime for k in kaynaklar)


def ozet(kare, klasor):
    q, k, L = kare.get("kalite") or {}, kare["kamera"], kare["oyuncular"]
    say = {t: sum(1 for o in L if o["takim"] == t) for t in ("a", "b", "ka", "kb", "h")}
    kaleci = say["ka"] + say["kb"]
    print(f"Kamera: güven {q.get('guven')} · {k['konum'][1]:.1f} m yüksekte · çizgi hatası {q.get('hata_px', 0):.1f} piksel" + (f" (~{q['hata_cm']:.0f} cm)" if q.get("hata_cm") is not None else ""))
    print(f"Bulunan: {say['a']} + {say['b']} oyuncu, {kaleci} kaleci, {say['h']} hakem, top {'var' if kare.get('top') else 'YOK'}")
    for u in q.get("uyarilar") or []:
        print("UYARI:", u)
    print(f"Bak: {klasor / 'kontrol.png'} (çizgiler sahaya oturuyor mu), {klasor}\\parca_*.png (sarı ayak çizgileri), {klasor / 'kusbakisi.png'}")


def main():
    ap = argparse.ArgumentParser(description="Maç karesinden 3D film ya da canlı sahne")
    ap.add_argument("foto", help="maç karesi (png, jpg)")
    ap.add_argument("-o", "--cikti", required=True, help="iş klasörü")
    ap.add_argument("--duzeltme")
    ap.add_argument("--plan")
    ap.add_argument("--cekim")
    ap.add_argument("--konusma")
    ap.add_argument("--isimler")
    ap.add_argument("--dikey", action="store_true")
    ap.add_argument("--sessiz", action="store_true")
    ap.add_argument("--taslak", action="store_true")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--canli", action="store_true")
    ap.add_argument("--yine-de", dest="yine_de", action="store_true")
    ap.add_argument("--saha", help="saha ölçüsü biliniyorsa, metre: 105x68")
    ap.add_argument("--port")
    ap.add_argument("--tarayici")
    ap.add_argument("--mikrofon")
    ap.add_argument("--hafif", action="store_true")
    args = ap.parse_args()
    foto, cikti = Path(args.foto).resolve(), Path(args.cikti).resolve()
    for ad in ("foto", "duzeltme", "plan", "konusma"):
        p = getattr(args, ad)
        if p and not Path(p).is_file() and not (p == "yok" and ad in ("duzeltme", "plan")):
            sys.exit(f"HATA: dosya yok: {p}")
    if args.render and args.canli:
        sys.exit("HATA: --render ile --canli birlikte verilmez.")
    kk, kj = cikti / "kare", cikti / "kare" / "kare.json"
    kk.mkdir(parents=True, exist_ok=True)

    # 1. kamera ve oyuncular
    onceki = kk / "girdi.json"
    eski = json.loads(onceki.read_text(encoding="utf-8")) if onceki.is_file() else {}
    for ad in ("duzeltme", "plan"):                                         # yazılmayan düzeltme önceki komuttan gelir: unutulunca silinmesin
        p = getattr(args, ad)
        if p == "yok":
            setattr(args, ad, None)
        elif p is None and eski.get("foto") == str(foto) and eski.get(ad) and Path(eski[ad]).is_file():
            setattr(args, ad, eski[ad])
            print(f"Önceki {ad} dosyası kullanılıyor: {eski[ad]} (istemiyorsanız: --{ad} yok)")
    if args.saha is None and eski.get("foto") == str(foto):
        args.saha = eski.get("saha")
    girdi = {"foto": str(foto), "saha": args.saha, **{ad: str(Path(getattr(args, ad)).resolve()) if getattr(args, ad) else None for ad in ("duzeltme", "plan")}}
    ayni = all(eski.get(ad) == girdi[ad] for ad in ("foto", "duzeltme", "saha"))
    if ayni and yeni_mi(kj, foto, args.duzeltme, BURASI / "kare3d.py"):
        print("1/3 Kamera ve oyuncular: önceki sonuç kullanılıyor")
    else:
        print("1/3 Kamera ve oyuncular aranıyor (yarım dakika kadar)")
        k = calistir("kare3d.py", foto, "--cikti", kk, *(["--duzeltme", args.duzeltme] if args.duzeltme else []), *(["--saha", args.saha] if args.saha else []), izin=(0, 2, 3))
        if k == 2:
            sys.exit("Kamera bulunamadı. Fotoğrafta görünen 4–6 saha noktasını duzeltme.json içine yazın (nokta adları: python kare3d.py --noktalar).")
    onceki.write_text(json.dumps(girdi, ensure_ascii=False), encoding="utf-8", newline="\n")
    kare = json.loads(kj.read_text(encoding="utf-8"))
    ozet(kare, kk)
    if (kare.get("kalite") or {}).get("guven") == "dusuk" and not args.yine_de:
        sys.exit("Kamera güveni düşük; yanlış yere dizmemek için durdum. duzeltme.json ile nokta verin ya da --yine-de ekleyin.")
    if not (args.duzeltme or args.plan or args.cekim or args.konusma or args.render or args.canli):
        print("\nKontrol görsellerine bakın. Eksik ya da yanlış oyuncu varsa --duzeltme, olay ve adlar için --plan verip komutu yeniden çalıştırın (biçimleri: references/kareden3d.md).")
        return

    # 2. konuşma varsa yazıya
    ses, tr = None, None
    if args.konusma:
        if Path(args.konusma).suffix.lower() == ".json":
            tr = Path(args.konusma).resolve()
        else:
            ses, tr = Path(args.konusma).resolve(), cikti / "konusma.json"
            if not yeni_mi(tr, ses):
                print("2/3 Konuşma yazıya çevriliyor")
                calistir("ses_coz.py", ses, "-o", tr, *(["--isimler", args.isimler] if args.isimler else []))

    # 3. sahne
    print("3/3 Sahne kuruluyor")
    ek = [x for ad in ("plan", "cekim") if getattr(args, ad) for x in (f"--{ad}", getattr(args, ad))]
    calistir("sahne3d.py", kj, "--foto", foto, "-o", cikti, *ek, *(["--konusma", tr] if tr else []), *(["--dikey"] if args.dikey else []))
    if args.canli:
        oda = [x for ad in ("port", "tarayici", "mikrofon") if getattr(args, ad) for x in (f"--{ad}", getattr(args, ad))]
        sys.exit(1 if oda_ac(cikti, *oda, *(["--hafif"] if args.hafif else [])) == 1 else 0)
    S = json.loads((cikti / "sahne.json").read_text(encoding="utf-8"))
    if not args.render:
        calistir("render_al.py", cikti, "--snapshots", ",".join(f"{x:g}" for x in S["kontrol_anlari"]))
        k3 = next(iter((cikti / "work" / "snap").glob(f"frame-*-at-{S['karsi']['t']:g}s.png")), None) if S.get("karsi") else None
        if k3:
            import sahne3d
            sahne3d.karsilastir(foto, k3, S, kare, cikti / "work" / "foto_3d.jpg")
            print(f"\nYerleşim: {cikti / 'work' / 'foto_3d.jpg'} (üstte fotoğraf, altta aynı kameradan 3D; oyuncular halkaların üstünde mi)")
        print(f"Kontrol kareleri: {cikti / 'work' / 'kontrol_ozet.jpg'}\nBeğenince aynı komutu --render ile (ya da içinde gezinmek için --canli ile) çalıştırın.")
        return
    wav = None
    if not args.sessiz:
        wav = cikti / "ses.wav"
        konusma = None
        if ses:                                                             # saha_sesi.py WAV ister
            from mac_videosu import ffmpeg_bul
            konusma = cikti / "work" / "konusma.wav"
            konusma.parent.mkdir(exist_ok=True)
            subprocess.run([ffmpeg_bul(), "-y", "-v", "error", "-i", str(ses), "-vn", "-ac", "1", "-ar", "48000", "-c:a", "pcm_s16le", str(konusma)], check=True)
        calistir("saha_sesi.py", cikti / "sahne.json", "-o", wav, *(["--konusma", konusma] if konusma else []))
    elif ses:
        wav = ses
    calistir("render_al.py", cikti, "--render", *(["--draft"] if args.taslak else []), *(["--audio", wav] if wav else []), *(["--no-norm"] if wav and wav != ses else []), "-o", cikti / "kare3d.mp4")
    print(f"\nHazır: {cikti / 'kare3d.mp4'} ({S['sure']:g} sn)")


if __name__ == "__main__":
    main()
