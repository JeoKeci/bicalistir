// Arabanın hareket kararları: arabadaki main/hareket.c'nin birebir çevirisi (Video 17, 25 Aralık 2026, Claude).
// Kuralları hareket.h'de. Saniyede 100 kez hareketAdim() çağrılır: sensörlerin o anki hâli girer, iki motorun gücü çıkar.
// Fonksiyon adları ve sıra C dosyasıyla aynı; C değişince burası da değişir, ../denetle/hareket.mjs farkı gösterir.
// Çip 32 bitlik kesirli sayıyla hesaplar; f() her işlemi aynı hassasiyete yuvarlar, böylece kararlar bire bir çıkar.
import { BR, GEZ_SN_EN_COK, HIZ, IS, kalipYaz } from "./kalip.js";

const f = Math.fround, abs = Math.abs;
const FREN_SN = f(0.2), KALKIS_GUC = 60, IC_TEKER_EN_AZ = 36, PIL_KAPALI_V = 3, PIL_ZAYIF_V = 4.4, GERI_CM = 30, SINIRSIZ_MS = 20000, KALKIS_SN = f(0.35), YANA_DONUS = 40, KACIS_MM = 160, OLCU_GUC = 58, KIRIK_SN = 1, GOZ_BEKLE_SN = 5;
export const UZAK_MM = 9999;
export const OL = { YOK: 0, BASLADI: 1, ADIM: 2, SONUC: 3, ENGEL: 4, CARPTI: 5, SIKISTI: 6, ISIK: 7, YAPAMAM: 8, BITTI: 9, DURDU: 10 };
export const PR = { YOK: 0, DUZ: 1, DON: 2, FREN: 3 };
const S = { SURUYOR: 0, TAMAM: 1, ENGEL: 2, CARPTI: 3, SIKISTI: 4, SENSOR: 5 };
export const MOD = { BOS: 0, ELLE: 1, PROGRAM: 2 };
export const GZ = { YOK: 0, ILERI: 1, FREN: 2, GERI: 3, DON: 4, TARA: 5, KACIS: 6, CIKIS: 7, GOZ: 8 };
const AD = { YOK: 0, HAREKET: 1, FREN: 2, KURTAR: 3 };              // program adımının evresi
const TARA_N = 24;

/* ---- küçük yardımcılar */
const kis = (v, a, b) => (v < a ? a : v > b ? b : v);
const sn = (a, b) => f(f(a - b) / 1e6);
const yuvarla = (v) => Math.trunc(f(v < 0 ? v - 0.5 : v + 0.5)) || 0;
const bol = (a, b) => Math.trunc(a / b);
function sar(a) { while (a > 180) a = f(a - 360); while (a < -180) a = f(a + 360); return a; }
function rasgele(h) { let x = h.rnd || 2463534242; x ^= x << 13; x ^= x >>> 17; x ^= x << 5; return (h.rnd = x >>> 0); }
function olay(h, us, kod, a, b, metin) { h.olay.push({ us, kod, a, b, metin }); if (h.olay.length > 15) h.olay.shift(); }
export const hareketOlayAl = (h) => h.olay.shift();

/* ---- gözler */
export function hareketOnMm(d) { let m = d.solMm; if (d.sagMm >= 0 && (m < 0 || d.sagMm < m)) m = d.sagMm; return m; }
export const hareketEsik = (h, guc) => Math.trunc(f(h.ayar.esikTaban + f(h.ayar.esikHiz * abs(guc))));
/** 0: takılı bütün gözler ölçüyor, -1: hiç göz yok, -2: takılı bir göz sustu */
function gozDurumu(d) { if (!d.solTakili && !d.sagTakili) return -1; return (d.solTakili && d.solMm < 0) || (d.sagTakili && d.sagMm < 0) ? -2 : 0; }
function gozNeden(d) { if (gozDurumu(d) === -1) return "mesafe sensörü yok"; return d.solTakili && d.solMm < 0 ? "sol göz sustu" : "sağ göz sustu"; }
function onAcik(h, d) { const m = hareketOnMm(d); return m >= 0 && m > hareketEsik(h, h.ayar.hiz[h.hizSec]) + 200; }
const anahtarAd = (d) => (d.onSol && d.onSag ? "iki ön" : d.onSol ? "sol ön" : d.onSag ? "sağ ön" : "arka");
/** Önden çarpınca hangi yan: 1 sol, -1 sağ, 0 bilinmiyor. Anahtar yoksa dönüşten anlaşılır: sol köşesi değen araba sola savrulur. */
function carpmaYani(d) { if (d.onSol || d.onSag) return d.onSol - d.onSag; if (!d.aciVar || abs(d.aciHizi) < YANA_DONUS) return 0; return d.aciHizi > 0 ? 1 : -1; }
function carpmaAd(h, d) {
  if (d.onSol || d.onSag || d.arka) return anahtarAd(d);
  if (h.p.tur === PR.DON) return "yan";
  if (h.p.yon < 0) return "arka";
  const y = carpmaYani(d);
  return y > 0 ? "sol ön" : y < 0 ? "sağ ön" : "ön";
}

/* ---- temel hareketler */
const primBos = () => ({ tur: 0, esik: 0, yon: 0, evre: 0, deneme: 0, bitti: 0, acikBitir: 0, basili0: 0, hiz: 0, hedefCm: 0, hedef: 0, enAz: 0, hedefMs: 0, enCokMs: 0, basUs: 0, evreUs: 0, hareketUs: 0, hizUs: 0,
  basAci: 0, basYol: 0, hareketYol: 0, hizYol: 0, vCm: 0, tahminCm: 0, itg: 0, guc: 0, duran: 0, patSol: 0, patSag: 0, patYol: 0, kirik: 0 });
function primKur(h, d, tur) {
  const p = Object.assign(h.p, primBos());
  p.tur = tur;
  p.basUs = p.evreUs = p.hareketUs = p.hizUs = d.us;
  p.basAci = d.aci;
  p.basYol = p.hareketYol = p.hizYol = d.yolCm;
  p.basili0 = d.anahtarVar && (d.onSol || d.onSag || d.arka) ? 1 : 0;
}
function primDuz(h, d, yon, cm, ms, enCokMs, hiz) { primKur(h, d, PR.DUZ); Object.assign(h.p, { yon, hedefCm: cm, hedefMs: ms, enCokMs, hiz }); }
/** derece: sola artı. acikBitir: enAz derece döndükten sonra önü açılınca biter. */
function primDon(h, d, derece, acikBitir, enAz) { primKur(h, d, PR.DON); Object.assign(h.p, { hedef: derece, acikBitir, enAz }); }
const primFren = (h, d) => primKur(h, d, PR.FREN);
const alinanYol = (h, d) => (d.yolVar ? f(d.yolCm - h.p.basYol) : h.p.tahminCm);

function duzAdim(h, d, m, dt) {
  const p = h.p, a = h.ayar, t = sn(d.us, p.basUs); let guc = p.hiz;

  /* 1. refleks */
  if (p.yon > 0) {
    if (d.anahtarVar && (d.onSol || d.onSag)) return S.CARPTI;
    if (gozDurumu(d)) return S.SENSOR;
    if (hareketOnMm(d) < (p.esik || hareketEsik(h, guc))) return S.ENGEL;
  } else if (d.anahtarVar && d.arka) return S.CARPTI;
  if (d.carpti && t > KALKIS_SN) return S.CARPTI;

  /* 2. yol ve hız */
  if (d.yolVar && d.us - p.hizUs >= 100000) {
    p.vCm = f(f(d.yolCm - p.hizYol) / sn(d.us, p.hizUs));
    p.hizYol = d.yolCm;
    p.hizUs = d.us;
  } else if (!d.yolVar) p.vCm = t > f(0.12) ? f(a.cmSn * kis(f(f(p.guc - 25) / (OLCU_GUC - 25)), 0, 4)) : 0;
  p.tahminCm = f(p.tahminCm + f(p.vCm * dt));
  if (p.hedefCm > 0) {
    const kalan = f(p.hedefCm - alinanYol(h, d));
    if (kalan <= f(p.vCm * a.ongoruYol)) return S.TAMAM;
    if (kalan < 25 && guc > a.hiz[HIZ.YAVAS]) guc = a.hiz[HIZ.YAVAS];
  }
  if (p.hedefMs > 0 && f(t * 1000) >= p.hedefMs) return S.TAMAM;
  if (p.enCokMs > 0 && f(t * 1000) >= p.enCokMs) return S.TAMAM;

  /* 3. sıkışma: teker dönmüyor ya da akım yüksek kalıyor */
  if (d.yolVar) {
    if (f(d.yolCm - p.hareketYol) > f(0.3)) { p.hareketYol = d.yolCm; p.hareketUs = d.us; }
    else if (t > 0.5 && d.us - p.hareketUs > 600000) return S.SIKISTI;
  }
  /* Patinaj: teker döndüğü hâlde iki gözün gördüğü şey hiç yaklaşmıyor */
  if (p.yon > 0 && d.solMm >= 0 && d.sagMm >= 0) {
    const yol = d.yolVar ? d.yolCm : p.tahminCm;
    const gorur = d.solMm < UZAK_MM && d.sagMm < UZAK_MM;
    if (!gorur || abs(d.solMm - p.patSol) > 40 || abs(d.sagMm - p.patSag) > 40) { p.patSol = d.solMm; p.patSag = d.sagMm; p.patYol = yol; }
    else if (f(yol - p.patYol) > (d.yolVar ? 25 : 40)) { if (!d.yolVar) p.tahminCm = p.patYol; return S.SIKISTI; }
  }
  if (d.akimVar && a.sikismaMa > 0 && t > f(0.4) && d.akimMa > a.sikismaMa) p.duran = f(p.duran + dt);
  else p.duran = 0;
  if (p.duran > f(0.4)) return S.SIKISTI;

  /* 4. kalkış, sonra yönü koruyarak gidiş */
  if (guc < KALKIS_GUC) { if (t < f(0.08)) guc = KALKIS_GUC; }
  else if (t < 0.25) guc = f(KALKIS_GUC + f(f(f(guc - KALKIS_GUC) * t) / 0.25));
  let k = 0;
  if (d.aciVar) {
    const e = kis(f(h.yonHedef - d.aci), -30, 30);
    p.itg = kis(f(p.itg + f(e * dt)), -15, 15);
    k = kis(f(f(a.kp * e) + f(a.ki * p.itg)), -20, 20);
    /* Bir yanı bir şeye dayalı: direksiyon sonuna kadar kırık ama açı düzelmiyor. */
    p.kirik = abs(k) > 19.5 ? f(p.kirik + dt) : 0;
    if (p.kirik > KIRIK_SN) return S.SIKISTI;
  }
  const sol = f(p.yon * guc - k), sag = f(p.yon * guc + k);               // k > 0: sola düzelt
  const az = Math.min(p.yon * sol, p.yon * sag);
  let kay = az < IC_TEKER_EN_AZ ? f(IC_TEKER_EN_AZ - az) : 0;
  const cok = f(Math.max(p.yon * sol, p.yon * sag) + kay);
  if (cok > 100) kay = f(kay - f(cok - 100));
  m.sol = yuvarla(f(sol + p.yon * kay));
  m.sag = yuvarla(f(sag + p.yon * kay));
  p.guc = guc;
  return S.SURUYOR;
}

function donAdim(h, d, m, dt) {
  const p = h.p, a = h.ayar, t = sn(d.us, p.basUs), s = p.hedef >= 0 ? 1 : -1;
  const basili = d.anahtarVar && (d.onSol || d.onSag || d.arka);
  if (basili && !p.basili0) return S.CARPTI;
  if (!basili) p.basili0 = 0;
  if (d.carpti && p.evre === 0 && t > KALKIS_SN) return S.CARPTI;

  if (!d.aciVar) {                                                  // açı sensörü yok: süreyle
    const olan = f(t * a.dereceSn);
    p.tahminCm = olan;                                              // burada derece
    if (olan >= abs(p.hedef)) return S.TAMAM;
    if (p.acikBitir && olan >= p.enAz && onAcik(h, d)) return S.TAMAM;
    m.sol = yuvarla(-s * a.donHiz);
    m.sag = yuvarla(s * a.donHiz);
    return S.SURUYOR;
  }

  const donulen = f(d.aci - p.basAci), kalan = f(p.hedef - donulen), te = sn(d.us, p.evreUs);
  switch (p.evre) {
    case 0: {                                                       // dönüyor
      if (p.acikBitir && abs(donulen) >= p.enAz && onAcik(h, d)) p.bitti = 1;
      if (p.bitti || kalan * s <= f(abs(d.aciHizi) * a.ongoruAci)) { p.evre = 1; p.evreUs = d.us; m.fren = 1; return S.SURUYOR; }
      let g = kalan * s > 45 ? a.donHiz : a.donYavas;
      if (t < f(0.08) && g < KALKIS_GUC) g = KALKIS_GUC;
      m.sol = yuvarla(-s * g);
      m.sag = yuvarla(s * g);
      p.duran = t > f(0.35) && abs(d.aciHizi) < 12 ? f(p.duran + dt) : 0;
      return p.duran > f(0.4) || t > f(f(abs(p.hedef) / 40) + 2) ? S.SIKISTI : S.SURUYOR;
    }
    case 1:                                                         // frende otursun, sonra kalan hataya bak
      m.fren = 1;
      if (te > f(0.15) && (abs(d.aciHizi) < 6 || te > 0.5)) {
        if (p.bitti || abs(kalan) <= 2.5 || p.deneme >= 3) return S.TAMAM;
        p.deneme++;
        p.yon = kalan >= 0 ? 1 : -1;
        p.evre = 2;
        p.evreUs = d.us;
      }
      return S.SURUYOR;
    default:                                                        // küçük düzeltme
      if (kalan * p.yon <= f(f(abs(d.aciHizi) * a.ongoruAci) + 0.5) || te > 0.5) { p.evre = 1; p.evreUs = d.us; m.fren = 1; return S.SURUYOR; }
      m.sol = yuvarla(-p.yon * a.donYavas);
      m.sag = yuvarla(p.yon * a.donYavas);
      return S.SURUYOR;
  }
}

function primAdim(h, d, m, dt) {
  switch (h.p.tur) {
    case PR.DUZ: return duzAdim(h, d, m, dt);
    case PR.DON: return donAdim(h, d, m, dt);
    case PR.FREN: m.fren = 1; return sn(d.us, h.p.basUs) >= FREN_SN ? S.TAMAM : S.SURUYOR;
    default: return S.TAMAM;
  }
}

/* ---- başlatma ve durdurma */
export function hareketVarsayilan() {
  return { hiz: [45, 58, 80], donHiz: 55, donYavas: 45, kp: f(1.2), ki: f(0.8), esikTaban: 150, esikHiz: 3, ongoruAci: f(0.05), ongoruYol: f(0.1), cmSn: 30, dereceSn: 200, sikismaMa: 0 };
}

export function hareketKur(ayar = hareketVarsayilan()) {
  return { ayar, mod: MOD.BOS, prog: [], adim: 0, adimAcik: AD.YOK, sonSonuc: 0, hizSec: HIZ.NORMAL, hizTaban: HIZ.NORMAL, kurtarma: 0, kalanDon: 0, istenen: 0, p: primBos(), yonHedef: 0, sonUs: 0, basUs: 0, sonAci0: 0, sonYol0: 0,
    elleSol: 0, elleSag: 0, elleBitisUs: 0, gz: GZ.YOK, gzDonYon: 1, gzSikinti: 0, gzTam: 0, gzTara: 0, taraMm: new Array(TARA_N).fill(0), taraBas: 0, serbestAci: 0, gzDonEnAz: 0, gezBasUs: 0, gezBitisUs: 0, izUs: [0, 0, 0, 0], izN: 0,
    rnd: 2463534242, engel: 0, carpma: 0, sikisma: 0, durum: "", neden: "", progMetin: "", olay: [] };
}

export const hareketSuruyor = (h) => h.mod !== MOD.BOS;

function kapat(h, d) { h.mod = MOD.BOS; h.adimAcik = AD.YOK; h.gz = GZ.YOK; h.durum = "duruyor"; primFren(h, d); }

export function hareketDur(h, d, neden) {
  if (h.mod === MOD.BOS) return;
  const programdi = h.mod === MOD.PROGRAM;
  kapat(h, d);
  if (programdi) { h.neden = neden; olay(h, d.us, OL.DURDU, h.engel, h.carpma, `durdu: ${neden}`); }
}

export function hareketElle(h, d, sol, sag, ms) {
  if (h.mod === MOD.PROGRAM) hareketDur(h, d, "elle sürüş");
  if (!sol && !sag) { hareketDur(h, d, ""); return; }
  h.mod = MOD.ELLE;
  h.p.tur = PR.YOK;
  h.elleSol = sol;
  h.elleSag = sag;
  h.elleBitisUs = d.us + ms * 1000;
  h.durum = "elle";
}

const anlikMi = (p) => p.length > 0 && p.every((a) => a.is === IS.HIZ || a.is === IS.ISIK || a.is === IS.YAPAMAM);

/** Süren işi kesmeden: hız hemen değişir, ışık yanar. */
function anlikUygula(h, p, d) {
  for (const a of p) {
    const s = kalipYaz([a]);
    olay(h, d.us, OL.ADIM, h.adim, a.is, s);
    if (a.is === IS.HIZ) {
      h.hizSec = a.deger;
      if (h.p.tur === PR.DUZ && h.gz !== GZ.GERI && h.gz !== GZ.KACIS) h.p.hiz = h.ayar.hiz[a.deger];
    } else if (a.is === IS.ISIK) olay(h, d.us, OL.ISIK, a.deger, 0, s);
    else olay(h, d.us, OL.YAPAMAM, 0, 0, "yapamam");
  }
}

/** Programı başlatır. null = başladı, yoksa neden başlamadığı. Yalnız hız, ışık ya da "yapamam" olan komut süren işi kesmez. */
export function hareketBaslat(h, p, d) {
  if (anlikMi(p)) {
    for (const a of p) if (a.is === IS.HIZ) h.hizTaban = a.deger;
    if (h.mod === MOD.PROGRAM) { anlikUygula(h, p, d); return null; }
  }
  const ileri = p.some((a) => a.is === IS.ILERI || a.is === IS.GEZ), motor = p.some((a) => a.is <= IS.SOL || a.is === IS.GEZ);
  if (motor && d.pilV >= 0 && d.pilV < PIL_KAPALI_V) return "AA anahtarı kapalı";
  if (motor && d.pilV >= 0 && d.pilV < f(PIL_ZAYIF_V)) return "AA piller zayıf";
  if (motor && d.devrik) return "devrik duruyorum";
  if (ileri && gozDurumu(d)) return gozNeden(d);
  if (h.mod !== MOD.BOS) kapat(h, d);
  h.prog = p.map((a) => ({ ...a }));
  h.adim = 0;
  h.adimAcik = AD.YOK;
  h.p.tur = PR.YOK;
  h.mod = MOD.PROGRAM;
  h.basUs = d.us;
  h.yonHedef = d.aci;
  h.engel = h.carpma = h.sikisma = 0;
  h.hizSec = h.hizTaban;
  h.neden = "";
  h.rnd = (h.rnd ^ (((d.us % 4294967296) >>> 0) | 1)) >>> 0;
  h.progMetin = kalipYaz(p);
  olay(h, d.us, OL.BASLADI, p.length, 0, h.progMetin);
  return null;
}

export function hareketOzet(h, d) {
  return { mod: h.mod, adim: h.adim, n: h.prog.length, carpma: h.carpma, engel: h.engel, sikisma: h.sikisma, esik: hareketEsik(h, h.ayar.hiz[h.hizSec]), hiz: h.mod === MOD.PROGRAM ? h.hizSec : h.hizTaban,
    gezKalanSn: h.gz !== GZ.YOK ? sn(h.gezBitisUs, d.us) : -1, durum: h.durum, neden: h.neden, prog: h.progMetin };
}

/* ---- gezinme
 * Düz gider; engel görünce açık tarafa döner. Çarpınca ya da sıkışınca geri çekilir. Kısa sürede dört olay olursa
 * dar yerdedir: olduğu yerde bir tur dönüp etrafına bakar, en açık yöne gider. */
const DUZ_EN_COK_CM = 300, DUZ_EN_COK_MS = 10000, SERBEST_CM = 120, SIKINTI_EN_COK = 12;
const gezHizi = (h) => h.ayar.hiz[h.hizSec];

function gzIleri(h, d) {
  h.gz = GZ.ILERI;
  h.yonHedef = d.aci;
  primDuz(h, d, 1, DUZ_EN_COK_CM, 0, DUZ_EN_COK_MS, gezHizi(h));
  h.durum = "geziyor";
}

/** Kısa çekilme: yon -1 geri, +1 ileri (arkası kapalıyken). */
function gzCekil(h, d, yon, cm) {
  const hz = yon > 0 ? h.ayar.hiz[HIZ.YAVAS] : gezHizi(h);
  h.gz = yon < 0 ? GZ.GERI : GZ.KACIS;
  h.yonHedef = d.aci;
  primDuz(h, d, yon, cm, 0, 2500, hz > h.ayar.hiz[HIZ.NORMAL] ? h.ayar.hiz[HIZ.NORMAL] : hz);
  if (yon > 0) h.p.esik = KACIS_MM;
  h.durum = yon < 0 ? "geri çekiliyor" : "öne çekiliyor";
}

function gzDon(h, d) {
  if (h.gzTara && d.aciVar) {                                       // etrafına bakma turu
    h.gz = GZ.TARA;
    h.taraBas = d.aci;
    h.taraMm.fill(-1);
    primDon(h, d, h.gzDonYon * 360, 0, 0);
    h.durum = "etrafına bakıyor";
    return;
  }
  h.gz = GZ.DON;
  if (h.gzTara) primDon(h, d, h.gzDonYon * 180, 0, 0);
  else if (h.gzTam) primDon(h, d, h.istenen, 0, 0);
  else primDon(h, d, h.gzDonYon * 150, 1, h.gzDonEnAz);
  h.gzTara = 0;
  h.durum = h.p.hedef > 0 ? "sola dönüyor" : "sağa dönüyor";
}

function gezBasla(h, d, sureSn) {
  h.gezBasUs = d.us;
  h.gezBitisUs = d.us + (sureSn > 0 ? sureSn : GEZ_SN_EN_COK) * 1000000;
  h.izN = h.gzSikinti = h.gzTam = h.gzTara = 0;
  h.serbestAci = d.aci;
  gzIleri(h, d);
}

/** Olayın saatini yazar. Son 10 saniyede dördüncü olaysa true. */
function sikOldu(h, d) {
  for (let i = 3; i > 0; i--) h.izUs[i] = h.izUs[i - 1];
  h.izUs[0] = d.us;
  if (h.izN < 4) h.izN++;
  if (h.izN < 4 || sn(d.us, h.izUs[3]) > 10) return false;
  h.izN = 0;
  return true;
}

/** Bakılan turda en açık yön: komşularıyla birlikte en uzak dilim. [açı, mm] ya da null */
function taraSec(h) {
  let en = -1, enI = 0, mm = 0;
  for (let i = 0; i < TARA_N; i++) {
    let dar = 1500, genis = 0;
    for (let k = -3; k <= 3; k++) {
      let v = h.taraMm[(i + k + TARA_N) % TARA_N];
      v = v < 0 ? 0 : v > 1500 ? 1500 : v;
      if (k >= -1 && k <= 1 && v < dar) dar = v;
      genis += v;
    }
    const puan = dar * 10 + genis;                                  // önce dar pencere, eşitse geniş çevre
    if (puan > en) { en = puan; enI = i; mm = dar; }
  }
  return en > 0 && mm > 0 ? [f(h.taraBas + (enI + 0.5) * (360 / TARA_N)), mm] : null;
}

/** Gezerken bir şey oldu: geri çekilme, dönüş yönü ve en az açı burada seçilir. */
function gzKarar(h, d, sonuc) {
  const sol = d.solMm, sag = d.sagMm, on = hareketOnMm(d);
  let geri = 0;
  const yeni = !h.izN || sn(d.us, h.izUs[0]) > 4;                   // az önce de dönmediyse yön değiştir
  const acik = sol >= 0 && sag >= 0 && (sol > sag + 60 || sag > sol + 60) ? (sol > sag ? 1 : -1) : 0;
  let yon = acik || (yeni ? -h.gzDonYon : h.gzDonYon);
  h.gzDonEnAz = 35 + (rasgele(h) % 30);
  h.gzTam = 0;
  if (alinanYol(h, d) > 40) h.gzSikinti = h.gzSikinti >> 1;          // düz gidebildiyse sıkışık değildir
  if (sonuc === S.TAMAM) geri = 8;                                  // uzun süre olaysız: yalnız yön değiştir
  else if (sonuc === S.ENGEL) {
    h.engel++;
    if (on < 170) geri = 12;
    olay(h, d.us, OL.ENGEL, sol, sag, `engel ${bol(on, 10)} cm: ${yon > 0 ? "sola" : "sağa"}`);
  } else if (sonuc === S.CARPTI) {
    h.carpma++;
    geri = 14;
    const yan = carpmaYani(d);
    if (yan) { yon = -yan; h.gzDonEnAz += 20; } else h.gzDonEnAz = 90;
    olay(h, d.us, OL.CARPTI, d.onSol, d.onSag, `çarptı: ${carpmaAd(h, d)}, ${yon > 0 ? "sola" : "sağa"}`);
  } else {
    h.sikisma++;
    geri = 16;
    h.gzDonEnAz = 80;
    olay(h, d.us, OL.SIKISTI, 0, 0, `sıkıştı: ${yon > 0 ? "sola" : "sağa"}`);
  }
  h.gzDonYon = yon;
  if (sonuc !== S.TAMAM && sikOldu(h, d)) {
    h.gzSikinti++;
    h.gzTara = 1;
    geri = h.gzSikinti > 1 ? 25 : 12;
    olay(h, d.us, OL.ENGEL, sol, sag, d.aciVar ? "dar yer: etrafıma bakıyorum" : "dar yer: geri dönüyorum");
  }
  if (geri > 0) gzCekil(h, d, -1, geri);
  else { h.gz = GZ.FREN; primFren(h, d); h.durum = "fren"; }
}

/** Gezerken göz susarsa kör gidilmez: durur, gözler geri gelince yoluna bakar. */
function gozBekle(h, d, m) {
  if (h.gz !== GZ.GOZ) {
    h.gz = GZ.GOZ;
    h.gzTam = h.gzTara = 0;
    primFren(h, d);
    h.durum = "gözünü açıyor";
    olay(h, d.us, OL.SONUC, d.solMm, d.sagMm, `${gozNeden(d)}, bekliyorum`);
  }
  const t = sn(d.us, h.p.basUs);
  if (t < FREN_SN) { m.fren = 1; return 0; }
  if (gozDurumu(d) === 0) { olay(h, d.us, OL.SONUC, d.solMm, d.sagMm, "gözler geri geldi"); gzIleri(h, d); return 0; }
  if (t < GOZ_BEKLE_SN) return 0;
  h.neden = gozNeden(d);
  return 2;
}

/** 0: sürüyor, 1: süre doldu, 2: durdu (h.neden dolu) */
function gezAdim(h, d, m, dt) {
  if (d.us >= h.gezBitisUs) return 1;
  if (h.gz === GZ.GOZ || gozDurumu(d) === -2) return gozBekle(h, d, m);
  const s = primAdim(h, d, m, dt);
  if (h.gz === GZ.ILERI) {
    const y = alinanYol(h, d);
    if (y > 40) h.serbestAci = d.aci;
    if (y > SERBEST_CM) h.gzSikinti = 0;
  }
  if (h.gz === GZ.TARA && hareketOnMm(d) >= 0) {
    const mm = hareketOnMm(d), j = Math.floor(f(sar(f(d.aci - h.taraBas)) / (360 / TARA_N))), i = ((j % TARA_N) + TARA_N) % TARA_N;
    if (h.taraMm[i] < 0 || mm < h.taraMm[i]) h.taraMm[i] = mm;
  }
  if (s === S.SURUYOR) return 0;
  let n = null;
  m.sol = m.sag = 0;
  m.fren = 1;
  if (s === S.SENSOR) n = gozNeden(d);
  else switch (h.gz) {
    case GZ.ILERI: gzKarar(h, d, s); break;
    case GZ.FREN: case GZ.KACIS: gzDon(h, d); break;
    case GZ.CIKIS: h.gzTara = 1; gzCekil(h, d, -1, 50); break;
    case GZ.GERI:
      if (d.anahtarVar && (d.onSol || d.onSag) && s === S.TAMAM) { n = `${anahtarAd(d)} anahtar bırakmıyor, kablosu kopuk olabilir`; break; }
      gzDon(h, d);
      break;
    case GZ.TARA: {
      const y = taraSec(h);
      h.gzTara = 0;
      if (y && y[1] > hareketEsik(h, gezHizi(h))) {
        h.istenen = sar(f(y[0] - d.aci));
        if (s !== S.TAMAM && h.istenen * h.p.hedef > 0) h.istenen = f(h.istenen - (h.istenen > 0 ? 360 : -360));   // değdiği yönden değil, geldiği yönden dön
        olay(h, d.us, OL.ENGEL, y[1], 0, `en açık yön: ${bol(y[1], 10)} cm`);
        h.gzTam = 1;
        gzDon(h, d);
        break;
      }
      if (++h.gzSikinti >= SIKINTI_EN_COK) { n = "etrafım kapalı, çıkamadım"; break; }
      gzCekil(h, d, -1, 15);
      break;
    }
    case GZ.DON:
      h.gzTam = 0;
      if (s === S.TAMAM && hareketOnMm(d) >= hareketEsik(h, gezHizi(h))) { gzIleri(h, d); break; }
      /* önü hâlâ kapalı, dönerken bir yere değdi ya da dönemedi */
      if (++h.gzSikinti >= SIKINTI_EN_COK) { n = "etrafım kapalı, çıkamadım"; break; }
      if (s === S.CARPTI) h.carpma++;
      if (s === S.SIKISTI) h.sikisma++;
      h.gzDonEnAz = 30;
      if (s === S.TAMAM) { gzDon(h, d); break; }
      if (h.gzSikinti % 2 === 0) h.gzDonYon = -h.gzDonYon;
      if (h.gzSikinti % 4 === 0) h.gzTara = 1;
      if (h.gzSikinti % 4 === 3 && d.aciVar) {                      // dönecek yer yok: girdiği yöne hizalan, düz geri çık
        h.gz = GZ.CIKIS;
        primDon(h, d, sar(f(h.serbestAci - d.aci)), 0, 0);
        h.durum = "geri çıkıyor";
        break;
      }
      /* gövdesi değiyor: önü açıksa öne, değilse geriye çekil */
      if (d.anahtarVar && d.arka) gzCekil(h, d, 1, 10);
      else if (d.anahtarVar && (d.onSol || d.onSag)) gzCekil(h, d, -1, 10);
      else gzCekil(h, d, h.gzSikinti % 3 && hareketOnMm(d) > KACIS_MM + 50 ? 1 : -1, 10);
      break;
    default: n = "?"; break;
  }
  if (n) { h.neden = n; return 2; }
  return 0;
}

/* ---- program */
function adimiBaslat(h, d) {
  const a = h.prog[h.adim], hz = h.ayar.hiz[h.hizSec], s = kalipYaz([a]);
  olay(h, d.us, OL.ADIM, h.adim, a.is, s);
  h.adimAcik = AD.HAREKET;
  h.kurtarma = 0;
  h.sonAci0 = d.aci;
  h.sonYol0 = d.yolCm;
  if (d.aciVar && abs(f(h.yonHedef - d.aci)) > 15) h.yonHedef = d.aci;
  switch (a.is) {
    case IS.ILERI: case IS.GERI: {
      const yon = a.is === IS.ILERI ? 1 : -1, cm = a.birim === BR.CM ? a.deger : a.birim === BR.YOK && yon < 0 ? GERI_CM : 0;
      primDuz(h, d, yon, cm, a.birim === BR.SN ? a.deger * 1000 : 0, a.birim === BR.YOK ? SINIRSIZ_MS : 0, hz);
      h.durum = yon > 0 ? "ileri gidiyor" : "geri gidiyor";
      break;
    }
    case IS.SAG: case IS.SOL: {
      const der = (a.birim === BR.DERECE ? a.deger : 90) * (a.is === IS.SOL ? 1 : -1);
      h.istenen = der;
      h.yonHedef = f(h.yonHedef + der);
      primDon(h, d, d.aciVar ? f(h.yonHedef - d.aci) : der, 0, 0);
      h.durum = der > 0 ? "sola dönüyor" : "sağa dönüyor";
      break;
    }
    case IS.GEZ: gezBasla(h, d, a.birim === BR.SN ? a.deger : 0); break;
    case IS.DUR: primFren(h, d); h.durum = "duruyor"; break;
    case IS.HIZ: h.hizSec = a.deger; h.adimAcik = AD.YOK; break;
    case IS.ISIK: olay(h, d.us, OL.ISIK, a.deger, 0, s); h.adimAcik = AD.YOK; break;
    default: olay(h, d.us, OL.YAPAMAM, 0, 0, "yapamam"); h.adimAcik = AD.YOK; break;
  }
}

/** Adım bitti, araba frende durdu: istenen ile olan yazılır. */
function adimSonucu(h, d) {
  const a = h.prog[h.adim];
  if (a.is === IS.ILERI || a.is === IS.GERI) {
    const cm = yuvarla(d.yolVar ? f(d.yolCm - h.sonYol0) : h.p.tahminCm), t = d.yolVar ? "" : "yaklaşık ";
    if (h.sonSonuc === S.ENGEL) olay(h, d.us, OL.ENGEL, cm, hareketOnMm(d), `${t}${cm} cm gitti, önü kapandı (${bol(hareketOnMm(d), 10)} cm)`);
    else olay(h, d.us, OL.SONUC, a.birim === BR.CM ? a.deger : 0, cm, `${t}${cm} cm gitti`);
  } else if (a.is === IS.SAG || a.is === IS.SOL) {
    const der = yuvarla(d.aciVar ? abs(f(d.aci - h.sonAci0)) : abs(h.istenen));
    olay(h, d.us, OL.SONUC, yuvarla(abs(h.istenen)), der, `${d.aciVar ? "" : "yaklaşık "}${der} derece döndü`);
  } else if (a.is === IS.GEZ) {
    const s = yuvarla(sn(d.us, h.gezBasUs));
    olay(h, d.us, OL.SONUC, s, h.carpma, `${s} sn gezdi, ${h.carpma} kez çarptı, ${h.engel} engelden döndü`);
  }
}

function birak(h, d, kod, neden) { kapat(h, d); h.neden = neden; olay(h, d.us, kod, h.engel, h.carpma, neden); }

function programAdim(h, d, m, dt) {
  /* Hız ve ışık gibi anlık adımlar aynı turda geçilir. */
  while (h.adimAcik === AD.YOK) {
    if (h.adim >= h.prog.length) { kapat(h, d); m.fren = 1; olay(h, d.us, OL.BITTI, h.engel, h.carpma, "bitti"); return; }
    adimiBaslat(h, d);
    if (h.adimAcik === AD.YOK) h.adim++;
  }
  const is = h.prog[h.adim].is; let s;
  if (h.adimAcik === AD.HAREKET && is === IS.GEZ) {
    const g = gezAdim(h, d, m, dt);
    if (g === 0) return;
    m.sol = m.sag = 0;
    m.fren = 1;
    if (g === 2) { const b = h.neden; adimSonucu(h, d); birak(h, d, OL.DURDU, b); return; }
    s = S.TAMAM;
  } else s = primAdim(h, d, m, dt);
  if (s === S.SURUYOR) return;

  m.sol = m.sag = 0;
  m.fren = 1;
  if (h.adimAcik === AD.FREN) { adimSonucu(h, d); h.adim++; h.adimAcik = AD.YOK; return; }   // durdu: sonucu yaz, sıradakine geç
  if (h.adimAcik === AD.KURTAR) {                                   // dönerken değmişti, çekildi: kalan açıyı dön
    h.adimAcik = AD.HAREKET;
    primDon(h, d, d.aciVar ? f(h.yonHedef - d.aci) : h.kalanDon, 0, 0);
    return;
  }
  h.sonSonuc = s;
  if (s === S.SENSOR) { birak(h, d, OL.DURDU, gozNeden(d)); return; }
  if (s === S.CARPTI) {
    h.carpma++;
    if ((is === IS.SAG || is === IS.SOL) && h.kurtarma < 2) {
      const yon = d.arka ? 1 : -1, yon0 = h.yonHedef;
      h.kurtarma++;
      h.kalanDon = f(h.p.hedef - (h.p.hedef > 0 ? 1 : -1) * h.p.tahminCm);
      olay(h, d.us, OL.CARPTI, d.onSol, d.onSag, `dönerken değdi: ${carpmaAd(h, d)}`);
      primDuz(h, d, yon, 6, 0, 1200, h.ayar.hiz[HIZ.NORMAL]);
      h.yonHedef = yon0;
      h.adimAcik = AD.KURTAR;
      return;
    }
    birak(h, d, OL.CARPTI, `çarptım (${carpmaAd(h, d)}), durdum`);
    return;
  }
  if (s === S.SIKISTI) { h.sikisma++; birak(h, d, OL.SIKISTI, "sıkıştım, durdum"); return; }
  /* tamam ya da önü kapandı: frene geç; sonuç durunca ölçülür */
  const tah = h.p.tahminCm;
  primFren(h, d);
  h.p.tahminCm = tah;
  h.adimAcik = AD.FREN;
}

/* ---- her 10 ms */
function elleAdim(h, d, m) {
  const s = h.elleSol, g = h.elleSag, mm = hareketOnMm(d);
  if (d.us >= h.elleBitisUs) { kapat(h, d); m.fren = 1; return; }
  if (s > 0 && g > 0 && ((mm >= 0 && mm < hareketEsik(h, (s + g) / 2)) || (d.anahtarVar && (d.onSol || d.onSag)))) m.fren = 1;
  else if (s < 0 && g < 0 && d.anahtarVar && d.arka) m.fren = 1;
  else { m.sol = s; m.sag = g; }
}

/** d: sensörlerin o anki hâli (us, solMm, sagMm, onSol ...). Dönen: { sol, sag, fren } motor gücü %. */
export function hareketAdim(h, d) {
  const m = { sol: 0, sag: 0, fren: 0 }, dt = h.sonUs ? kis(sn(d.us, h.sonUs), 0, f(0.1)) : f(0.01);
  h.sonUs = d.us;
  if (d.devrik && h.mod !== MOD.BOS) hareketDur(h, d, "devrildim ya da kaldırıldım");
  switch (h.mod) {
    case MOD.PROGRAM: programAdim(h, d, m, dt); break;
    case MOD.ELLE: elleAdim(h, d, m); break;
    default:                                                        // durdu: önce kısa fren, sonra serbest
      if (h.p.tur === PR.FREN) { if (sn(d.us, h.p.basUs) < FREN_SN) m.fren = 1; else h.p.tur = PR.YOK; }
      break;
  }
  return m;
}
