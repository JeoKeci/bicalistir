// Kurgu: stadyum + oyuncular + top + yönetmen + son görüntü tek yerde. ciz(t) saf fonksiyondur.
import * as THREE from "three";
import { modelYukle, YAKIN, KOL_GOR, KOL_SOL, SOLUK } from "./oyuncu.js";
import { Oyun } from "./sahne.js";
import { Yonetmen } from "./yonetmen.js";
import { stadyumKur } from "./stadyum.js";
import { islemeKur } from "./isleme.js";
import { isaretKur } from "./isaret.js";
import { ofsaytBul } from "./ofsayt.js";

const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z), sik = (x, a, b) => Math.max(a, Math.min(b, x)), yum = (x) => { x = sik(x, 0, 1); return x * x * (3 - 2 * x); };

// ---------------------------------------------------------------- top: 12 beşgen + 20 altıgen panel, dikişler gölgelendiricide
export function topYap(renk = "#16202c") {
  const F = (1 + Math.sqrt(5)) / 2, B = [], A = []; for (const a of [-1, 1]) for (const b of [-F, F]) B.push([0, a, b], [a, b, 0], [b, 0, a]);
  for (const a of [-1, 1]) for (const b of [-1, 1]) for (const c of [-1, 1]) A.push([a, b, c]); for (const a of [-1 / F, 1 / F]) for (const b of [-F, F]) A.push([0, a, b], [a, b, 0], [b, 0, a]);
  const vec = (q) => V(...q).normalize(), mrk = [...B.map((q) => vec(q).divideScalar(0.9393)), ...A.map((q) => vec(q).divideScalar(0.9149))];
  const m = new THREE.MeshStandardMaterial({ color: "#f3f4f2", roughness: 0.36 }), u = { mrk: { value: mrk }, koyu: { value: new THREE.Color(renk) } };
  m.onBeforeCompile = (s) => {
    Object.assign(s.uniforms, u); s.vertexShader = s.vertexShader.replace("#include <common>", "#include <common>\nvarying vec3 vTop;").replace("#include <begin_vertex>", "#include <begin_vertex>\nvTop = position;");
    s.fragmentShader = s.fragmentShader.replace("#include <common>", "#include <common>\nvarying vec3 vTop; uniform vec3 mrk[32]; uniform vec3 koyu; float dikis;").replace("#include <color_fragment>", `#include <color_fragment>
      { vec3 n = normalize(vTop); float a = -1., b = -1.; int k = 0; for (int i = 0; i < 32; i++) { float d = dot(n, mrk[i]); if (d > a) { b = a; a = d; k = i; } else if (d > b) b = d; }
        float w = fwidth(a - b) + .002; dikis = 1. - smoothstep(.010, .010 + w * 1.5, a - b); if (k < 12) diffuseColor.rgb = koyu; diffuseColor.rgb *= 1. - .62 * dikis; }`)
      .replace("#include <roughnessmap_fragment>", "#include <roughnessmap_fragment>\nroughnessFactor = mix(roughnessFactor, .8, dikis);");
  }; m.customProgramCacheKey = () => "futboltopu";
  const t = new THREE.Mesh(new THREE.SphereGeometry(0.11, 48, 32), m); t.castShadow = t.receiveShadow = true; return t;
}

/** Zaman çizelgesi [[t, değer], …] → t anındaki değer (yumuşak ara). */
const zamanda = (L, t) => { let a = L[0]; for (const b of L) { if (t < b[0]) return a === b ? a[1] : a[1] + (b[1] - a[1]) * yum((t - a[0]) / Math.max(1e-6, b[0] - a[0])); a = b; } return a[1]; };

/** Aynı çizelge, düz ara (saat). */
const cizgide = (L, t) => { let a = L[0]; for (const b of L) { if (t < b[0]) return a === b ? a[1] : a[1] + (b[1] - a[1]) * (t - a[0]) / Math.max(1e-6, b[0] - a[0]); a = b; } return a[1]; };

export async function sahneKur({ canvas, veri: S, kok = "./varlik/", gen, yuk, kalite }) {
  const olcek = S.cozunurluk || 1; gen = Math.round(gen * olcek); yuk = Math.round(yuk * olcek);   // yalnız canlı odanın hafif kipi küçültür
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: "high-performance", preserveDrawingBuffer: true }); renderer.setPixelRatio(1); renderer.setSize(gen, yuk, false);
  const scene = new THREE.Scene(), kam = new THREE.PerspectiveCamera(30, gen / yuk, 0.12, 700);
  const model = await modelYukle(kok), dk = (ad, renkli) => fetch(kok + ad).then((r) => { if (!r.ok) throw new Error("dosya yok: " + ad); return r.blob(); }).then((b) => createImageBitmap(b, { premultiplyAlpha: "none", colorSpaceConversion: "none", imageOrientation: "flipY" })).then((im) => { const t = new THREE.Texture(im); t.flipY = false; t.colorSpace = renkli ? THREE.SRGBColorSpace : THREE.NoColorSpace; t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter; t.anisotropy = 4; t.needsUpdate = true; return t; });
  const [seyirciRenk, seyirciMaske] = await Promise.all([dk("seyirci_renk.webp", true), dk("seyirci_maske.webp", false)]);
  const st = await stadyumKur({ THREE, renderer, scene, secenek: { isik: "gece", kalite: kalite || "yuksek", tohum: S.tohum || 7, ...S.stadyum, takimlar: { a: S.takimlar.a, b: S.takimlar.b, ...(S.stadyum || {}).takimlar } }, varlik: { seyirciRenk, seyirciMaske } });
  const oyun = new Oyun(model, scene, S), top = topYap((S.topRenk) || "#16202c"); scene.add(top);
  if (S.ofsayt) { oyun.kur(0); S._ofsayt = ofsaytBul(oyun, S, S.foto && V(...S.foto.konum)); }
  // temas gölgesi: ayak ve top altında yumuşak karartı
  const gd = (() => { const c = document.createElement("canvas"); c.width = c.height = 64; const g = c.getContext("2d"), r = g.createRadialGradient(32, 32, 0, 32, 32, 32); r.addColorStop(0, "rgba(0,0,0,1)"); r.addColorStop(0.35, "rgba(0,0,0,.62)"); r.addColorStop(0.7, "rgba(0,0,0,.16)"); r.addColorStop(1, "rgba(0,0,0,0)"); g.fillStyle = r; g.fillRect(0, 0, 64, 64); return new THREE.CanvasTexture(c); })();
  const nTemas = oyun.kisiler.length * 7 + 1, temas = new THREE.InstancedMesh(new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ map: gd, transparent: true, depthWrite: false, toneMapped: false, color: "#000000", polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 }), nTemas);
  temas.instanceColor = null; temas.frustumCulled = false; temas.renderOrder = 3; const tg = new Float32Array(nTemas); temas.geometry.setAttribute("tg", new THREE.InstancedBufferAttribute(tg, 1)); temas.material.onBeforeCompile = (s) => { s.vertexShader = s.vertexShader.replace("#include <common>", "#include <common>\nattribute float tg; varying float vTg;").replace("#include <begin_vertex>", "#include <begin_vertex>\nvTg = tg;"); s.fragmentShader = s.fragmentShader.replace("#include <common>", "#include <common>\nvarying float vTg;").replace("#include <opaque_fragment>", "diffuseColor.a *= vTg;\n#include <opaque_fragment>"); }; scene.add(temas);
  const yn = new Yonetmen(S, oyun, gen / yuk), isl = islemeKur({ THREE, renderer, scene, kamera: kam, gen, yuk }), is_ = isaretKur({ scene, oyun, S }), M = new THREE.Matrix4(), v = V(), gol = S.gol || null; let sonG = null, son = null;
  const temasKur = () => { let i = 0; const koy = (x, y, z, r, g, dus = 5.5) => { const h = Math.max(0, y); M.makeScale(r * (1 + h * 1.5), 1, r * (1 + h * 1.5)); M.setPosition(x, 0.012, z); temas.setMatrixAt(i, M); tg[i++] = g * Math.exp(-h * dus); };
    for (const p of oyun.kisiler) if (!p.grup.visible) { for (let j = 0; j < 7; j++) koy(0, -9, 0, 0, 0); } else { for (const y of ["R", "L"]) { const a = p.kemik["burun" + y].localToWorld(v.set(0, -0.028, 0.03)).toArray(), b = p.kemik["ayak" + y].localToWorld(v.set(0, -0.075, -0.05)).toArray(); koy(a[0], a[1], a[2], 0.23, 0.8, 13); koy(b[0], b[1], b[2], 0.21, 0.8, 13); koy((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2, 0.58, 0.5); } p.kemik.kok.getWorldPosition(v); koy(v.x, Math.max(0, v.y - 0.75) * 0.5 + (v.y < 0.6 ? v.y * 0.6 : 0), v.z, v.y < 0.6 ? 1.5 : 1.15, v.y < 0.6 ? 0.6 : 0.34); }
    v.copy(top.position); koy(v.x, v.y - 0.11, v.z, 0.36, 0.7); temas.instanceMatrix.needsUpdate = true; temas.geometry.attributes.tg.needsUpdate = true; };
  // Kameranın dibindeki oyuncu bütün olarak saydamlaşır: filmde alt karelerin f kadarında hiç çizilmez (gölgesi, ayakkabısı kalmaz), canlı odada noktalı.
  // kam.sil = [oyuncu, g]: o andan sonra çizilmez (top kamerası vuranın içinden geçer).
  let cokKare = false, altSira = 0;
  const soluklastir = (kes, t, g, sil, haric) => {
    const L = [], esik = ((altSira + 0.5) * 0.6180339887) % 1;
    for (const p of oyun.kisiler) {
      let f = 0; if (kes && p !== haric) { p.kemik.kok.getWorldPosition(v); if (v.distanceTo(kam.position) < kes + 2.2) f = 1 - yum((oyun.aciklik(p, kam.position) - kes * 0.5) / (kes * 0.6)); }
      if (sil && String(p.o.id) === String(sil[0])) f = Math.max(f, yum((g - sil[1]) / 0.05)); p.grup.visible = !(f > 0.998 || (cokKare && f > 0.002 && esik < f)); if (!cokKare && f > 0.002 && f <= 0.998) { p.kemik.kok.getWorldPosition(v); L.push([f, v.clone(), 0.18 + Math.max(...["burunR", "burunL", "elR", "elL"].map((a) => { const q = p.kemik[a].getWorldPosition(V()); return Math.hypot(q.x - v.x, q.z - v.z); }))]); }
    }
    L.sort((a, b) => b[0] - a[0]); for (let i = 0; i < 3; i++) { const u = SOLUK.kisi.value[i]; if (L[i]) { SOLUK.yari.value[i] = L[i][2]; L[i][1].applyMatrix4(kam.matrixWorldInverse); u.set(L[i][1].x, L[i][1].y, L[i][1].z, L[i][0]); } else u.set(0, 0, 0, 0); }
    SOLUK.yukari.value.set(0, 1, 0).transformDirection(kam.matrixWorldInverse); SOLUK.tohum.value = (((t * 7919.7) % 1) + 1) % 1; SOLUK.golge.value = cokKare ? (((t * 5237.3) % 1) + 1) % 1 : 0;
  };
  // Göz kamerası: gözün tam önüne giren kol (dirsekten parmak ucuna) görüşü kapatmasın, bütünüyle silinsin. Yüzün yanından geçen kol görünür.
  // Canlı odada sahne donabildiği için el yarı saydam kalmaz: ya bütün görünür ya hiç (kolAcik, eşikte titremesin diye iki sınırlı).
  const e1 = new THREE.Vector3(), e2 = new THREE.Vector3(), kolAcik = [1, 1], kolGor = (o) => {
    if (!o) { KOL_GOR.value.set(1, 1); kolAcik.fill(1); return; } const ileri = new THREE.Vector3(0, 0, -1).applyQuaternion(kam.quaternion);
    ["R", "L"].forEach((y, i) => { let m = 9; const L = ["onkol", "bilek", "el"].map((a) => o.kemik[a + y].getWorldPosition(new THREE.Vector3())); L.push(e2.copy(L[2]).sub(L[1]).setLength(0.1).add(L[2]).clone());
      for (let j = 0; j < 3; j++) for (let q = 0; q <= 4; q++) { e1.copy(L[j]).lerp(L[j + 1], q / 4).sub(kam.position); const u = e1.length(), z = e1.dot(ileri); if (z > 0.6 * u) m = Math.min(m, j ? u - 0.055 : u); /* el ön koldan geniş: 13 cm'den yakınsa içi boş eldiven görünürdü */ } let h = yum((m - 0.08) / 0.03); if (!cokKare) h = kolAcik[i] += ((h > (kolAcik[i] > 0.5 ? 0.4 : 0.85) ? 1 : 0) - kolAcik[i]) * 0.3; KOL_GOR.value.setComponent(i, h); });
  };
  // Göz kamerasının içinde durduğu beden çizilmez (gölgesi düşer); ön kollar ve eldivenler ya da eller görünür
  const GIZLI = new THREE.MeshBasicMaterial({ colorWrite: false, depthWrite: false }); let gozde = null;
  const gozBeden = (p) => { if (p === gozde) return; if (gozde) gozde.bakan(null); if (p) p.bakan(GIZLI); gozde = p; };
  function an(t) {                                                              // sahneyi film zamanı t'ye getirir
    const g = yn.zaman(t); if (g !== sonG) { const p = oyun.kur(g); oyun.sonG = g; top.position.copy(p); top.quaternion.copy(oyun.topDonus(g)); sonG = g; }
    son = yn.uygula(t, kam); const goz = son.c.kam.tur === "goz" ? yn.kisi(son.c.kam.kim) : null, icinde = goz && goz.kemik.kafa.localToWorld(v.set(0, 0.085, 0.04)).distanceTo(kam.position) < 0.62 ? goz : null, kes = son.c.kam.kes ?? (goz ? 0.7 : 0);
    YAKIN.value = Math.min(kes, 0.3); gozBeden(icinde); kolGor(icinde); soluklastir(kes, t, g, son.c.kam.sil, icinde); if (icinde) YAKIN.value = 0.07; KOL_SOL.value.set(icinde ? 0.12 : 0, icinde ? 0.24 : 0); temasKur(); is_.guncelle(t, g, kam);
    let cA = 0.12, cB = 0.1; for (const o of S.olaylar || []) { const q = yum((g - o.g) / 0.5) * (1 - 0.35 * yum((g - o.g - 5) / 5)); if (o.takim === "a") { cA = Math.max(cA, q); cB *= 1 - q; } else { cB = Math.max(cB, q); cA *= 1 - q; } }
    if (S.coskuYol) cA = Math.max(cA, zamanda(S.coskuYol, t)); if (S.yagmurYol) st.yagmurAyarla(zamanda(S.yagmurYol, t));
    const od = son.h || top.position, kay = (S.zamanKay || 20) + (S.ortamYol ? cizgide(S.ortamYol, t) : 0);   // ortamYol: oyuncular donmuşken yağmur ve tribün yürüsün
    st.guncelle(g + kay, kam, { coskuA: cA, coskuB: cB, agVurus: gol ? { t0: gol.g + kay, kale: 1, y: gol.y, z: gol.z, guc: gol.guc ?? 0.8 } : null, odak: [od.x, od.y, od.z] }); return son;
  }
  function ciz(t, ek = {}) {
    an(t); const c = son.c, u = son.h ? son.h.distanceTo(son.p) : 30, gr = c.golge || sik(u * 1.15, 9, 46), gx = son.h ? sik(son.h.x, -52, 52) : 40, gz = son.h ? sik(son.h.z, -34, 34) : 0; st.golgeOdagi(Math.round(gx * 2) / 2, Math.round(gz * 2) / 2, Math.round(gr));
    const ust = c.t1 - 1e-6;                                                    // alt kareler kesmenin öbür yanına taşmaz
    const altKare = ek.altKare ?? c.altKare ?? S.altKare ?? (son.diyafram > 0.004 ? 40 : 20); cokKare = altKare > 1;
    isl.ciz({ t, anCiz: (tA, i) => { altSira = i || 0; an(sik(tA, c.t0, ust)); }, altKare, enstantane: son.enstantane, odakMesafe: son.odak, diyafram: ek.altKare === 1 ? 0 : son.diyafram, parlama: S.parlama ?? 1, pozlama: (S.pozlama ?? 1) * (c.pozlama ?? 1), vinyet: S.vinyet ?? 0.35, ton: S.ton || "mac", karart: ek.karart || 0 }); return son;
  }
  // Çimi fotoğraftaki renge yaklaştırır: aynı yer noktaları 3D'de fotoğrafın kamerasından ölçülür, çarpan birkaç turda oturur.
  // S.foto.cim = [[x, z, r, g, b, güneşte], …] (doğrusal renk; foto_isik.py). guc: 0 = dokunma, 1 = birebir.
  function cimEsle(P, guc = 0.85) {
    const f = S.foto, gl = renderer.getContext(), b = new Uint8Array(gen * yuk * 4), dog = (v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4), D = new Float32Array(256).map((_, i) => dog(i / 255));
    const o = Math.max(1, (f.gen / f.yuk) / (gen / yuk)), kur = () => { const q = oyun.kur(0); top.position.copy(q); kam.position.copy(yn.fotoK); kam.quaternion.copy(yn.fotoQ); kam.fov = 2 * Math.atan(Math.tan(f.fov * Math.PI / 360) * o) * 180 / Math.PI; kam.aspect = gen / yuk; kam.near = 0.12; kam.updateProjectionMatrix(); kam.updateMatrixWorld(true); st.guncelle(S.zamanKay || 20, kam, { coskuA: 0.1, coskuB: 0.1, agVurus: null, odak: [40, 0, 0] }); };
    const cp = [1, 1, 1], gp = [1, 1, 1]; let olcum = null;
    for (let tur = 0; tur < 5; tur++) {
      isl.ciz({ t: 0, anCiz: kur, altKare: 1, enstantane: 0, parlama: S.parlama ?? 1, pozlama: S.pozlama ?? 1, vinyet: 0, ton: S.ton || "mac" }); gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.readPixels(0, 0, gen, yuk, gl.RGBA, gl.UNSIGNED_BYTE, b);
      const T = [0, 1].map(() => ({ n: 0, f: [0, 0, 0], s: [0, 0, 0] }));
      for (const [x, z, r, g, bl, is] of P) {
        v.set(x, 0, z).project(kam); const px = Math.round((v.x + 1) / 2 * gen), py = Math.round((v.y + 1) / 2 * yuk); if (px < 3 || py < 3 || px >= gen - 3 || py >= yuk - 3 || v.z > 1) continue;
        const c = [0, 0, 0]; for (let j = -2; j <= 2; j++) for (let i = -2; i <= 2; i++) { const k = ((py + j) * gen + px + i) * 4; for (let q = 0; q < 3; q++) c[q] += D[b[k + q]] / 25; }
        if (c[0] > c[1] * 1.1) continue; const t = T[is ? 1 : 0]; t.n++; [r, g, bl].forEach((q, i) => { t.f[i] += q; t.s[i] += c[i]; });
      }
      const oran = (t) => t.f.map((q, i) => sik(q / Math.max(1e-5, t.s[i]), 0.4, 2.5)), A = T[1].n >= 8 ? T[1] : T[0]; if (A.n < 8) return null; const ra = oran(A), rg = T[0].n >= 8 && T[1].n >= 8 ? oran(T[0]) : null;
      olcum = { tur, gunes: T[1].n, golge: T[0].n, oran: ra, oranGolge: rg }; if (tur === 4) break;
      for (let i = 0; i < 3; i++) { cp[i] = sik(cp[i] * ra[i] ** 0.85, 0.35, 2.6); if (rg) gp[i] = sik(gp[i] * (rg[i] / ra[i]) ** 0.85, 0.35, 2.6); }
      st.cimAyarla({ carpan: cp, golge: gp });
    }
    const son_ = { carpan: cp.map((q) => q ** guc), golge: gp.map((q) => q ** guc) }; st.cimAyarla(son_); sonG = null; return { ...son_, olcum };
  }
  const cim = S.foto && S.foto.cim ? cimEsle(S.foto.cim, S.foto.cimGuc ?? 0.85) : null;
  return { sure: yn.sure, isaret: is_, cim, ciz, an, oyun, yonetmen: yn, kamera: kam, renderer, scene, stadyum: st, isleme: isl, top, model };
}
