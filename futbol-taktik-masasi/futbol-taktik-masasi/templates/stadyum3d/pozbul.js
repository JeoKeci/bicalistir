// Fotoğraftaki duruş: oyuncunun fotoğrafta okunan eklem noktalarından (piksel) 3B poz çözer.
// Levenberg–Marquardt; anatomik sınırlar + başlangıç duruşuna gevşek bağ. Aynı girdi hep aynı sonucu verir.
//
// nokta = { kafa:[px,py], omuzR, omuzL, dirsekR, dirsekL, elR, elL, kalcaR, kalcaL, dizR, dizL, ayakR, ayakL (bilek), burunR, burunL }
//   R/L oyuncunun kendi sağı/solu. Görünmeyen eklem yazılmaz. Üçüncü sayı isteğe bağlı: eklemin gövdeye göre kameraya yakınlığı (m; + yakın, − uzak).
// yerde = "R" | "L" | "RL" | "" : fotoğrafta yere basan ayak(lar); verilmezse en alttaki ayak yere değer
import * as THREE from "three";
import * as HR from "./hareket.js";

const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
const YER = { kafa: ["kafa", 0, 0.09, 0.03], boyun: ["boyun", 0, 0, 0] };
for (const s of ["R", "L"]) Object.assign(YER, { ["omuz" + s]: ["ustkol" + s, 0, 0, 0], ["dirsek" + s]: ["onkol" + s, 0, 0, 0], ["kalca" + s]: ["uyluk" + s, 0, 0, 0], ["diz" + s]: ["baldir" + s, 0, 0, 0], ["ayak" + s]: ["ayak" + s, 0, 0, 0], ["burun" + s]: ["burun" + s, 0, -0.012, 0.05] });
export const NOKTALAR = [...Object.keys(YER), "elR", "elL"];

// kanal, alt sınır, üst sınır, başlangıçtan sapmanın gevşekliği
const ORTAK = [["kok", "x", -0.6, 0.6, 0.16], ["kok", "z", -0.6, 0.6, 0.16], ["kok", "one", -80, 80, 30], ["kok", "don", -120, 120, 30], ["kok", "yat", -110, 110, 30],
  ["bel", "one", -25, 45, 14], ["bel", "don", -25, 25, 10], ["bel", "yat", -25, 25, 10], ["govde", "one", -18, 30, 10], ["govde", "don", -20, 20, 8], ["govde", "yat", -18, 18, 8], ["gogus", "one", -18, 28, 10], ["gogus", "don", -24, 24, 10], ["gogus", "yat", -18, 18, 8],
  ["boyun", "one", -35, 40, 14], ["boyun", "don", -45, 45, 16], ["boyun", "yat", -30, 30, 12]];
const YAN = [["ustkol", "one", -65, 178, 60], ["ustkol", "yan", -12, 150, 45], ["ustkol", "don", -70, 70, 25], ["dirsek", "buk", 0, 148, 45], ["uyluk", "one", -38, 125, 45], ["uyluk", "yan", -20, 65, 20], ["uyluk", "don", -40, 45, 18], ["diz", "buk", 0, 145, 45], ["ayak", "kaldir", -48, 30, 22]];
const DEG = [...ORTAK, ...["R", "L"].flatMap((s) => YAN.map(([k, e, ...r]) => [k + s, e, ...r]))].map(([k, e, lo, hi, s]) => ({ i: HR.kanal(k, e), lo, hi, s, adim: e === "x" || e === "z" ? 0.004 : 0.6 }));

export function fotoKamera(f) {                                                  // dünya → fotoğraf pikseli ve derinlik
  const z = V(...f.ileri).normalize(), x = z.clone().cross(V(...f.yukari)).normalize(), y = x.clone().cross(z), k = V(...f.konum), o = f.yuk / 2 / Math.tan(f.fov * Math.PI / 360), k1 = f.k1 || 0, d = V();
  return (p) => { d.copy(p).sub(k); const D = d.dot(z), a = d.dot(x) / D, b = d.dot(y) / D, q = 1 + k1 * (a * a + b * b); return [f.gen / 2 + o * a * q, f.yuk / 2 - o * b * q, D, o / D]; };
}

function coz(A, b) {                                                             // simetrik pozitif dizge: Cholesky
  const n = b.length, L = A.map((r) => r.slice()), x = b.slice();
  for (let j = 0; j < n; j++) { for (let k = 0; k < j; k++) { const q = L[j][k]; for (let i = j; i < n; i++) L[i][j] -= L[i][k] * q; } const d = Math.sqrt(Math.max(1e-12, L[j][j])); for (let i = j; i < n; i++) L[i][j] /= d; }
  for (let i = 0; i < n; i++) { for (let k = 0; k < i; k++) x[i] -= L[i][k] * x[k]; x[i] /= L[i][i]; } for (let i = n - 1; i >= 0; i--) { for (let k = i + 1; k < n; k++) x[i] -= L[k][i] * x[k]; x[i] /= L[i][i]; } return x;
}

/** durum: { poz, x, y, z, yon } (o anki genel duruş; başlangıç ve bağ). boyCoz: oyuncunun boyunu da çözer (p.olcek değişir). Dönüş: { poz, y, hata (px, kök ortalama kare), adet } */
export function pozBul(oyun, p, nokta, foto, durum, { yerde, birim = 0.045, boyCoz = false, alcak = true } = {}) {
  const goster = fotoKamera(foto), ad = Object.keys(nokta).filter((k) => Array.isArray(nokta[k])), g = V(), B0 = p.olcek, M = DEG.length + 1 + (boyCoz ? 1 : 0); for (const k of ad) if (!NOKTALAR.includes(k)) throw new Error("bilinmeyen eklem noktası: " + k + " (" + NOKTALAR.join(", ") + ")");
  const kokD = V(durum.x, durum.y, durum.z), [, , , olcek] = goster(kokD), taban = V();                       // olcek: px / m
  const yeri = (k) => { if (k === "elR" || k === "elL") { const s = k[2]; return p.kemik["el" + s].localToWorld(g.fromArray(p.avuc[s]).multiplyScalar(0.7)); } const [b, x, y, z] = YER[k]; return p.kemik[b].localToWorld(g.set(x, y, z)); };
  const taban_ = (s) => { let y = 9; for (const [b, a, c, d] of [["ayak", 0, -0.075, -0.055], ["burun", 0, -0.026, 0], ["burun", 0, -0.03, 0.07]]) y = Math.min(y, p.kemik[b + s].localToWorld(taban.set(a, c, d)).y); return y; };
  const kalan = (P, Y, ilk, b = B0) => {
    if (boyCoz) { p.olcek = b; p.grup.scale.setScalar(b); }
    oyun.yerlestir(p, P, durum.x, Y, durum.z, durum.yon); const r = []; p.kemik.kok.getWorldPosition(taban); const Dk = goster(taban)[2];
    for (const k of ad) { const q = nokta[k], s = goster(yeri(k)), w = 1 / (olcek * birim) * (k.startsWith("kalca") || k.startsWith("omuz") ? 0.8 : k.startsWith("burun") ? 0.7 : 1); r.push((s[0] - q[0]) * w, (s[1] - q[1]) * w); if (q.length > 2 && q[2] !== null) r.push((Dk - s[2] - q[2]) / 0.12); }
    { const a = taban_("R"), b = taban_("L"); if (yerde === "R" || yerde === "RL") r.push(a / 0.02); if (yerde === "L" || yerde === "RL") r.push(b / 0.02); if (yerde === undefined || yerde === null) r.push(Math.min(a, b) / 0.03); r.push(Math.max(0, 0.005 - a) / 0.02, Math.max(0, 0.005 - b) / 0.02); if (yerde !== "" && alcak) r.push(a / 0.32, b / 0.32); }      // öne kalkmış ayak ile geride kalan ayak aynı piksele düşer: alçak olan seçilir
    for (const d of DEG) { const x = P[d.i]; r.push((x - ilk[d.i]) / d.s * 0.35, Math.max(0, d.lo - x, x - d.hi) / (d.adim < 0.1 ? 0.03 : 4)); } r.push((Y - durum.y) / 0.5 * 0.35); if (boyCoz) r.push((b - 1) / 0.05, Math.max(0, 0.86 - b, b - 1.14) / 0.01); return r;
  };
  const top = (r) => r.reduce((t, x) => t + x * x, 0); let en = null;
  for (const bas of [durum.poz, HR.karistir(durum.poz, HR.aynala(durum.poz), 1), HR.karistir(durum.poz, HR.DURUS.dur, 0.7)]) {
    const P = Float32Array.from(durum.poz); if (bas !== durum.poz) for (const [i, [k]] of HR.KANAL.entries()) if (/ustkol|dirsek|uyluk|diz|ayak/.test(k)) P[i] = bas[i];
    let Y = durum.y, b = B0, r = kalan(P, Y, durum.poz, b), c = top(r), lam = 0.02;
    for (let tur = 0; tur < 45; tur++) {
      const J = []; for (let j = 0; j < M; j++) { if (j < DEG.length) { const d = DEG[j], x = P[d.i]; P[d.i] = x + d.adim; const q = kalan(P, Y, durum.poz, b); P[d.i] = x; J.push(q.map((v, i) => (v - r[i]) / d.adim)); } else { const boy = j > DEG.length, q = kalan(P, Y + (boy ? 0 : 0.004), durum.poz, b + (boy ? 0.004 : 0)); J.push(q.map((v, i) => (v - r[i]) / 0.004)); } }
      const A = J.map((a) => J.map((b) => { let t = 0; for (let i = 0; i < a.length; i++) t += a[i] * b[i]; return t; })), B = J.map((a) => { let t = 0; for (let i = 0; i < a.length; i++) t -= a[i] * r[i]; return t; }); let oldu = false;
      for (let dene = 0; dene < 7 && !oldu; dene++) {
        const dx = coz(A.map((s, i) => s.map((v, j) => (i === j ? v * (1 + lam) + 1e-9 : v))), B), P2 = Float32Array.from(P); DEG.forEach((d, j) => { P2[d.i] += Math.max(-25, Math.min(25, dx[j])); }); const Y2 = Y + Math.max(-0.2, Math.min(0.2, dx[DEG.length])), b2 = boyCoz ? b + Math.max(-0.05, Math.min(0.05, dx[M - 1])) : b, r2 = kalan(P2, Y2, durum.poz, b2), c2 = top(r2);
        if (c2 < c) { const az = (c - c2) / c; P.set(P2); Y = Y2; b = b2; r = r2; c = c2; lam = Math.max(1e-4, lam * 0.35); oldu = true; if (az < 1e-4) tur = 99; } else lam *= 4;
      }
      if (!oldu) break;
    }
    if (!en || c < en.c) en = { c, P: Float32Array.from(P), Y, b }; if (boyCoz) break;                 // boy için tek başlangıç yeter
  }
  if (boyCoz) { p.olcek = en.b; p.grup.scale.setScalar(en.b); }
  oyun.yerlestir(p, en.P, durum.x, en.Y, durum.z, durum.yon); let h = 0; for (const k of ad) { const s = goster(yeri(k)); h += (s[0] - nokta[k][0]) ** 2 + (s[1] - nokta[k][1]) ** 2; }
  return { poz: en.P, y: en.Y, hata: Math.sqrt(h / ad.length), adet: ad.length, pxMetre: olcek, boy: p.olcek };
}
