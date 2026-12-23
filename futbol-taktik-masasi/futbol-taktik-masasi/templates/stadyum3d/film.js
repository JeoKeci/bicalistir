// Film sayfası: 3D sahne + fotoğraf + ölçüm çizgileri + etiketler. Her şey t'nin saf fonksiyonu.
// Yazılar HTML'de hazır durur (sahne3d.py yazar); burada yalnız yeri ve görünürlüğü ayarlanır.
import * as THREE from "three";
import { sahneKur } from "./kurgu.js";
import { metre } from "./ofsayt.js";

const sik = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x)), yum = (x) => { x = sik(x); return x * x * (3 - 2 * x); }, cik = (x) => 1 - Math.pow(1 - sik(x), 3), geri = (x) => { x = sik(x); const c = 1.9; return 1 + (c + 1) * Math.pow(x - 1, 3) + c * Math.pow(x - 1, 2); };
const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z), NS = "http://www.w3.org/2000/svg", el = (k) => document.getElementById(k), svgEl = (ad, o, ust) => { const e = document.createElementNS(NS, ad); for (const [k, v] of Object.entries(o)) e.setAttribute(k, v); if (ust) ust.appendChild(e); return e; };
/** Belirme / kaybolma: gir ve cik saniye. */
const gorun = (t, k) => yum((t - k.t0) / (k.gir ?? 0.35)) * (1 - yum((t - k.t1 + (k.cik ?? 0.3)) / (k.cik ?? 0.3)));

/** Saha çizgileri (dünya, metre): çokgen çizgiler. */
export function sahaCizgileri(L = 105, W = 68) {
  const X = L / 2, Z = W / 2, C = [], yay = (cx, cz, r, a, b, n = 40) => Array.from({ length: n + 1 }, (_, i) => { const u = (a + (b - a) * i / n) * Math.PI / 180; return [cx + Math.cos(u) * r, 0, cz + Math.sin(u) * r]; }), bol = (P, n = 24) => { const o = []; for (let i = 0; i < P.length - 1; i++) for (let k = 0; k < n; k++) o.push(P[i].map((v, e) => v + (P[i + 1][e] - v) * k / n)); o.push(P[P.length - 1]); return o; };
  C.push(bol([[-X, 0, -Z], [X, 0, -Z]], 60), bol([[X, 0, -Z], [X, 0, Z]], 40), bol([[X, 0, Z], [-X, 0, Z]], 60), bol([[-X, 0, Z], [-X, 0, -Z]], 40), bol([[0, 0, -Z], [0, 0, Z]], 40), yay(0, 0, 9.15, 0, 360, 80));
  const d = Math.acos(5.5 / 9.15) * 180 / Math.PI; for (const s of [1, -1]) { const x = (m) => s * (X - m); C.push(bol([[x(0), 0, -20.16], [x(16.5), 0, -20.16], [x(16.5), 0, 20.16], [x(0), 0, 20.16]]), bol([[x(0), 0, -9.16], [x(5.5), 0, -9.16], [x(5.5), 0, 9.16], [x(0), 0, 9.16]]), yay(x(11), 0, 9.15, s > 0 ? 180 - d : -d, s > 0 ? 180 + d : d), yay(x(11), 0, 0.16, 0, 360, 10)); C.push(bol([[x(0), 0, -3.66], [x(0), 2.44, -3.66], [x(0), 2.44, 3.66], [x(0), 0, 3.66]], 10)); }
  return C;
}

export async function filmKur({ veri: S, varlik = "./varlik/" }) {
  const G = S.genislik, Y = S.yukseklik, f = S.foto, sc = await sahneKur({ canvas: el("sahne"), veri: S, kok: varlik, gen: G, yuk: Y, kalite: S.kalite }), kam = sc.kamera, yn = sc.yonetmen;
  const foto = el("foto"), arka = el("foto-arka"), cer = el("foto-cerceve"), tara = el("tara"), svg = el("cizim"), W3 = sahaCizgileri(...(S.saha || [105, 68])).map((P) => P.map((p) => V(...p)));
  if (foto && !foto.complete) await new Promise((r, h) => { foto.onload = r; foto.onerror = () => h(new Error("fotoğraf açılamadı")); });
  // ---- SVG katmanları
  let gL, gK, kutular = [], yollar = [], kes; if (svg) {
    const tan = svgEl("defs", {}, svg), cp = svgEl("clipPath", { id: "tara-kes" }, tan); kes = svgEl("rect", { x: 0, y: 0, width: G, height: Y }, cp); gL = svgEl("g", { "clip-path": "url(#tara-kes)", fill: "none", "stroke-linecap": "round", "stroke-linejoin": "round" }, svg); gK = svgEl("g", { fill: "none" }, svg);
    yollar = W3.map(() => [svgEl("path", { stroke: "#FFD542", "stroke-width": 9, "stroke-opacity": 0.22 }, gL), svgEl("path", { stroke: "#FFE27A", "stroke-width": 2.6, "stroke-opacity": 0.95 }, gL)]);
    kutular = (S.kutular || []).map((k) => { const g = svgEl("g", {}, gK); return { ...k, g, golge: svgEl("path", { stroke: "#0B1114", "stroke-width": 5, "stroke-opacity": 0.45 }, g), cizgi: svgEl("path", { stroke: k.renk, "stroke-width": 2.6 }, g) }; });
  }
  // ---- fotoğraf sahaya serilir: fotoğraf pikseli → yer düzlemi → şimdiki kamera (3×3 dönüşüm, CSS matrix3d). Sahaya düşmeyen kısım kırpılır
  const kirpO = f?.kirp ?? 1; if (foto && kirpO < 1) foto.style.clipPath = `inset(${((1 - kirpO) * 50).toFixed(3)}%)`;      // mercek düzeltmesinin kenarda bıraktığı şerit gösterilmez
  const serE = el("foto-ser"); let serA, serP = [], serC; if (serE) {
    const e = new THREE.Matrix4().makeRotationFromQuaternion(yn.fotoQ).elements, K = yn.fotoK, o = f.yuk / 2 / Math.tan(f.fov * Math.PI / 360), d = [0, 1, 2].map((k) => [e[k] / o, -e[4 + k] / o, (e[4 + k] * f.yuk - e[k] * f.gen) / 2 / o - e[8 + k]]);
    serA = [d[0].map((q, i) => q * K.y - d[1][i] * K.x), d[2].map((q, i) => q * K.y - d[1][i] * K.z), d[1].map((q) => -q)];
    const [L, B] = S.saha || [105, 68], m = 1.2, sat = (r, p) => r[0] * p[0] + r[1] * p[1] + r[2], [X, Z, W] = serA, kirp = (P, h) => P.flatMap((p, i) => { const q = P[(i + 1) % P.length], a = h(p), b = h(q), r = a >= 0 ? [p] : []; if ((a >= 0) !== (b >= 0)) { const u = a / (a - b); r.push([p[0] + (q[0] - p[0]) * u, p[1] + (q[1] - p[1]) * u]); } return r; });
    serP = [[0, 0], [f.gen, 0], [f.gen, f.yuk], [0, f.yuk]].map((p) => [f.gen / 2 + (p[0] - f.gen / 2) * kirpO, f.yuk / 2 + (p[1] - f.yuk / 2) * kirpO]); for (const h of [(p) => sat(W, p) - 0.004, (p) => (L / 2 + m) * sat(W, p) - sat(X, p), (p) => (L / 2 + m) * sat(W, p) + sat(X, p), (p) => (B / 2 + m) * sat(W, p) - sat(Z, p), (p) => (B / 2 + m) * sat(W, p) + sat(Z, p)]) serP = kirp(serP, h);
    serE.style.clipPath = `polygon(${serP.map((p) => `${p[0].toFixed(2)}px ${p[1].toFixed(2)}px`).join(",")})`; if (svg) serC = svgEl("path", { fill: "none", stroke: "#FFD542", "stroke-width": 3, "stroke-linejoin": "round" }, svg);
  }
  function seril(t) {
    const F = (S.film || {}).ser, g = F ? gorun(t, F) : 0; serE.style.opacity = g.toFixed(4); serE.style.visibility = g > 0.001 ? "visible" : "hidden"; if (serC) serC.style.opacity = g.toFixed(3); if (g <= 0.001 || serP.length < 3) return;
    const e = kam.matrixWorld.elements, C = kam.position, o = Y / 2 / Math.tan(kam.fov * Math.PI / 360), b = [0, 4, 8].map((k) => [e[k], e[k + 2], -(e[k] * C.x + e[k + 1] * C.y + e[k + 2] * C.z)]), R = [b[0].map((q, i) => o * q - G / 2 * b[2][i]), b[1].map((q, i) => -o * q - Y / 2 * b[2][i]), b[2].map((q) => -q)];
    let M = R.map((r) => [0, 1, 2].map((j) => r[0] * serA[0][j] + r[1] * serA[1][j] + r[2] * serA[2][j])); const en = Math.max(...serP.map((p) => M[2][0] * p[0] + M[2][1] * p[1] + M[2][2])); M = M.map((r) => r.map((q) => q / en));
    const n = (q) => q.toExponential(8); serE.style.transform = `matrix3d(${[M[0][0], M[1][0], 0, M[2][0], M[0][1], M[1][1], 0, M[2][1], 0, 0, 1, 0, M[0][2], M[1][2], 0, M[2][2]].map(n).join(",")})`;
    if (serC) serC.setAttribute("d", kirpKam(serP, M));
  }
  const kirpKam = (P, M) => { let L = P.map((p) => M.map((r) => r[0] * p[0] + r[1] * p[1] + r[2])); L = L.flatMap((p, i) => { const q = L[(i + 1) % L.length], a = p[2] - 0.01, b = q[2] - 0.01, r = a >= 0 ? [p] : []; if ((a >= 0) !== (b >= 0)) { const u = a / (a - b); r.push(p.map((v, k) => v + (q[k] - v) * u)); } return r; }); return L.length > 2 ? "M" + L.map((p) => `${sik(p[0] / p[2], -9000, 9000).toFixed(1)} ${sik(p[1] / p[2], -9000, 9000).toFixed(1)}`).join("L") + "Z" : ""; };
  const yerde = (n) => (Array.isArray(n) ? V(n[0], 0, n[n.length - 1]) : n === "top" ? sc.top.position.clone().setY(0) : (yn.kisi(n) || {}).yer || V(40, 0, 0));   // ölçü yazısı: yer | "top" | "oyuncu:<id>"
  const altyazi = (S.altyazi || []).map((k) => ({ ...k, e: el(k.id) })).filter((k) => k.e), katman = (S.katman || []).map((k) => ({ ...k, e: el(k.id) })).filter((k) => k.e), a = V(), b = V();
  const izdus = (p) => { a.copy(p).applyMatrix4(kam.matrixWorldInverse); if (a.z > -0.15) return null; b.copy(p).project(kam); return [(b.x * 0.5 + 0.5) * G, (0.5 - b.y * 0.5) * Y, -a.z]; };
  const yolYap = (P) => { let d = "", on = null; for (const p of P) { const q = izdus(p); if (!q || Math.abs(q[0]) > 9000 || Math.abs(q[1]) > 9000) { on = null; continue; } d += (on ? "L" : "M") + q[0].toFixed(1) + " " + q[1].toFixed(1); on = q; } return d; };
  const koseler = (x0, y0, x1, y1, u) => `M${x0} ${y0 + u}V${y0}H${x0 + u}M${x1 - u} ${y0}H${x1}V${y0 + u}M${x1} ${y1 - u}V${y1}H${x1 - u}M${x0 + u} ${y1}H${x0}V${y1 - u}`;

  // oyuncu adları ve ölçü yazıları birbirine binmez: sırayla yerleşir, çakışan yukarı kayar; skorun ya da altyazının üstüne düşen söner
  const boyu = (k) => { const m = k.sonYazi || k.metin || ""; if (!k.boy || k.boyY !== m || !k.boy[0]) { k.boy = [k.e.offsetWidth, k.e.offsetHeight]; k.boyY = m; } return k.boy; }, SABIT = new Set(["skor", "temsil", "temsili", "kart", "kunye", "hava", "karar"]);
  const alani = (e) => { const c = [...e.children].filter((q) => q.offsetWidth), x = e.offsetLeft, y = e.offsetTop; return c.length && e.offsetWidth > G * 0.8 ? [x + Math.min(...c.map((q) => q.offsetLeft)), y, x + Math.max(...c.map((q) => q.offsetLeft + q.offsetWidth)), y + e.offsetHeight] : [x, y, x + e.offsetWidth, y + e.offsetHeight]; };
  function etiketle(L, t) {
    const oda = document.getElementById("oda-altyazi"), mik = document.getElementById("oda-mik"), yasak = [...katman.filter((k) => SABIT.has(k.tur) && +k.e.style.opacity > 0.3).map((k) => k.e), ...altyazi.filter((k) => t >= k.t0 && t < k.t1).map((k) => k.e), ...(oda && +oda.style.opacity > 0.3 ? [oda] : [])].map(alani), dolu = []; if (mik && mik.offsetWidth) yasak.push([mik.offsetLeft - mik.offsetWidth / 2, mik.offsetTop, mik.offsetLeft + mik.offsetWidth / 2, mik.offsetTop + mik.offsetHeight]);
    for (const q of L.sort((m, n) => m.sira - n.sira || m.uzak - n.uzak)) {
      const [w, h] = boyu(q.k), x0 = q.x - w / 2, x1 = q.x + w / 2; let y = q.y, g = q.g;
      for (let i = 0; i < 5; i++) { let it = 0; for (const d of dolu) { const ux = Math.min(x1, d[2]) - Math.max(x0, d[0]); if (ux > 0 && y > d[1] && y - h < d[3]) it = Math.max(it, (y - d[1] + 5) * yum(ux / 18)); } if (it < 0.5) break; y -= it; }
      for (const d of yasak) { const u = Math.min(x1, d[2]) - Math.max(x0, d[0]), v = Math.min(y, d[3]) - Math.max(y - h, d[1]); if (u > 0 && v > 0) g *= 1 - yum(Math.min(u, v) / 12); }
      if (g > 0.05) dolu.push([x0, y - h, x1, y]);
      q.k.e.style.transform = `translate(${q.x.toFixed(1)}px, ${y.toFixed(1)}px) translate(-50%, -100%) scale(${(0.85 + 0.15 * geri((t - q.k.t0) / 0.35)).toFixed(3)})`; q.k.e.style.opacity = g.toFixed(4);
    }
  }

  /** Ofsayt yazıları: hangi oyuncunun üstünde ne yazar (-1 = çizgiyi belirleyen savunmacı). */
  const ofsaytYazi = (k) => { const O = S._ofsayt, n = O && (k.ofsayt < 0 ? (O.topta ? null : O.son) : O.onde[k.ofsayt]); if (!n) return null; const m = k.ofsayt < 0 ? "SONDAN İKİNCİ" : n.karar === "sinir" ? "KIL PAYI" : `${metre(n.d)} ${n.karar === "ileri" ? "ÖNDE" : "GERİDE"}`; if (k.sonYazi !== m) { k.sonYazi = m; (k.e.querySelector("span") || k.e).textContent = m; k.e.dataset.karar = k.ofsayt < 0 ? "son" : n.karar; } return yn.kisi(n.id); };

  function ustler(t) {                                                          // çizimden sonra: bütün HTML/SVG katmanları
    kam.updateMatrixWorld(true); const F = S.film || {}, c = yn.cekim(t); if (serE) seril(t);
    if (foto) {                                                                 // fotoğraf 3D kameranın açısına göre ölçeklenir: hep tam üst üste
      const acik = c.kam.tur === "foto", o = Math.tan(kam.fov * Math.PI / 360) / Math.tan(f.fov * Math.PI / 360), h = Y / o, w = h * f.gen / f.yuk; let gor = 0; for (const q of F.foto || []) gor = Math.max(gor, gorun(t, q));
      if (!acik || (c.gecis && t < c.t0 + c.gecis)) gor = 0; foto.style.opacity = gor.toFixed(4); foto.style.transform = `translate(${((G - w) / 2).toFixed(3)}px, ${((Y - h) / 2).toFixed(3)}px) scale(${(w / f.gen).toFixed(6)}, ${(h / f.yuk).toFixed(6)})`;
      if (arka) arka.style.opacity = (F.arka ? gorun(t, F.arka) : 0).toFixed(4);
      if (cer) { let g = 0; for (const q of F.cerceve || []) g = Math.max(g, gorun(t, q)); if (!acik) g = 0; cer.style.opacity = g.toFixed(4); cer.style.transform = `translate(${((G - w * kirpO) / 2).toFixed(2)}px, ${((Y - h * kirpO) / 2).toFixed(2)}px)`; cer.style.width = (w * kirpO).toFixed(2) + "px"; cer.style.height = (h * kirpO).toFixed(2) + "px"; }
      // tarama
      if (svg) { const T = F.tara; let cg = 0, x = 0; if (T && acik) { const u = yum((t - T.t0) / T.sure), s0 = (G - w) / 2 - 40; x = s0 + (w + 80) * u; cg = yum((t - T.t0) / 0.2) * (1 - yum((t - T.cizgiSon + 0.6) / 0.6)); kes.setAttribute("width", Math.max(0, u >= 1 ? G * 3 : x).toFixed(1)); kes.setAttribute("x", u >= 1 ? -G : 0);
          tara.style.opacity = (yum((t - T.t0) / 0.15) * (1 - yum((u - 0.965) / 0.035))).toFixed(3); tara.style.transform = `translate(${x.toFixed(1)}px, 0)`; } else if (tara) tara.style.opacity = 0;
        gL.style.opacity = cg.toFixed(3); if (cg > 0.002) W3.forEach((P, i) => { const d = yolYap(P); yollar[i][0].setAttribute("d", d); yollar[i][1].setAttribute("d", d); });
        for (const k of kutular) { const kx = (G - w) / 2 + k.kutu[0] * w / f.gen, ky = (Y - h) / 2 + k.kutu[1] * h / f.yuk, kx1 = (G - w) / 2 + k.kutu[2] * w / f.gen, ky1 = (Y - h) / 2 + k.kutu[3] * h / f.yuk; let s = 0; if (T && acik) { const tg = T.t0 + T.sure * sik(((kx + kx1) / 2 - (G - w) / 2) / w), d = t - tg; s = d > 0 ? geri(d / 0.35) * (1 - yum((t - T.kutuSon + 0.5) / 0.5)) : 0; }
          k.g.style.opacity = sik(s).toFixed(3); if (s > 0.002) { const p = 5 + 16 * (1 - sik(s)), d = koseler(kx - p, ky - p, kx1 + p, ky1 + p, Math.min(12, (kx1 - kx) * 0.4)); k.golge.setAttribute("d", d); k.cizgi.setAttribute("d", d); } } }
    }
    const og = yn.zaman(t), etiket = []; for (const k of katman) {                          // gAralik: yalnız bu oyun zamanlarında; gFark: yalnız fotoğraf anından ayrılınca
      let g = gorun(t, k); if ((k.gAralik && !(og >= k.gAralik[0] && og < k.gAralik[1])) || (k.gFark && Math.abs(og) < k.gFark)) g = 0; if (k.tur === "isim" || k.tur === "nokta") {
        let q = null; if (g > 0.001) { const kisi = k.ofsayt !== undefined ? ofsaytYazi(k) : k.kim !== undefined ? yn.kisi(k.kim) : null, v = V(); if (k.ofsayt !== undefined && !kisi) v.set(0, -99, 0); else if (k.olc) { const [A, B] = k.olc.map(yerde), d = Math.hypot(A.x - B.x, A.z - B.z), m = `${d < 9.95 ? d.toFixed(1).replace(".", ",") : Math.round(d)} m`; if (k.sonYazi !== m) { k.sonYazi = m; (k.e.querySelector("span") || k.e).textContent = m; } v.set((A.x + B.x) / 2, 0.05, (A.z + B.z) / 2); } else if (kisi) { kisi.kemik.kafa.localToWorld(v.set(0, 0.1, 0)); v.y += k.yuk ?? 0.42; } else v.set(...k.yer3); q = v.y < -9 ? null : izdus(v); if (q && kisi) q[1] = Math.max(q[1], Y * 0.17); if (kisi && c.kam.kim !== undefined && String(c.kam.kim) === String(k.kim) && c.kam.tur === "goz") q = null; }
        const ke = q ? sik((q[0] - 24) / 70) * sik((G - 24 - q[0]) / 70) : 0; g *= ke; if (g > 0.001) { etiket.push({ k, g, x: q[0], y: q[1], uzak: q[2], sira: k.tur === "nokta" ? 0 : k.sinif === "ana" ? 1 : 2 }); continue; }
      } else if (k.tur === "baslik") { const u = cik((t - k.t0) / 0.5); k.e.style.transform = `translate(${((1 - u) * -46).toFixed(1)}px, 0)`; }
      else if (k.tur === "karar") { const O = S._ofsayt; if (O && k.sonYazi !== O.yazi) { k.sonYazi = O.yazi; k.e.querySelector("b").textContent = O.yazi; k.e.querySelector("small").textContent = O.alt; k.e.style.borderLeftColor = O.renk; } if (!O) g = 0; k.e.style.transform = `translate(${((1 - cik((t - k.t0) / 0.5)) * -40).toFixed(1)}px, 0)`; }
      else if (k.tur === "kart") k.e.style.transform = `translate(0, ${((1 - cik((t - k.t0) / 0.6)) * 42).toFixed(1)}px)`;
      else if (k.tur === "cip" || k.tur === "olcu") k.e.style.transform = `translate(0, ${((1 - cik((t - k.t0) / 0.4)) * 14).toFixed(1)}px)`;
      if (k.d1 !== undefined) { const s = k.d0 + (k.d1 - k.d0) * cik((t - k.t0 - 0.1) / (k.say ?? 0.9)); k.e.querySelector("b").textContent = s.toFixed(k.basamak ?? 0).replace(".", ","); }
      k.e.style.opacity = g.toFixed(4);
    }
    for (const k of altyazi) k.e.style.opacity = (t >= k.t0 && t < k.t1 ? 1 : 0).toFixed(0);
    if (etiket.length) etiketle(etiket, t);
    const fl = el("flas"); if (fl) { let g = 0; for (const q of F.flas || []) { const d = t - q; if (d >= -0.04 && d < 0.4) g = Math.max(g, d < 0 ? 1 + d / 0.04 : Math.pow(1 - d / 0.4, 2)); } fl.style.opacity = (g * 0.85).toFixed(3); }
  }
  /** Canlı oda: çalışırken yazı ekler (HTML öğesini de kurar); süresi geçenler silinir. */
  function katmanEkle(k, t) {
    for (let i = katman.length - 1; i >= 0; i--) if (katman[i].canli && !katman[i].kalici && t > katman[i].t1 + 0.5) { katman[i].e.remove(); katman.splice(i, 1); }
    const e = document.createElement("div"), s = document.createElement("span"); e.className = ["k", k.tur, k.sinif].filter(Boolean).join(" "); if (k.html) e.innerHTML = k.html; else { s.textContent = k.metin || ""; e.appendChild(s); } if (k.tur === "isim") e.appendChild(document.createElement("i")); el("root").appendChild(e); const q = { ...k, e, canli: true }; katman.push(q); return q;
  }
  function ciz(t, ek) { t = sik(t, 0, sc.sure - 1e-4); let kr = 0; for (const q of (S.film || {}).karart || []) kr = Math.max(kr, gorun(t, q)); sc.ciz(t, { ...ek, karart: kr }); const s = sc.an(t); ustler(t); return s; }
  return { ...sc, ciz, ustler, katmanEkle };
}
