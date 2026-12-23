// Yönetmen: çekim listesi → her film anında oyun zamanı (g), kamera, odak. Saf fonksiyon; sıra fark etmez.
//
// cekim = { ad, sure, g, gecis, yay, kam, odak, diyafram, enstantane, flas }
//   g       sayı (donmuş an) | [g0, g1] | [[oran, g], ...] | (t) => g   (oyun saniyesi; işlev yalnız canlı odada)
//   gecis   sn; önceki çekimden kesmeden uçarak geçer (0 = kes), yay = uçuşun havalanma payı (m)
//   kam     { tur: "foto",    olcek: 1 | [a, b] }                     fotoğrafın çekildiği kamera; olcek > 1 = daha geniş
//           { tur: "anahtar", k: [{ s, konum, hedef, fov }] }          elle verilen yol
//           { tur: "yorunge", merkez, yaricap, yuk, aci, bak, fov }    etrafında dönüş; açı 0 = +x tarafı, 90 = +z tarafı
//           { tur: "goz",     kim, bak, fov }                          oyuncunun gözünden
//           { tur: "omuz",    kim, bak, uzak, yan, yuk, fov }          omuz üstünden
//           { tur: "top",     uzak, yuk, fov }                         topun arkasından
//           { tur: "yayin",   taraf, uzak, yuk, takip, fov }           ana kamera
//           { tur: "tepe",    merkez, yuk, don, fov }                  kuşbakışı
//           { tur: "kale",    geri, yan, yuk, bak, fov }               kale arkasından
//           { tur: "ofsayt",  hizala }                                  yandan yanaşır, `hizala` sn içinde ofsayt çizgisinin tam hizasına oturur
//           { tur: "sabit",   p, q, fov, h }                          hazır duruş (canlı oda: ekrandaki kameradan başlayan geçiş, fareyle gezinme)
//   yorunge: aci yerine { aci0, hiz } verilirse derece/sn ile durmadan döner (canlı oda)
//   merkez / bak / odak: "top" | "oyuncu:<id>" | [x, y, z]
//   sayı isteyen her alan [ilk, son] de olabilir (çekim boyunca yumuşak değişir).
import * as THREE from "three";
import { ofsaytKamera } from "./ofsayt.js";

const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z), DR = Math.PI / 180;
const sik = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x)), yum = (x) => { x = sik(x); return x * x * (3 - 2 * x); }, yum2 = (x) => { x = sik(x); return x * x * x * (x * (x * 6 - 15) + 10); };
const lerp = (a, b, f) => a + (b - a) * f, kis = (x) => ((((x + 180) % 360) + 360) % 360) - 180;
const BAS_HIZ = 300;                                                            // göz kamerasında başın en hızlı dönüşü (film zamanında, °/sn)
const EGRI = { lin: (x) => x, io: yum, in: (x) => x * x, out: (x) => 1 - (1 - x) * (1 - x) };

export class Yonetmen {
  /** S: { foto: {konum, ileri, yukari, fov}, cekimler: [...] }, oyun: Oyun, en/boy oranı */
  constructor(S, oyun, oran) {
    this.S = S; this.oyun = oyun; this.oran = oran; let t = 0;
    this.L = S.cekimler.map((c, i) => { const q = { ...c, i, t0: t, t1: t + c.sure }; t = q.t1; return q; }); this.sure = t;
    if (S.foto) { const f = S.foto, z = V(...f.ileri).normalize().negate(), x = V(...f.yukari).cross(z).normalize(), y = z.clone().cross(x); this.fotoQ = new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().makeBasis(x, y, z)); this.fotoK = V(...f.konum); }
  }
  cekim(t) { let q = this.L[0]; for (const c of this.L) if (t >= c.t0 - 1e-9) q = c; return q; }
  gz(c, t) {                                                                    // çekim içi zaman → oyun zamanı
    const f = sik((t - c.t0) / c.sure), g = c.g; if (typeof g === "number") return g; if (typeof g === "function") return g(t); if (!Array.isArray(g)) return 0;
    if (!Array.isArray(g[0])) return lerp(g[0], g[1], (EGRI[c.egri] || EGRI.lin)(f));
    let a = g[0], b = g[g.length - 1]; for (let i = 0; i < g.length - 1; i++) if (f >= g[i][0] && f <= g[i + 1][0]) { a = g[i]; b = g[i + 1]; break; } if (f <= a[0]) return a[1]; if (f >= b[0]) return b[1];
    return lerp(a[1], b[1], (EGRI[b[2]] || EGRI.lin)((f - a[0]) / (b[0] - a[0])));
  }
  zaman(t) { return this.gz(this.cekim(t), t); }
  say(x, f, on) { if (x === undefined || x === null) return on; return Array.isArray(x) ? lerp(x[0], x[1], yum(f)) : x; }
  // yumuşak top yeri: film zamanında ±h saniyenin ağırlıklı ortalaması
  topYum(c, t, h = 0.35) { const s = V(), v = V(); let w = 0; for (let i = -4; i <= 4; i++) { const a = Math.exp(-i * i / 6); this.oyun.topYeri(this.gz(c, sik(t + i * h / 4, c.t0, c.t1)), v); s.addScaledVector(v, a); w += a; } return s.multiplyScalar(1 / w); }
  kisi(k) { return this.oyun.id[String(k).replace("oyuncu:", "")] || this.oyun.id[+String(k).replace("oyuncu:", "")]; }
  kisiYer(k, g, y = 1.0) { const p = this.kisi(k); if (!p) return V(40, y, 0); if (Math.abs((this.oyun.sonG ?? 1e9) - g) < 1e-6 && p.yer) { const v = V(); p.kemik.govde.getWorldPosition(v); return v.setY(lerp(v.y, y, 0.35)); } return V(p.iz.oku(p.iz.x, g), y, p.iz.oku(p.iz.z, g)); }
  nokta(n, c, t, y) { if (Array.isArray(n)) return V(...n); if (!n || n === "top") { const v = this.topYum(c, t); return v; } return this.kisiYer(n, this.gz(c, t), y ?? 1.05); }
  bakQ(k, h, yat = 0) { const m = new THREE.Matrix4().lookAt(k, h, Math.abs(h.x - k.x) + Math.abs(h.z - k.z) < 0.05 ? V(1, 0, 0) : V(0, 1, 0)), q = new THREE.Quaternion().setFromRotationMatrix(m); if (yat) q.multiply(new THREE.Quaternion().setFromAxisAngle(V(0, 0, 1), yat * DR)); return q; }
  // ───────────── göz kamerası: baş, topu insan gibi izler. Dönüş hızı sınırlıdır, tepeye ve ayak ucuna devrilmez; top yanından geçince bakış arkasından yetişir.
  gozHam(c, t, o) {                                                             // sınırsız hedef: [yön, eğim] °, başın yeri ve yatışı
    const k = c.kam, kaf = V(); o.kemik.kafa.localToWorld(kaf.set(0, 0.085, 0.1)); const u = (k.bak && k.bak !== "top" ? this.nokta(k.bak, c, t, 1.3) : this.topYum(c, t, 0.12)).sub(kaf), uzak = u.length(); u.normalize();
    const yan = V(1, 0, 0).applyQuaternion(o.kemik.kafa.getWorldQuaternion(new THREE.Quaternion()));
    let one = -0.6; for (const y of ["R", "L"]) {                              // dirsek yüzün dibinde, ön kol bakış yönündeyse kamera dirseğin önüne geçer: kolun kesik ağzı görünmesin
      const e = o.kemik["onkol" + y].getWorldPosition(V()), w = o.kemik["bilek" + y].getWorldPosition(V()).sub(e).normalize(); e.sub(kaf); one = Math.max(one, lerp(-0.6, e.dot(u) + 0.02, yum((w.dot(u) - 0.3) / 0.25) * yum((0.36 - e.length()) / 0.14)));
    }
    return { kaf, uzak, one, az: Math.atan2(u.z, u.x) / DR, el: sik(Math.asin(sik(u.y, -1, 1)) / DR, -58, 65), yat: Math.asin(sik(yan.y, -1, 1)) / DR, dir: Math.min(...["onkolR", "onkolL"].map((a) => o.kemik[a].getWorldPosition(V()).distanceTo(kaf))) };
  }
  gozAn(c, t) {
    const yon = (az, el) => V(Math.cos(el * DR) * Math.cos(az * DR), Math.sin(el * DR), Math.cos(el * DR) * Math.sin(az * DR)), o = this.kisi(c.kam.kim), O = this.oyun;
    if (typeof c.g === "function") {                                            // canlı oda: gelecek belli değil, önceki kareden sürer
      const b = this.gozHam(c, t, o), e = this._canliGoz, dt = e && e.k === c.kam ? t - e.t : -1; let { az, el } = b; if (dt >= 0 && dt < 0.5) { const m = BAS_HIZ * dt; az = e.az + sik(kis(b.az - e.az), -m, m); el = e.el + sik(b.el - e.el, -m * 0.6, m * 0.6); } this._canliGoz = { k: c.kam, t, az, el }; return { ...b, d: yon(az, el) };
    }
    const T = (this._goz ||= new Map()).get(c.kam) || (() => {                  // film: çekimin tamamı 120 Hz tabloda, t'nin saf fonksiyonu
      const n = Math.max(2, Math.ceil(c.sure * 120) + 1), hepsi = O.kisiler, L = []; O.kisiler = [o]; for (let i = 0; i < n; i++) { const tt = c.t0 + c.sure * i / (n - 1); O.kur(this.gz(c, tt)); L.push(this.gozHam(c, tt, o)); } if (O.sonG !== undefined) O.kur(O.sonG); O.kisiler = hepsi;
      const m = BAS_HIZ / 120, hedef = (a, j, f) => { for (let i = 1; i < n; i++) L[i][a] = L[i - 1][a] + sik(f(L[i][a] - L[i - 1][a]), -j, j); }; hedef("az", m, kis); hedef("el", m * 0.6, (x) => x);
      for (const a of ["az", "el", "yat", "dir", "one"]) { const x = L.map((q) => q[a]); L.forEach((q, i) => { let s = 0, w = 0; for (let j = -9; j <= 9; j++) { const e = Math.exp(-j * j / 24); s += x[sik(i + j, 0, n - 1)] * e; w += e; } q[a] = s / w; }); }
      this._goz.set(c.kam, L); return L;
    })();
    const x = sik((t - c.t0) / c.sure) * (T.length - 1), i = Math.min(T.length - 2, Math.floor(x)), f = x - i, a = T[i], b = T[i + 1], L = (k) => lerp(a[k], b[k], f); return { kaf: a.kaf.clone().lerp(b.kaf, f), uzak: L("uzak"), yat: L("yat"), dir: L("dir"), one: L("one"), d: yon(L("az"), L("el")) };
  }
  /** Tek çekimin kamerası (oyun g anına getirilmiş olmalı). */
  kamera(c, t) {
    const k = c.kam, f = sik((t - c.t0) / c.sure), g = this.gz(c, t), S = (x, on) => this.say(x, f, on), fov = S(k.fov, 38); let p, h, q, F = fov;
    if (k.tur === "foto") { const o = S(k.olcek, 1); return { p: this.fotoK.clone(), q: this.fotoQ.clone(), fov: 2 * Math.atan(Math.tan(this.S.foto.fov * DR / 2) * o) / DR, h: null }; }
    if (k.tur === "sabit") return { p: k.p.clone(), q: k.q.clone(), fov: k.fov, h: k.h ? k.h.clone() : null };
    if (k.tur === "anahtar") {
      const L = k.k, n = L.length; let i = 0; while (i < n - 2 && f > L[i + 1].s) i++; const a = L[Math.max(0, i - 1)], b = L[i], d = L[Math.min(n - 1, i + 1)], e = L[Math.min(n - 1, i + 2)], u = n === 1 ? 0 : yum(sik((f - b.s) / Math.max(1e-6, d.s - b.s))) * (n === 2 ? 1 : 0.35) + (n === 2 ? 0 : 0.65 * sik((f - b.s) / Math.max(1e-6, d.s - b.s)));
      const cr = (x) => { const P = [a, b, d, e].map((z) => (x === "hedef" && typeof z.hedef === "string" ? this.nokta(z.hedef, c, t) : V(...z[x]))), r = V(); for (const m of ["x", "y", "z"]) r[m] = 0.5 * (2 * P[1][m] + (P[2][m] - P[0][m]) * u + (2 * P[0][m] - 5 * P[1][m] + 4 * P[2][m] - P[3][m]) * u * u + (3 * P[1][m] - P[0][m] - 3 * P[2][m] + P[3][m]) * u * u * u); return r; };
      p = cr("konum"); h = cr("hedef"); F = lerp(b.fov ?? fov, d.fov ?? fov, u);
    } else if (k.tur === "yorunge") { const m = this.nokta(k.merkez, c, t), a = (k.hiz !== undefined ? k.aci0 + k.hiz * (t - c.t0) : Array.isArray(k.aci) ? lerp(k.aci[0], k.aci[1], k.aciEgri === "lin" ? f : 0.55 * f + 0.45 * yum(f)) : k.aci ?? 0) * DR, r = S(k.yaricap, 6); p = V(m.x + Math.cos(a) * r, S(k.yuk, 1.6), m.z + Math.sin(a) * r); h = (k.bak ? this.nokta(k.bak, c, t) : m).clone(); h.y = k.bakYuk !== undefined ? S(k.bakYuk) : lerp(h.y, 1.0, 0.5); }
    else if (k.tur === "goz") {
      const b = this.gozAn(c, t), u = b.d; p = b.kaf.addScaledVector(u, Math.max(0.09 + 0.13 * yum((0.42 - b.dir) / 0.14) - S(k.geri, 0), Math.min(b.one, 0.2)));   // dirsekler yüzün yanındaysa göz biraz öne: kol ağzı görüşü kapatmasın
      h = p.clone().addScaledVector(u, Math.max(1.2, b.uzak)); q = this.bakQ(p, h, b.yat * (k.yat ?? 0.55)); F = S(k.fov, 72);
    } else if (k.tur === "omuz") { const o = this.kisiYer(k.kim, g, 1.5), m = this.nokta(k.bak, c, t, 1.2), d = m.clone().sub(o).setY(0).normalize(), sag = V(-d.z, 0, d.x); p = V(o.x, 0, o.z).addScaledVector(d, -S(k.uzak, 2.4)).addScaledVector(sag, S(k.yan, 0.7)); p.y = S(k.yuk, 1.85); h = m; }
    else if (k.tur === "top") { const b = this.topYum(c, t, 0.12), a = V(), e = V(); this.oyun.topYeri(g - 0.2, a); this.oyun.topYeri(g + 0.25, e); let d = e.sub(a).setY(0); if (d.length() < 0.25) d = V(k.yon ? Math.cos(k.yon * DR) : 1, 0, k.yon ? Math.sin(k.yon * DR) : 0); d.normalize(); p = b.clone().addScaledVector(d, -S(k.uzak, 2.6)); p.y = Math.max(0.25, b.y + S(k.yuk, 0.45)); h = b.clone().addScaledVector(d, 3); }
    else if (k.tur === "yayin") { const b = this.topYum(c, t, 0.9), s = k.taraf || 1, tk = S(k.takip, 0.75), mx = S(k.x, 30); p = V(lerp(mx, b.x, 0.3), S(k.yuk, 17), s * (34 + S(k.uzak, 34))); h = V(lerp(mx, b.x, tk), 0.6, lerp(0, b.z, tk * 0.8)); F = S(k.fov, 20); }
    else if (k.tur === "tepe") { const m = this.nokta(k.merkez, c, t); p = V(m.x, S(k.yuk, 45), m.z); q = new THREE.Quaternion().setFromAxisAngle(V(1, 0, 0), -Math.PI / 2).premultiply(new THREE.Quaternion().setFromAxisAngle(V(0, 1, 0), S(k.don, 0) * DR)); h = V(m.x, 0, m.z); }
    else if (k.tur === "kale") { p = V(52.5 + S(k.geri, 3.2), S(k.yuk, 1.3), S(k.yan, 0)); h = this.nokta(k.bak, c, t, 1.2); }
    else if (k.tur === "ofsayt") { const O = this.S._ofsayt; if (!O) throw new Error("ofsayt çizgisi kurulamadı"); const s = t - c.t0 - (c.gecis || 0) * 0.7, hz = S(k.hizala, 2.6), a = ofsaytKamera(O, yum2(s / hz), this.oran, yum((s - hz * 0.8) / 7)); p = a.p; h = a.h; F = a.fov; }
    else throw new Error("bilinmeyen kamera: " + k.tur);
    p.y = Math.max(0.12, p.y); return { p, q: q || this.bakQ(p, h, S(k.egim, 0)), fov: F, h };
  }
  /** Çekimin ucundaki kamera: oyun o anın duruşuna getirilip ölçülür, sonra şimdiki ana döner. */
  ucta(c, t) {
    const O = this.oyun, s = O.sonG, g = this.gz(c, t); if (typeof c.g === "function" || s === undefined || Math.abs(s - g) < 1e-9) return this.kamera(c, t);
    O.kur(g); O.sonG = g; const k = this.kamera(c, t); O.kur(s); O.sonG = s; return k;
  }
  /** t anı: { g, c, p, q, fov, odak, diyafram, enstantane }. Çağıran önce oyun.kur(zaman(t)) yapar. */
  an(t) {
    const c = this.cekim(t), a = this.kamera(c, t); let odak = c.odak !== undefined ? (typeof c.odak === "number" ? c.odak : this.nokta(c.odak, c, t).distanceTo(a.p)) : a.h ? a.h.distanceTo(a.p) : 25, diy = this.say(c.diyafram, sik((t - c.t0) / c.sure), 0);
    if (c.gecis && c.i > 0 && t < c.t0 + c.gecis) {
      // uçuşta bakılan yer hep kadrajda: hedef noktası düz, kameranın yönü (sağa sola), eğimi ve yatışı ayrı ayrı, uzaklık logaritmik kayar.
      // Dönüş yanı geçişin ilk karesinde seçilir: varılan kamera dönerken yan değiştirmez. onDon: dönüş uzaklaşmadan önce biter (0…0.6).
      const o = this.L[c.i - 1], b = (c._onceki ??= this.ucta(o, o.t1)), x = sik((t - c.t0) / c.gecis), on = c.onDon ?? 0, f = yum2(x), fd = yum2(x / (1 - on)), fu = yum2((x - on) / (1 - on)), yay = (c.yay ?? 0) * 4 * f * (1 - f);
      const ilk = (c._ilk ??= this.ucta(c, c.t0));
      const H = (k) => { const d = V(0, 0, -1).applyQuaternion(k.q), u = k.h ? k.h.distanceTo(k.p) : d.y < -0.03 ? Math.min(-k.p.y / d.y, 130) : 60; return { u, h: k.p.clone().addScaledVector(d, u), e: new THREE.Euler().setFromQuaternion(k.q, "YXZ") }; }, dn = (x) => Math.atan2(Math.sin(x), Math.cos(x)), A = H(b), B = H(a), I = H(ilk);
      const e = new THREE.Euler(lerp(A.e.x, B.e.x, fd), A.e.y + (dn(I.e.y - A.e.y) + dn(B.e.y - I.e.y)) * fd, dn(A.e.z) + dn(B.e.z - A.e.z) * fd, "YXZ"); a.q = new THREE.Quaternion().setFromEuler(e); const h = A.h.clone().lerp(B.h, f);
      a.p = h.addScaledVector(V(0, 0, -1).applyQuaternion(a.q), -Math.exp(lerp(Math.log(A.u), Math.log(B.u), fu))); a.p.y = Math.max(0.12, a.p.y + yay);
      const tb = Math.tan(b.fov * DR / 2), ta = Math.tan(a.fov * DR / 2); a.fov = 2 * Math.atan(Math.exp(lerp(Math.log(tb), Math.log(ta), f))) / DR; const od = o.odak === undefined && b.h ? b.h.distanceTo(b.p) : odak; odak = lerp(od, odak, f); diy = lerp(this.say(o.diyafram, 1, 0), diy, f);
    }
    return { ...a, g: this.gz(c, t), c, odak: Math.max(0.3, odak), diyafram: diy, enstantane: c.enstantane ?? 1 / 60 };
  }
  uygula(t, kam) { const a = this.an(t); kam.position.copy(a.p); kam.quaternion.copy(a.q); kam.fov = a.fov; kam.aspect = this.oran; kam.near = a.c.kam.tur === "goz" ? 0.06 : 0.12; kam.updateProjectionMatrix(); kam.updateMatrixWorld(true); return a; }
}
