// Odadaki Tekir: durur, arabayı izler, araba yaklaşınca uzak bir köşeye yürür (Video 17, 25 Aralık 2026, Claude).
// Araba onu gözleriyle gerçekten görür: fizikte iki daire (göğüs ve kalça) olarak durur.
import { DURAK } from "./oda.js";

const uz = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
const sar = (a) => Math.atan2(Math.sin(a), Math.cos(a));
/** p-q doğru parçasının n noktasına uzaklığı */
function parcaUz(p, q, n) { const dx = q[0] - p[0], dy = q[1] - p[1], t = Math.max(0, Math.min(1, ((n[0] - p[0]) * dx + (n[1] - p[1]) * dy) / (dx * dx + dy * dy || 1))); return Math.hypot(n[0] - p[0] - dx * t, n[1] - p[1] - dy * t); }

export class Kedi {
  constructor(oda, x, y, yon, r) {
    Object.assign(this, { oda, x, y, yon, r, yol: [], hiz: 0, adimlar: 0, bak: 0, t: 0, bekle: 2, korku: 0 });
    this.parca = [oda.ekle({ tur: "daire", x, y, r: 7, kedi: 1 }), oda.ekle({ tur: "daire", x, y, r: 7, kedi: 1 })]; this.yerles();
  }
  yerles() { const c = Math.cos(this.yon), s = Math.sin(this.yon); [10, -8].forEach((u, i) => { this.parca[i].x = this.x + u * c; this.parca[i].y = this.y + u * s; }); }

  acik(p, q, araba, pay) {                                          // p'den q'ya düz yürünebilir mi?
    const n = Math.ceil(uz(p, q) / 6);
    for (let i = 1; i <= n; i++) { const x = p[0] + ((q[0] - p[0]) * i) / n, y = p[1] + ((q[1] - p[1]) * i) / n; if (!this.bos(x, y, 11)) return false; }
    return parcaUz(p, q, [araba.x, araba.y]) > pay;
  }
  bos(x, y, r) { const k = this.oda.cisimler; this.oda.cisimler = k.filter((c) => !c.kedi); const b = this.oda.bos(x, y, r); this.oda.cisimler = k; return b; }

  yolBul(araba) {                                                   // duraklar arasında arabadan en uzağa giden yol
    const b = [this.x, this.y], A = [araba.x, araba.y], pay = Math.min(34, uz(b, A) * 0.72), once = new Map(), sira = [];
    DURAK.forEach((d, i) => { if (uz(d, b) > 14 && this.acik(b, d, araba, pay)) { once.set(i, -1); sira.push(i); } });
    for (let k = 0; k < sira.length; k++) DURAK.forEach((d, i) => { if (!once.has(i) && this.acik(DURAK[sira[k]], d, araba, 34)) { once.set(i, sira[k]); sira.push(i); } });
    let en = null, puan = -1; for (const i of sira) { const p = uz(DURAK[i], A) * (0.75 + 0.5 * this.r()) + (uz(DURAK[i], b) > 60 ? 20 : 0); if (p > puan) { puan = p; en = i; } }
    if (en === null) return []; const yol = []; for (let i = en; i >= 0; i = once.get(i)) yol.unshift(DURAK[i]); return yol;
  }

  adim(dt, araba) {
    this.t += dt; const dx = araba.x - this.x, dy = araba.y - this.y, u = Math.hypot(dx, dy), gidiyor = Math.abs(araba.vs) + Math.abs(araba.vg) > 4;
    this.korku = Math.max(0, this.korku - dt); this.bekle -= dt;
    if (!this.yol.length && this.bekle <= 0 && ((u < 66 && gidiyor) || u < 34)) { this.yol = this.yolBul(araba); this.bekle = 1.2; this.korku = 2.5; }
    let hedefHiz = 0;
    if (this.yol.length) {
      const [hx, hy] = this.yol[0], a = Math.atan2(hy - this.y, hx - this.x), e = sar(a - this.yon), don = Math.min(Math.abs(e), 5.2 * dt); this.yon += Math.sign(e) * don;
      hedefHiz = Math.abs(e) > 0.7 ? 8 : this.korku > 0 ? 74 : 52;
      if (Math.hypot(hx - this.x, hy - this.y) < 6) { this.yol.shift(); if (!this.yol.length) this.bekle = 1.5; }
      const s = this.hiz * dt, x = this.x + Math.cos(this.yon) * s, y = this.y + Math.sin(this.yon) * s;
      if (Math.hypot(araba.x - x, araba.y - y) < 27 && Math.hypot(araba.x - x, araba.y - y) < u) { this.yol = []; this.bekle = 0.4; hedefHiz = 0; } else { this.x = x; this.y = y; }
      this.adimlar += s;
    }
    this.hiz += (hedefHiz - this.hiz) * Math.min(1, dt * 7);
    const b = sar(Math.atan2(dy, dx) - this.yon), h = this.yol.length ? 0.25 * b : Math.abs(b) < 2.4 ? b : 0;       // başını arabaya çevirir
    this.bak += (Math.max(-1.15, Math.min(1.15, h)) - this.bak) * Math.min(1, dt * 4); this.yerles();
  }
}
