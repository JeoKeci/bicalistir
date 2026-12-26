// Sanal odanın denemeleri (Video 17, 25 Aralık 2026, Claude): node denetle/oda.mjs [gezinti sayısı]
// Dönüş ve mesafe doğru mu, duvardan önce duruyor mu, sayfadaki odada üç dakika takılmadan geziyor mu?
import { Araba, Oda, rasgele } from "../src/fizik.js";
import { Kedi } from "../src/kedi.js";
import { BASLA, BOY, EN, ESYA, KEDI } from "../src/oda.js";

let hata = 0; const bak = (ad, tamam, ek = "") => { if (!tamam) hata++; console.log(`${tamam ? "  ok  " : "  HATA"} ${ad}${ek ? `  (${ek})` : ""}`); };
const yap = (a, k, enCok = 60) => { const n = a.komut(k); if (n) return n; while (a.suruyor() && enCok > 0) { a.adim(); enCok -= 0.01; } for (let i = 0; i < 60; i++) a.adim(); return enCok > 0 ? null : "SÜRE DOLDU"; };
const bosOda = () => new Oda(1200, 1200), aci = (a, a0) => (a.a - a0) * 180 / Math.PI;

for (const [k, der] of [["sol 90", 90], ["sag 90", -90], ["sol 30", 30], ["sag 180", -180], ["sol 360", 360]]) {
  const e = []; for (let i = 0; i < 40; i++) { const a = new Araba(bosOda(), 600, 600, 10, { tohum: i + 1, sans: i > 0 }), a0 = a.a; const n = yap(a, k); e.push(n ? 999 : aci(a, a0) - der); }
  const en = Math.max(...e.map(Math.abs)); bak(k, en < 4 + Math.abs(der) * 0.02, `en büyük hata ${en.toFixed(1)}°`);
}
for (const [k, cm] of [["ileri 10 cm", 10], ["ileri 50 cm", 50], ["ileri 2 m", 200], ["geri 30 cm", -30], ["hiz hizli; ileri 3 m", 300]]) {
  const e = [], y = []; for (let i = 0; i < 40; i++) { const a = new Araba(bosOda(), 400, 600, 0, { tohum: i + 1, sans: i > 0 }); yap(a, k); e.push(a.x - 400 - cm); y.push(a.y - 600); }
  const en = Math.max(...e.map(Math.abs)), ey = Math.max(...y.map(Math.abs)); bak(k, en < 4 + Math.abs(cm) * 0.03 && ey < 3 + Math.abs(cm) * 0.04, `en büyük hata ${en.toFixed(1)} cm, yana ${ey.toFixed(1)} cm`);
}
for (const h of ["yavas", "normal", "hizli"]) {
  let c = 0; const k = []; for (let i = 0; i < 40; i++) { const a = new Araba(new Oda(400, 400), 80, 200, (i - 20) * 1.2, { tohum: i + 1, sans: i > 0 }); yap(a, `hiz ${h}; ileri`); c += a.carpma; k.push(a.oda.isin(a.x + a.on * Math.cos(a.a), a.y + a.on * Math.sin(a.a), a.a)); }
  bak(`duvardan önce durur, ${h}`, c === 0, `kalan en az ${Math.min(...k).toFixed(0)} cm, çarpma ${c}`);
}
const n = +process.argv[2] || 100; let bitti = 0, engel = 0, carpti = 0, sikisti = 0, takilma = 0, hucre = 0; const kotu = [];
for (let i = 0; i < n; i++) {
  const oda = new Oda(EN, BOY, Object.values(ESYA).map((c) => ({ ...c }))), r = rasgele(i + 77); let x, y, t;
  if (i) do { x = 20 + r() * (EN - 40); y = 20 + r() * (BOY - 40); t = r() * 360; } while (!oda.bos(x, y, 22)); else ({ x, y, aci: t } = BASLA);
  const a = new Araba(oda, x, y, t, { tohum: i + 1, sans: i > 0 }); a.komut("gez 3 dk"); let son = [a.x, a.y], sonT = 0, en = 0; const h = new Set();
  while (a.suruyor() && a.t < 190) { a.adim(); h.add(`${(a.x / 25) | 0},${(a.y / 25) | 0}`); if (Math.hypot(a.x - son[0], a.y - son[1]) > 12) { son = [a.x, a.y]; sonT = a.t; } en = Math.max(en, a.t - sonT); }
  const s = a.olaylar.at(-1); if (s.kod === 9) bitti++; else kotu.push(`${i}: ${a.t.toFixed(0)}. sn ${s.metin}`);
  engel += a.olaylar.filter((o) => o.kod === 4).length; carpti += a.olaylar.filter((o) => o.kod === 5).length; sikisti += a.olaylar.filter((o) => o.kod === 6).length; takilma = Math.max(takilma, en); hucre += h.size;
}
bak(`sayfadaki odada ${n} gezinti, üçer dakika`, bitti >= n * 0.97, `sonuna kadar gezen ${bitti}/${n}; ortalama ${(engel / n).toFixed(0)} engel, ${(carpti / n).toFixed(1)} çarpma, ${(sikisti / n).toFixed(1)} sıkışma, gezilen ${(hucre / n).toFixed(0)} kare, aynı yerde en çok ${takilma.toFixed(0)} sn`);
kotu.slice(0, 6).forEach((k) => console.log("       ", k));
/* Tekir ve elle bırakılan kutularla: kedi eşyanın içine girmez, araba ona binmez, kimse takılıp kalmaz */
function acikAlan(oda, x, y, r = 10) {                              // arabanın bulunduğu yerden gidebileceği alan (m²): kutuların arasında hapis mi?
  const g = 5, gor = new Set(), S = [[Math.round(x / g), Math.round(y / g)]]; while (S.length) { const [i, j] = S.pop(), ad = i + "," + j; if (gor.has(ad)) continue; if (gor.size && !oda.bos(i * g, j * g, r)) continue; gor.add(ad); S.push([i + 1, j], [i - 1, j], [i, j + 1], [i, j - 1]); } return (gor.size * g * g) / 10000;
}
{ let hapis = 0, enYakin = 1e9, icinde = 0, yuruyus = 0, son = 0, enDurgun = 0, bitmedi = 0; const m = Math.max(10, n / 4 | 0);
  for (let i = 0; i < m; i++) {
    const oda = new Oda(EN, BOY, Object.values(ESYA).map((c) => ({ ...c }))), r = rasgele(i + 5), a = new Araba(oda, BASLA.x, BASLA.y, BASLA.aci, { tohum: i + 1, sans: i > 0 }), k = new Kedi(oda, KEDI.x, KEDI.y, KEDI.yon, r); let x0 = k.x, y0 = k.y, yer = [a.x, a.y], yerT = 0;
    a.komut("gez 5 dk"); while (a.suruyor() && a.t < 310) {
      if (Math.round(a.t * 100) % 3000 === 1500 && oda.cisimler.filter((c) => c.kutu).length < 6) for (let d = 0; d < 40; d++) { const x = r() * EN, y = r() * BOY; if (oda.bos(x, y, 13) && Math.hypot(x - a.x, y - a.y) > 27) { oda.ekle({ tur: "kutu", x, y, a: 13.5, b: 10.5, aci: r() * 70 - 35, kutu: 1 }); break; } }
      k.adim(0.01, a); a.adim(); if (!(a.x > 0 && a.y > 0 && a.x < EN && a.y < BOY && k.x > 0 && k.y > 0 && k.x < EN && k.y < BOY)) { hata++; console.log("  HATA dışarı çıktı", a.x, a.y, k.x, k.y); break; }
      enYakin = Math.min(enYakin, Math.hypot(a.x - k.x, a.y - k.y)); if (oda.cisimler.some((c) => !c.kedi && !c.kutu && c.tur === "daire" && Math.hypot(c.x - k.x, c.y - k.y) < c.r)) icinde++;
      yuruyus += Math.hypot(k.x - x0, k.y - y0); x0 = k.x; y0 = k.y; if (Math.hypot(a.x - yer[0], a.y - yer[1]) > 12) { yer = [a.x, a.y]; yerT = a.t; } enDurgun = Math.max(enDurgun, a.t - yerT);
    } if (a.olaylar.at(-1).kod !== 9) { const m2 = acikAlan(oda, a.x, a.y); if (m2 < 0.6) hapis++; else bitmedi++; console.log("        ", i, a.t.toFixed(0) + ". sn", a.olaylar.at(-1).metin, `(gidebileceği alan ${m2.toFixed(2)} m²)`); }
  }
  bak(`Tekir ve kutularla ${m} gezinti, beşer dakika`, icinde === 0 && enYakin > 12 && bitmedi <= m * 0.05, `araba-Tekir en yakın ${enYakin.toFixed(0)} cm, Tekir ortalama ${(yuruyus / m / 100).toFixed(0)} m yürüdü, aynı yerde en çok ${enDurgun.toFixed(0)} sn, kutularla hapsedilen ${hapis}, yolu açıkken pes eden ${bitmedi}`); }
console.log(hata ? `${hata} HATA` : "hepsi geçti"); process.exit(hata ? 1 : 0);
