// Oyun: oyuncuların ve topun oyun zamanındaki (g, saniye) yeri ve duruşu. Hepsi kurulumda hesaplanır, kur(g) saf fonksiyondur.
import * as THREE from "three";
import { Oyuncu } from "./oyuncu.js";
import * as HR from "./hareket.js";
import { pozBul } from "./pozbul.js";

const YC = 9.81, TOP_R = 0.11, V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
const sik = (x, a, b) => Math.max(a, Math.min(b, x)), yum = (x) => { x = sik(x, 0, 1); return x * x * (3 - 2 * x); }, lerp = (a, b, f) => a + (b - a) * f;
export function mulberry32(a) { return () => { a |= 0; a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
const aciFark = (a, b) => { let d = (b - a) % 360; if (d > 180) d -= 360; if (d < -180) d += 360; return d; };

/** Aşmasız kübik (PCHIP): [[g, x, z], …] → g'de [x, z]. */
function pchip(K) {
  const n = K.length, G = K.map((k) => k[0]), E = [1, 2].map((e) => {
    const y = K.map((k) => k[e]), h = [], d = [], m = new Array(n).fill(0); for (let i = 0; i < n - 1; i++) { h[i] = Math.max(1e-6, G[i + 1] - G[i]); d[i] = (y[i + 1] - y[i]) / h[i]; }
    for (let i = 1; i < n - 1; i++) if (d[i - 1] * d[i] > 0) { const a = 2 * h[i] + h[i - 1], b = h[i] + 2 * h[i - 1]; m[i] = (a + b) / (a / d[i - 1] + b / d[i]); }
    if (n > 1) { m[0] = d[0]; m[n - 1] = d[n - 2]; } return { y, m };
  });
  return (g) => {
    if (n === 1 || g <= G[0]) return [E[0].y[0], E[1].y[0]]; if (g >= G[n - 1]) return [E[0].y[n - 1], E[1].y[n - 1]];
    let i = 0; while (g > G[i + 1]) i++; const h = G[i + 1] - G[i], t = (g - G[i]) / h, t2 = t * t, t3 = t2 * t;
    return E.map(({ y, m }) => (2 * t3 - 3 * t2 + 1) * y[i] + (t3 - 2 * t2 + t) * h * m[i] + (3 * t2 - 2 * t3) * y[i + 1] + (t3 - t2) * h * m[i + 1]);
  };
}
/** Eşit aralıklı diziyi Gauss ile yumuşatır. */
function gauss(a, s) { const r = Math.ceil(s * 3), w = []; let t = 0; for (let i = -r; i <= r; i++) { w.push(Math.exp(-i * i / (2 * s * s))); t += w[w.length - 1]; } const n = a.length, b = new Float32Array(n); for (let i = 0; i < n; i++) { let x = 0; for (let j = -r; j <= r; j++) x += a[sik(i + j, 0, n - 1)] * w[j + r]; b[i] = x / t; } return b; }

/** Açı dizisi (derece, açılmış) en çok hiz °/sn ile değişir; ileri ve geri geçişin ortalaması gecikme bırakmaz. */
function donusSinir(y, hiz) { const n = y.length, d = hiz / HZ, a = Float32Array.from(y), b = Float32Array.from(y); for (let i = 1; i < n; i++) a[i] = a[i - 1] + sik(y[i] - a[i - 1], -d, d); for (let i = n - 2; i >= 0; i--) b[i] = b[i + 1] + sik(y[i] - b[i + 1], -d, d); return a.map((v, i) => (v + b[i]) / 2); }
/** Eylemin girişinde ve çıkışında koşunun fazı: [giriş anı, faz, çıkış anı, faz]. Bacaklar koşudan vuruşa yer değiştirmeden geçer. yari: iki ayak simetrik, yarım döngü fark etmez. */
const EYLEM_FAZ = { sut: [-0.3, 0.42, 0.5, 0.93], pas: [-0.24, 0.42, 0.39, 0.95], kafa: [-0.43, 0.125, 0.52, 0.125, "yari"] };
// Eylemin ayağın yere bastığı aralıkları: [baş, son, değişmeyen an, ayak sayısı] (sn, vuruş anı 0)
const BASIS = { sut: [[-0.17, 0.1, 0, 1]], pas: [[-0.17, 0.1, 0, 1]], kafa: [[-0.36, -0.28, -0.28, 2], [0.36, 0.52, 0.36, 2]] };

const KAPSUL = [["kok", "gogus", 0.15], ["gogus", "boyun", 0.13], ...["R", "L"].flatMap((y) => [["ustkol" + y, "onkol" + y, 0.05], ["onkol" + y, "bilek" + y, 0.04], ["bilek" + y, "el" + y, 0.05], ["uyluk" + y, "baldir" + y, 0.075], ["baldir" + y, "ayak" + y, 0.05], ["ayak" + y, "burun" + y, 0.045]])];
const HZ = 60, UR = HR.kanal("uylukR", 0), UL = HR.kanal("uylukL", 0);
class Iz {                                                                       // bir oyuncunun yolu: konum, hız, yön, adım fazı (60 Hz tablo)
  constructor(o, g0, g1) {
    const n = Math.ceil((g1 - g0) * HZ) + 1; this.g0 = g0; this.n = n; const f = pchip(o.yol), x0 = new Float32Array(n), z0 = new Float32Array(n);
    for (let i = 0; i < n; i++) { const p = f(g0 + i / HZ); x0[i] = p[0]; z0[i] = p[1]; }
    let x = gauss(x0, o.yumusak ?? 5), z = gauss(z0, o.yumusak ?? 5);
    const kilit = (o.kilit || []).map((g) => { const i = sik(Math.round((g - g0) * HZ), 0, n - 1), p = f(g); return [g, p[0] - x[i], p[1] - z[i]]; });   // bu anlarda yer tam tutar
    if (kilit.length) { const kk = [[kilit[0][0] - 0.8, 0, 0], ...kilit, [kilit[kilit.length - 1][0] + 0.8, 0, 0]], r = pchip(kk); for (let i = 0; i < n; i++) { const d = r(g0 + i / HZ); x[i] += d[0]; z[i] += d[1]; } }
    this.x = x; this.z = z; this.hizla(); this.faz = new Float32Array(n); this.yon = new Float32Array(n);
  }
  hizla() { const { x, z, n } = this, vx = new Float32Array(n), vz = new Float32Array(n); for (let i = 0; i < n; i++) { const a = Math.max(0, i - 1), b = Math.min(n - 1, i + 1); vx[i] = (x[b] - x[a]) * HZ / Math.max(1, b - a); vz[i] = (z[b] - z[a]) * HZ / Math.max(1, b - a); } this.vx = gauss(vx, 4); this.vz = gauss(vz, 4); }
  oku(a, g) { const p = sik((g - this.g0) * HZ, 0, this.n - 1), i = Math.min(this.n - 2, Math.floor(p)), f = p - i; return a[i] + (a[i + 1] - a[i]) * f; }
}

export class Oyun {
  /** S: sahne verisi (oyuncular, top, takimlar, g0, g1, tohum), model: modelYukle() sonucu */
  constructor(model, scene, S) {
    this.S = S; this.scene = scene; this.g0 = S.g0; this.g1 = S.g1; const rnd = mulberry32(S.tohum || 7); this.kisiler = []; this.id = {};
    S.oyuncular.forEach((o, i) => {
      const T = S.takimlar[o.takim] || S.takimlar.a, kal = !!o.kaleci, gor = o.gorunum || {}, r = [rnd(), rnd(), rnd(), rnd(), rnd()];
      const kadin = o.kadin ?? S.kadin ?? /^k/.test(gor.cesit || ""), sec = (L, x) => L[Math.min(L.length - 1, Math.floor(x * L.length))], uygun = kadin ? ["sac3", "sac6", "sac7"] : ["sac1", "sac2", "sac3", "sac5"];
      const cesit = gor.cesit || (kadin ? sec(["k1", "k2", "k1", "k3", "k2", "k1"], r[0]) : sec(["a", "e", "b", "a", "c", "e", "d", "a"], r[0])), koyu = cesit === "c" || cesit === "k3";
      const ten = gor.ten || (kadin ? (koyu ? "ten6" : sec(["ten5", "ten7"], r[1])) : { c: "ten3", d: "ten2" }[cesit] || sec(["ten1", "ten4", "ten2"], r[1])), boyali = ten === "ten2" || ten === "ten3";
      let sac = gor.sac !== undefined ? gor.sac : boyali ? null : kadin ? sec(["sac6", "sac6", "sac3", "sac6"], r[2]) : sec(["sac1", "sac2", "sac3", "sac1"], r[2]); if (sac && !uygun.includes(sac)) sac = kadin ? "sac6" : "sac1";
      const p = new Oyuncu(model, { cesit, ten, tenTon: gor.tenTon || (ten === "ten3" || ten === "ten6" ? [1.5, 1.42, 1.36] : sec(["#ffffff", "#f3e2d2", "#e6cbb2", "#fff3ea"], r[3])), sac, sacRenk: gor.sacRenk || (kadin && !koyu ? sec(["#5a3a22", "#c39a62", "#2a1b13", "#8a5f38", "#1a110d", "#d8b67e"], r[4]) : sec(["#1d1512", "#2a1d14", "#120d0a", "#4a3320", "#6a4a2a"], r[4])), boy: gor.boy || 0.985 + r[2] * 0.07, kaleci: kal, dokuBoyut: o.yakin ? 2048 : 1024,
        krampon: gor.krampon || T.krampon || ["#16181b", "#e9ff3f", "#f4f4f4", "#ff5226", "#16181b", "#3fd0ff"][Math.floor(r[1] * 6)], eldiven: gor.eldiven || T.eldiven, forma: { ...T, renk: T.renk, sort: T.sort || T.renk, corap: T.corap || T.renk, no: o.no, ad: o.ad, font: S.font } });
      p.R = HR.referans(p.eklem, p.ad); p.o = o; p.h0 = p.eklem[0][1]; p.tohum = r[0]; { const c = Math.floor(r[0] * 7919), D = HR.DUR_CESIT[kal ? 0 : c % 4]; p.dur = c & 8 ? HR.aynala(D) : D; } scene.add(p.grup); this.kisiler.push(p); this.id[o.id] = p;
    });
    this.v = V(); this.gecici = V();
    this.topKur(); const fotolu = S.foto ? this.kisiler.filter((p) => p.o.eklem) : [], sakla = fotolu.map((p) => ({ yol: p.o.yol.map((q) => q.slice()), kilit: p.o.kilit && p.o.kilit.slice(), eylem: (p.o.eylem || []).map((e) => ({ ...e })) })); for (const p of this.kisiler) this.izKur(p); this.topBitir(); for (const p of this.kisiler) this.yonKur(p); this.donusKur();
    if (fotolu.length) {                                                         // önce boylar fotoğraftan, sonra yollar o boyla yeniden, en son duruşlar
      this.fotoDurus(true); fotolu.forEach((p, i) => { Object.assign(p.o, sakla[i]); this.izKur(p); }); for (const p of fotolu) this.yonKur(p); this.fotoDurus();
    } else if (S.temizle !== false) this.temizle();
  }
  /** Topla oyuncunun en küçük açıklığı (m, eksi = iç içe); kapsül gövde. */
  aciklik(p, top) {
    const k = p.olcek, a = this.gecici, b = V(), ab = V(), c = V(); let en = 9;
    for (const [x, y, r] of KAPSUL) { p.kemik[x].getWorldPosition(a); p.kemik[y].getWorldPosition(b); ab.subVectors(b, a); c.subVectors(top, a); const t = sik(c.dot(ab) / Math.max(1e-9, ab.lengthSq()), 0, 1); en = Math.min(en, c.addScaledVector(ab, -t).length() - r * k - TOP_R); }
    p.kemik.kafa.localToWorld(a.set(0, 0.1, 0.02)); return Math.min(en, a.distanceTo(top) - 0.105 * k - TOP_R);
  }
  /** Havadaki ya da yerden giden top kimsenin içinden geçmesin: yolu kesen oyuncu bir adım yana alınır (en çok 0,7 m). Vuranlara dokunmaz. */
  temizle() {
    const top = V(), hepsi = this.kisiler, vuran = new Set(hepsi.filter((p) => p.o.eylem.some((e) => e.hedef && e.tur !== "ucus")));
    for (const q of this.parca) {
      if (q.tur !== "ucus" && q.tur !== "yer") continue; const a = q.p0 || q.a.toArray(), dx = q.p1[0] - a[0], dz = q.p1[2] - a[2], l = Math.hypot(dx, dz) || 1, nx = -dz / l, nz = dx / l;
      for (const p of hepsi) {
        if (vuran.has(p)) continue; let kay = 0; for (let tur = 0; tur < 5; tur++) {
          let en = 9, taraf = 1; for (let g = q.g0 + 0.03; g < q.g1 - 0.01; g += 1 / 90) { this.topYeri(g, top); const ux = p.iz.oku(p.iz.x, g) - top.x, uz = p.iz.oku(p.iz.z, g) - top.z; if (Math.hypot(ux, uz) > 2.4 || top.y > 2.9) continue; this.kisiler = [p]; this.kur(g); const u = this.aciklik(p, top); if (u < en) { en = u; taraf = ux * nx + uz * nz >= 0 ? 1 : -1; } }
          if (en > 0.03 || kay > 0.7) break; const m = Math.min(0.3, 0.09 - en) * (kay ? Math.sign(p.kayma) : taraf); p.kayma = (p.kayma || 0) + m; kay += Math.abs(m);
          p.o.yol = p.o.yol.map((r) => [r[0], r[1] + nx * m, r[2] + nz * m]); for (const e of p.o.eylem) if (e.hedef) { e.hedef = [e.hedef[0] + nx * m, e.hedef[1], e.hedef[2] + nz * m]; delete e.bas; } this.izKur(p); this.yonKur(p);
        }
      }
    } this.kisiler = hepsi;
  }
  /** Fotoğrafta eklemleri okunan oyuncular: g = 0'daki duruşları fotoğraftan çözülür. */
  fotoDurus(boyCoz = false) {
    const L = this.kisiler.filter((p) => p.o.eklem), eski = L.map((p) => p.o.sabitPoz); L.forEach((p) => { p.o.sabitPoz = null; }); this.kur(0); const D = L.map((p) => ({ ...p.durum, poz: Float32Array.from(p.durum.poz) })); this.fotoHata = {};
    L.forEach((p, i) => { const e = eski[i], d = D[i]; if (e && !p.o.eylem.length) { d.poz = e.dongu ? this.adim(p, e.dongu, e.faz || 0) : e.eylem ? HR.eylemPozu(e.eylem, e.an || 0, e.ters).p : d.poz; } const r = pozBul(this, p, p.o.eklem, this.S.foto, d, { yerde: p.o.yerde, boyCoz, alcak: !p.o.eylem.length }); if (boyCoz) { p.o.sabitPoz = eski[i]; return; } p.o.sabitPoz = { dizi: r.poz, y: r.y, g: 0, sure: 0.04, gecis: p.o.eklemGecis ?? 0.28 }; this.fotoHata[p.o.id] = [+r.hata.toFixed(2), r.adet, +r.pxMetre.toFixed(1), +p.olcek.toFixed(3)]; });
  }
  // ------------------------------------------------ FK yardımcıları
  ayakAlt(p) { let alt = 9; const v = this.gecici; for (const y of ["R", "L"]) for (const [b, a, c, d] of [["ayak", 0, -0.075, -0.055], ["burun", 0, -0.026, 0], ["burun", 0, -0.03, 0.07]]) { v.set(a, c, d); p.kemik[b + y].localToWorld(v); alt = Math.min(alt, v.y); } return alt; }
  /** Diz üstü duruşta en alçak nokta: diz kapağı ya da ayak sırtı. */
  dizAlt(p) { let alt = 9; const v = this.gecici, k = p.olcek; for (const y of ["R", "L"]) for (const [b, a, c, d, r] of [["baldir", 0, 0, 0, 0.056], ["ayak", 0, 0.012, 0.055, 0.012], ["burun", 0, 0.018, 0.045, 0.006]]) { v.set(a, c, d); p.kemik[b + y].localToWorld(v); alt = Math.min(alt, v.y - r * k); } return alt; }
  /** Oyuncuyu kök konumu (x,y,z) ve yönle yerleştirir (y = kalça yüksekliği, ölçekli). */
  yerlestir(p, poz, x, y, z, yon) { const k = p.olcek; p.grup.position.set(x, 0, z); p.grup.rotation.set(0, 0, 0); this.v.set(poz[1], y / k, poz[2]); HR.pozUygula(p.kemik, p.R, poz, this.v, yon); p.grup.updateMatrixWorld(true); }
  nokta(p, tur, ayna) {                                                          // vuruş noktası: ayak üstü / iç, alın, iki elin ortası
    const v = V(); if (tur === "ayak") { v.set(0, -0.035, 0.055); return p.kemik["ayak" + (ayna ? "L" : "R")].localToWorld(v); } if (tur === "ayakic") { v.set(ayna ? -0.05 : 0.05, -0.045, 0.045); return p.kemik["ayak" + (ayna ? "L" : "R")].localToWorld(v); }
    if (tur === "alin") { v.set(0, 0.115, 0.115); return p.kemik.kafa.localToWorld(v); }
    const a = V(), e = p.eklem; void e; return p.kemik.elR.localToWorld(v.fromArray(p.avuc.R)).add(p.kemik.elL.localToWorld(a.fromArray(p.avuc.L))).multiplyScalar(0.5);
  }
  // ------------------------------------------------ top: parçalar
  topKur() { this.parca = (this.S.top || []).map((q) => ({ ...q })); }
  topBitir() {                                                                   // uçuş parçalarının başlangıç hızları, fizik parçalarının tablosu
    let son = null; for (const q of this.parca) {
      if (!q.p0 && son) q.p0 = son; const p0 = V(...(q.p0 || [0, TOP_R, 0])), T = q.g1 - q.g0;
      if (q.tur === "ucus") { const p1 = V(...q.p1); q.v0 = V((p1.x - p0.x) / T, (p1.y - p0.y) / T + (YC * T) / 2 * (q.yercekimi ?? 1), (p1.z - p0.z) / T); q.a = p0; q.b = p1; const d = V(p1.x - p0.x, 0, p1.z - p0.z).normalize(); q.yan = V(-d.z, 0, d.x); son = q.p1; }
      else if (q.tur === "fizik") { this.fizik(q, p0, V(...q.v0)); const z = q.tablo.length - 1; son = q.tablo[z].toArray(); }
      else if (q.tur === "dur") son = q.p0; else if (q.tur === "ayakta") son = null;
    }
  }
  fizik(q, p, v) {                                                               // sekme, sürtünme, file; 240 Hz adım, 60 Hz kayıt
    const n = Math.ceil((q.g1 - q.g0) * HZ) + 1, dt = 1 / 240; p = p.clone(); v = v.clone(); q.tablo = [p.clone()]; const kale = (p) => Math.abs(p.x) > 52.5 && Math.abs(p.z) < 3.66 + 0.1 && p.y < 2.5;
    for (let i = 1; i < n; i++) { for (let k = 0; k < 4; k++) {
      v.y -= YC * dt; const hz = v.length(); v.multiplyScalar(1 - 0.012 * hz * dt); p.addScaledVector(v, dt);
      if (p.y < TOP_R) { p.y = TOP_R; if (v.y < -0.4) { v.y = -v.y * 0.62; v.x *= 0.8; v.z *= 0.8; } else { v.y = 0; const y = Math.hypot(v.x, v.z), y2 = Math.max(0, y - 1.6 * dt); if (y > 1e-4) { v.x *= y2 / y; v.z *= y2 / y; } } }
      if (kale(p)) { const s = Math.sign(p.x), arka = 52.5 + 2.0 - 0.25 * (p.y / 2.44); if (Math.abs(p.x) > arka) { p.x = s * arka; if (v.x * s > 0) { v.x *= -0.12; v.z *= 0.35; v.y *= 0.5; } } if (Math.abs(p.z) > 3.5) { p.z = Math.sign(p.z) * 3.5; v.z *= -0.12; v.x *= 0.4; } if (p.y > 2.35 - 0.4 * (Math.abs(p.x) - 52.5) / 2) { v.y = Math.min(v.y, 0) * 0.3; } }
    } q.tablo.push(p.clone()); }
  }
  donusKur() {                                                                   // topun dönüşü: yerde yuvarlanma, havada falso (60 Hz tablo)
    const n = Math.ceil((this.g1 - this.g0) * HZ) + 1, a = V(), b = V(), w = V(), q = new THREE.Quaternion(), d = new THREE.Quaternion(), T = [q.clone()]; for (let i = 1; i < n; i++) { const g = this.g0 + i / HZ; this.topYeri(g - 1 / HZ, a); this.topYeri(g, b); const p = this.parcaAn(g); w.set(b.z - a.z, 0, -(b.x - a.x)).divideScalar(TOP_R);
      if (p && (p.tur === "ucus" || (p.tur === "fizik" && b.y > TOP_R + 0.05))) { const l = Math.hypot(w.x, w.z); w.multiplyScalar(l > 0 ? -Math.min(l, 0.32) / l : 0); w.y = p.kavis ? Math.sign(p.kavis) * 0.42 : 0.05; } const aci = w.length(); if (aci > 1e-5) q.premultiply(d.setFromAxisAngle(w.divideScalar(aci), aci)); T.push(q.clone()); } this.donT = T; }
  topDonus(g) { const T = this.donT, i = sik((g - this.g0) * HZ, 0, T.length - 1), k = Math.min(T.length - 2, Math.floor(i)); return T[k].clone().slerp(T[k + 1], i - k); }
  parcaAn(g) { let q = this.parca[0]; for (const r of this.parca) if (g >= r.g0 - 1e-6) q = r; return q; }
  topYeri(g, v = V()) {
    const P = this.parca; if (!P.length) return v.set(0, TOP_R, 0); let q = P[0]; for (const r of P) if (g >= r.g0 - 1e-6) q = r;
    const t = sik(g, q.g0, q.g1) - q.g0, T = q.g1 - q.g0;
    if (q.tur === "ucus") { const f = t / T, h = q.hizlanma ? f * (1 + q.hizlanma * (1 - f)) : f; v.set(lerp(q.a.x, q.b.x, h), q.a.y + q.v0.y * t - (YC * t * t) / 2 * (q.yercekimi ?? 1), lerp(q.a.z, q.b.z, h)); if (q.kavis) v.addScaledVector(q.yan, q.kavis * 4 * f * (1 - f)); v.y = Math.max(TOP_R, v.y); return v; }
    if (q.tur === "yer") { const a = q.p0, b = q.p1, f = t / T, h = f * (1.35 - 0.35 * f); return v.set(lerp(a[0], b[0], h), TOP_R, lerp(a[2], b[2], h)); }
    if (q.tur === "fizik") { const i = t * HZ, k = Math.min(q.tablo.length - 2, Math.floor(i)); return v.copy(q.tablo[k]).lerp(q.tablo[k + 1], sik(i - k, 0, 1)); }
    if (q.tur === "ayakta") { const p = this.id[q.oyuncu], z = p.iz, u = q.uzak ?? 0.55, y = z.oku(z.yon, g) * Math.PI / 180, vur = Math.abs(Math.sin(z.oku(z.faz, g) * Math.PI * 2)); v.set(z.oku(z.x, g) + Math.sin(y) * (u + 0.25 * vur), TOP_R, z.oku(z.z, g) + Math.cos(y) * (u + 0.25 * vur)); const w = Math.min(0.3, T / 2); if (q.p1 && t > T - w) v.lerp(this.gecici.fromArray(q.p1), yum((t - T + w) / w)); if (q.p0 && t < w) v.lerp(this.gecici.fromArray(q.p0), 1 - yum(t / w)); return v; }
    return v.fromArray(q.p0);
  }
  yolda(o, g) { return pchip(o.yol)(g); }
  // ------------------------------------------------ yol, eylem hizalama
  izKur(p) {
    const o = p.o; o.eylem = o.eylem || []; p.avuc = {}; for (const s of ["R", "L"]) { const e = p.eklem[p.ad.indexOf("el" + s)], b = p.eklem[p.ad.indexOf("bilek" + s)]; const d = V(e[0] - b[0], e[1] - b[1], e[2] - b[2]).normalize().multiplyScalar(0.095); p.avuc[s] = d.toArray(); }
    for (const e of o.eylem) if (e.hedef) {                                      // vuruş uzvu tam topta: kök yeri geriye çözülür
      if (e.tur === "ucus" && e.ters === undefined) { const y = (e.yon ?? (typeof o.yon === "number" ? o.yon : -90)) * Math.PI / 180, k = this.yolda(o, e.g - 0.3); e.ters = (e.hedef[0] - k[0]) * Math.cos(y) - (e.hedef[2] - k[1]) * Math.sin(y) < 0; if (e.yon === undefined) e.yon = y * 180 / Math.PI; }
      const E = HR.EYLEM[e.tur], ep = HR.eylemPozu(e.tur, 0, e.ters), h = V(...e.hedef); if (e.tur === "ucus") { const i = this.parca.findIndex((q) => q.tur === "ucus" && Math.abs(q.g1 - e.g) < 0.2), q = this.parca[i], o0 = q && (q.p0 || (this.parca[i - 1] || {}).p0); if (o0 && V(...q.p1).distanceTo(h) < 0.3) h.addScaledVector(V(...q.p1).sub(V(...o0)).normalize(), 0.1); }        // eller topun arkasında
      const yon = e.yon ?? o.yon ?? 0;
      if (e.tur === "sut" || e.tur === "pas" || e.tur === "kafa") { const q = this.parca.find((q) => Math.abs(q.g0 - e.g) < 0.02 && q.p1), a = (q && (q.p0 || (this.parca[this.parca.indexOf(q) - 1] || {}).p0)) || e.hedef, y = yon * Math.PI / 180, w = q ? V(q.p1[0] - a[0], 0, q.p1[2] - a[2]) : V(Math.sin(y), 0, Math.cos(y)); if (w.lengthSq() > 1e-6) h.addScaledVector(w.normalize(), { sut: -0.17, pas: -0.14, kafa: -0.1 }[e.tur]); }   // uzuv topun arkasına değer, içine girmez
      if (e.tur === "ucus") { ep.p[HR.kanal("kok", "yat")] *= lerp(1.12, 0.66, sik((h.y - 0.25) / 1.9, 0, 1)); }
      this.yerlestir(p, ep.p, 0, p.h0 * p.olcek + ep.p[0] * p.olcek, 0, yon); let y0 = (p.h0 + ep.p[0]) * p.olcek; if (e.tur !== "ucus") y0 -= this.ayakAlt(p) - ep.z;
      const n = this.nokta(p, { sut: "ayak", pas: "ayakic", kafa: "alin", ucus: "el" }[e.tur] || "ayak", e.ters), k = V(h.x - n.x, h.y - n.y + (p.h0 + ep.p[0]) * p.olcek, h.z - n.z); e.kok = k; void E; void y0;
      if (e.tur === "kafa") { const g_ = this.ayakAlt(p); e.ziplama = Math.max(0.05, h.y - (n.y - g_)); }
      if (e.tur === "ucus") { e.bas = e.bas || o.yol[0].slice(1); }
      else { o.yol = o.yol.filter((q) => Math.abs(q[0] - e.g) > 0.18); o.yol.push([e.g, k.x, k.z]); o.yol.sort((a, b) => a[0] - b[0]); (o.kilit = o.kilit || []).push(e.g); o.kilit.sort((a, b) => a - b); }
    }
    p.iz = new Iz(o, this.g0, this.g1);
  }
  yonKur(p) {                                                                     // baktığı yön ve adım fazı
    const o = p.o, z = p.iz, n = z.n, bx = new Float32Array(n), bz = new Float32Array(n), t = V(), yonK = Array.isArray(o.yon) ? o.yon : null;
    for (let i = 0; i < n; i++) {
      const g = z.g0 + i / HZ, h = Math.hypot(z.vx[i], z.vz[i]); let ax, az;
      if (yonK) { let a = yonK[0], b = yonK[yonK.length - 1]; for (let k = 0; k < yonK.length - 1; k++) if (g >= yonK[k][0] && g <= yonK[k + 1][0]) { a = yonK[k]; b = yonK[k + 1]; } const f = b[0] > a[0] ? yum((g - a[0]) / (b[0] - a[0])) : 0, y = (a[1] + aciFark(a[1], b[1]) * f) * Math.PI / 180; ax = Math.sin(y); az = Math.cos(y); }
      else if (typeof o.yon === "number") { ax = Math.sin(o.yon * Math.PI / 180); az = Math.cos(o.yon * Math.PI / 180); } else { this.topYeri(g, t); ax = t.x - z.x[i]; az = t.z - z.z[i]; const l = Math.hypot(ax, az) || 1; ax /= l; az /= l; }
      const w = o.yanKos ? 0 : yum((h - 0.7) / 1.8); bx[i] = lerp(ax, h > 0.05 ? z.vx[i] / h : ax, w); bz[i] = lerp(az, h > 0.05 ? z.vz[i] / h : az, w);
      for (const e of o.eylem) if (e.yon !== undefined) { const E = HR.EYLEM[e.tur], q = yum((g - e.g - E.bas + 0.25) / 0.3) * yum((e.g + (e.tutYon ?? Math.min(E.son, E.tutYon ?? 0.5)) + 0.3 - g) / 0.4); if (q > 0) { bx[i] = lerp(bx[i], Math.sin(e.yon * Math.PI / 180), q); bz[i] = lerp(bz[i], Math.cos(e.yon * Math.PI / 180), q); } }
    }
    const sx = gauss(bx, 6), sz = gauss(bz, 6); let y0 = Math.atan2(sx[0], sz[0]) * 180 / Math.PI; for (let i = 0; i < n; i++) { const y = Math.atan2(sx[i], sz[i]) * 180 / Math.PI; y0 += aciFark(y0, y); z.yon[i] = y0; }
    z.yon = gauss(donusSinir(z.yon, 520), 3); this.basisKur(p); this.basKur(p);
    let f = p.tohum; for (let i = 0; i < n; i++) { const h = Math.hypot(z.vx[i], z.vz[i]), ile = (z.vx[i] * Math.sin(z.yon[i] * Math.PI / 180) + z.vz[i] * Math.cos(z.yon[i] * Math.PI / 180)) < -0.2 ? -1 : 1; if (h > 0.05) f += ile * (h / HZ) / HR.hizKarisimi(h).boy; z.faz[i] = f; }
    if (o.kare) { const i = sik(Math.round((o.kare.g - z.g0) * HZ), 0, n - 1), d = (o.kare.faz ?? z.faz[i]) - z.faz[i]; for (let k = 0; k < n; k++) z.faz[k] += d; }
    this.fazKur(p); z.wK = gauss(Float32Array.from({ length: n }, (_, i) => yum((Math.hypot(z.vx[i], z.vz[i]) - 0.25) / 0.9)), Math.round(HZ * 0.09));      // ani duruş ve dönüşte bacaklar koşudan duruşa zıplamasın
    const donus = new Float32Array(n), ivme = new Float32Array(n); for (let i = 1; i < n - 1; i++) { donus[i] = (z.yon[i + 1] - z.yon[i - 1]) * HZ / 2; ivme[i] = (Math.hypot(z.vx[i + 1], z.vz[i + 1]) - Math.hypot(z.vx[i - 1], z.vz[i - 1])) * HZ / 2; } z.donus = gauss(donus, 6); z.ivme = gauss(ivme, 6);
    p.duz = {}; p.yuk = {}; for (const tur of Object.keys(HR.DONGU)) this.donguKur(p, tur);
  }
  /** Adımları vuruşa uydurur: fark, vuruştan önceki en çok 2 sn'lik koşuya yayılır; vuruşun içinde (koşu görünmezken) çıkış fazına geçilir. */
  fazKur(p) {
    const z = p.iz, n = z.n, kare = (g) => sik(Math.round((g - z.g0) * HZ), 0, n - 1), fark = (d, yari) => { const m = yari ? 0.5 : 1; return d - Math.round(d / m) * m; }; let son = 0;
    for (const e of p.o.eylem.filter((q) => EYLEM_FAZ[q.tur]).sort((a, b) => a.g - b.g)) {
      const [t0, f0, t1, f1, yari] = EYLEM_FAZ[e.tur], h = e.hiz || 1, ek = e.ters && !yari ? 0.5 : 0, i0 = kare(e.g + t0 / h), im = kare(e.g), i1 = kare(e.g + t1 / h), bas = Math.max(son, i0 - 2 * HZ);
      const d0 = fark(f0 + ek - z.faz[i0], yari); for (let i = bas; i < im; i++) z.faz[i] += d0 * (i >= i0 ? 1 : yum((i - bas) / Math.max(1, i0 - bas)));
      const d1 = fark(f1 + ek - z.faz[i1], yari); for (let i = im; i < n; i++) z.faz[i] += d1; son = i1;
    }
  }
  /** Vuruşta destek ayağı, kafa vuruşunda iki ayak yere bastığı sürece yerinde kalır. Yolla duruş arasındaki fark önceki ve sonraki koşuya yayılır (sıçrama olmaz). */
  basisKur(p) {
    const o = p.o, z = p.iz, n = z.n, W = []; for (const e of o.eylem) for (const [a, b, c, ayak] of (e.hedef && BASIS[e.tur]) || []) W.push({ e, ayak, c: e.g + c, i0: Math.ceil((e.g + a - z.g0) * HZ), i1: Math.floor((e.g + b - z.g0) * HZ) });
    const L = W.filter((w) => w.i0 >= 0 && w.i1 < n && w.i1 > w.i0).sort((a, b) => a.i0 - b.i0); if (!L.length) return;
    const yer = (w, g) => { const q = HR.eylemPozu(w.e.tur, (g - w.e.g) * (w.e.hiz || 1), w.e.ters), v = this.gecici; this.yerlestir(p, q.p, 0, p.h0 * p.olcek, 0, z.oku(z.yon, g)); let x = z.oku(z.x, g), y = z.oku(z.z, g); const A = w.ayak === 1 ? [w.e.ters ? "R" : "L"] : ["R", "L"]; for (const k of A) { p.kemik["burun" + k].getWorldPosition(v); x += v.x / A.length; y += v.z / A.length; } return [x, y]; };
    for (const w of L) { const c = yer(w, w.c); w.k = []; for (let i = w.i0; i <= w.i1; i++) { const q = yer(w, z.g0 + i / HZ); w.k.push([c[0] - q[0], c[1] - q[1]]); } }
    const kx = new Float32Array(n), kz = new Float32Array(n), kilit = (o.kilit || []).filter((g) => !o.eylem.some((e) => Math.abs(e.g - g) < 1e-6)).map((g) => Math.round((g - z.g0) * HZ)), boy = (c) => HZ * sik(Math.hypot(...c) * 1.15, 0.35, 1.3);
    for (let s = 0; s <= L.length; s++) {
      const o0 = L[s - 1], o1 = L[s], a = o0 ? o0.i1 : 0, b = o1 ? o1.i0 : n - 1; if (o1) o1.k.forEach((c, i) => { kx[o1.i0 + i] = c[0]; kz[o1.i0 + i] = c[1]; });
      if (o0) { const c = o0.k[o0.k.length - 1], son = Math.min(b, ...kilit.filter((i) => i > a)), m = Math.max(1, Math.min(son - a, boy(c))); for (let i = a + 1; i < b; i++) { const f = 1 - yum((i - a) / m); kx[i] += c[0] * f; kz[i] += c[1] * f; } }
      if (o1) { const c = o1.k[0], bas = Math.max(a, ...kilit.filter((i) => i < b)), m = Math.max(1, Math.min(b - bas, boy(c))); for (let i = a + (o0 ? 1 : 0); i < b; i++) { const f = yum((i - b + m) / m); kx[i] += c[0] * f; kz[i] += c[1] * f; } }
    }
    for (let i = 0; i < n; i++) { z.x[i] += kx[i]; z.z[i] += kz[i]; } z.hizla();
  }
  /** Başın topa (ya da basKisi'ye) dönüşü. Top arkaya geçince baş önüne döner; dönüş hızı sınırlıdır. */
  basKur(p) {
    const o = p.o, z = p.iz, n = z.n, D = new Float32Array(n), E = new Float32Array(n), t = V(), B = o.basKisi && this.id[o.basKisi[1]];
    for (let i = 0; i < n; i++) {
      const g = z.g0 + i / HZ, wT = typeof o.basTop === "number" ? 1 - yum((g - o.basTop) / 0.45) : o.basTop === false ? 0 : 1, wB = B && B.iz ? yum((g - o.basKisi[0]) / 0.45) : 0; this.topYeri(g, t);      // basTop sayı: o ana kadar topa bakar; basKisi [g, id]: o andan sonra o oyuncuya
      for (const [w, bx, bh, bz] of [[wT * (1 - wB), t.x, t.y, t.z], ...(wB > 0 ? [[wB, B.iz.oku(B.iz.x, g), 1.15, B.iz.oku(B.iz.z, g)]] : [])]) if (w > 0) { const f = aciFark(z.yon[i], Math.atan2(bx - z.x[i], bz - z.z[i]) * 180 / Math.PI), uz = Math.hypot(bx - z.x[i], bz - z.z[i]), on = w * (1 - yum((Math.abs(f) - 105) / 60)); D[i] += sik(f, -75, 75) * on; E[i] += sik(Math.atan2(1.6 - bh, Math.max(uz, 0.8)) * 180 / Math.PI, -35, 40) * on; }
    } z.basD = gauss(donusSinir(D, 640), 4); z.basE = gauss(donusSinir(E, 420), 4);
  }
  /** Basan ayak yerde kaymasın diye uyluk düzeltmesi + kalça yüksekliği (basışta ayak yerde, uçuşta balistik). */
  donguKur(p, tur) {
    const T = HR.DONGU[tur], M = 40, sur = T.boy / T.hiz, son = Math.round(T.temas * M), d = new Float32Array(M), e = new Float32Array(M), v = this.gecici, h = p.h0 * p.olcek; p.duz[tur] = [d, e];
    for (let tekrar = 0; tekrar < 3; tekrar++) {
      const zf = [], xf = [], hh = []; for (let i = 0; i <= son; i++) { this.yerlestir(p, this.adim(p, tur, i / M), 0, h, 0, 0); p.kemik.burunR.getWorldPosition(v); zf.push(v.z + T.boy * i / M); xf.push(v.x); hh.push(h - v.y); }
      const ort = (L) => L.reduce((a, b) => a + b, 0) / L.length, c = ort(zf), cx = ort(xf); for (let i = 0; i <= son; i++) { d[i] = sik(d[i] + (c - zf[i]) / hh[i] * 180 / Math.PI, -16, 16); e[i] = sik(e[i] - (cx - xf[i]) / hh[i] * 180 / Math.PI, -8, 8); }
      const S = Math.max(3, Math.round((M - son) * 0.3)); for (let i = son + 1; i < M; i++) { const a = 1 - yum((i - son) / S), b = 1 - yum((M - i) / S); d[i] = d[son] * a + d[0] * b; e[i] = e[son] * a + e[0] * b; }
    }
    const y = []; for (let i = 0; i < M; i++) { this.yerlestir(p, this.adim(p, tur, i / M), 0, h, 0, 0); y.push(h - this.ayakAlt(p)); }
    const a = y.slice(); if (T.temas < 0.5) for (let i = 0; i < M; i++) { const f = (i / M) % 0.5; if (f > T.temas) { const u = (f - T.temas) / (0.5 - T.temas), yari = i / M >= 0.5 ? M / 2 : 0, i0 = son + yari, tf = (0.5 - T.temas) * sur; y[i] = lerp(a[i0 % M], a[(M / 2 + yari) % M], u) + (YC / 2) * u * (1 - u) * tf * tf; } }
    p.yuk[tur] = y;
  }
  adim(p, tur, faz) { const a = HR.adimPozu(tur, faz), [d, e] = p.duz[tur], M = d.length, oku = (d, f) => { const q = ((f % 1) + 1) % 1 * M, i = Math.floor(q); return lerp(d[i % M], d[(i + 1) % M], q - i); }; a[UR] += oku(d, faz); a[UL] += oku(d, faz + 0.5); a[UR + 1] += oku(e, faz); a[UL + 1] += oku(e, faz + 0.5); return a; }
  yukseklik(p, k, faz) { const oku = (tur) => { const T = p.yuk[tur], M = T.length, q = ((faz % 1) + 1) % 1 * M, i = Math.floor(q); return lerp(T[i % M], T[(i + 1) % M], q - i); }; return lerp(oku(k.a), oku(k.b), k.f); }
  // ------------------------------------------------ bir an
  kur(g) {
    const top = this.topYeri(g, V()), HRk = HR.kanal; this.topP = top;
    for (const p of this.kisiler) {
      const o = p.o, z = p.iz, vx = z.oku(z.vx, g), vz = z.oku(z.vz, g), h = Math.hypot(vx, vz), faz = z.oku(z.faz, g), yon = z.oku(z.yon, g); let x = z.oku(z.x, g), zz = z.oku(z.z, g);
      let D = (o.durus !== "dur" && HR.DURUS[o.durus]) || p.dur; if (Array.isArray(o.durus)) { D = HR.DURUS[o.durus[0][1]] || D; for (const q of o.durus.slice(1)) if (g > q[0]) D = HR.karistir(D, HR.DURUS[q[1]] || HR.DURUS.dur, yum((g - q[0]) / (q[2] ?? 0.5))); }
      const wK = z.oku(z.wK, g), k = HR.hizKarisimi(h), kos = HR.karistir(this.adim(p, k.a, faz), this.adim(p, k.b, faz), k.f), poz = HR.karistir(D, kos, wK);
      // nefes ve küçük salınım, ivme ve viraj yatması
      const s = p.tohum * 6.28; poz[HRk("gogus", "one")] += 1.2 * Math.sin(g * 1.9 + s) * (1 - wK); poz[HRk("bel", "yat")] += 1.5 * Math.sin(g * 0.7 + s) * (1 - wK); poz[HRk("kok", "one")] += sik(z.oku(z.ivme, g) * 2.2, -12, 12) * wK; poz[HRk("kok", "yat")] += sik(h * z.oku(z.donus, g) * Math.PI / 180 / YC * 50, -22, 22) * wK;
      let y; if (wK < 0.999) { this.yerlestir(p, poz, x, p.h0 * p.olcek, zz, yon); y = lerp(p.h0 * p.olcek - this.ayakAlt(p), this.yukseklik(p, k, faz), wK); } else y = this.yukseklik(p, k, faz);
      { const d = z.oku(z.basD, g), eg = z.oku(z.basE, g); poz[HRk("boyun", "don")] += d * 0.35; poz[HRk("kafa", "don")] += d * 0.4; poz[HRk("gogus", "don")] += d * 0.12; poz[HRk("kafa", "one")] += eg * 0.45; poz[HRk("boyun", "one")] += eg * 0.25; }   // baş topa döner (basKur)
      let son = poz;
      const sabit = () => { const P = o.sabitPoz, gc = Array.isArray(P.gecis) ? P.gecis[g < P.g ? 0 : 1] : P.gecis ?? 0.35, w = P.g === undefined ? 1 : 1 - yum((Math.abs(g - P.g) - (P.sure ?? 0.05)) / gc); if (w > 0) { if (P.dizi) { son = HR.karistir(son, P.dizi, w); y = lerp(y, P.y, w); return; } son = HR.karistir(son, P.dongu ? this.adim(p, P.dongu, P.faz || 0) : P.eylem ? HR.eylemPozu(P.eylem, P.an || 0, P.ters).p : HR.poz(P.poz || {}, P.taban ? HR.DURUS[P.taban] : undefined), w); this.yerlestir(p, son, x, p.h0 * p.olcek, zz, yon); y = lerp(y, p.h0 * p.olcek - this.ayakAlt(p) + (P.yuk || 0), w); } };
      if (o.sabitPoz && !o.eylem.length) sabit();
      for (const e of o.eylem) {
        const q = HR.eylemPozu(e.tur, (g - e.g) * (e.hiz || 1), e.ters); if (!q || q.w <= 0) continue;
        if (e.tur === "ucus") { this.ucus(p, e, q, g, son, { x, y, zz, yon }); son = p.sonPoz; x = p.sonX; y = p.sonY; zz = p.sonZ; continue; }
        if (q.ustGovde) { const a = son.slice(); HR.karistir(son, q.p, q.w, a); for (const [i, [kk]] of HR.KANAL.entries()) if (/kok|uyluk|diz|ayak|burun|bel/.test(kk)) a[i] = son[i]; son = a; continue; }
        if (e.tur === "sut" || e.tur === "pas") { const d = z.oku(z.basD, g); for (const [k, m] of [["boyun", 0.35], ["kafa", 0.4]]) q.p[HRk(k, "don")] = sik(q.p[HRk(k, "don")] + d * m, -42, 42); }        // vuruşa girerken de baş topta kalır
        son = HR.karistir(son, q.p, q.w); this.yerlestir(p, son, x, p.h0 * p.olcek, zz, yon); const zip = e.ziplama !== undefined && q.z > 0 ? q.z / HR.EYLEM[e.tur].zipla.yuk * e.ziplama / 0.92 : q.z; y = lerp(y, p.h0 * p.olcek - (HR.EYLEM[e.tur].diz ? this.dizAlt(p) : this.ayakAlt(p)) + zip, q.w);
      }
      if (o.sabitPoz && o.eylem.length) sabit();                                // fotoğraftaki duruş, eylemin üstüne biner
      y -= 0.014; this.yerlestir(p, son, x, y, zz, yon); p.yer = V(x, 0, zz); p.yonD = yon; p.hiz = h; p.durum = { poz: son, x, y, z: zz, yon };        // krampon çimin içine oturur (1,4 cm)
    }
    return top;
  }
  ucus(p, e, q, g, once, d) {                                                     // kaleci uçuşu: el topa g anında varır; kök balistik
    const t = (g - e.g) * (e.hiz || 1), k = p.olcek, egim = lerp(1.12, 0.66, sik((e.hedef[1] - 0.25) / 1.9, 0, 1)), poz = q.p; poz[HR.kanal("kok", "yat")] *= t > 0.1 ? lerp(egim, 1, yum((t - 0.1) / 0.25)) : lerp(1, egim, yum((t + 0.4) / 0.35));
    const y0 = (p.h0 - 0.16) * k, y1 = e.kok.y, KALK = -0.24, IN = Math.max(0.24, 0.02 + Math.sqrt(2 * Math.max(0.05, y1 - 0.2) / YC)); let y, f;
    if (t < KALK) { y = null; f = 0.22 * yum((t + 0.62) / 0.38); } else { f = 0.22 + 0.78 * (1 - Math.pow(1 - sik((t - KALK) / -KALK, 0, 1), 1.15)); const vy = (y1 - y0) / -KALK + (YC / 2) * -KALK; if (t <= 0) { const s = t - KALK; y = y0 + vy * s - (YC / 2) * s * s; } else { const v0 = vy - YC * -KALK, yy = y1 + v0 * t - (YC / 2) * t * t; y = Math.max(0.185 * k, yy); if (t > IN) y = 0.185 * k + 0.03 * Math.exp(-(t - IN) * 7) * Math.abs(Math.sin((t - IN) * 16)); } }
    const iz = p.iz, gk = Math.min(g, e.g + KALK / (e.hiz || 1)), x0 = iz.oku(iz.x, gk), z0 = iz.oku(iz.z, gk), ileri = t > 0 ? 0.55 * (1 - Math.exp(-t * 3.2)) : 0, hx = e.hedef[0] - e.kok.x, hz = e.hedef[2] - e.kok.z, l = Math.hypot(hx, hz) || 1;       // yerden kalkınca koşu yolu biter
    const x = lerp(x0, e.kok.x, f) + hx / l * ileri, z = lerp(z0, e.kok.z, f) + hz / l * ileri, son = HR.karistir(once, poz, q.w);
    if (y === null) { this.yerlestir(p, son, x, p.h0 * k, z, d.yon); y = p.h0 * k - this.ayakAlt(p); }
    p.sonPoz = son; p.sonX = lerp(d.x, x, Math.min(1, q.w * 1.6)); p.sonZ = lerp(d.zz, z, Math.min(1, q.w * 1.6)); p.sonY = t > KALK ? y : lerp(d.y, y, q.w);
  }
}
