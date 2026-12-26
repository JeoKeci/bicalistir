// Uydurma oda: eşyaların yeri (cm; sol alt köşe 0,0; +y kameradan uzağa). Gerçek evle ilgisi yok. (Video 17, 25 Aralık 2026, Claude)
export const EN = 360, BOY = 270;
export const BASLA = { x: 108, y: 158, aci: -80 }, KEDI = { x: 172, y: 96, yon: 2.35 };

export const ESYA = {
  koltuk: { tur: "kutu", x: 100, y: 235, a: 80, b: 34 },
  dolap: { tur: "kutu", x: 341, y: 172, a: 18, b: 58 },
  puf: { tur: "daire", x: 28, y: 28, r: 23 },
  saksi: { tur: "daire", x: 25, y: 172, r: 14 },
  lamba: { tur: "daire", x: 212, y: 246, r: 13 },
  kitap: { tur: "kutu", x: 292, y: 40, a: 12, b: 9, aci: 24 },
  terlik1: { tur: "kutu", x: 156, y: 26, a: 5, b: 12, aci: 62, basik: true },
  terlik2: { tur: "kutu", x: 183, y: 22, a: 5, b: 12, aci: 84, basik: true },
};
export const SEHPA = { x: 214, y: 156, a: 40, b: 25, r: 1.9 };       // dört ince ayak; araba altından geçer
for (const [i, [u, v]] of [[-1, -1], [1, -1], [1, 1], [-1, 1]].entries()) ESYA["ayak" + i] = { tur: "daire", x: SEHPA.x + u * SEHPA.a, y: SEHPA.y + v * SEHPA.b, r: SEHPA.r };

/** Kedinin durabileceği yerler */
export const DURAK = [[282, 226], [62, 118], [250, 92], [322, 92], [206, 60], [98, 172], [262, 206], [92, 30], [330, 30], [160, 188]];
