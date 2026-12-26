// Öndeki 12 ışığın ne göstereceği: main/main.c gosterge() ile aynı (Video 17, 25 Aralık 2026, Claude). Renkler 0-45, 20 kare/sn.
import { kalipCoz } from "./kalip.js";
import { MOD, OL } from "./hareket.js";

const SECIM = [[0, 0, 0], [40, 40, 40], [45, 0, 0], [0, 40, 0], [0, 0, 45], [40, 28, 0], [40, 40, 40]];   // söndür, yak, kırmızı, yeşil, mavi, sarı, beyaz
const YESIL = [0, 22, 0], TURUNCU = [36, 14, 0], KIRMIZI = [45, 0, 0], MAVI = [0, 10, 40], MOR = [30, 0, 30], SONUK = [0, 0, 0];
const kisik = (c, y) => c.map((v) => Math.trunc((v * y) / 100));

export class Halka {
  constructor() { this.secili = SONUK; this.secildi = false; this.kirmizi = this.mor = this.tur = this.birik = 0; this.p = Array(12).fill(SONUK); }
  olay(o) {
    if (o.kod === OL.ISIK) { const { kod, p } = kalipCoz(o.metin); if (!kod) { this.secili = SECIM[p[0].deger % 7]; this.secildi = p[0].deger !== 0; } }
    else if (o.kod === OL.ENGEL) this.kirmizi = 8;
    else if (o.kod === OL.CARPTI || o.kod === OL.SIKISTI) this.kirmizi = 20;
    else if (o.kod === OL.YAPAMAM) this.mor = 24;
  }
  adim(dt, ozet) { this.birik = Math.min(0.5, this.birik + dt); while (this.birik >= 0.05) { this.birik -= 0.05; this.kare(ozet); } return this.p; }
  kare({ mod, durum }) {
    const { tur, kirmizi, mor } = this;
    this.p = this.p.map((_, i) => {
      let c = this.secildi ? this.secili : mod !== MOD.BOS ? YESIL : SONUK;
      if (durum.includes("etraf")) { const k = (i - tur + 12000000) % 12; c = kisik(MAVI, k < 5 ? 100 - k * 20 : 4); }
      else if (durum.includes("dönüyor")) { const k = (durum.includes("sola") ? i + tur : i - tur + 12000000) % 12; c = kisik(TURUNCU, k < 6 ? 100 : 15); }
      else if (durum.includes("geri")) c = TURUNCU;
      if (kirmizi && (kirmizi < 9 || kirmizi % 4 < 2)) c = KIRMIZI;
      if (mor) c = mor % 12 < 6 ? MOR : SONUK;
      return c;
    });
    if (kirmizi) this.kirmizi--; if (mor) this.mor--; this.tur++;
  }
}
