// Komut kalıbı: arabadaki main/kalip.c'nin birebir çevirisi (Video 17, 25 Aralık 2026, Claude).
// Fonksiyon adları ve sıra C dosyasıyla aynı; C değişince burası da değişir, ../denetle/ farkı gösterir.

export const ADIM_EN_COK = 4;
const CM_EN_AZ = 5, CM_EN_COK = 1000, SN_EN_COK = 60, DERECE_EN_AZ = 5, DERECE_EN_COK = 720;
export const GEZ_SN_EN_COK = 600;

export const IS = { ILERI: 0, GERI: 1, SAG: 2, SOL: 3, HIZ: 4, DUR: 5, GEZ: 6, ISIK: 7, YAPAMAM: 8 };
export const BR = { YOK: 0, CM: 1, SN: 2, DERECE: 3, SECIM: 4 };
export const HIZ = { YAVAS: 0, NORMAL: 1, HIZLI: 2 };
export const KALIP = { TAMAM: 0, BOS: -1, BILINMEYEN: -2, DEGER: -3, COK: -4, SINIR: -5 };

const IS_AD = ["ileri", "geri", "sag", "sol", "hiz", "dur", "gez", "isik", "yapamam"];
const HIZ_AD = ["yavas", "normal", "hizli"];
const ISIK_AD = ["sondur", "yak", "kirmizi", "yesil", "mavi", "sari", "beyaz"];

const rakam = (c) => c >= "0" && c <= "9";

/** Yalnız rakam; en çok 4 hane. Değilse -1. */
function sayi(s) { return /^[0-9]{1,4}$/.test(s) ? +s : -1; }

/** "5", "1.5", "0.75" (en çok 2 ondalık) x carpan, yuvarlanmış. Değilse -1. */
function ondalik(s, carpan) {
  const m = /^([0-9]{1,3})(?:\.([0-9]{1,2}))?$/.exec(s);
  if (!m) return -1;
  const on = m[2] || "", bol = 10 ** on.length, v = +(m[1] + on);
  return Math.trunc((v * carpan + Math.trunc(bol / 2)) / bol);
}

function adimCoz(k, a) {
  const n = k.length, is = IS_AD.indexOf(k[0]);
  if (is < 0) return KALIP.BILINMEYEN;
  a.is = is; a.birim = BR.YOK; a.deger = 0;
  switch (is) {
    case IS.DUR: case IS.YAPAMAM: return n === 1 ? KALIP.TAMAM : KALIP.DEGER;
    case IS.HIZ: case IS.ISIK: {
      if (n !== 2) return KALIP.DEGER;
      const v = (is === IS.HIZ ? HIZ_AD : ISIK_AD).indexOf(k[1]);
      if (v < 0) return KALIP.DEGER;
      a.birim = BR.SECIM; a.deger = v;
      return KALIP.TAMAM;
    }
    case IS.SAG: case IS.SOL: {
      if (n === 1) return KALIP.TAMAM;
      const v = n === 2 ? sayi(k[1]) : -1;
      if (v < 0) return KALIP.DEGER;
      if (v < DERECE_EN_AZ || v > DERECE_EN_COK) return KALIP.SINIR;
      a.birim = BR.DERECE; a.deger = v;
      return KALIP.TAMAM;
    }
    default: {                                                    // ileri, geri, gez
      if (n === 1) return KALIP.TAMAM;
      if (n !== 3) return KALIP.DEGER;
      const sure = k[2] === "sn" || k[2] === "dk", yol = is !== IS.GEZ && (k[2] === "cm" || k[2] === "m");
      if (!sure && !yol) return KALIP.DEGER;
      const v = k[2] === "dk" ? ondalik(k[1], 60) : k[2] === "m" ? ondalik(k[1], 100) : sayi(k[1]);
      if (v < 0) return KALIP.DEGER;
      if (sure && (v < 1 || v > (is === IS.GEZ ? GEZ_SN_EN_COK : SN_EN_COK))) return KALIP.SINIR;
      if (yol && (v < CM_EN_AZ || v > CM_EN_COK)) return KALIP.SINIR;
      a.birim = sure ? BR.SN : BR.CM; a.deger = v;
      return KALIP.TAMAM;
    }
  }
}

/** Metni adımlara çevirir: { kod, p: [{is, birim, deger}, ...] } */
export function kalipCoz(metin) {
  const p = [];
  if (metin == null) return { kod: KALIP.BOS, p };
  if (metin.length >= 128) return { kod: KALIP.DEGER, p };
  for (const s of metin.split(";")) {
    const k = s.split(" ").filter(Boolean);
    if (k.length > 3) return { kod: KALIP.DEGER, p };
    if (!k.length) continue;
    if (p.length >= ADIM_EN_COK) return { kod: KALIP.COK, p };
    const a = {}, r = adimCoz(k, a);
    if (r !== KALIP.TAMAM) return { kod: r, p };
    p.push(a);
  }
  return { kod: p.length ? KALIP.TAMAM : KALIP.BOS, p };
}

function olculu(ad, v, bol, birim) {                               // 150 cm -> "1.5 m", 90 sn -> "1.5 dk"
  const tam = Math.trunc(v / bol), kes = Math.trunc((v % bol) * 100 / bol);
  if (!kes) return `${ad} ${tam} ${birim}`;
  if (kes % 10 === 0) return `${ad} ${tam}.${kes / 10} ${birim}`;
  return `${ad} ${tam}.${String(kes).padStart(2, "0")} ${birim}`;
}

export function kalipYaz(p) {
  return p.map((a) => {
    const ad = IS_AD[a.is] ?? "?";
    if (a.birim === BR.CM && a.deger >= 100) return olculu(ad, a.deger, 100, "m");
    if (a.birim === BR.CM) return `${ad} ${a.deger} cm`;
    if (a.birim === BR.SN && a.deger >= 60 && a.deger % 30 === 0) return olculu(ad, a.deger, 60, "dk");
    if (a.birim === BR.SN) return `${ad} ${a.deger} sn`;
    if (a.birim === BR.DERECE) return `${ad} ${a.deger}`;
    if (a.birim === BR.SECIM) return `${ad} ${a.is === IS.HIZ ? HIZ_AD[a.deger] : ISIK_AD[a.deger]}`;
    return ad;
  }).join("; ");
}

export function kalipHata(kod) {
  return { 0: "tamam", "-1": "boş komut", "-2": "bilinmeyen iş", "-3": "ölçü anlaşılmadı", "-4": "en çok 4 iş", "-5": "ölçü sınırın dışında" }[kod] ?? "?";
}

/* ---- önek denetimi (dil modeli için)
 * # : 1-3 haneli tam sayı, sıfırla başlamaz.  % : en çok 2 hane ve 2 ondalık ("5", "1.5", "0.75"). */
const SABLON = [
  "ileri", "ileri # cm", "ileri % m", "ileri # sn", "geri", "geri # cm", "geri % m", "geri # sn", "sag", "sag #", "sol", "sol #",
  "hiz yavas", "hiz normal", "hiz hizli", "dur", "gez", "gez # sn", "gez % dk", "isik yak", "isik sondur", "isik kirmizi", "isik yesil",
  "isik mavi", "isik sari", "isik beyaz", "yapamam",
];

/** s şablona uyuyor mu: 0 hayır, 1 başı uyuyor, 2 tam */
function es(t, s) {
  let i = 0; const son = s.length;
  for (let j = 0; j < t.length; j++) {
    if (i === son) return 1;
    const c = t[j];
    if (c === "#" || c === "%") {
      let n = 0; const cok = c === "#" ? 3 : 2;
      if (!rakam(s[i])) return 0;
      if (s[i] === "0") { if (c === "#") return 0; if (++i === son) return 1; if (s[i] !== ".") return 0; }
      else while (i < son && rakam(s[i]) && n < cok) { i++; n++; }
      if (c === "%" && i < son && s[i] === ".") {
        let m = 0;
        for (i++; i < son && rakam(s[i]) && m < 2; i++) m++;
        if (i === son) return 1;
        if (!m || s[i - 1] === "0") return 0;
      }
      continue;
    }
    if (s[i++] !== c) return 0;
  }
  return i === son ? 2 : 0;
}

function adimEs(s, kacinci) {
  let en = 0;
  for (let i = 0; i < SABLON.length && en < 2; i++) {
    if (kacinci > 0 && i === SABLON.length - 1) break;             // "yapamam" yalnız başına
    const r = es(SABLON[i], s);
    if (r > en) en = r;
  }
  return en;
}

/** 0 = böyle başlayan geçerli komut yok, 1 = yarım ama doğru gidiyor, 2 = bu hâliyle tam komut */
export function kalipOnek(s) {
  for (let k = 0; k < ADIM_EN_COK; k++) {
    const a = s.indexOf(";");
    if (a < 0) return adimEs(s, k);
    if (k === ADIM_EN_COK - 1 || adimEs(s.slice(0, a), k) !== 2 || (k === 0 && s.startsWith("yapamam"))) return 0;
    if (a + 1 === s.length) return 1;
    if (s[a + 1] !== " ") return 0;
    s = s.slice(a + 2);
    if (!s.length) return 1;
  }
  return 0;
}

/* ---- cümle sadeleştirme */
const TR = { ç: "c", Ç: "c", ğ: "g", Ğ: "g", ı: "i", İ: "i", ö: "o", Ö: "o", ş: "s", Ş: "s", ü: "u", Ü: "u", â: "a", Â: "a", î: "i", Î: "i", û: "u", Û: "u" };

export function cumleSade(u, n = 300) {
  let b = "";
  const s = [...u];
  const ekle = (h) => { if (b.length + 1 < n) b += h; };
  for (let i = 0; i < s.length && b.length + 1 < n; i++) {
    const k = s[i], son = b[b.length - 1];
    let h = "";
    if (k >= "A" && k <= "Z") h = k.toLowerCase();
    else if ((k >= "a" && k <= "z") || rakam(k)) h = k;
    else if ((k === "," || k === ".") && b && rakam(son) && i + 1 < s.length && rakam(s[i + 1])) h = ".";
    else if (k === "'" || k === "\u2019" || k === "\u0307") continue;            // kesme işareti; İ'nin ayrı noktası
    else if (k === "\u00B0") { for (const d of son === " " ? "derece " : " derece ") ekle(d); continue; }
    else h = TR[k] || "";
    if (!h) { if (b && son !== " ") ekle(" "); continue; }
    if (b && h !== "." && son !== " " && son !== "." && rakam(h) !== rakam(son)) ekle(" ");
    ekle(h);
  }
  return b.replace(/ +$/, "");
}
