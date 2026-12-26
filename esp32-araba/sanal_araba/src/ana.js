// Sanal Tekir Araba sayfası: cümle -> beyin -> komut -> araba (Video 17, 25 Aralık 2026, Claude)
import { MODEL, SOZLUK } from "../yapim/veri.js";
import { anla } from "./anla.js";
import { Araba, Oda, rasgele } from "./fizik.js";
import { Halka } from "./halka.js";
import { MOD, OL } from "./hareket.js";
import { IS, kalipCoz } from "./kalip.js";
import { Kedi } from "./kedi.js";
import { modelKur, sozlukKur } from "./llama2.js";
import { BASLA, BOY, EN, ESYA, KEDI } from "./oda.js";
import { sahneKur } from "./sahne.js";

const BASLADI = performance.now(), $ = (i) => document.getElementById(i), CIP_HIZI = 76;         // gerçek arabadaki çipin okuma-yazma hızı (parça/sn)
const coz64 = (s) => { const b = atob(s), n = b.length, a = new Uint8Array(n); for (let i = 0; i < n; i++) a[i] = b.charCodeAt(i); return a.buffer; };
const model = modelKur(coz64(MODEL)), beyin = { model, sozluk: sozlukKur(coz64(SOZLUK), 512) };
const oda = new Oda(EN, BOY, Object.values(ESYA).map((c) => ({ ...c }))), araba = new Araba(oda, BASLA.x, BASLA.y, BASLA.aci, { tohum: 4 }), r = rasgele(Date.now() & 0xffff), kedi = new Kedi(oda, KEDI.x, KEDI.y, KEDI.yon, r), halka = new Halka(), kutular = [];
const S = sahneKur($("sahne")), dokunmatik = matchMedia("(pointer: coarse)").matches;
let lamba = false, ifade = "ana", ifadeSn = 0;

// ---------- söz: arabanın o anki cümlesi ----------
const soz = { ad: "", alt: "", sn: 0 };
function de(ad, alt = "", sn = 3.2) { Object.assign(soz, { ad, alt, sn }); }
const TR = { ileri: "ileri", geri: "geri", sag: "sağa", sol: "sola", hiz: "hız", yavas: "yavaş", hizli: "hızlı", isik: "ışık", sondur: "söndür", kirmizi: "kırmızı", yesil: "yeşil", sari: "sarı" };
function guzel(s) { s = s.trim(); if (s === "sag" || s === "sol") return s === "sag" ? "sağa dön" : "sola dön"; const t = s.split(/\s+/).map((w) => TR[w] || w).join(" ").replace(/(\d)\.(\d)/, "$1,$2"); return /^(sag|sol) \d/.test(s) ? t + "°" : t; }
function olay(o) {
  halka.olay(o); let e;
  if (o.kod === OL.ENGEL) { if ((e = o.metin.match(/^engel (\d+) cm: (\S+)/))) de("Önüm kapalı", `${e[1]} cm kaldı, ${e[2]} dönüyorum`, 1.6); else if (o.metin.startsWith("dar yer")) de("Dar yerdeyim", "etrafıma bakıyorum", 2.4); else if ((e = o.metin.match(/^en açık yön: (\d+)/))) de("Yolu buldum", +e[1] > 900 ? "o taraf bomboş" : `önümde ${e[1]} cm boşluk var`, 1.8); else if ((e = o.metin.match(/(\d+) cm gitti, önü kapandı/))) { de("Önüm kapandı", `${e[1]} santim gidebildim`, 3.6); yolBitti(+e[1]); } }
  else if (o.kod === OL.CARPTI) de("Göremediğim bir şeye değdim", "sarsıntıdan anladım", 2.2);
  else if (o.kod === OL.SIKISTI) de("Sıkıştım", "başka yerden çıkıyorum", 2.2);
  else if (o.kod === OL.YAPAMAM) de("Bunu yapamam", "gider, döner, ışık yakarım", 4.5);
  else if (o.kod === OL.SONUC) { if ((e = o.metin.match(/(\d+) cm gitti/))) { de("Tamam", `${e[1]} santim gittim`); yolBitti(0); } else if ((e = o.metin.match(/(\d+) derece döndü/))) de("Tamam", `${e[1]} derece döndüm`); else if ((e = o.metin.match(/^(\d+) sn gezdi, (\d+) kez çarptı, (\d+) engelden/))) de("Gezmem bitti", `${e[3]} engelden döndüm`, 6); }
  else if (o.metin.startsWith("etrafım kapalı")) de("Etrafım kapalı", kutular.length ? "bir kutuyu kaldırır mısın?" : "çıkacak yer bulamadım", 7);
  else if (o.kod === OL.DURDU) de("Durdum", "", 2);
}
/** Bir ileri/geri adımı bitti. kisa: önü kapandığı için kaç santimde kaldı (0: tamamı gidildi). Etikette görünür. */
function yolBitti(kisa) { if (!son || !son.hazir) return; const p = son.komut.split(";"); let i = son.yol || 0; while (i < p.length && !/^\s*(ileri|geri)/.test(p[i])) i++; if (i < p.length) { son.yol = i + 1; if (kisa) (son.kisa ||= {})[i] = kisa; ciz = true; } }

// ---------- beyin: cümleyi okur, komutu parça parça yazar ----------
let is = null, son = null;                                          // son: { cumle, komut, hazir, sure }
function soyle(cumle) {
  cumle = cumle.replace(/\s+/g, " ").trim().slice(0, 190); if (!cumle) return;
  is = { g: anla(beyin, cumle), hak: 0, sure: 0 }; son = { cumle, komut: "", hazir: false, oran: 0, sure: 0, hata: "" }; ciz = true;
}
function dusun(dt) {
  if (!is) return; is.hak += dt * CIP_HIZI; is.sure += dt; const t0 = performance.now(); ciz = true;
  while (is.hak >= 1 && performance.now() - t0 < 14) {
    is.hak--; const q = is.g.next();
    if (q.done) { Object.assign(son, { komut: q.value.komut, hazir: true, sure: is.sure }); is = null; uygula(son); return; }
    son.komut = q.value.metin || ""; son.oran = q.value.toplam ? q.value.okunan / q.value.toplam : 1;
  }
}
function uygula(b) {
  const { kod, p } = kalipCoz(b.komut);
  if (kod) { b.hata = "anlayamadım"; de("Anlayamadım", "başka türlü söyler misin?", 4); return; }
  if (p.length === 1 && p[0].is === IS.DUR) { if (araba.suruyor()) araba.dur("dur komutu"); else de("Zaten duruyorum", "", 2.4); return; }
  const n = araba.komut(b.komut); if (n) { b.hata = n; de("Olmadı", n, 4); } else if (p.every((a) => a.is === IS.ISIK || a.is === IS.HIZ)) { const a = p.at(-1); if (a.is === IS.HIZ) de(["Yavaşladım", "Normal hızdayım", "Hızlandım"][a.deger], araba.h.gezBitisUs && araba.suruyor() ? "gezmeye devam" : "bir sonraki sürüşte görürsün", 2.6); else de(["Işığımı söndürdüm", "Işığım yandı", "Kırmızı yandım", "Yeşil yandım", "Mavi yandım", "Sarı yandım", "Beyaz yandım"][a.deger], "", 2.4); }
}
function komut(k) { is = null; son = { cumle: "", komut: k, hazir: true, sure: 0, hata: "" }; const n = araba.komut(k); if (n) de("Olmadı", n, 4); ciz = true; }

// ---------- panel ----------
const ONERI = {
  dur: ["burası çok karanlık", "canın sıkıldıysa kafana göre takıl", "önce yarım metre ileri git sonra sağa dön", "bana çay getir", "etrafında bir tur at", "arkana dön ve yarım metre git"],
  gez: ["kaplumbağa gibisin", "yavaş ol biraz", "kırmızı yan", "burası çok karanlık", "dur"],
};
let ciz = true, oneriHal = "", imza = "", ipucu = 0;
const leds = [...document.querySelectorAll("#halka circle")];
function panel(led, z) {
  led.forEach(([a, b, c], i) => { const k = Math.max(a, b, c), m = k ? 255 / Math.max(k, 30) : 0, v = k ? `rgb(${Math.min(255, a * m + 28) | 0},${Math.min(255, b * m + 28) | 0},${Math.min(255, c * m + 28) | 0})` : ""; if (leds[i].dataset.v !== v) { leds[i].dataset.v = v; leds[i].style.fill = v; } });
  const gidiyor = z.mod !== MOD.BOS, hal = gidiyor && z.gezKalanSn >= 0 ? "gez" : gidiyor ? "is" : "dur";
  let ad = soz.sn > 0 ? soz.ad : "", alt = soz.sn > 0 ? soz.alt : "";
  if (!ad) { if (is) ad = "Düşünüyorum"; else if (!gidiyor) { ad = "Hazırım"; alt = "yaz, gerisi bende"; } else if (hal === "gez") { ad = "Geziyorum"; const s = Math.round(z.gezKalanSn); alt = `${z.engel ? `${z.engel} engelden döndüm · ` : ""}${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")} kaldı`; } else ad = { "ileri gidiyor": "Gidiyorum", "geri gidiyor": "Geri gidiyorum", "sola dönüyor": "Sola dönüyorum", "sağa dönüyor": "Sağa dönüyorum" }[z.durum] || "Yapıyorum"; }
  const i = [ad, alt, hal, z.adim, z.mod, son && son.komut, son && son.hazir, son && son.cumle, is && son.oran].join("|"); if (i === imza && !ciz) return; imza = i; ciz = false;
  $("ad").textContent = ad; $("alt").textContent = alt; $("gez").textContent = gidiyor ? "DUR" : "Kendin gez"; $("gez").classList.toggle("dur", gidiyor);
  if (son) {
    $("cumle").textContent = son.cumle ? `“${son.cumle}”` : ""; const k = $("komut");
    if (!son.hazir) { k.className = "yaziyor"; k.innerHTML = ""; const m = document.createElement("code"); m.textContent = son.komut; k.append(m); $("cizgi").style.transform = `scaleX(${son.oran})`; }
    else { k.className = ""; k.innerHTML = ""; const suruyor = gidiyor && z.prog === son.komut; for (const [n, p] of son.komut.split(";").entries()) { const c = document.createElement("i"); c.textContent = p.trim() === "yapamam" ? "yapamam" : guzel(p); c.className = p.trim() === "yapamam" || son.hata ? "yok" : suruyor && n === z.adim ? "simdi" : suruyor && n > z.adim ? "" : son.kisa?.[n] ? "kisa" : "bitti"; if (c.className === "kisa") c.textContent += ` (${son.kisa[n]} cm gidebildi)`; k.append(c); } $("cizgi").style.transform = "scaleX(0)"; }
    }
  const h = hal === "gez" ? "gez" : "dur"; if (h !== oneriHal) { oneriHal = h; $("oneri").replaceChildren(...ONERI[h].map((m) => { const b = document.createElement("button"); b.type = "button"; b.textContent = m; b.onclick = () => soyle(m); return b; })); $("oneri").scrollLeft = 0; }
  if (hal === "gez" && !ipucu) { ipucu = 1; $("ipucu").textContent = `${dokunmatik ? "Yere dokun" : "Yere tıkla"}, önüne kutu koy`; $("ipucu").classList.add("var"); setTimeout(() => $("ipucu").classList.remove("var"), 14000); }
}

$("yaz").addEventListener("submit", (e) => { e.preventDefault(); const m = $("metin"); soyle(m.value); m.value = ""; if (dokunmatik) m.blur(); });
$("gez").onclick = () => { is = null; if (araba.suruyor()) araba.dur("dur komutu"); else komut("gez 3 dk"); };
addEventListener("keydown", (e) => { if (e.key === "Escape" && !$("bilgi").open && araba.suruyor()) araba.dur("dur komutu"); });
const KIP = { takip: ["oda", "Yakın"], oda: ["goz", "Tüm oda"], goz: ["takip", "Arabadan"] };
function kipYaz(ad) { S.kip(ad); $("kam").lastElementChild.textContent = KIP[ad][1]; }
$("kam").onclick = () => kipYaz(KIP[S.kip()][0]);
$("lam").onclick = () => { lamba = !lamba; $("lam").setAttribute("aria-pressed", lamba); };
$("bil").onclick = () => $("bilgi").showModal(); $("bilgi").addEventListener("click", (e) => { if (e.target === $("bilgi") || e.target.closest("[data-kapat]")) $("bilgi").close(); });

// ---------- sahneye dokunma: sürükle çevirir, iki parmak yaklaştırır, kısa dokunuş kutu bırakır ----------
const P = new Map(); let bas = null, ara = 0; const tuval = $("sahne");
tuval.addEventListener("pointerdown", (e) => { tuval.setPointerCapture(e.pointerId); P.set(e.pointerId, [e.clientX, e.clientY]); if (document.activeElement === $("metin")) $("metin").blur(); if (P.size === 1) bas = { x: e.clientX, y: e.clientY, t: performance.now(), oynadi: false }; else { bas = null; const [a, b] = [...P.values()]; ara = Math.hypot(a[0] - b[0], a[1] - b[1]); } });
tuval.addEventListener("pointermove", (e) => {
  const o = P.get(e.pointerId); if (!o) return; const n = [e.clientX, e.clientY]; P.set(e.pointerId, n);
  if (P.size === 1) { if (bas && Math.hypot(n[0] - bas.x, n[1] - bas.y) > 7) bas.oynadi = true; if (!bas || bas.oynadi) S.cevir(n[0] - o[0], n[1] - o[1]); }
  else { const [a, b] = [...P.values()], u = Math.hypot(a[0] - b[0], a[1] - b[1]); if (ara > 0 && u > 0) S.yaklas(ara / u); ara = u; }
});
for (const ad of ["pointerup", "pointercancel"]) tuval.addEventListener(ad, (e) => { P.delete(e.pointerId); if (ad === "pointerup" && bas && !bas.oynadi && performance.now() - bas.t < 450) dokun(e.clientX, e.clientY); bas = null; });
tuval.addEventListener("wheel", (e) => { e.preventDefault(); S.yaklas(Math.exp(e.deltaY * 0.0011)); }, { passive: false });
function dokun(x, y) {
  if (S.kip() === "goz") { kipYaz("takip"); return; } const n = S.yerBul(x, y, { araba, kedi }); if (!n) return;
  if (n.tur === "kedi") { ifade = "mutlu"; ifadeSn = 1.8; de("Tekir mırladı", "yaklaşınca yolundan çekilir", 2.4); return; }
  if (n.tur === "araba") { kipYaz(S.kip() === "takip" ? "oda" : "takip"); return; }
  if (n.tur === "kutu") { const i = kutular.indexOf(n.c); if (i >= 0) { kutular.splice(i, 1); oda.cikar(n.c); S.kutuCikar(n.c); } return; }
  if (kutular.length >= 6) { de("Kutu bitti", "birine dokunursan kalkar", 2.6); return; }
  if (!oda.bos(n.x, n.y, 13) || Math.hypot(n.x - araba.x, n.y - araba.y) < 27) { de("Oraya sığmaz", "boş bir yere koy", 2); return; }
  const c = oda.ekle({ tur: "kutu", x: n.x, y: n.y, a: 13.5, b: 10.5, aci: Math.round(r() * 70 - 35) }); kutular.push(c); S.kutuEkle(c); $("ipucu").classList.remove("var"); ipucu = 2;
}

// ---------- yerleşim ----------
function yerlesim() {
  const w = innerWidth, h = innerHeight, yatik = matchMedia("(max-height: 520px) and (min-width: 600px)").matches, vv = window.visualViewport, klavye = vv ? Math.max(0, h - vv.height - vv.offsetTop) : 0;
  $("panel").style.setProperty("--klavye", `${klavye > 80 ? klavye : 0}px`); const p = $("panel").getBoundingClientRect(); document.documentElement.style.setProperty("--p", `${h - p.top}px`); S.boyut(w, h, yatik ? { sol: p.right, ust: 0, alt: 0 } : { sol: 0, ust: $("ust").getBoundingClientRect().bottom, alt: h - p.top });
}
new ResizeObserver(yerlesim).observe($("panel")); addEventListener("resize", yerlesim); window.visualViewport?.addEventListener("resize", yerlesim); yerlesim();

// ---------- döngü: karar kodu saniyede 100 kez, çizim ekranın hızında ----------
let onceki = performance.now(), birik = 0, ilk = true, dokunus = onceki;   // kimse dokunmuyor, araba da duruyorsa saniyede 30 kare: telefon ısınmasın
for (const o of ["pointerdown", "pointermove", "keydown", "wheel"]) addEventListener(o, () => { dokunus = performance.now(); }, { passive: true });
function kare(t) {
  requestAnimationFrame(kare); if (is || araba.suruyor()) dokunus = t; const bosta = t - dokunus > 6000; if (!ilk && t - onceki < (bosta ? 30 : 11)) return; const dt = Math.min(0.1, Math.max(0, (t - onceki) / 1000)); onceki = t; dusun(dt);
  birik += dt; while (birik >= 0.01) { birik -= 0.01; kedi.adim(0.01, araba); araba.adim(); }
  for (const o of araba.olaylar.splice(0)) olay(o); const z = araba.ozet(), led = halka.adim(dt, z); soz.sn -= dt; ifadeSn -= dt; if (ifadeSn <= 0) ifade = Math.hypot(kedi.x - araba.x, kedi.y - araba.y) < 46 && araba.suruyor() ? "saskin" : "ana";
  panel(led, z); S.ciz({ araba, kedi, led, lamba, ifade }, dt, bosta); if (ilk) { ilk = false; window.tekir.acilis = performance.now() - BASLADI; $("acilis").classList.add("bitti"); setTimeout(() => $("acilis").remove(), 700); }
}
requestAnimationFrame(kare);
window.tekir = { araba, kedi, oda, S, soyle, komut, halka, kip: kipYaz };   // meraklısına: konsoldan sürülebilir
