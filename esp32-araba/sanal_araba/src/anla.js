// Cümleden komuta: arabadaki main/anla.c'nin birebir çevirisi (Video 17, 25 Aralık 2026, Claude).
// Ne yaptığı ve nedeni anla.h'de. Fonksiyon adları ve sıra C dosyasıyla aynı.
import { ADIM_EN_COK, cumleSade, kalipOnek } from "./kalip.js";
import { uretKisitli } from "./llama2.js";

const SOZ_N = 72, UZUN = 300, PARCA_EN_COK = 48;
export const ayar = { duzelt: 1, sayi: 1, bol: 10, bolAdim: 0 };

/* ---- söz yardımcıları */
const sozler = (s) => s.split(" ").filter(Boolean).slice(0, SOZ_N);
const ekle = (b, s, n = UZUN) => (b + (b ? " " : "") + s).slice(0, n - 1);

/* ---- sayılar */
const SAYI = [["bir", 1], ["iki", 2], ["uc", 3], ["dort", 4], ["bes", 5], ["alti", 6], ["yedi", 7], ["sekiz", 8], ["dokuz", 9], ["on", 10], ["yirmi", 20], ["otuz", 30],
  ["kirk", 40], ["elli", 50], ["altmis", 60], ["yetmis", 70], ["seksen", 80], ["doksan", 90], ["yuz", 100]];
const SAYI_V = new Map(SAYI);
const sayiSozu = (w) => SAYI_V.get(w) ?? (w === "bi" ? 1 : 0);
const rakamla = (w) => w !== undefined && w[0] >= "0" && w[0] <= "9";
const sayiMi = (w) => rakamla(w) || !!sayiSozu(w) || w === "bucuk" || w === "yarim" || w === "ceyrek" || w === "virgul";

/** "onbes" -> "on bes"; bütünü sayı sözlerinden oluşmuyorsa null */
function bitisikSayi(w) {
  let b = "", adet = 0;
  while (w) {
    let en = null;
    for (const [ad] of SAYI) if (w.startsWith(ad) && (!en || ad.length > en.length)) en = ad;
    if (!en && w.startsWith("bucuk")) en = "bucuk";
    if (!en) return null;
    b = ekle(b, en, 48); w = w.slice(en.length); adet++;
  }
  return adet > 1 ? b : null;
}

/** w[i..j) sayı sözlerinin değeri x100 */
function deger100(w, i, j) {
  if (i + 1 < j && sayiSozu(w[i]) === 1 && w[i + 1] !== "bucuk" && w[i + 1] !== "virgul") i++;   // "bir 10 derece", "bi yarım metre"
  let v = 0; const tam = i;
  for (; i < j; i++) {
    const s = sayiSozu(w[i]);
    if (rakamla(w[i])) v += Math.trunc(parseFloat(w[i]) * 100 + 0.5);
    else if (s === 100) v = (v || 100) * 100;
    else if (s) v += s * 100;
    else if (w[i] === "bucuk" || w[i] === "yarim") v += 50;
    else if (w[i] === "ceyrek") v = v ? Math.trunc(v / 4) : 25;
    else if (w[i] === "virgul" && i > tam && i + 1 < j) { const k = sayiSozu(w[i + 1]); v += k < 10 ? k * 10 : k; i++; }
  }
  return v;
}

const B = { YOK: 0, METRE: 1, SANTIM: 2, SANIYE: 3, DAKIKA: 4, DERECE: 5, TUR: 6 };
function birim(w) {
  if (w.startsWith("metre") || w === "m" || w === "mt") return B.METRE;
  if (w.startsWith("santim") || w === "cm") return B.SANTIM;
  if (w.startsWith("saniye") || w === "sn") return B.SANIYE;
  if (w.startsWith("dakika") || w === "dk") return B.DAKIKA;
  if (w.startsWith("derece")) return B.DERECE;
  return w === "tur" || w === "turu" ? B.TUR : B.YOK;
}

/** w, bir harf yanlış yazılmış sayı sözü olabilir mi ("drt", "ikki", "yz") */
function sayiyaBenzer(w) {
  const n = w.length;
  if (n < 2) return false;
  for (const [a] of SAYI) {
    const m = a.length; let i = 0, x = n - 1, y = m - 1;
    if (m < 2 || n - m > 1 || m - n > 1) continue;
    while (i < n && i < m && w[i] === a[i]) i++;
    while (x >= i && y >= i && w[x] === a[y]) { x--; y--; }
    if (x - i < 1 && y - i < 1) return true;
    if (x - i === 1 && y - i === 1 && w[i] === a[i + 1] && w[i + 1] === a[i]) return true;
  }
  return false;
}

/* Modelin yazabileceği sayılar */
const IZIN_N = 24;
let izin = [], izinAcik = false;

function izinEkle(v100) {
  if (v100 <= 0 || v100 >= 100000 || izin.length >= IZIN_N) return;
  const t = Math.trunc(v100 / 100);
  const s = v100 % 100 === 0 ? `${t}` : v100 % 10 === 0 ? `${t}.${Math.trunc(v100 / 10) % 10}` : `${t}.${String(v100 % 100).padStart(2, "0")}`;
  izin.push(s.slice(0, 7));
}

function izinleriKur(w) {
  const n = w.length;
  izin = []; izinAcik = ayar.sayi !== 0;
  for (const v of [3000, 9000, 18000, 36000]) izinEkle(v);         // "biraz", "dik açı", "arkanı", "etrafında"
  let oncekiBirim = B.YOK, oncekiV = 0;
  for (let i = 0; i < n; i++) {
    if (sayiMi(w[i])) {
      let j = i;
      while (j < n && sayiMi(w[j])) j++;
      const v = deger100(w, i, j), b = j < n ? birim(w[j]) : B.YOK, belirsiz = b === B.YOK;   // birimi okunamadı: her birim olabilir
      if (w[i] === "bucuk" || (i && sayiyaBenzer(w[i - 1])) || (belirsiz && j < n && sayiyaBenzer(w[j]))) izinAcik = false;
      izinEkle(v);
      if ((belirsiz || b === B.METRE) && v < 100) izinEkle(v * 100);   // yarım metre: 50 cm
      if ((belirsiz || b === B.DAKIKA) && v < 100) izinEkle(v * 60);   // yarım dakika: 30 sn
      if (belirsiz || b === B.TUR) izinEkle(v * 360);
      if (b === B.SANTIM && oncekiBirim === B.METRE) izinEkle(oncekiV + Math.trunc(v / 100));
      if (b === B.SANIYE && oncekiBirim === B.DAKIKA) izinEkle(oncekiV + Math.trunc(v / 60));
      oncekiBirim = b; oncekiV = v;
      i = b === B.YOK ? j - 1 : j;
    } else {
      const b = birim(w[i]);
      if (b !== B.YOK && b !== B.TUR) izinAcik = false;             // sayısı okunamayan ölçü: yazım hatası olabilir, karışma
      oncekiBirim = B.YOK;
    }
  }
}

/** kalipOnek + "yalnız cümledeki sayılar" */
function onekSayili(s) {
  let r = kalipOnek(s);
  if (!r || !izinAcik) return r;
  for (let p = 0; p < s.length;) {
    if (!rakamla(s[p])) { p++; continue; }
    let q = p;
    while (q < s.length && (rakamla(s[q]) || s[q] === ".")) q++;
    const d = s.slice(p, q);
    let tam = false, basi = false;
    for (const z of izin) if (z.startsWith(d)) { basi = true; if (z.length === d.length) tam = true; }
    if (q < s.length ? !tam : !basi) return 0;
    if (q === s.length && !tam && r === 2) r = 1;                   // "sag 9" daha bitemez, "sag 90" olacak
    p = q;
  }
  return r;
}

/* ---- modelin bilmediği söyleyişler */
const BAGLAC = new Set(["sonra", "ardindan", "ve", "ondan", "oradan", "pesinden", "arkasindan", "sonrasinda", "hemen", "en", "son"]);
const baglac = (w, i) => i >= w.length || BAGLAC.has(w[i]) || (w[i] === "daha" && w[i + 1] === "sonra");

const F_GIT = new Set(["git", "gidin", "gidelim", "ilerle", "ilerleyin", "yuru", "yuruyun", "gel", "cekil", "kac", "sur"]);
const F_DON = new Set(["don", "donun", "donelim", "kir", "cevir"]), F_GEZ = new Set(["gez", "gezin", "dolas", "dolan", "takil"]);
const fiil = (w) => (F_GIT.has(w) ? 1 : F_DON.has(w) ? 2 : F_GEZ.has(w) ? 3 : 0);
const uyar = (f, br) => (f === 1 && (br === B.METRE || br === B.SANTIM || br === B.SANIYE)) || (f === 2 && (br === B.DERECE || br === B.TUR)) || (f === 3 && (br === B.SANIYE || br === B.DAKIKA));

/** i'den sonraki ilk fiil bu ölçüyü alamıyorsa ölçü öndeki fiilindir: "git bir metre dön sağa" */
function sonrakiAlmaz(w, i, br) {
  for (let k = i; k < w.length && k < i + 5; k++) { const f = fiil(w[k]); if (f) return !uyar(f, br); }
  return false;
}

export function cumleDuzelt(s) {
  let w = sozler(s), b = "";
  /* 1. söz söz: bitişik sayı, saat yönü, anlam taşımayan "toplam" */
  for (let i = 0; i < w.length; i++) {
    if (w[i] === "toplam" || w[i] === "toplamda") continue;
    if (!sayiMi(w[i])) { const ay = bitisikSayi(w[i]); if (ay) { b = ekle(b, ay); continue; } }
    if (w[i].startsWith("saat") && w[i + 1]?.startsWith("yon")) {
      const ters = !!(w[i + 2]?.startsWith("ters") || w[i + 2]?.startsWith("aks")), y = ters ? "sola" : "saga";
      i += ters ? 2 : 1;
      if (ters && (w[i + 1]?.startsWith("yon") || w[i + 1]?.startsWith("istikamet"))) i++;
      if (w[i + 1] === "dogru") i++;
      if (!b.endsWith(y) && w[i + 1] !== y) b = ekle(b, y);
      continue;
    }
    b = ekle(b, w[i]);
  }
  if (b === "geri" || b === "ileri") b = ekle(b, "git");
  /* 2. ölçü fiilden sonra söylenmişse öne al: "ileri git 2 metre sonra" -> "ileri 2 metre git sonra" */
  w = sozler(b); b = "";
  const m = w.length;
  let olculu = false;
  for (let i = 0; i < m; i++) {
    if (baglac(w, i)) olculu = false;
    if (birim(w[i])) olculu = true;
    const f = fiil(w[i]); let j = i + 1;
    if (f && !olculu) {
      while (j < m && sayiMi(w[j])) j++;
      const br = j < m && j > i + 1 ? birim(w[j]) : B.YOK;
      if (uyar(f, br)) {
        let k = j + 1;
        if (k < m && (w[k] === "boyunca" || w[k] === "kadar" || (w[k] === "daha" && !baglac(w, k)))) k++;
        if (baglac(w, k) || sonrakiAlmaz(w, k, br)) {
          for (let q = i + 1; q < k; q++) b = ekle(b, w[q]);
          b = ekle(b, w[i]);
          i = k - 1;
          continue;
        }
      }
    }
    if (f) olculu = false;
    b = ekle(b, w[i]);
  }
  return b;
}

/* ---- bölme */
/** "gittikten" -> "git", "ilerleyip" -> "ilerle": cümle ortasındaki fiili emre çevirir. [tur, emir]: 1 -dikten, 2 -ip; değilse 0 */
function emreCevir(w) {
  const u = w.length;
  if (u > 7 && (w.endsWith("kten") || w.endsWith("ktan")) && (w[u - 6] === "d" || w[u - 6] === "t")) return [1, w.slice(0, u - 6).slice(0, 23)];
  if (u > 4 && w[u - 1] === "p" && (w[u - 2] === "i" || w[u - 2] === "u")) {
    let k = u - 2;
    if (w[k - 1] === "y" && "aeiou".includes(w[k - 2])) k--;        // ilerleyip, yuruyup
    const b = w.slice(0, k).slice(0, 23);
    return [2, b === "gid" ? "git" : b];
  }
  return [0, ""];
}

const TEK = new Set(["ardindan", "pesinden", "arkasindan", "sonrasinda", "oradan", "sonunda"]);
/** i'de başlayan ayırıcı kaç söz sürüyor (0: ayırıcı değil). "gittikten sonra", "daha önce" ayırıcı değildir. */
function ayirici(w, i) {
  const a = w[i], b = w[i + 1] ?? "", c = w[i + 2] ?? "", o = i ? w[i - 1] : "";
  const dikten = o.length > 5 && (o.endsWith("ten") || o.endsWith("tan"));
  if (i && o === "sonra") return 0;                                 // "gittikten sonra en sonunda dur": parça sonda yarım kalmasın
  if (a === "sonra") return dikten ? 0 : 1;
  if (a === "ve") return b === "sonra" || TEK.has(b) ? 2 : b === "en" && c.startsWith("son") ? 3 : 1;
  if (a === "hemen" && TEK.has(b)) return 2;
  if ((a === "ondan" || a === "daha" || a === "bundan") && b === "sonra" && !dikten) return 2;
  if (a === "en" && (b === "son" || b === "sonunda" || b === "sonda")) return 2;
  if (a === "son" && b === "olarak") return 2;
  return TEK.has(a) ? 1 : 0;
}

/** yalin: parça tek başına sorulurken "önce", "ilk olarak" gibi sıra sözleri atılır */
function* sor(beyin, w, yalin) {
  let istem = "";
  for (let i = 0; i < w.length; i++) {
    if (yalin) {
      const o = i ? w[i - 1] : "", meden = o.length > 4 && (o.endsWith("den") || o.endsWith("dan"));   // "dönmeden önce" kalır
      if ((w[i] === "once" || w[i] === "evvela") && !meden) { if (w[i + 1] === "bir" && i + 2 < w.length && !birim(w[i + 2]) && !sayiMi(w[i + 2])) i++; continue; }
      if (w[i] === "ilk" && (w[i + 1] === "once" || w[i + 1] === "olarak")) { i++; continue; }
    }
    istem = ekle(istem, w[i], UZUN + 4);
  }
  if (!istem) return { metin: "", token: 0 };
  izinleriKur(w);
  return yield* uretKisitli(beyin.model, beyin.sozluk, ekle(istem, "=>", UZUN + 8), PARCA_EN_COK, onekSayili, 128);
}

const adimSay = (c) => (c ? c.split(";").length : 0);

/** Cümleyi komuta çevirir. Her parçadan sonra durur (yield). Sonuç: { komut, parca, token, sade } */
export function* anla(beyin, cumle) {
  let s = cumleSade(cumle, UZUN);
  if (ayar.duzelt) s = cumleDuzelt(s);
  const w = sozler(s), m = w.length, w2 = w.slice(), kes = [], top = { parca: 0, token: 0 };
  let ilk = 0, butun = "", komut = "";
  const son = (k) => ({ komut: k, ...top, sade: s });
  for (let i = 0; i < m && ayar.bol && m >= ayar.bol; i++) {
    const ay = ayirici(w, i);
    let [f, emir] = ay || i + 1 >= m || i === ilk ? [0, ""] : emreCevir(w[i]);
    if (f === 1 && w[i + 1] !== "sonra") f = 0;
    if (f) {                                                        // "... gittikten sonra | ...", "... dönüp | ..."
      w2[i] = emir;
      kes.push([ilk, i + 1]);
      ilk = i + (f === 1 ? 2 : 1);
      while (ilk < m) { const a = ayirici(w.slice(ilk), 0); if (!a) break; ilk += a; }
      i = ilk - 1;
      continue;
    }
    if (!ay) continue;
    let ince = false;                                               // "ilerle ve duvara yaklaşınca dur": "ve"den sonrası öncekine bağlı
    for (let q = i + ay; q < m && !ayirici(w, q); q++) ince ||= w[q].length > 5 && (w[q].endsWith("nce") || w[q].endsWith("nca"));
    if (ince && w[i] === "ve") continue;
    if (i > ilk) kes.push([ilk, i]);
    ilk = i + ay;
    i = ilk - 1;
  }
  if (ilk < m) kes.push([ilk, m]);
  if (kes.length <= 1 || ayar.bolAdim) {                            // önce bütünü
    const u = yield* sor(beyin, w, false);
    butun = u.metin; top.parca = u.token ? 1 : 0; top.token = u.token;
    if (kes.length <= 1 || adimSay(butun) < ayar.bolAdim || butun === "yapamam") return son(butun);
  }
  for (const [a, b] of kes) {
    const u = yield* sor(beyin, w2.slice(a, b), true);
    top.parca++; top.token += u.token;
    if (u.metin === "yapamam") return son(butun || u.metin);
    for (const p of u.metin.split(";")) {                           // en çok 4 adım
      if (!p) continue;
      if (adimSay(komut) >= ADIM_EN_COK) break;
      komut = (komut + (komut ? "; " : "") + p.replace(/^ +/, "")).slice(0, 127);
    }
  }
  if (adimSay(butun) > adimSay(komut)) komut = butun;
  return son(komut);
}

/** Sonuna kadar yürütür (denetim için). */
export function anlaHemen(beyin, cumle) {
  const g = anla(beyin, cumle);
  for (;;) { const r = g.next(); if (r.done) return r.value; }
}
