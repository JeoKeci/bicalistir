// Sanal oda ve sanal arabanın bedeni (Video 17, 25 Aralık 2026, Claude). Ölçüler cm ve saniye; açı derece/radyan, sola artı; +y kameradan uzağa.
// Karar kodu gerçeğin aynısı (hareket.js). Sahte olan burası: iki teker (gecikme, ölü bölge, sağ-sol farkı), iki lazer göz, teker sayacı,
// açı sensörü (çarpmayı da onun sarsıntısından anlar; arabada tampon anahtarı yok). pc_deneme/sahte_araba.py'nin tarayıcı hâli; hız sayıları gerçek arabanın yerde ölçülen hızlarına uyduruldu (25 Aralık: yavaş 21, normal 33 cm/sn, hafif sağa çekiyor).
import { hareketAdim, hareketBaslat, hareketDur, hareketElle, hareketKur, hareketOlayAl, hareketOzet, hareketSuruyor, hareketVarsayilan, UZAK_MM } from "./hareket.js";
import { kalipCoz, kalipHata } from "./kalip.js";

const RAD = Math.PI / 180, f = Math.fround, DARBE = 12;            // cm/sn; daha yavaş değmeyi sensör duymaz
export function rasgele(tohum) { let s = tohum >>> 0; return () => ((s = (Math.imul(s, 1664525) + 1013904223) >>> 0) / 4294967296); }
const gauss = (r) => Math.sqrt(-2 * Math.log(1 - r())) * Math.cos(2 * Math.PI * r());

/** Cisimler: { tur: "kutu", x, y, a, b, aci } (yarım en, yarım boy) ya da { tur: "daire", x, y, r }. basik: gözlerden alçak, araba ancak değince anlar. */
export class Oda {
  constructor(en, boy, cisimler = []) { this.en = en; this.boy = boy; this.cisimler = []; for (const c of cisimler) this.ekle(c); }
  ekle(c) { if (c.tur === "kutu") { c.c = Math.cos((c.aci || 0) * RAD); c.s = Math.sin((c.aci || 0) * RAD); } this.cisimler.push(c); return c; }
  cikar(c) { const i = this.cisimler.indexOf(c); if (i >= 0) this.cisimler.splice(i, 1); }

  /** Işının ilk çarptığı yer (cm). */
  isin(x, y, a, enCok = 200) {
    const dx = Math.cos(a), dy = Math.sin(a); let en = enCok;
    if (dx > 1e-9) en = Math.min(en, (this.en - x) / dx); else if (dx < -1e-9) en = Math.min(en, -x / dx);
    if (dy > 1e-9) en = Math.min(en, (this.boy - y) / dy); else if (dy < -1e-9) en = Math.min(en, -y / dy);
    for (const c of this.cisimler) {
      if (c.basik) continue;
      const fx = c.x - x, fy = c.y - y;
      if (c.tur === "daire") {
        const b = fx * dx + fy * dy; if (b <= 0) continue;
        const q = fx * fx + fy * fy - b * b; if (q < c.r * c.r) { const t = b - Math.sqrt(c.r * c.r - q); if (t > 0 && t < en) en = t; }
      } else {                                                      // kutu: ışın kutunun kendi eksenlerine çevrilir (dilim yöntemi)
        const ox = -(fx * c.c + fy * c.s), oy = fx * c.s - fy * c.c, ux = dx * c.c + dy * c.s, uy = -dx * c.s + dy * c.c; let t0 = 0, t1 = en;
        if (Math.abs(ux) < 1e-9) { if (Math.abs(ox) > c.a) continue; } else { const p = (-c.a - ox) / ux, q = (c.a - ox) / ux; t0 = Math.max(t0, Math.min(p, q)); t1 = Math.min(t1, Math.max(p, q)); }
        if (Math.abs(uy) < 1e-9) { if (Math.abs(oy) > c.b) continue; } else { const p = (-c.b - oy) / uy, q = (c.b - oy) / uy; t0 = Math.max(t0, Math.min(p, q)); t1 = Math.min(t1, Math.max(p, q)); }
        if (t0 < t1 && t0 > 0) en = t0;
      }
    }
    return Math.max(0, en);
  }

  /** Gövdedeki dikdörtgen (x: x0..x1, y: y0..y1, gövde koordinatında) bir şeye değiyor mu? */
  deger(x, y, a, x0, x1, y0, y1) {
    const c = Math.cos(a), s = Math.sin(a), mx = (x0 + x1) / 2, my = (y0 + y1) / 2, hx = (x1 - x0) / 2, hy = (y1 - y0) / 2, ox = x + mx * c - my * s, oy = y + mx * s + my * c;
    const ex = Math.abs(c) * hx + Math.abs(s) * hy, ey = Math.abs(s) * hx + Math.abs(c) * hy;
    if (ox - ex < 0 || oy - ey < 0 || ox + ex > this.en || oy + ey > this.boy) return true;
    for (const k of this.cisimler) {
      const dx = k.x - ox, dy = k.y - oy;
      if (k.tur === "daire") {
        const u = Math.abs(dx * c + dy * s) - hx, v = Math.abs(-dx * s + dy * c) - hy;
        if (u < k.r && v < k.r && (u <= 0 || v <= 0 || u * u + v * v < k.r * k.r)) return true;
      } else {                                                      // iki dönük dikdörtgen: ayıran eksen yoksa değiyorlar
        const cc = Math.abs(c * k.c + s * k.s), cs = Math.abs(s * k.c - c * k.s);
        if (Math.abs(dx * c + dy * s) < hx + k.a * cc + k.b * cs && Math.abs(-dx * s + dy * c) < hy + k.a * cs + k.b * cc &&
          Math.abs(dx * k.c + dy * k.s) < k.a + hx * cc + hy * cs && Math.abs(-dx * k.s + dy * k.c) < k.b + hx * cs + hy * cc) return true;
      }
    }
    return false;
  }

  /** (x, y) çevresindeki r yarıçaplı yer boş mu? */
  bos(x, y, r, haric) {
    if (x < r || y < r || x > this.en - r || y > this.boy - r) return false;
    return this.cisimler.every((k) => { if (k === haric) return true; const dx = x - k.x, dy = y - k.y; if (k.tur === "daire") return Math.hypot(dx, dy) > r + k.r; return Math.hypot(Math.max(0, Math.abs(dx * k.c + dy * k.s) - k.a), Math.max(0, Math.abs(-dx * k.s + dy * k.c) - k.b)) > r; });
  }
}

/** Karar kodu + beden. adim() 10 milisaniye ilerletir. */
export class Araba {
  constructor(oda, x, y, aci, { tohum = 1, sans = null } = {}) {
    const r = (this.r = rasgele(tohum)), arasi = (a, b, d) => (sans ? a + (b - a) * r() : d);
    this.oda = oda; this.x = x; this.y = y; this.a = aci * RAD;
    this.on = 5; this.arka = 12.5; this.yan = 7.5; this.iz = 13;    // teker ekseninden öne, arkaya, yana; iki teker arası
    this.kaz = arasi(0.75, 1.1, 0.92);                              // cm/sn, güç yüzdesi başına
    this.olu = arasi(18, 28, 22); this.kalkis = this.olu + arasi(6, 14, 9);   // ölü bölge; durgunken en az güç
    this.fark = arasi(-0.1, 0.1, -0.04);                            // sağ teker sola göre
    this.tau = arasi(0.07, 0.14, 0.1); this.tauFren = arasi(0.03, 0.08, 0.05);
    this.olcek = 1 + arasi(-0.015, 0.015, 0.004); this.kayma = arasi(-0.08, 0.08, 0.02);
    this.menzil = 120; this.gozSira = 1;
    this.vs = this.vg = this.w = 0; this.solTeker = this.sagTeker = 0;
    this.t = 0; this.us0 = 5000000; this.goz = { sol: [UZAK_MM, UZAK_MM, 0], sag: [UZAK_MM, UZAK_MM, 0.016] };
    this.aciTop = 0; this.yolHam = 0; this.carpma = 0; this.degiyor = false; this.darbe = this.savrul = 0; this.m = { sol: 0, sag: 0, fren: 0 };
    this.d = { us: this.us0, solTakili: 1, sagTakili: 1, solMm: UZAK_MM, sagMm: UZAK_MM, anahtarVar: 0, onSol: 0, onSag: 0, arka: 0, aciVar: 1, aci: 0, aciHizi: 0, yolVar: 1, yolCm: 0, akimVar: 0, akimMa: 0, pilV: 6, devrik: 0, carpti: 0 };
    this.h = hareketKur({ ...hareketVarsayilan(), cmSn: 33, dereceSn: 220 }); this.olaylar = [];   // arabada kayıtlı iki ölçü
    this.duy(0.01);
  }

  gozOku(yan) {                                                     // 9 ışınlık koni (±12°); en yakın ikinci ışın okunur
    const c = Math.cos(this.a), s = Math.sin(this.a), x = this.x + this.on * c - yan * s, y = this.y + this.on * s + yan * c, m = [];
    for (let q = -12; q <= 12; q += 3) m.push(this.oda.isin(x, y, this.a + q * RAD));
    m.sort((p, q) => p - q);
    const v = m[this.gozSira];
    return v >= this.menzil ? UZAK_MM : Math.trunc(Math.max(1, v * 10 * (1 + 0.015 * gauss(this.r)) + 4 * gauss(this.r)));
  }

  duy(dt) {
    const d = this.d, t = this.t; d.us = this.us0 + Math.round(t * 1e6);
    for (const [ad, yan] of [["sol", 4.5], ["sag", -4.5]]) { const q = this.goz[ad]; if (t >= q[2]) { const y = this.gozOku(yan); q[0] = Math.max(y, q[1]); q[1] = y; q[2] = t + 0.033; } d[ad + "Mm"] = q[0]; }
    d.carpti = this.darbe > DARBE ? 1 : 0; this.darbe = 0;
    const w = this.degiyor ? this.w : ((this.vg - this.vs) / this.iz) / RAD, hiz = w * this.olcek + this.kayma + 0.3 * gauss(this.r) + (d.carpti ? this.savrul : 0);
    this.aciTop += hiz * dt; d.aci = f(this.aciTop); d.aciHizi = f(hiz); d.yolCm = f(Math.floor(this.yolHam / 0.51) * 0.51);
  }

  yuru(m, dt) {
    const hedef = (g, v, k) => (Math.abs(g) <= this.olu || (Math.abs(v) < 0.5 && Math.abs(g) < this.kalkis) ? 0 : Math.sign(g) * (Math.abs(g) - this.olu) * this.kaz * k);
    let hs = 0, hg = 0, tau = this.tauFren;
    if (!m.fren) { hs = hedef(m.sol, this.vs, 1); hg = hedef(m.sag, this.vg, 1 + this.fark); tau = m.sol || m.sag ? this.tau : 0.2; }
    const k = 1 - Math.exp(-dt / tau); this.vs += (hs - this.vs) * k; this.vg += (hg - this.vg) * k;
    const v = (this.vs + this.vg) / 2, w = (this.vg - this.vs) / this.iz, x = this.x + v * Math.cos(this.a) * dt, y = this.y + v * Math.sin(this.a) * dt, a = this.a + w * dt;
    const olur = (px, py, pa) => !this.oda.deger(px, py, pa, -this.arka, this.on, -this.yan, this.yan), eski = this.degiyor; this.degiyor = false; this.w = w / RAD;
    this.solTeker += this.vs * dt; this.sagTeker += this.vg * dt;
    if (olur(x, y, a)) { this.x = x; this.y = y; this.a = a; this.yolHam += Math.abs(this.vs) * dt; return; }
    this.degiyor = true;
    if (!eski) {                                                    // darbe: hız kadar sert; yalnız bir köşesi değen araba o yana savrulur
      const sol = this.oda.deger(x, y, a, -this.arka, this.on, 1, this.yan), sag = this.oda.deger(x, y, a, -this.arka, this.on, -this.yan, -1);
      this.carpma++; this.darbe = Math.abs(v) + Math.abs(w) * 8; this.savrul = v > 0 && sol !== sag ? (sol ? 90 : -90) : 0;
    }
    if (olur(this.x, this.y, a)) this.a = a; else this.w = 0;
    if (olur(x, y, this.a)) { this.x = x; this.y = y; }
    this.vs *= 0.8; this.vg *= 0.8;
  }

  adim(dt = 0.01) {
    this.t += dt; this.duy(dt); this.m = hareketAdim(this.h, this.d); this.yuru(this.m, dt);
    for (let o; (o = hareketOlayAl(this.h)); ) this.olaylar.push(o);
  }

  /** Kalıp hâlindeki komut ("ileri 50 cm; sag 90"). null = başladı, yoksa neden olmadığı. */
  komut(kalip) {
    const { kod, p } = kalipCoz(kalip);
    if (kod) return kalipHata(kod);
    return hareketBaslat(this.h, p, this.d);
  }
  dur(neden) { hareketDur(this.h, this.d, neden); }
  elle(sol, sag, ms) { hareketElle(this.h, this.d, sol, sag, ms); }
  suruyor() { return hareketSuruyor(this.h); }
  ozet() { return hareketOzet(this.h, this.d); }
}
