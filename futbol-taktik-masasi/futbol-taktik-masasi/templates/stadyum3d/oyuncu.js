// Futbolcu: MakeHuman (CC0) gövdesi, 24 kemik, takım forması. Hareketi hareket.js verir.
import * as THREE from "three";

const PARCA_KIT = ["forma", "sort", "corap"], PARCA_KALECI = ["forma", "uzunkol", "sort", "corap"];

// ---------------------------------------------------------------- dosyalar
async function al(kok, ad, tur) { const r = await fetch(kok + ad); if (!r.ok) throw new Error("dosya yok: " + ad); return tur === "json" ? r.json() : r.arrayBuffer(); }
async function doku(kok, ad, renkli) {
  const im = await createImageBitmap(await (await fetch(kok + ad)).blob(), { premultiplyAlpha: "none", colorSpaceConversion: "none", imageOrientation: "flipY" });
  const t = new THREE.Texture(im); t.flipY = false; t.colorSpace = renkli ? THREE.SRGBColorSpace : THREE.NoColorSpace; t.anisotropy = 8; t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.needsUpdate = true; return t;
}

export async function modelYukle(kok) {
  const [bilgi, bin] = await Promise.all([al(kok, "oyuncu.json", "json"), al(kok, "oyuncu.bin")]); bilgi.kemikler.forEach((k, i) => { KOL.value[i] = /^(ustkol|onkol|bilek|el)[RL]$/.test(k.ad) ? (k.ad.endsWith("R") ? 1 : -1) : 0; });
  const dokular = {}, L = [["ten1", "jpg", 1], ["ten2", "jpg", 1], ["ten3", "jpg", 1], ["ten4", "jpg", 1], ["kumas_n", "jpg", 0], ["sac1", "webp", 1], ["sac2", "webp", 1], ["sac3", "webp", 1], ["sac5", "webp", 1], ["sac6", "webp", 1], ["sac7", "webp", 1], ["ten5", "jpg", 1], ["ten6", "jpg", 1], ["ten7", "jpg", 1], ["kas", "webp", 1], ["goz", "jpg", 1]];
  await Promise.all(L.map(async ([a, u, r]) => { dokular[a] = await doku(kok, `${a}.${u}`, r); }));
  const P = Object.fromEntries(bilgi.parcalar.map((p) => [p.ad, p])), onbellek = new Map();
  const oz = (p, c) => ({
    n: p.kose, dizin: new Uint16Array(bin, p.dizin, p.ucgen * 3), konum: new Int16Array(bin, p.konum[c], p.kose * 3), normal: new Int8Array(bin, p.normal[c], p.kose * 4),
    uv: new Uint16Array(bin, p.uv, p.kose * 2), uv2: p.uv2 !== undefined ? new Uint16Array(bin, p.uv2, p.kose * 2) : null, eklem: new Uint8Array(bin, p.eklem, p.kose * 4), agirlik: new Uint8Array(bin, p.agirlik, p.kose * 4) });
  const elK = bilgi.kemikler.map((k) => /^el[RL]$/.test(k.ad));                    // "onkol": eller parçasının eldivenin dışında kalan bölümü (kısa kollu kaleci)
  const onkol = (c) => { const x = oz(P.eller, c), el = (i) => { let t = 0; for (let j = 0; j < 4; j++) if (elK[x.eklem[i * 4 + j]]) t += x.agirlik[i * 4 + j]; return t > 150; }, D = []; for (let i = 0; i < x.dizin.length; i += 3) if (!(el(x.dizin[i]) && el(x.dizin[i + 1]) && el(x.dizin[i + 2]))) D.push(x.dizin[i], x.dizin[i + 1], x.dizin[i + 2]); return { ...x, dizin: new Uint16Array(D) }; };
  // Kaleci eldiveni. aEl = (enine m, bilekten parmak ucuna m, el sırtı 1 … avuç içi -1); manşette ikinci değer 1 eksiktir (b - 1)
  const kNo = (ad) => bilgi.kemikler.findIndex((k) => k.ad === ad), Q = new THREE.Vector3();
  const elEksen = (c, sol) => { const h = sol ? "L" : "R", E = bilgi.cesitler[c].eklem, W = new THREE.Vector3().fromArray(E[kNo("el" + h)]), D = W.clone().sub(new THREE.Vector3().fromArray(E[kNo("onkol" + h)])).normalize(), N = new THREE.Vector3(sol ? 0.753 : -0.753, 0.586, 0.301); N.addScaledVector(D, -N.dot(D)).normalize(); return { W, D, N, A: new THREE.Vector3().crossVectors(N, D).multiplyScalar(sol ? -1 : 1) }; };
  const nokta = (x, i) => Q.set(x.konum[i * 3], x.konum[i * 3 + 1], x.konum[i * 3 + 2]).multiplyScalar(bilgi.konumOlcek);
  const eldiven = (c) => { const x = oz(P.eldiven, c), F = [elEksen(c, 0), elEksen(c, 1)], el = new Float32Array(x.n * 3); for (let i = 0; i < x.n; i++) { const f = F[nokta(x, i).x > 0 ? 1 : 0]; Q.sub(f.W); el[i * 3] = Q.dot(f.A); el[i * 3 + 1] = Q.dot(f.D); el[i * 3 + 2] = (x.normal[i * 4] * f.N.x + x.normal[i * 4 + 1] * f.N.y + x.normal[i * 4 + 2] * f.N.z) / 127; } return { ...x, el }; };
  /** Manşet: kolun (uzun kolda formanın) biçimini birkaç milim dışından izleyen halkalar; ağırlıkları derininkiyle aynı, bilek bükülünce kola girmez. */
  const manset = (c, uzun) => {
    const kol = oz(P.eller, c), X = [[kol, 0.0045], [oz(P.eldiven, c), 0.002], ...(uzun ? [[oz(P.uzunkol, c), 0.003]] : [])], NA = 24, K = NA + 1, T = 2 * Math.PI / NA;
    const B = [[-0.03, -0.0035, -1, 0], [-0.0455, -0.0035, -0.3, -1], [-0.0465, 0, 0.6, -0.6], [-0.036, 0.0004, 1, 0], [-0.026, 0.0004, 1, 0], [-0.016, 0.0004, 1, 0], [-0.005, 0.0002, 1, 0], [0.006, 0, 1, 0], [0.0165, 0, 1, 0.1], [0.0185, -0.0012, 0.7, 0.7], [0.0185, -0.0045, 0, 1]];   // [b, yarıçap farkı, normal: dışa, parmağa]
    const v = B.length * K, n = 2 * v, x = { n, dizin: [], konum: new Int16Array(n * 3), normal: new Int8Array(n * 4), uv: new Uint16Array(n * 2), uv2: null, eklem: new Uint8Array(n * 4), agirlik: new Uint8Array(n * 4), el: new Float32Array(n * 3) };
    for (const sol of [0, 1]) {
      const { W, D, N, A } = elEksen(c, sol), S = [], o = sol * v;
      for (const [m, pay] of X) for (let i = 0; i < m.n; i++) { if ((nokta(m, i).x > 0 ? 1 : 0) !== sol) continue; Q.sub(W); const b = Q.dot(D); if (b < -0.075 || b > 0.04) continue; const e = Q.dot(A), k = Q.dot(N); S.push([b, Math.atan2(k, e), Math.hypot(e, k) + pay, m === kol ? i : -1]); }
      const yaricap = (b) => { const r = []; for (let j = 0; j < NA; j++) { let m = 0; for (let en = 0.012; !m && en < 0.08; en += 0.006) for (const s of S) { const f = s[1] - j * T; if (Math.abs(s[0] - b) < en && Math.cos(f) > 0.92) m = Math.max(m, s[2]); } r.push(m || 0.03); } return r.map((q, j) => (r[(j + NA - 1) % NA] + 2 * q + r[(j + 1) % NA]) / 4); };
      const agirlik = (b) => { const t = {}; let top = 0; for (let en = 0.01; !top && en < 0.08; en += 0.006) for (const s of S) if (s[3] >= 0 && Math.abs(s[0] - b) < en) for (let z = 0; z < 4; z++) { const w = kol.agirlik[s[3] * 4 + z], k = kol.eklem[s[3] * 4 + z]; if (w) { t[k] = (t[k] || 0) + w; top += w; } } const U = Object.entries(t).sort((p, q) => q[1] - p[1]).slice(0, 4), tt = U.reduce((q, u) => q + u[1], 0); let kalan = 255; return U.map(([k, w], i) => { const q = i === U.length - 1 ? kalan : Math.round(w / tt * 255); kalan -= q; return [Number(k), q]; }); };
      B.forEach(([b, dr, nr, nd], h) => {
        const R = yaricap(b), G = agirlik(b);
        for (let j = 0; j <= NA; j++) {
          const a = j * T, r = R[j % NA] + dr, i = o + h * K + j; Q.copy(A).multiplyScalar(Math.cos(a)).addScaledVector(N, Math.sin(a)); const y = Q.clone(); Q.multiplyScalar(r).addScaledVector(D, b).add(W);
          for (let z = 0; z < 3; z++) x.konum[i * 3 + z] = Math.round(Q.getComponent(z) / bilgi.konumOlcek); y.multiplyScalar(nr).addScaledVector(D, nd).normalize(); for (let z = 0; z < 3; z++) x.normal[i * 4 + z] = Math.round(y.getComponent(z) * 127);
          G.forEach(([k, w], z) => { x.eklem[i * 4 + z] = k; x.agirlik[i * 4 + z] = w; }); x.el.set([Math.cos(a) * r, b - 1, Math.sin(a)], i * 3);
          if (h && j < NA) { const q = i - K; if (sol) x.dizin.push(q, i, q + 1, q + 1, i, i + 1); else x.dizin.push(q, q + 1, i, q + 1, i + 1, i); }
        }
      });
    }
    return x;
  };
  function geometri(adlar, c) {
    const k = adlar.join("+") + c; if (onbellek.has(k)) return onbellek.get(k);
    const L = adlar.map((a) => (a === "onkol" ? onkol(c) : a === "eldiven" ? eldiven(c) : a.startsWith("manset") ? manset(c, a.endsWith("+")) : oz(P[a], c))), n = L.reduce((t, x) => t + x.n, 0), ni = L.reduce((t, x) => t + x.dizin.length, 0);
    const kon = new Float32Array(n * 3), nor = new Float32Array(n * 3), uv = new Float32Array(n * 2), uv1 = new Float32Array(n * 2), ek = new Uint8Array(n * 4), ag = new Uint8Array(n * 4), di = n > 65535 ? new Uint32Array(ni) : new Uint16Array(ni);
    let v = 0, d = 0;
    for (const x of L) {
      for (let i = 0; i < x.n; i++) { for (let j = 0; j < 3; j++) { kon[(v + i) * 3 + j] = x.konum[i * 3 + j] * bilgi.konumOlcek; nor[(v + i) * 3 + j] = x.normal[i * 4 + j] / 127; } uv[(v + i) * 2] = x.uv[i * 2] / 65535; uv[(v + i) * 2 + 1] = x.uv[i * 2 + 1] / 65535; if (x.uv2) { uv1[(v + i) * 2] = x.uv2[i * 2] / 65535; uv1[(v + i) * 2 + 1] = x.uv2[i * 2 + 1] / 65535; } }
      ek.set(x.eklem, v * 4); ag.set(x.agirlik, v * 4); for (let i = 0; i < x.dizin.length; i++) di[d + i] = x.dizin[i] + v; v += x.n; d += x.dizin.length;
    }
    const g = new THREE.BufferGeometry(); if (L[0].el) { const el = new Float32Array(n * 3); let i = 0; for (const x of L) { el.set(x.el, i * 3); i += x.n; } g.setAttribute("aEl", new THREE.BufferAttribute(el, 3)); } g.setIndex(new THREE.BufferAttribute(di, 1)); g.setAttribute("position", new THREE.BufferAttribute(kon, 3)); g.setAttribute("normal", new THREE.BufferAttribute(nor, 3)); g.setAttribute("uv", new THREE.BufferAttribute(uv, 2));
    g.setAttribute("uv1", new THREE.BufferAttribute(uv1, 2)); g.setAttribute("skinIndex", new THREE.BufferAttribute(ek, 4)); g.setAttribute("skinWeight", new THREE.BufferAttribute(ag, 4, true)); onbellek.set(k, g); return g;
  }
  return { bilgi, dokular, geometri, malzemeler: new Map() };
}

// ---------------------------------------------------------------- forma tuvali
// 1024² yerleşim: üst yarı forma (ön | arka, 45 × 78 cm), altında şort (ön | arka, 50 × 36 cm), çorap ve kol şeritleri.
// Genişlik ortadan yan dikişe yay uzunluğudur; ağ da yan dikişten bölünür: ±22,5 (şortta ±25) iki yüzün buluştuğu yerdir.
const parlaklik = (r) => { const c = new THREE.Color(r); return 0.3 * c.r + 0.59 * c.g + 0.11 * c.b; };
export const karsit = (r) => (parlaklik(r) > 0.32 ? "#15181c" : "#ffffff");
export function ton(r, k) { const c = new THREE.Color(r).convertLinearToSRGB(), f = (x) => Math.round(255 * Math.max(0, Math.min(1, k > 0 ? x + (1 - x) * k : x * (1 + k)))); return `rgb(${f(c.r)},${f(c.g)},${f(c.b)})`; }
/** Formanın eteği: doku yüksekliği (uv1.y) bunun altında kalan bölüm çizilmez; modeldeki uzun etek maç formasına göre 7,5 cm kısalır. */
const EN_PAY = 0.87;                                                           // doku önden yana yay uzunluğuna göre açılır (45 cm doku = 52 cm kumaş): yazı ve numara bu payla daralır, gövdede doğru oranda durur
const ETEK = 0.57, ETEK_CM = (1 - ETEK) * 2 * 78;
const DESEN = { solid: "duz", stripes: "cizgili", halves: "parcali", hoops: "enine", sash: "capraz" };
/** f = {renk, renk2, desen: duz|yandan|cizgili|ince|parcali|enine|capraz|bant, sort, corap, no, ad, yazi, font, gogusYazi} */
export function formaTuvali(f, boyut = 1024, B = {}) {
  const c = document.createElement("canvas"); c.width = c.height = boyut; const g = c.getContext("2d"), k = boyut / 1024;
  const r2 = f.renk2 || ton(f.renk, -0.3), yazi = f.yazi || karsit(f.renk), font = f.font || "'Barlow Condensed','Arial Narrow',Arial,sans-serif", desen = DESEN[f.desen] || f.desen || "duz";
  const cizili = ["cizgili", "ince", "enine", "parcali", "capraz"].includes(desen), dolu = (v) => v !== null && v !== undefined && v !== "";
  const duz = () => g.setTransform(k, 0, 0, k, 0, 0), govde = (arka, ayna) => g.setTransform(k * 512 / 45 * (ayna ? -1 : 1), 0, 0, k * 512 / 78, k * (arka ? 768 : 256), 0), sort = (arka) => g.setTransform(k * 512 / 50, 0, 0, k * 266 / 36, k * (arka ? 768 : 256), k * 532);
  duz(); g.fillStyle = f.renk; g.fillRect(0, 0, 1024, 1024);
  for (const arka of [0, 1]) {                                                 // desen: gövde sarması tutsun diye arka yüz aynalı
    g.save(); duz(); g.beginPath(); g.rect(arka * 512, 0, 512, 512); g.clip(); govde(arka, arka); g.fillStyle = r2;
    if (desen === "cizgili") for (let i = -5; i <= 5; i += 2) g.fillRect(i * 4.5 - 2.25, i * i > 9 ? 26 : 0, 4.5, 78);          // yan dikişte ön ve arka çubuk birleşir
    else if (desen === "ince") for (let i = -9; i <= 9; i++) g.fillRect(i * 2.5 - 0.3, i * i > 49 ? 26 : 0, 0.6, 78);
    else if (desen === "parcali") g.fillRect(0, 0, 23, 78);
    else if (desen === "enine") for (let i = 1; i < 10; i += 2) g.fillRect(-23, 7 + i * 7, 46, 7);
    else if (desen === "capraz") { g.beginPath(); g.moveTo(-17, 8); g.lineTo(-7, 8); g.lineTo(20, 74); g.lineTo(9, 74); g.fill(); }
    else if (desen === "bant") g.fillRect(-23, 24, 46, 11);
    else { g.beginPath(); for (const s of [-1, 1]) { g.moveTo(s * 23, 25); g.quadraticCurveTo(s * 20, 33, s * 20.2, 78); g.lineTo(s * 23, 78); g.closePath(); } g.fill(); }        // düz forma: yan paneller
    g.fillStyle = "rgba(0,0,0,0.035)"; for (let i = -30; i < 30; i++) { g.save(); g.transform(1, 0, 0.35, 1, 0, 0); g.fillRect(i * 1.6, 0, 0.7, 78); g.restore(); }                    // ton içi dokuma
    g.restore();
  }
  if (f.omuz) for (const arka of [0, 1]) for (const y of [-1, 1]) {            // omuz şeridi: boyundan kola doğru renk geçişi
    g.save(); duz(); g.beginPath(); g.rect(arka * 512, 0, 512, 512); g.clip(); govde(arka, arka); g.scale(y, 1); const gr = g.createLinearGradient(8, 0, 20.5, 0), L = [f.omuz].flat(); L.forEach((r, i) => { const n = L.length; if (i) gr.addColorStop(Math.max(0, i / n - 0.02), L[i - 1]); gr.addColorStop(Math.min(1, i / n + 0.06), r); });
    g.fillStyle = gr; g.beginPath(); g.moveTo(5, -2); g.lineTo(24, -2); g.lineTo(24, 12.5); g.lineTo(16, 10.5); g.lineTo(9.5, 6.4); g.lineTo(7, 3); g.closePath(); g.fill(); g.restore();
  }
  for (const arka of [0, 1]) { govde(arka, arka); g.fillStyle = "rgba(0,0,0,.16)"; g.fillRect(-23, ETEK_CM - 1.9, 46, 0.35); }                                     // etek dikişi
  if (B.yaka) for (const arka of [0, 1]) {                                     // yaka şeridi gerçek yaka kenarını izler
    const zO = B.yaka.reduce((t, q) => t + q[2], 0) / B.yaka.length, L = B.yaka, n = L.length, bas = L.findIndex((q, i) => (q[2] > zO) !== !arka && (L[(i + 1) % n][2] > zO) === !arka); g.save(); duz(); g.beginPath(); g.rect(arka * 512, 0, 512, 512); g.clip(); govde(arka, arka); g.strokeStyle = f.yaka || r2; g.lineWidth = 3.4; g.lineJoin = "round"; g.beginPath();
    for (let i = 0; i <= n; i++) { const q = L[(bas + i) % n]; if (i > 0 && (q[2] > zO) === !!arka) { g.lineTo(q[0] * 100, (0.72 - q[1]) * 100); break; } g.lineTo(q[0] * 100, (0.72 - q[1]) * 100); } g.stroke(); g.restore();
  }
  g.textAlign = "center"; g.textBaseline = "middle"; g.lineJoin = "round";
  const yaz = (s, x, y, p, kal, en) => { g.font = `${kal} ${p * 10}px ${font}`; g.save(); g.translate(x, y); g.scale(0.1 * EN_PAY, 0.1); const w = g.measureText(s).width; if (en && w > en * 10) g.scale(en * 10 / w, 1); if (cizili) { g.lineWidth = p * 1.1; g.strokeStyle = parlaklik(yazi) > 0.4 ? "rgba(14,17,21,.92)" : "rgba(255,255,255,.95)"; g.strokeText(s, 0, 0); } g.fillStyle = yazi; g.fillText(s, 0, 0); g.restore(); };
  if (f.gogusYazi) { govde(0); yaz(f.gogusYazi, 0, 27.5, 6.4, 700, 25); }
  if (dolu(f.no)) { govde(1); yaz(String(f.no), 0, dolu(f.ad) ? 36.5 : 33, 30, 800, 28); if (dolu(f.ad)) yaz(String(f.ad).toLocaleUpperCase("tr"), 0, 18.6, 7.4, 700, 29); govde(0); yaz(String(f.no), f.gogusYazi ? 0 : -7.5, f.gogusYazi ? 36.5 : 21, 9.5, 800); }
  duz(); g.fillStyle = f.sort; g.fillRect(0, 512, 1024, 300);                  // şort
  for (const arka of [0, 1]) { sort(arka); g.fillStyle = f.sort2 || (f.sort === r2 ? f.renk : r2); for (const s of [-1, 1]) g.fillRect(s * 24.25 - 0.75, 0, 1.5, 38); g.fillStyle = "rgba(0,0,0,.2)"; g.fillRect(-25, 34.3, 50, 0.3); }          // yan dikişte 4 cm şerit; paça dikişi (dokuda en 0,7 ölçekli)
  if (dolu(f.no)) { sort(0); g.font = `800 90px ${font}`; g.save(); g.translate(-10.4, 25); g.scale(0.07, 0.1); g.fillStyle = karsit(f.sort); g.fillText(String(f.no), 0, 0); g.restore(); }
  duz(); g.fillStyle = f.corap; g.fillRect(0, 812, 1024, 86); g.fillStyle = f.corap2 || (f.corap === r2 ? f.renk : r2); g.fillRect(0, 822, 1024, 6); g.fillRect(0, 832, 1024, 6);
  const u = B.kolUcu || { kR: 1.55, kL: 1.55 };                                 // kollar: kol ağzı şeridi gerçek uçta
  for (const [i, ad] of [["R", "kR"], ["L", "kL"]].entries()) { g.fillStyle = f.kol || (desen === "parcali" && i ? r2 : f.renk); g.fillRect(i * 512, 898, 512, 126); const y = 1024 * (1 - (0.02 + 0.1 * (u[ad[1]] + 0.6) / 2.6)); g.fillStyle = f.kolAgzi || (desen === "parcali" && i ? f.renk : r2); g.fillRect(i * 512, 898, 512, y - 898 + 8); }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; t.channel = 1; return t;
}

/** Kameraya bundan yakın beden parçaları çizilmez (m); 0 = kapalı. Göz kamerasında bakanın yüzünün dibine gelen kolu bütün olarak silinir (KOL_GOR: sağ, sol). kurgu.js ayarlar. */
export const YAKIN = { value: 0 };
/** Göz kamerasında kolun göze yakın ucu yumuşakça silinir: [bu uzaklıktan yakını yok, bu uzaklıktan sonrası tam] (m). */
export const KOL_SOL = { value: new THREE.Vector2(0, 0) };
export const KOL_GOR = { value: new THREE.Vector2(1, 1) };
const KOL = { value: new Float32Array(24) };                                    // kemik: sağ kol 1, sol kol -1 (modelYukle doldurur)
/** Kameranın dibinden geçtiği oyuncular bütün olarak saydamlaşır (canlı oda; filmde kurgu.js oyuncuyu alt karelerin bir bölümünde gizler).
 *  uSoluk: xyz = kamera uzayında leğen, w = saydamlık; yari: bedenin leğenden en uzak ucu (m). */
export const SOLUK = { kisi: { value: [0, 1, 2].map(() => new THREE.Vector4(0, 0, 0, 0)) }, yari: { value: [0.9, 0.9, 0.9] }, yukari: { value: new THREE.Vector3(0, 1, 0) }, tohum: { value: 0 }, golge: { value: 0 } };
// Yumuşak gölgenin örnekleme açısı alt kareden alt kareye değişir: film karesinde noktalı kenar kalmaz (tek alt karede sabittir)
const GOLGE_PARCA = THREE.ShaderChunk.shadowmap_pars_fragment.replaceAll("interleavedGradientNoise( gl_FragCoord.xy ) * PI2", "fract( interleavedGradientNoise( gl_FragCoord.xy ) + uGolgeT ) * PI2");
const yakinKes = (s, ad) => { const kol = ad === "ten" || ad === "kit" || ad === "eldiven"; if (kol) { s.uniforms.uKol = KOL; s.uniforms.uKolGor = KOL_GOR; s.uniforms.uKolSol = KOL_SOL; s.vertexShader = s.vertexShader.replace("#include <common>", "#include <common>\nuniform float uKol[24]; varying float vKol;").replace("#include <begin_vertex>", "#include <begin_vertex>\n#ifdef USE_SKINNING\n vKol = skinWeight.x*uKol[int(skinIndex.x)] + skinWeight.y*uKol[int(skinIndex.y)] + skinWeight.z*uKol[int(skinIndex.z)] + skinWeight.w*uKol[int(skinIndex.w)];\n#endif"); }
  s.uniforms.uYakin = YAKIN; s.uniforms.uSoluk = SOLUK.kisi; s.uniforms.uSolukR = SOLUK.yari; s.uniforms.uSolukU = SOLUK.yukari; s.uniforms.uSolukT = SOLUK.tohum; s.uniforms.uGolgeT = SOLUK.golge; s.fragmentShader = s.fragmentShader.replace("#include <shadowmap_pars_fragment>", GOLGE_PARCA).replace("#include <common>", "#include <common>\nuniform float uYakin, uSolukT, uGolgeT; uniform vec4 uSoluk[3]; uniform float uSolukR[3]; uniform vec3 uSolukU;" + (kol ? " uniform vec2 uKolGor, uKolSol; varying float vKol;" : "")).replace("#include <clipping_planes_fragment>", `#include <clipping_planes_fragment>
  { float d = length(vViewPosition); if (d < uYakin) discard;${kol ? ` if (uKolSol.y > 0. && d < 1. && abs(vKol) > .3 && fract(52.9829189*fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715))) + uSolukT) >= (vKol > 0. ? uKolGor.x : uKolGor.y) * smoothstep(uKolSol.x${ad === "eldiven" ? "*.6" : ""}, uKolSol.y${ad === "eldiven" ? "*.6" : ""}, d)) discard;` : ""} }
  for (int i = 0; i < 3; i++) if (uSoluk[i].w > 0.) { vec3 q = -vViewPosition - uSoluk[i].xyz; if (length(q - dot(q, uSolukU)*uSolukU) < uSolukR[i] && fract(52.9829189*fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715))) + uSolukT) < uSoluk[i].w) discard; }`); };
const kesilir = (m, ad) => { const o = m.onBeforeCompile; m.onBeforeCompile = (s, r) => { o.call(m, s, r); yakinKes(s, ad); }; m.customProgramCacheKey = () => ad + "|kes"; return m; };
// ---------------------------------------------------------------- tek oyuncu
const renkYap = (r) => (Array.isArray(r) ? new THREE.Color().setRGB(...r) : new THREE.Color(r));
export class Oyuncu {
  /** s = {cesit, ten, tenTon, sac, sacRenk, boy, kaleci, forma:{}, krampon, eldiven, dokuBoyut} */
  constructor(model, s) {
    this.s = s; const { bilgi, dokular: D } = model, c = s.cesit || "a"; this.grup = new THREE.Group(); this.eklem = bilgi.cesitler[c].eklem; this.ad = bilgi.kemikler.map((k) => k.ad);
    const kemikler = bilgi.kemikler.map((k) => { const b = new THREE.Bone(); b.name = k.ad; return b; });
    bilgi.kemikler.forEach((k, i) => { const e = this.eklem[i], u = k.ust < 0 ? [0, 0, 0] : this.eklem[k.ust]; kemikler[i].position.set(e[0] - u[0], e[1] - u[1], e[2] - u[2]); if (k.ust >= 0) kemikler[k.ust].add(kemikler[i]); });
    this.kemik = Object.fromEntries(kemikler.map((b) => [b.name, b])); const yer = new THREE.Group(); yer.add(kemikler[0]); this.grup.add(yer); yer.updateMatrixWorld(true);
    this.iskelet = new THREE.Skeleton(kemikler, this.eklem.map((e) => new THREE.Matrix4().makeTranslation(-e[0], -e[1], -e[2])));
    const mal = model.malzemeler, al = (k, f) => { if (!mal.has(k)) mal.set(k, kesilir(f(), k.split("|")[0])); return mal.get(k); };
    const ekle = (parcalar, mat, golge = true) => { const m = new THREE.SkinnedMesh(model.geometri(parcalar, c), mat); m.bind(this.iskelet, new THREE.Matrix4()); m.castShadow = golge; m.receiveShadow = true; m.frustumCulled = false; this.grup.add(m); return m; };
    const ten = s.ten || "ten1", tt = s.tenTon || "#ffffff"; this.ekle = ekle; this.tenMesh = ekle(!s.kaleci ? ["ten", "eller"] : s.forma.kisaKol ? ["ten", "onkol"] : ["ten"], al(`ten|${ten}|${tt}`, () => tenMalzemesi(D[ten], renkYap(tt).multiplyScalar(TEN_KIS[ten] || 1))));
    this.formaDoku = formaTuvali(s.forma, s.dokuBoyut || 1024, bilgi.tuval);
    this.kitMalzeme = new THREE.MeshStandardMaterial({ color: new THREE.Color().setScalar(parlaklik(s.forma.renk) > 0.6 ? 0.8 : 0.93), map: this.formaDoku, normalMap: D.kumas_n, normalScale: new THREE.Vector2(0.9, 0.9), roughness: 0.74, side: THREE.DoubleSide, shadowSide: THREE.BackSide }); sortGeri(this.kitMalzeme); kesilir(this.kitMalzeme, "kit"); ekle(s.kaleci && !s.forma.kisaKol ? PARCA_KALECI : PARCA_KIT, this.kitMalzeme);
    if (s.kaleci) { const e = s.eldiven || "#e9edf0"; this.eldivenMesh = ekle(["eldiven", s.forma.kisaKol ? "manset" : "manset+"], al("eldiven|" + e, () => eldivenMalzemesi(e))); }
    const kr = s.krampon || "#16181b"; ekle(["krampon"], al("krampon|" + kr, () => kramponMalzemesi(kr)));
    ekle(["goz"], al("goz", () => new THREE.MeshStandardMaterial({ map: D.goz, roughness: 0.12 })), false);
    const sr = s.sacRenk || "#1d1512"; ekle(["kas"], al("kas|" + sr, () => new THREE.MeshStandardMaterial({ map: D.kas, color: sr, transparent: true, depthWrite: false, roughness: 0.8, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -1 })), false);
    if (s.sac) ekle([s.sac], al(`${s.sac}|${sr}`, () => new THREE.MeshStandardMaterial({ map: D[s.sac], color: new THREE.Color(sr).multiplyScalar(1.7), alphaTest: 0.38, side: THREE.DoubleSide, roughness: 0.55 })));
    this.olcek = s.boy || 1; this.grup.scale.setScalar(this.olcek);
  }
  /** Göz kamerası bu oyuncunun başındayken: gizli = görünmez malzeme (beden çizilmez, gölgesi düşer; kollar, eller, eldivenler görünür). null: eski hali. */
  bakan(gizli) {
    if (!this.asil) {
      const { kaleci, forma } = this.s; this.asil = this.grup.children.filter((m) => m.isSkinnedMesh && m !== this.eldivenMesh).map((m) => [m, m.material]);
      this.kolMesh = kaleci && !forma.kisaKol ? this.ekle(["uzunkol"], this.kitMalzeme, false) : this.ekle([kaleci ? "onkol" : "eller"], this.tenMesh.material, false);
    }
    for (const [m, malzeme] of this.asil) m.material = gizli || malzeme; this.kolMesh.visible = !!gizli;
  }
}
/** Şortun forma altında kalan bölümü derinlikte 15 cm geriye itilir: bacak kalkınca formanın eteğini delmez. */
function sortGeri(m) {
  m.onBeforeCompile = (s) => { s.vertexShader = s.vertexShader.replace("#include <project_vertex>", "#include <project_vertex>\n  { float geri = smoothstep(.362, .398, uv1.y) * step(uv1.y, .49) * .15; vec4 q = mvPosition; q.xyz *= 1. + geri / max(.1, -q.z); vec4 e = projectionMatrix * q; gl_Position.z = e.z / e.w * gl_Position.w; }"); };
  const o = m.onBeforeCompile; m.onBeforeCompile = (s) => { o(s); s.fragmentShader = s.fragmentShader.replace("#include <map_fragment>", `if (vMapUv.y > .5 && vMapUv.y < ${ETEK.toFixed(4)}) discard;\n#include <map_fragment>`); };
  m.customProgramCacheKey = () => "kit";
}
/** Açık ten dokuları güneşte patlıyordu: ortalama yansıtma gerçek tenin düzeyine (kırmızıda yaklaşık 0,55) iner. */
const TEN_KIS = { ten1: 0.72, ten2: 0.80, ten4: 0.86, ten5: 0.86, ten7: 0.88 };
const G_GUR3 = `float kar3(vec3 p){ p = fract(p*.3183099 + .1); p *= 17.; return fract(p.x*p.y*p.z*(p.x + p.y + p.z)); }
float gur3(vec3 x){ vec3 i = floor(x), f = fract(x); f = f*f*(3. - 2.*f); return mix(mix(mix(kar3(i), kar3(i + vec3(1,0,0)), f.x), mix(kar3(i + vec3(0,1,0)), kar3(i + vec3(1,1,0)), f.x), f.y), mix(mix(kar3(i + vec3(0,0,1)), kar3(i + vec3(1,0,1)), f.x), mix(kar3(i + vec3(0,1,1)), kar3(i + vec3(1,1,1)), f.x), f.y), f.z); }`;
function tenMalzemesi(map, renk) {
  const m = new THREE.MeshStandardMaterial({ map, roughness: 0.52 }); m.color.copy(renk);
  m.onBeforeCompile = (s) => {                                                    // ucuz deri altı saçılım: kenarlar ve gölge sınırı kızıla çalar; yakında gözenek ve ton dalgası
    s.vertexShader = s.vertexShader.replace("#include <common>", "#include <common>\nvarying vec3 vTen;").replace("#include <begin_vertex>", "#include <begin_vertex>\nvTen = position;");
    s.fragmentShader = s.fragmentShader.replace("#include <common>", "#include <common>\nvarying vec3 vTen;\n" + G_GUR3).replace("#include <map_fragment>", `#include <map_fragment>
  { float y = 1. - smoothstep(.7, 2.2, length(vViewPosition)); if (y > 0.) { float n = gur3(vTen*38.), k = gur3(vTen*760.)*.6 + gur3(vTen*1700.)*.4; diffuseColor.rgb *= mix(vec3(1.), mix(vec3(.93,.90,.89), vec3(1.05,1.03,1.02), n) * (.90 + .20*k), y); } }`)
      .replace("#include <lights_fragment_end>", "#include <lights_fragment_end>\n  { float sss = pow(1.0 - saturate(dot(geometryNormal, geometryViewDir)), 3.0); reflectedLight.directDiffuse += diffuseColor.rgb * vec3(0.55, 0.16, 0.08) * sss * 0.3 * min(1.0, dot(reflectedLight.directDiffuse, vec3(3.0))); }");
  }; m.customProgramCacheKey = () => "ten"; return m;
}
/** Kaleci eldiveni: manşet ve cırt bant, parmak aralarından bileğe inen dikişler, yumruk bölgesinde kauçuk çubuklar, açık renk lateks avuç. Marka yok. */
function eldivenMalzemesi(renk) {
  const m = new THREE.MeshStandardMaterial({ color: renk, roughness: 0.8, side: THREE.DoubleSide }), iki = new THREE.Color(karsit(renk)); if (parlaklik(renk) <= 0.32) iki.multiplyScalar(0.7);
  m.onBeforeCompile = (s) => {
    s.uniforms.uEl2 = { value: iki };
    s.vertexShader = s.vertexShader.replace("#include <common>", "#include <common>\nattribute vec3 aEl; varying vec3 vEl;").replace("#include <begin_vertex>", "#include <begin_vertex>\nvEl = aEl;");
    s.fragmentShader = s.fragmentShader.replace("#include <common>", `#include <common>
  varying vec3 vEl; uniform vec3 uEl2; float elKabar = 0., elLat = 0.;\n${G_GUR3}
  float elCizgi(float d, float en, float px) { return 1. - smoothstep(en, en + px + .0002, abs(d)); }
  vec3 kabart(vec3 P, vec3 N, float h) { vec3 a = dFdx(P), b = dFdy(P), r1 = cross(b, N), r2 = cross(N, a); float d = dot(a, r1); vec3 g = sign(d)*(dFdx(h)*r1 + dFdy(h)*r2); return normalize(abs(d)*N - g); }`)
      .replace("#include <color_fragment>", `#include <color_fragment>
  { bool ms = vEl.y < -.5; float ex = vEl.x, ey = ms ? vEl.y + 1. : vEl.y, px = max(fwidth(ex), fwidth(ey)), yak = 1. - smoothstep(.0008, .0028, px), srt = smoothstep(-.12, .16, vEl.z), k = .62 + .38*clamp(ey/.11, 0., 1.);
    vec3 ana = diffuseColor.rgb*.80, c; float g = gur3(vec3(ex, ey, vEl.z*.01)*900.);
    if (ms) {                                                      // manşet: fitilli kumaş, sırtta cırt bant, uçta biye
      float bant = smoothstep(-.0315, -.0305, ey)*(1. - smoothstep(-.0055, -.0045, ey))*smoothstep(-.35, -.30, vEl.z), kn = elCizgi(ey + .0308, .0005, px)*step(-.33, vEl.z) + elCizgi(ey + .0052, .0005, px)*step(-.33, vEl.z), biye = 1. - smoothstep(-.0435, -.0428, ey), fit = .5 + .5*cos(ey*6.2832/.0021);
      c = mix(uEl2*.9 + .01, ana*1.05, max(bant, biye)); c *= 1. - .5*min(kn, 1.); c *= mix(1., .80 + .20*fit, yak*(1. - max(bant, biye))); c *= mix(1., .90 + .2*g, yak); elKabar = yak*(.0010*bant + .00018*fit*(1. - bant) + .00012*g);
    } else {
      // avuç: soğuk gri lateks, tutuş noktaları, boğumlarda büküm çizgisi, bilekte koyu bant (formanın renginden pay almaz, yoksa güneşte çıplak ele benzer)
      vec2 nq = vec2(ex, ey)/.0062; nq.x += .5*mod(floor(nq.y), 2.); float nok = yak*(1. - smoothstep(.25, .33 + px/.0062, length(fract(nq) - .5)));
      vec3 lat = mix(vec3(.245,.265,.29), vec3(.10,.115,.135), nok); lat *= 1. - .6*min(1., elCizgi(ey - .106, .0008, px) + elCizgi(ey - .132, .0007, px) + elCizgi(ey - .152, .0007, px)); lat = mix(lat, uEl2*.9 + .01, 1. - smoothstep(.013, .014, ey));
      c = mix(lat, ana, srt);
      float dik = srt*(1. - smoothstep(.107, .111, ey))*max(elCizgi(ex + .027*k, .0006, px), max(elCizgi(ex + .001*k, .0006, px), elCizgi(ex - .029*k, .0006, px)));
      float yum = srt*smoothstep(.074, .076, ey)*(1. - smoothstep(.110, .113, ey))*smoothstep(-.044, -.041, ex)*(1. - smoothstep(.046, .049, ex)), f = abs(fract(ey/.0074) - .5), cub = yum*(1. - smoothstep(.27, .27 + px/.0074 + .06, f))*(1. - dik);
      float kir = srt*(elCizgi(ey - .132, .0005, px) + elCizgi(ey - .152, .0005, px));
      c = mix(c, uEl2*.9 + .01, cub); c *= 1. - .5*max(dik, kir*.6); c *= 1. - .30*(1. - smoothstep(.0, .5, abs(srt - .5)*2.)); c *= mix(1., .90 + .2*g, yak); elLat = 1. - srt;
      elKabar = yak*(.0010*cub - .0009*dik - .0004*kir + .00012*g); }
    diffuseColor.rgb = c; }`)
      .replace("#include <normal_fragment_maps>", "#include <normal_fragment_maps>\n  normal = kabart(-vViewPosition, normal, elKabar);")
      .replace("#include <roughnessmap_fragment>", "#include <roughnessmap_fragment>\n  roughnessFactor = mix(roughnessFactor, .95, elLat);");
  }; m.customProgramCacheKey = () => "eldiven"; return m;
}
/** Krampon: taban, topuk, dil ve bağcık boyası (uv = ayak yerel koordinatı: u yan, v topuk→burun). Marka yok. */
function kramponMalzemesi(renk) {
  const m = new THREE.MeshStandardMaterial({ color: renk, roughness: 0.34 }), ak = new THREE.Color(karsit(renk)), koyu = parlaklik(renk) < 0.05;
  m.defines = { USE_UV: "" };
  m.onBeforeCompile = (s) => {
    s.uniforms.aksan = { value: ak }; s.uniforms.taban = { value: new THREE.Color(koyu ? "#c9ced2" : "#191b1e") };
    s.vertexShader = s.vertexShader.replace("#include <common>", "#include <common>\nvarying vec3 vAyak; varying vec2 vYer; varying float vUst;").replace("#include <begin_vertex>", "#include <begin_vertex>\nvAyak = position; vYer = uv; vUst = normal.y;");
    s.fragmentShader = s.fragmentShader.replace("#include <common>", "#include <common>\nvarying vec3 vAyak; varying vec2 vYer; varying float vUst; uniform vec3 aksan; uniform vec3 taban;\nfloat yum(float a, float b, float x) { return smoothstep(a, b, x); }").replace("#include <color_fragment>", `#include <color_fragment>
      float yan = abs(vYer.x - 0.5), y = vAyak.y;
      float sole = 1.0 - yum(0.013, 0.0155, y - 0.012 * yum(0.72, 1.0, vYer.y) - 0.006 * yum(0.3, 0.0, vYer.y));
      float topuk = yum(0.17, 0.13, vYer.y + 0.35 * (y - 0.04)) * yum(0.018, 0.022, y);
      float dil = yum(0.15, 0.125, yan) * yum(0.40, 0.44, vYer.y) * yum(0.75, 0.71, vYer.y) * yum(0.25, 0.4, vUst);
      float bag = dil * yum(0.32, 0.24, abs(fract((vYer.y - 0.44) * 19.0 + 0.6 * yan) - 0.5));
      float kavis = abs((y - 0.03) - 0.034 * sin(vYer.y * 4.2 - 0.55)); float serit = yum(0.0042, 0.003, kavis) * yum(0.2, 0.24, vYer.y) * yum(0.70, 0.62, vYer.y) * yum(0.12, 0.2, yan);
      diffuseColor.rgb = mix(diffuseColor.rgb, aksan, serit * 0.9); diffuseColor.rgb = mix(diffuseColor.rgb, diffuseColor.rgb * 0.45, topuk);
      diffuseColor.rgb = mix(diffuseColor.rgb, diffuseColor.rgb * 0.38 + 0.004, dil); diffuseColor.rgb = mix(diffuseColor.rgb, aksan * 0.9 + 0.03, bag); diffuseColor.rgb = mix(diffuseColor.rgb, taban, sole);`);
  }; m.customProgramCacheKey = () => "krampon"; return m;
}
