// Hareket: anatomik açılarla poz (53 kanal), koşu döngüleri, vuruş / kafa / kaleci uçuşu gibi eylemler.
// Açılar derece. Karakter +z'ye bakar, sol = +x. Artı yönler: gövde öne / sola dön / sola yat; uyluk ve kol öne;
// abd = yana açılma, rot = dışa dönme (iki yanda aynı işaret); diz ve dirsek bükülme; ayak = parmak yukarı.
import * as THREE from "three";

const YANLI = { kopru: ["yukari", "one"], ustkol: ["one", "yan", "don"], dirsek: ["buk", "cevir"], el: ["buk", "yan"], uyluk: ["one", "yan", "don"], diz: ["buk"], ayak: ["kaldir", "yan"], burun: ["kaldir"] };
const ORTA = { kok: ["y", "x", "z", "one", "don", "yat"], bel: ["one", "don", "yat"], govde: ["one", "don", "yat"], gogus: ["one", "don", "yat"], boyun: ["one", "don", "yat"], kafa: ["one", "don", "yat"] };
export const KANAL = []; const YER = {};
for (const [k, l] of Object.entries(ORTA)) { YER[k] = KANAL.length; for (const e of l) KANAL.push([k, e]); }
for (const [k, l] of Object.entries(YANLI)) for (const s of ["R", "L"]) { YER[k + s] = KANAL.length; for (const e of l) KANAL.push([k + s, e]); }
export const N = KANAL.length;
const TERS = KANAL.map(([k, e]) => (k in ORTA ? (e === "don" || e === "yat" || e === "x" ? -1 : 1) : 1));
const ES = KANAL.map(([k, e]) => { if (k in ORTA) return KANAL.findIndex((q) => q[0] === k && q[1] === e); const y = k.slice(0, -1) + (k.endsWith("R") ? "L" : "R"); return KANAL.findIndex((q) => q[0] === y && q[1] === e); });

/** {uylukR:[40,5], gogus:[10,-8]} biçimini kanal dizisine çevirir; `taban` verilmezse 0'dan başlar. */
export function poz(o, taban) { const a = taban ? Float32Array.from(taban) : new Float32Array(N); for (const [k, v] of Object.entries(o)) { if (!(k in YER)) throw new Error("poz: bilinmeyen eklem " + k); (Array.isArray(v) ? v : [v]).forEach((x, i) => { if (x !== null) a[YER[k] + i] = x; }); } return a; }
export function aynala(a) { const b = new Float32Array(N); for (let i = 0; i < N; i++) b[i] = a[ES[i]] * TERS[i]; return b; }
export function karistir(a, b, f, c = new Float32Array(N)) { for (let i = 0; i < N; i++) c[i] = a[i] + (b[i] - a[i]) * f; return c; }
export const kanal = (k, e) => YER[k] + (typeof e === "number" ? e : KANAL.slice(YER[k]).findIndex((q) => q[0] === k && q[1] === e));

// ---------------------------------------------------------------- duruşlar
const DUR = poz({ kok: [-0.012], bel: [2], gogus: [-1], ustkolR: [4, 9, -12], ustkolL: [2, 9, -12], dirsekR: [22, 0], dirsekL: [18, 0], uylukR: [7, 6, 8], uylukL: [5, 6, 8], dizR: 10, dizL: 8, ayakR: 3, ayakL: 3 });
export const DURUS = {
  dur: DUR,
  bekle: poz({ kok: [-0.012], bel: [2], gogus: [2], ustkolR: [-18, 42, -38], ustkolL: [-18, 42, -38], dirsekR: [98, 40], dirsekL: [98, 40], uylukR: [4, 8, 10], uylukL: [9, 7, 12], dizR: 6, dizL: 14, ayakR: 2, ayakL: 5, kafa: [4] }),
  hazir: poz({ kok: [-0.075, 0, 0, 8], bel: [10], govde: [6], gogus: [4], boyun: [-10], kafa: [-8], ustkolR: [16, 26, -18], ustkolL: [12, 28, -18], dirsekR: [58, 0], dirsekL: [54, 0], uylukR: [38, 13, 8], uylukL: [36, 13, 8], dizR: 46, dizL: 44, ayakR: 16, ayakL: 16 }),
  egik: poz({ kok: [-0.05, 0, 0, 22], bel: [18], govde: [12], gogus: [8], boyun: [-14], kafa: [-14], ustkolR: [52, 14, -20], ustkolL: [52, 14, -20], dirsekR: [18, 0], dirsekL: [18, 0], uylukR: [46, 10, 10], uylukL: [46, 10, 10], dizR: 34, dizL: 34, ayakR: 10, ayakL: 10 }),
  kaleci: poz({ kok: [-0.13, 0, 0, 14], bel: [12], govde: [8], gogus: [2], boyun: [-14], kafa: [-12], ustkolR: [34, 34, -10], ustkolL: [34, 34, -10], dirsekR: [52, 0], dirsekL: [52, 0], elR: [-20, 0], elL: [-20, 0], uylukR: [54, 20, 14], uylukL: [54, 20, 14], dizR: 62, dizL: 62, ayakR: 22, ayakL: 22 }),
  baraj: poz({ kok: [-0.012], bel: [3], gogus: [4], boyun: [6], ustkolR: [22, 4, -52], ustkolL: [22, 4, -52], dirsekR: [42, 0], dirsekL: [42, 0], uylukR: [6, 3, 4], uylukL: [6, 3, 4], dizR: 8, dizL: 8, ayakR: 2, ayakL: 2 }),
  eller_basta: poz({ kok: [-0.012], bel: [-2], gogus: [-6], boyun: [8], ustkolR: [120, 58, 10], ustkolL: [120, 58, 10], dirsekR: [138, 0], dirsekL: [138, 0], uylukR: [4, 7, 8], uylukL: [6, 7, 8], dizR: 8, dizL: 10, ayakR: 3, ayakL: 3 }),
  tac: poz({ kok: [-0.012], bel: [-8], govde: [-4], gogus: [-8], ustkolR: [158, 6, 0], ustkolL: [158, 6, 0], dirsekR: [62, 0], dirsekL: [62, 0], uylukR: [14, 5, 6], uylukL: [-6, 5, 6], dizR: 10, dizL: 14, ayakR: 2, ayakL: -10, burunL: 12 }, DUR),
  el_kaldir: poz({ ustkolR: [168, 8, 0], dirsekR: [12, 0], gogus: [-3, 6], kafa: [-4] }, DUR),
  isaret: poz({ ustkolR: [82, 18, 0], dirsekR: [8, 0], gogus: [0, 10] }, DUR),
  kollar_acik: poz({ ustkolR: [18, 84, 0], ustkolL: [18, 84, 0], dirsekR: [16, 0], dirsekL: [16, 0], gogus: [-8], kafa: [-8] }, DUR),
};

/** Duran oyuncular birbirinin eşi olmasın: ağırlığı tek bacakta, hafif çömelik, hafif eğik. */
export const DUR_CESIT = [DUR, poz({ kok: [-0.022, 0, 0, 1, 5, 3], bel: [2, -3, -4], govde: [0, 0, -1], ustkolR: [7, 12, -14], ustkolL: [-3, 10, -12], dirsekR: [28, 0], dirsekL: [14, 0], uylukR: [3, 8, 8], uylukL: [17, 9, 16], dizR: 5, dizL: 27, ayakR: 2, ayakL: 9 }), karistir(DUR, DURUS.hazir, 0.45), karistir(DUR, DURUS.egik, 0.3)];

// ---------------------------------------------------------------- koşu döngüleri (sağ bacak; sol yarım döngü sonra). %5 aralık
const D = {
  yuru: { boy: 1.42, hiz: 1.35, temas: 0.62, uyluk: [30, 28, 24, 19, 13, 8, 3, -2, -6, -9, -11, -9, -3, 7, 17, 25, 30, 32, 32, 31], diz: [5, 12, 18, 17, 13, 9, 6, 4, 5, 8, 14, 25, 40, 54, 60, 56, 43, 26, 10, 3], ayak: [0, -5, -3, 1, 4, 6, 8, 9, 10, 8, 2, -8, -17, -14, -6, 0, 2, 2, 1, 0],
    govde: 3, kalcaDon: 5, gogusDon: 6, kol: [-2, 20], kolYan: 9, dirsek: [24, 10], kalcaYat: 3 },
  hafif: { boy: 2.15, hiz: 2.9, temas: 0.42, uyluk: [32, 31, 28, 23, 17, 10, 3, -3, -7, -7, -3, 5, 15, 25, 33, 38, 41, 40, 37, 34], diz: [14, 24, 34, 38, 37, 32, 25, 19, 20, 32, 50, 68, 80, 83, 76, 60, 40, 22, 12, 10], ayak: [4, 8, 14, 20, 23, 20, 10, -4, -16, -18, -12, -7, -4, -2, 0, 2, 3, 4, 5, 5],
    govde: 7, kalcaDon: 6, gogusDon: 10, kol: [-4, 28], kolYan: 15, dirsek: [82, 12], kalcaYat: 4 },
  kos: { boy: 3.2, hiz: 4.8, temas: 0.35, uyluk: [42, 40, 35, 28, 19, 9, 0, -8, -12, -10, -2, 10, 23, 35, 45, 52, 56, 55, 50, 45], diz: [18, 30, 40, 45, 42, 34, 25, 20, 28, 45, 66, 86, 100, 104, 98, 82, 58, 34, 18, 14], ayak: [8, 12, 20, 26, 26, 18, 4, -14, -24, -22, -14, -8, -4, -2, 0, 2, 4, 6, 8, 8],
    govde: 11, kalcaDon: 8, gogusDon: 13, kol: [-6, 42], kolYan: 17, dirsek: [88, 15], kalcaYat: 5 },
  depar: { boy: 4.3, hiz: 8, temas: 0.25, uyluk: [45, 38, 28, 17, 5, -6, -14, -15, -10, 2, 18, 36, 52, 65, 74, 78, 76, 69, 60, 52], diz: [24, 32, 36, 34, 28, 22, 24, 40, 64, 90, 112, 124, 126, 118, 102, 80, 56, 36, 24, 20], ayak: [8, 15, 22, 22, 10, -8, -24, -26, -20, -12, -6, -2, 0, 2, 4, 6, 8, 8, 8, 8],
    govde: 16, kalcaDon: 9, gogusDon: 15, kol: [-4, 58], kolYan: 14, dirsek: [92, 20], kalcaYat: 5 },
};
function dongu(T, p) { const n = T.length; p = ((p % 1) + 1) % 1 * n; const i = Math.floor(p), f = p - i, a = T[(i + n - 1) % n], b = T[i % n], c = T[(i + 1) % n], d = T[(i + 2) % n]; return b + 0.5 * f * (c - a + f * (2 * a - 5 * b + 4 * c - d + f * (3 * (b - c) + d - a))); }
/** Tek döngünün pozu; faz 0 = sağ ayak yere değer. */
export function adimPozu(tur, faz) {
  const T = D[tur], a = new Float32Array(N), P2 = Math.PI * 2, c = Math.cos(P2 * faz), s = Math.sin(P2 * faz), koy = (k, i, x) => { a[YER[k] + i] = x; };
  for (const [y, f] of [["R", faz], ["L", faz + 0.5]]) { koy("uyluk" + y, 0, dongu(T.uyluk, f)); koy("uyluk" + y, 1, 2 + T.kalcaYat * 0.3); koy("uyluk" + y, 2, 5); koy("diz" + y, 0, dongu(T.diz, f)); const ay = dongu(T.ayak, f); koy("ayak" + y, 0, ay); koy("burun" + y, 0, Math.max(0, -ay * 1.1)); }
  koy("kok", 3, T.govde * 0.45); koy("kok", 4, T.kalcaDon * c); koy("kok", 5, T.kalcaYat * Math.sin(P2 * faz + 0.35));
  koy("bel", 0, T.govde * 0.35); koy("bel", 1, -T.kalcaDon * 0.6 * c); koy("bel", 2, -T.kalcaYat * 0.7 * Math.sin(P2 * faz + 0.35));
  koy("govde", 0, T.govde * 0.15); koy("govde", 1, -(T.kalcaDon * 0.4 + T.gogusDon * 0.35) * c); koy("gogus", 0, T.govde * 0.05); koy("gogus", 1, -T.gogusDon * 0.65 * c);
  koy("boyun", 0, -T.govde * 0.35); koy("boyun", 1, T.gogusDon * 0.5 * c); koy("kafa", 0, -T.govde * 0.35); koy("kafa", 1, T.gogusDon * 0.5 * c);
  for (const [y, g] of [["R", -c], ["L", c]]) { const kol = T.kol[0] + T.kol[1] * g; koy("ustkol" + y, 0, kol); koy("ustkol" + y, 1, T.kolYan + 3 * Math.max(0, -g)); koy("ustkol" + y, 2, -16 - 10 * Math.max(0, g)); koy("dirsek" + y, 0, T.dirsek[0] + T.dirsek[1] * g); koy("kopru" + y, 1, 5 * g); }
  void s; return a;
}
export const DONGU = D;
/** Hıza göre iki döngü arası karışım: [a, b, f] ve adım boyu (iki adım, m). */
export function hizKarisimi(v) {
  const L = ["yuru", "hafif", "kos", "depar"]; if (v <= D.yuru.hiz) return { a: "yuru", b: "yuru", f: 0, boy: D.yuru.boy * (0.55 + 0.45 * v / D.yuru.hiz) };
  for (let i = 0; i < 3; i++) if (v <= D[L[i + 1]].hiz) { const f = (v - D[L[i]].hiz) / (D[L[i + 1]].hiz - D[L[i]].hiz); return { a: L[i], b: L[i + 1], f, boy: D[L[i]].boy + (D[L[i + 1]].boy - D[L[i]].boy) * f }; }
  return { a: "depar", b: "depar", f: 0, boy: D.depar.boy * Math.min(1.12, v / D.depar.hiz) };
}

// ---------------------------------------------------------------- eylemler: anahtar pozlar (sn, vuruş anı 0). Sağ ayak / sola uçuş; aynala() öbür yanı verir
const A = (t, o) => ({ t, p: poz(o) });
export const EYLEM = {
  sut: { bas: -0.36, son: 0.62, gir: 0.12, cik: 0.24, k: [
    A(-0.36, { kok: [-0.03, 0, 0, 6, -6], bel: [4, -4], govde: [2, -6], gogus: [2, -10], uylukR: [-8, 8, 6], dizR: 34, ayakR: -20, burunR: 20, uylukL: [48, 4, 6], dizL: 42, ayakL: 6, ustkolR: [-20, 26, -10], dirsekR: [58], ustkolL: [34, 42, -8], dirsekL: [46], boyun: [6], kafa: [8] }),
    A(-0.2, { kok: [-0.05, 0, 0, 2, -14, 6], bel: [0, -8, 2], govde: [-4, -8], gogus: [-4, -12], uylukR: [-24, 14, 10], dizR: 74, ayakR: -22, uylukL: [36, -2, 6], dizL: 20, ayakL: 2, ustkolR: [-34, 32, -8], dirsekR: [44], ustkolL: [22, 78, 4], dirsekL: [28], boyun: [10], kafa: [12, 4] }),
    A(-0.1, { kok: [-0.085, 0, 0, -2, -18, 11], bel: [0, -8, 4], govde: [-4, -8], gogus: [-4, -10], uylukR: [-22, 18, 12], dizR: 104, ayakR: -28, uylukL: [27, -6, 6], dizL: 32, ayakL: 12, ustkolR: [-38, 36, -6], dirsekR: [36], ustkolL: [34, 84, 6], dirsekL: [22], boyun: [14], kafa: [14, 6] }),
    A(-0.045, { kok: [-0.085, 0, 0, -4, -8, 13], bel: [4, -4, 5], govde: [2, -4], gogus: [2, -4], uylukR: [6, 18, 12], dizR: 90, ayakR: -32, uylukL: [22, -8, 6], dizL: 36, ayakL: 16, ustkolR: [-34, 38, -6], dirsekR: [34], ustkolL: [46, 74, 4], dirsekL: [24], boyun: [16], kafa: [16, 4] }),
    A(0, { kok: [-0.075, 0, 0, -6, 6, 14], bel: [8, 0, 5], govde: [6, 2], gogus: [6, 4], uylukR: [27, 15, 10], dizR: 44, ayakR: -36, uylukL: [17, -9, 6], dizL: 34, ayakL: 18, ustkolR: [-30, 40, -6], dirsekR: [34], ustkolL: [54, 60, 2], dirsekL: [30], boyun: [16], kafa: [16, 0] }),
    A(0.07, { kok: [-0.05, 0, 0, -8, 16, 12], bel: [12, 4, 4], govde: [8, 4], gogus: [6, 8], uylukR: [58, 11, 6], dizR: 10, ayakR: -34, uylukL: [10, -8, 6], dizL: 27, ayakL: 12, ustkolR: [-34, 42, -4], dirsekR: [36], ustkolL: [58, 46, 0], dirsekL: [38], boyun: [10], kafa: [10, -4] }),
    A(0.17, { kok: [-0.0, 0, 0, -8, 24, 8], bel: [14, 6, 2], govde: [10, 6], gogus: [6, 12], uylukR: [88, 4, 2], dizR: 14, ayakR: -26, uylukL: [2, -4, 6], dizL: 16, ayakL: -14, burunL: 14, ustkolR: [-40, 40, 0], dirsekR: [40], ustkolL: [52, 38, -4], dirsekL: [48], boyun: [2], kafa: [0, -8] }),
    A(0.32, { kok: [-0.01, 0, 0, 4, 18, 3], bel: [8, 2], govde: [4, 2], gogus: [4, 8], uylukR: [62, 2, 2], dizR: 48, ayakR: -8, uylukL: [-6, 2, 6], dizL: 20, ayakL: -16, burunL: 16, ustkolR: [-14, 30, -8], dirsekR: [60], ustkolL: [24, 34, -10], dirsekL: [60], boyun: [-4], kafa: [-4, -6] }),
    A(0.62, { kok: [-0.03, 0, 0, 6, 4], bel: [4], govde: [2], gogus: [2, 2], uylukR: [34, 4, 5], dizR: 20, ayakR: 6, uylukL: [2, 4, 6], dizL: 36, ayakL: -8, ustkolR: [-6, 20, -14], dirsekR: [66], ustkolL: [10, 22, -14], dirsekL: [64], boyun: [-4], kafa: [-4] }) ] },
  pas: { bas: -0.3, son: 0.5, gir: 0.12, cik: 0.22, k: [
    A(-0.3, { kok: [-0.03, 0, 0, 6], bel: [4], gogus: [2, -6], uylukR: [-6, 8, 12], dizR: 34, ayakR: -8, uylukL: [38, 4, 6], dizL: 26, ayakL: 4, ustkolR: [-14, 22, -12], dirsekR: [50], ustkolL: [20, 34, -10], dirsekL: [46], boyun: [8], kafa: [10] }),
    A(-0.1, { kok: [-0.055, 0, 0, 4, -10, 6], bel: [2, -4], gogus: [0, -8], uylukR: [-18, 14, 44], dizR: 56, ayakR: 4, uylukL: [22, -3, 6], dizL: 26, ayakL: 8, ustkolR: [-22, 28, -10], dirsekR: [44], ustkolL: [24, 52, -4], dirsekL: [34], boyun: [14], kafa: [14] }),
    A(0, { kok: [-0.055, 0, 0, 2, 2, 8], bel: [4], gogus: [2, 0], uylukR: [16, 12, 62], dizR: 30, ayakR: 8, uylukL: [16, -5, 6], dizL: 28, ayakL: 12, ustkolR: [-20, 28, -10], dirsekR: [44], ustkolL: [28, 46, -6], dirsekL: [40], boyun: [14], kafa: [14] }),
    A(0.13, { kok: [-0.03, 0, 0, 2, 12, 6], bel: [6], gogus: [2, 8], uylukR: [46, 8, 54], dizR: 16, ayakR: 6, uylukL: [6, -2, 6], dizL: 20, ayakL: 4, ustkolR: [-20, 26, -10], dirsekR: [48], ustkolL: [26, 34, -10], dirsekL: [48], boyun: [6], kafa: [6] }),
    A(0.5, { kok: [-0.03, 0, 0, 6], bel: [4], gogus: [2], uylukR: [22, 4, 8], dizR: 26, ayakR: 4, uylukL: [2, 4, 6], dizL: 26, ayakL: -4, ustkolR: [-4, 18, -14], dirsekR: [60], ustkolL: [8, 18, -14], dirsekL: [60] }) ] },
  kafa: { bas: -0.5, son: 0.62, gir: 0.14, cik: 0.2, zipla: { bas: -0.3, son: 0.36, yuk: 0.46 }, k: [
    A(-0.5, { kok: [-0.12, 0, 0, 12], bel: [10], govde: [6], gogus: [4], uylukR: [52, 6, 6], dizR: 62, ayakR: 24, uylukL: [44, 6, 6], dizL: 56, ayakL: 22, ustkolR: [-44, 20, -10], dirsekR: [40], ustkolL: [-44, 20, -10], dirsekL: [40], boyun: [-20], kafa: [-18] }),
    A(-0.3, { kok: [0.02, 0, 0, 2], bel: [-2], govde: [-4], gogus: [-4], uylukR: [8, 5, 6], dizR: 8, ayakR: -34, burunR: 24, uylukL: [4, 5, 6], dizL: 8, ayakL: -34, burunL: 24, ustkolR: [66, 34, -10], dirsekR: [70], ustkolL: [58, 38, -10], dirsekL: [74], boyun: [-14], kafa: [-14] }),
    A(-0.12, { kok: [0, 0, 0, -8], bel: [-10], govde: [-10], gogus: [-8], uylukR: [-6, 7, 6], dizR: 62, ayakR: -20, uylukL: [2, 7, 6], dizL: 52, ayakL: -20, ustkolR: [62, 58, -4], dirsekR: [82], ustkolL: [54, 62, -4], dirsekL: [86], boyun: [-14], kafa: [-12] }),
    A(0, { kok: [0, 0, 0, 2], bel: [10], govde: [8], gogus: [8], uylukR: [14, 7, 6], dizR: 52, ayakR: -20, uylukL: [20, 7, 6], dizL: 46, ayakL: -20, ustkolR: [28, 62, -4], dirsekR: [76], ustkolL: [20, 64, -4], dirsekL: [80], boyun: [12], kafa: [8] }),
    A(0.14, { kok: [0, 0, 0, 8], bel: [18], govde: [12], gogus: [10], uylukR: [30, 7, 6], dizR: 36, ayakR: -16, uylukL: [34, 7, 6], dizL: 34, ayakL: -16, ustkolR: [-6, 56, -6], dirsekR: [64], ustkolL: [-10, 58, -6], dirsekL: [68], boyun: [16], kafa: [10] }),
    A(0.36, { kok: [-0.07, 0, 0, 8], bel: [12], govde: [6], gogus: [4], uylukR: [34, 9, 6], dizR: 40, ayakR: 12, uylukL: [34, 9, 6], dizL: 40, ayakL: 12, ustkolR: [10, 44, -8], dirsekR: [54], ustkolL: [6, 46, -8], dirsekL: [56], boyun: [-6], kafa: [-6] }),
    A(0.62, { kok: [-0.03, 0, 0, 5], bel: [4], gogus: [2], uylukR: [18, 7, 6], dizR: 20, ayakR: 6, uylukL: [16, 7, 6], dizL: 18, ayakL: 6, ustkolR: [6, 22, -12], dirsekR: [44], ustkolL: [4, 22, -12], dirsekL: [44] }) ] },
  // sola uçuş; kok x/y'sini oyuncu.js eli topa götürerek kurar
  ucus: { bas: -0.62, son: 99, gir: 0.12, cik: 0.3, tutYon: 99, k: [
    A(-0.62, { kok: [-0.13, 0, 0, 14], bel: [12], govde: [8], gogus: [2], boyun: [-14], kafa: [-12], ustkolR: [34, 34, -10], ustkolL: [34, 34, -10], dirsekR: [52], dirsekL: [52], uylukR: [54, 20, 14], uylukL: [54, 20, 14], dizR: 62, dizL: 62, ayakR: 22, ayakL: 22 }),
    A(-0.4, { kok: [-0.2, 0, 0, 14, 6, 18], bel: [12, 0, 6], govde: [6, 0, 4], gogus: [0, 4, 4], boyun: [-10, 8], kafa: [-10, 10], ustkolR: [30, 40, -6], ustkolL: [40, 40, -6], dirsekR: [60], dirsekL: [46], uylukR: [40, 34, 10], uylukL: [66, 14, 14], dizR: 40, dizL: 80, ayakR: 10, ayakL: 26 }),
    A(-0.24, { kok: [-0.12, 0, 0, 10, 8, 42], bel: [4, 0, 6], govde: [0, 0, 4], gogus: [-4, 6, 6], boyun: [-6, 10], kafa: [-6, 14], ustkolR: [92, 24, 0], ustkolL: [104, 30, 0], dirsekR: [52], dirsekL: [36], uylukR: [24, 34, 6], uylukL: [34, 22, 10], dizR: 46, dizL: 36, ayakR: -4, ayakL: -22, burunL: 20 }),
    A(-0.1, { kok: [0, 0, 0, 4, 8, 66], bel: [-4, 0, 2], govde: [-4, 0, 0], gogus: [-6, 6, 4], boyun: [-8, 8, -6], kafa: [-8, 12, -8], ustkolR: [138, 16, 0], ustkolL: [148, 18, 0], dirsekR: [26], dirsekL: [16], elR: [-12, 0], elL: [-12, 0], uylukR: [38, 18, 6], uylukL: [6, 10, 6], dizR: 62, dizL: 14, ayakR: -18, ayakL: -30 }),
    A(0, { kok: [0, 0, 0, 0, 8, 79], bel: [-8, 0, -2], govde: [-6, 0, -4], gogus: [-8, 6, 0], boyun: [-10, 6, -10], kafa: [-10, 10, -12], ustkolR: [158, 8, 0], ustkolL: [166, 14, 0], dirsekR: [12], dirsekL: [6], elR: [-22, 0], elL: [-22, 0], uylukR: [44, 14, 6], uylukL: [-6, 8, 6], dizR: 64, dizL: 18, ayakR: -22, ayakL: -32 }),
    A(0.16, { kok: [0, 0, 0, 2, 10, 86], bel: [-4, 0, -4], govde: [-2, 0, -4], gogus: [-2, 6, 0], boyun: [-8, 4, -10], kafa: [-8, 8, -10], ustkolR: [150, 6, 0], ustkolL: [162, 12, 0], dirsekR: [20], dirsekL: [10], elR: [-10, 0], elL: [-10, 0], uylukR: [48, 10, 6], uylukL: [8, 6, 6], dizR: 58, dizL: 30, ayakR: -20, ayakL: -26 }),
    A(0.4, { kok: [0, 0, 0, 8, 14, 88], bel: [6, 0, -2], govde: [4], gogus: [4, 6, 0], boyun: [0, 2, -8], kafa: [0, 4, -8], ustkolR: [118, 4, 0], ustkolL: [142, 8, 0], dirsekR: [44], dirsekL: [24], uylukR: [56, 6, 6], uylukL: [24, 4, 6], dizR: 62, dizL: 46, ayakR: -14, ayakL: -18 }),
    A(1.3, { kok: [0, 0, 0, 14, 20, 84], bel: [12, 0, 0], govde: [8], gogus: [8, 6, 0], boyun: [6], kafa: [4], ustkolR: [96, 2, 0], ustkolL: [120, 6, 0], dirsekR: [58], dirsekL: [40], uylukR: [60, 4, 6], uylukL: [32, 2, 6], dizR: 70, dizL: 54, ayakR: -10, ayakL: -14 }) ] },
  kayma: { bas: -0.42, son: 99, gir: 0.14, cik: 0.3, tutYon: 99, k: [
    A(-0.42, { kok: [-0.1, 0, 0, 4], bel: [6], gogus: [4], uylukR: [50, 6, 6], dizR: 40, ayakR: 6, uylukL: [6, 6, 6], dizL: 50, ayakL: -10, ustkolR: [-20, 30, -8], dirsekR: [50], ustkolL: [30, 40, -8], dirsekL: [50] }),
    A(-0.16, { kok: [-0.56, 0, 0, -34, 0, 14], bel: [14], govde: [8], gogus: [8], boyun: [14], kafa: [12], uylukR: [66, 6, 4], dizR: 24, ayakR: -8, uylukL: [58, 28, 30], dizL: 112, ayakL: -20, ustkolR: [-30, 40, -6], dirsekR: [30], ustkolL: [-46, 46, -6], dirsekL: [30] }),
    A(0, { kok: [-0.72, 0, 0, -46, 0, 18], bel: [18], govde: [10], gogus: [10], boyun: [18], kafa: [14], uylukR: [68, 8, 4], dizR: 8, ayakR: -14, uylukL: [64, 34, 34], dizL: 122, ayakL: -24, ustkolR: [-24, 52, -6], dirsekR: [28], ustkolL: [-54, 40, -6], dirsekL: [16], elL: [-40, 0] }),
    A(0.45, { kok: [-0.74, 0, 0, -40, 0, 20], bel: [20], govde: [12], gogus: [12], boyun: [18], kafa: [12], uylukR: [70, 8, 4], dizR: 14, ayakR: -8, uylukL: [66, 34, 34], dizL: 118, ayakL: -20, ustkolR: [0, 48, -6], dirsekR: [34], ustkolL: [-50, 36, -6], dirsekL: [18], elL: [-40, 0] }),
    A(0.9, { kok: [-0.6, 0, 0, -10, 0, 12], bel: [16], govde: [10], gogus: [10], uylukR: [80, 8, 4], dizR: 62, ayakR: 0, uylukL: [72, 30, 26], dizL: 120, ayakL: -20, ustkolR: [20, 30, -6], dirsekR: [40], ustkolL: [-30, 30, -6], dirsekL: [30] }) ] },
  // gol sevinçleri. Uçak: kanat gibi açık kollar, gövde bir yana bir öbür yana yatar (yalnız üst gövde; bacaklar koşar)
  sevinc: { bas: 0, son: 9, gir: 0.4, cik: 0.4, ustGovde: true, k: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9].map((i) => { const u = i % 2 ? 1 : -1, ust = [-14, 104, 0], alt = [-10, 58, 0]; return A(i * 0.62, { ustkolR: u > 0 ? ust : alt, ustkolL: u > 0 ? alt : ust, dirsekR: [u > 0 ? 14 : 26], dirsekL: [u > 0 ? 26 : 14], govde: [-2, 0, u * 7], gogus: [-8, u * 5, u * 8], boyun: [-4, 0, -u * 5], kafa: [-8, -u * 6, -u * 6] }); }).concat([A(9, { ustkolR: [-12, 84, 0], ustkolL: [-12, 84, 0], dirsekR: [20], dirsekL: [20], gogus: [-8], kafa: [-8] })]) },
  // diz üstü kayma: t = 0'da dizler çime değer; geriye yaslanır, kollar açılıp yukarı kalkar
  dizkayma: { bas: -0.34, son: 9, gir: 0.26, cik: 0.5, diz: true, tutYon: 9, k: [
    A(-0.34, { kok: [-0.08, 0, 0, 5], bel: [5], gogus: [0], uylukR: [50, 8, 6], dizR: 62, ayakR: 2, uylukL: [16, 8, 6], dizL: 66, ayakL: -18, ustkolR: [-14, 38, -10], dirsekR: [52], ustkolL: [18, 40, -10], dirsekL: [52], kafa: [-4] }),
    A(-0.13, { kok: [-0.3, 0, 0, -5], bel: [1], govde: [-2], gogus: [-4], uylukR: [40, 11, 5], dizR: 104, ayakR: -34, uylukL: [28, 11, 5], dizL: 108, ayakL: -40, ustkolR: [-20, 56, -4], dirsekR: [36], ustkolL: [-8, 58, -4], dirsekL: [38], kafa: [-6] }),
    A(0, { kok: [-0.45, 0, 0, -13], bel: [-2], govde: [-3], gogus: [-5], boyun: [2], kafa: [2], uylukR: [17, 14, 4], dizR: 126, ayakR: -54, uylukL: [13, 14, 4], dizL: 124, ayakL: -54, ustkolR: [-28, 64, 0], dirsekR: [26], ustkolL: [-24, 66, 0], dirsekL: [28] }),
    A(0.4, { kok: [-0.45, 0, 0, -20], bel: [-5], govde: [-5], gogus: [-9], boyun: [6], kafa: [6], uylukR: [13, 16, 4], dizR: 132, ayakR: -56, uylukL: [11, 16, 4], dizL: 131, ayakL: -56, ustkolR: [-34, 76, 4], dirsekR: [18], ustkolL: [-32, 78, 4], dirsekL: [18] }),
    A(1.0, { kok: [-0.45, 0, 0, -14], bel: [-5], govde: [-5], gogus: [-9], boyun: [3], kafa: [2], uylukR: [12, 16, 4], dizR: 126, ayakR: -56, uylukL: [11, 16, 4], dizL: 125, ayakL: -56, ustkolR: [-6, 118, 0], dirsekR: [26], ustkolL: [-4, 114, 0], dirsekL: [30] }),
    A(1.6, { kok: [-0.45, 0, 0, -10], bel: [-5], govde: [-5], gogus: [-9], boyun: [1], kafa: [-3], uylukR: [11, 16, 4], dizR: 121, ayakR: -56, uylukL: [10, 16, 4], dizL: 120, ayakL: -56, ustkolR: [4, 132, 0], dirsekR: [18], ustkolL: [6, 128, 0], dirsekL: [22] }),
    A(9, { kok: [-0.45, 0, 0, -9], bel: [-5], govde: [-5], gogus: [-8], boyun: [1], kafa: [-3], uylukR: [11, 16, 4], dizR: 120, ayakR: -56, uylukL: [10, 16, 4], dizL: 119, ayakL: -56, ustkolR: [4, 126, 0], dirsekR: [24], ustkolL: [6, 122, 0], dirsekL: [28] }) ] },
  yumruk: { bas: -0.35, son: 9, gir: 0.15, cik: 0.3, zipla: { bas: -0.12, son: 0.5, yuk: 0.5 }, k: [
    A(-0.35, { kok: [-0.13, 0, 0, 12], bel: [8], uylukR: [50, 6, 6], dizR: 60, ayakR: 22, uylukL: [46, 6, 6], dizL: 56, ayakL: 22, ustkolR: [-40, 16, -10], dirsekR: [60], ustkolL: [-30, 20, -10], dirsekL: [50] }),
    A(-0.1, { kok: [0.02], bel: [-4], gogus: [-6], uylukR: [6, 5, 6], dizR: 8, ayakR: -32, uylukL: [6, 5, 6], dizL: 8, ayakL: -32, ustkolR: [120, 14, 0], dirsekR: [70], ustkolL: [20, 30, -8], dirsekL: [70] }),
    A(0.18, { kok: [0, 0, 0, -4], bel: [-6], gogus: [-8, 8], kafa: [-10], uylukR: [52, 6, 6], dizR: 86, ayakR: -16, uylukL: [-6, 6, 6], dizL: 40, ayakL: -26, ustkolR: [172, 10, 0], dirsekR: [16], ustkolL: [10, 40, -8], dirsekL: [84] }),
    A(0.5, { kok: [-0.09, 0, 0, 8], bel: [6], uylukR: [40, 8, 6], dizR: 48, ayakR: 16, uylukL: [38, 8, 6], dizL: 46, ayakL: 16, ustkolR: [150, 14, 0], dirsekR: [50], ustkolL: [12, 34, -8], dirsekL: [80] }),
    A(0.95, { kok: [-0.05, 0, 0, 7], bel: [4], govde: [2], gogus: [2, 6], kafa: [2], uylukR: [26, 15, 12], dizR: 34, ayakR: 12, uylukL: [22, 15, 12], dizL: 30, ayakL: 11, ustkolR: [44, 40, -16], dirsekR: [112], ustkolL: [30, 42, -16], dirsekL: [116] }),
    A(1.35, { kok: [-0.03, 0, 0, -3], bel: [-5], govde: [-5], gogus: [-12], boyun: [-3], kafa: [-9], uylukR: [14, 16, 14], dizR: 20, ayakR: 5, uylukL: [18, 16, 14], dizL: 22, ayakL: 5, ustkolR: [-20, 44, -20], dirsekR: [102], ustkolL: [-22, 46, -20], dirsekL: [104] }),
    A(2.1, { kok: [-0.03, 0, 0, -4], bel: [-6], govde: [-6], gogus: [-14], boyun: [-3], kafa: [-11], uylukR: [14, 16, 14], dizR: 20, ayakR: 5, uylukL: [18, 16, 14], dizL: 22, ayakL: 5, ustkolR: [-26, 48, -20], dirsekR: [94], ustkolL: [-26, 50, -20], dirsekL: [96] }),
    A(9, { kok: [-0.03, 0, 0, -3], bel: [-5], govde: [-5], gogus: [-12], boyun: [-3], kafa: [-9], uylukR: [14, 16, 14], dizR: 20, ayakR: 5, uylukL: [18, 16, 14], dizL: 22, ayakL: 5, ustkolR: [-22, 46, -20], dirsekR: [98], ustkolL: [-22, 48, -20], dirsekL: [100] }) ] },
};
const yum = (x) => { x = Math.max(0, Math.min(1, x)); return x * x * (3 - 2 * x); };
/** Eylemin t anındaki pozu, ağırlığı ve zıplama yüksekliği. ters: sol ayak / sağa uçuş. */
export function eylemPozu(tur, t, ters) {
  const E = EYLEM[tur]; if (!E || t < E.bas - 1e-6 || t > E.son) return null;
  const K = E.k; let i = 0; while (i < K.length - 2 && t > K[i + 1].t) i++;
  const a = K[Math.max(0, i - 1)], b = K[i], c = K[i + 1], d = K[Math.min(K.length - 1, i + 2)], h = c.t - b.t, f = Math.max(0, Math.min(1, (t - b.t) / h)), p = new Float32Array(N), f2 = f * f, f3 = f2 * f;
  for (let j = 0; j < N; j++) { const m0 = c.t > a.t ? (c.p[j] - a.p[j]) / (c.t - a.t) * h : 0, m1 = d.t > b.t ? (d.p[j] - b.p[j]) / (d.t - b.t) * h : 0; p[j] = (2 * f3 - 3 * f2 + 1) * b.p[j] + (f3 - 2 * f2 + f) * m0 * 0.75 + (3 * f2 - 2 * f3) * c.p[j] + (f3 - f2) * m1 * 0.75; }
  let z = 0; if (E.zipla) { const s = (t - E.zipla.bas) / (E.zipla.son - E.zipla.bas); if (s > 0 && s < 1) z = 4 * E.zipla.yuk * s * (1 - s); }
  return { p: ters ? aynala(p) : p, w: Math.min(yum((t - E.bas) / E.gir), yum((E.son - t) / E.cik)), z, ustGovde: !!E.ustGovde };
}

// ---------------------------------------------------------------- pozu iskelete uygula
const DR = Math.PI / 180, X = new THREE.Vector3(1, 0, 0), Y = new THREE.Vector3(0, 1, 0), Z = new THREE.Vector3(0, 0, 1), ASAGI = new THREE.Vector3(0, -1, 0);
const q1 = new THREE.Quaternion(), q2 = new THREE.Quaternion(), q3 = new THREE.Quaternion(), q4 = new THREE.Quaternion();
const eks = (q, e, d) => q.setFromAxisAngle(e, d * DR);
/** Dinlenme pozundan anatomik sıfıra geçiş dönüşleri (kol aşağıda, dirsek düz; bacak düz, ayak yerde). */
export function referans(eklem, ad) {
  const J = Object.fromEntries(ad.map((a, i) => [a, new THREE.Vector3().fromArray(eklem[i])])), yon = (a, b) => J[b].clone().sub(J[a]).normalize(), R = {};
  for (const s of ["R", "L"]) {
    const a0 = yon("ustkol" + s, "onkol" + s), f0 = yon("onkol" + s, "el" + s), h0 = a0.clone().cross(f0).normalize(), m = new THREE.Matrix4().makeBasis(a0, h0, a0.clone().cross(h0)), h1 = new THREE.Vector3(-1, 0, 0), n = new THREE.Matrix4().makeBasis(ASAGI, h1, ASAGI.clone().cross(h1));
    const qU = new THREE.Quaternion().setFromRotationMatrix(n.multiply(m.transpose())); R["kol" + s] = { qU, qUt: qU.clone().invert(), fi: a0.angleTo(f0) / DR, f0 };
    const t0 = yon("uyluk" + s, "baldir" + s), qT = new THREE.Quaternion().setFromUnitVectors(t0, ASAGI), s0 = yon("baldir" + s, "ayak" + s).applyQuaternion(qT), qA = new THREE.Quaternion().setFromUnitVectors(s0, ASAGI);
    R["bacak" + s] = { qT, qTt: qT.clone().invert(), qA, qSt: qA.clone().multiply(qT).invert() };
  }
  return R;
}
export function pozUygula(kemik, R, p, kokKonum, yon) {
  const g = (k, i) => p[YER[k] + i], govde = (k, b) => kemik[b].quaternion.copy(eks(q1, Y, g(k, 1))).multiply(eks(q2, X, g(k, 0))).multiply(eks(q3, Z, -g(k, 2)));
  kemik.kok.position.copy(kokKonum); kemik.kok.quaternion.copy(eks(q1, Y, yon + g("kok", 4))).multiply(eks(q2, X, g("kok", 3))).multiply(eks(q3, Z, -g("kok", 5)));
  for (const k of ["bel", "govde", "gogus", "boyun", "kafa"]) govde(k, k);
  for (const [s, i] of [["R", -1], ["L", 1]]) {
    const K = R["kol" + s], B = R["bacak" + s];
    const kalk = Math.acos(Math.max(-1, Math.min(1, Math.cos(g("ustkol" + s, 0) * DR) * Math.cos(g("ustkol" + s, 1) * DR)))) / DR, omuz = Math.min(34, -9 + 0.32 * Math.max(0, kalk - 22));      // kol kalktıkça kürek kemiği de kalkar
    q4.copy(eks(q1, Z, i * (g("kopru" + s, 0) + omuz))).multiply(eks(q2, Y, -i * g("kopru" + s, 1))); kemik["kopru" + s].quaternion.copy(q4);
    kemik["ustkol" + s].quaternion.copy(q4.invert()).multiply(eks(q1, Z, i * g("ustkol" + s, 1))).multiply(eks(q2, X, -g("ustkol" + s, 0))).multiply(eks(q3, Y, i * g("ustkol" + s, 2))).multiply(K.qU);
    kemik["onkol" + s].quaternion.copy(K.qUt).multiply(eks(q1, X, -(g("dirsek" + s, 0) - K.fi))).multiply(K.qU);
    eks(q1, K.f0, i * g("dirsek" + s, 1) * 0.5); kemik["bilek" + s].quaternion.copy(q1); kemik["el" + s].quaternion.copy(q1).multiply(eks(q2, X, -g("el" + s, 0))).multiply(eks(q3, Z, i * g("el" + s, 1)));
    kemik["uyluk" + s].quaternion.copy(eks(q1, Z, i * g("uyluk" + s, 1))).multiply(eks(q2, X, -g("uyluk" + s, 0))).multiply(eks(q3, Y, i * g("uyluk" + s, 2))).multiply(B.qT);
    kemik["baldir" + s].quaternion.copy(B.qTt).multiply(eks(q1, X, g("diz" + s, 0))).multiply(B.qA).multiply(B.qT);
    kemik["ayak" + s].quaternion.copy(B.qSt).multiply(eks(q1, X, -g("ayak" + s, 0))).multiply(eks(q2, Z, i * g("ayak" + s, 1)));
    kemik["burun" + s].quaternion.copy(eks(q1, X, -g("burun" + s, 0)));
  }
}
