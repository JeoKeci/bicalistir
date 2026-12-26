// Üç boyutlu oda, ışıklar, kamera (Video 17, 25 Aralık 2026, Claude). Fizik cm, sahne metre: X sağa, Z kameraya.
import * as THREE from "three";
import { kediYap, KALEM, DOLGU } from "../yapim/karakter3d.js";
import { arabaYap } from "./araba3d.js";
import { BOY, EN, ESYA, SEHPA } from "./oda.js";
import { ahsapDoku, dokuYap, kutuGeo, malzeme, rasgele, Yapici } from "./yapi.js";

export const X = (x) => (x - EN / 2) / 100, Z = (y) => (BOY / 2 - y) / 100;
const kis = (v, a, b) => Math.min(b, Math.max(a, v)), yum = (v) => { v = kis(v, 0, 1); return v * v * (3 - 2 * v); };
const RAD = Math.PI / 180, DUVAR = 1.42, SUPUR = 0.1;               // duvar ve süpürgelik boyu (m)

export function sahneKur(tuval) {
  const cizer = new THREE.WebGLRenderer({ canvas: tuval, antialias: true, powerPreference: "high-performance" });
  cizer.toneMapping = THREE.ACESFilmicToneMapping; cizer.toneMappingExposure = 1.22; cizer.shadowMap.enabled = true; cizer.shadowMap.type = THREE.PCFShadowMap;
  const sahne = new THREE.Scene(), kamera = new THREE.PerspectiveCamera(34, 1, 0.02, 40);
  const arka = dokuYap(16, 512, (g, w, h) => { const r = g.createLinearGradient(0, 0, 0, h); r.addColorStop(0, "#0a0e1a"); r.addColorStop(0.45, "#111a30"); r.addColorStop(1, "#0a0d16"); g.fillStyle = r; g.fillRect(0, 0, w, h); }, false); sahne.background = arka;
  { const s = new THREE.Scene(), k = (w, h, d, x, y, z, c, g) => { const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), new THREE.MeshBasicMaterial({ color: new THREE.Color(c).multiplyScalar(g), side: THREE.DoubleSide })); m.position.set(x, y, z); s.add(m); };
    k(9, 6, 9, 0, 1, 0, 0x27324f, 0.55); k(2.2, 1.6, 0.1, 2, 1.8, -4, 0xa9c2ff, 7); k(1, 1, 1, -1.4, 2.6, -2.5, 0xffc88a, 9); k(4, 0.1, 4, 0, 3.8, 1, 0xdfe6ff, 0.9); k(9, 0.1, 9, 0, -1.9, 0, 0x6a4a30, 0.6);
    const p = new THREE.PMREMGenerator(cizer); sahne.environment = p.fromScene(s, 0.04).texture; p.dispose(); }

  // ---------- ışıklar ----------
  const gok = new THREE.HemisphereLight(0x8fa8ff, 0x3a2a24, 1); sahne.add(gok);
  const ana = new THREE.DirectionalLight(0xffffff, 1); ana.castShadow = true; ana.shadow.mapSize.set(2048, 2048); ana.shadow.radius = 2; ana.shadow.bias = -0.0008; ana.shadow.normalBias = 0.012; Object.assign(ana.shadow.camera, { left: -2.5, right: 2.5, top: 2.1, bottom: -2.1, near: 0.5, far: 9 }); sahne.add(ana, ana.target);
  const lambaI = new THREE.PointLight(0xffb26b, 0, 7, 1.5); lambaI.position.set(X(ESYA.lamba.x), 1.2, Z(ESYA.lamba.y) + 0.02); sahne.add(lambaI);
  const farI = new THREE.SpotLight(0xffffff, 0, 4, 0.7, 0.8, 0.75); farI.castShadow = true; farI.shadow.mapSize.set(1024, 1024); farI.shadow.radius = 2; farI.shadow.bias = -0.0025; farI.shadow.normalBias = 0.006; farI.shadow.camera.near = 0.03; sahne.add(farI, farI.target);
  const halkaI = new THREE.PointLight(0xffffff, 0, 1.5, 1.7); sahne.add(halkaI);
  const dolguI = new THREE.DirectionalLight(0xc6d4ff, 0.3); dolguI.position.set(-2.2, 2.4, 3); sahne.add(dolguI);
  const AY = { renk: new THREE.Color(0xa8c0ff), yer: new THREE.Vector3(1.5, 3.4, -2.3) }, SICAK = { renk: new THREE.Color(0xffd3a0), yer: new THREE.Vector3(0.5, 3.8, -1.7) };

  // ---------- oda ----------
  const Y = new Yapici(), ev = new THREE.Group(); sahne.add(ev);
  const beyaz = malzeme(0xe9ebf0, 0.6), boya = malzeme(0x415284, 0.92), boyaU = malzeme(0xe9ebf0, 0.55), ahsapA = malzeme(0xc99a63, 0.6), ahsapK = malzeme(0x7d5232, 0.6), metal = malzeme(0x3a4152, 0.45, { metalness: 0.4 });
  Y.koy(kutuGeo(EN / 100 + 0.18, 0.12, BOY / 100 + 0.18, 0.02), malzeme(0x232b42, 0.8), { y: -0.121 });
  { const t = ahsapDoku(["#b9814f", "#ae7645", "#c28b58", "#a56e3f", "#b67d4a"], 7); t.repeat.set(EN / 230, BOY / 230); const m = new THREE.Mesh(new THREE.PlaneGeometry(EN / 100, BOY / 100), new THREE.MeshStandardMaterial({ map: t, roughness: 0.52 })); m.rotation.x = -Math.PI / 2; m.receiveShadow = true; ev.add(m); }
  const duvar = [["arka", 0, -BOY / 200, 0, EN / 100], ["on", 0, BOY / 200, Math.PI, EN / 100], ["sol", -EN / 200, 0, Math.PI / 2, BOY / 100], ["sag", EN / 200, 0, -Math.PI / 2, BOY / 100]].map(([ad, x, z, don, u]) => {   // yerel +z odaya bakar
    const g = new THREE.Group(), yuksek = new THREE.Group(), S = new Yapici(), T = new Yapici(); g.position.set(x, 0, z); g.rotation.y = don; ev.add(g); g.add(yuksek);
    S.koy(kutuGeo(u + 0.12, SUPUR, 0.06, 0.008), beyaz, { z: -0.03 }); S.bitir(g);
    T.koy(new THREE.BoxGeometry(u + 0.12, DUVAR, 0.045), boya, { y: DUVAR / 2, z: -0.036 }); T.koy(new THREE.BoxGeometry(u + 0.135, 0.02, 0.06), boyaU, { y: DUVAR + 0.01, z: -0.036 }); T.bitir(yuksek, false);
    return { ad, g, yuksek, n: [Math.sin(don), Math.cos(don)], k: 1 };
  });
  const dv = Object.fromEntries(duvar.map((d) => [d.ad, d.yuksek]));

  /* pencere: gece, ay, uzakta şehir */
  { const px = X(299), g = new THREE.Group(); g.position.set(px, 0.99, 0); dv.arka.add(g); const w = 0.84, h = 0.66, P = new Yapici();
    const gece = dokuYap(640, 512, (c, W, H) => { const r = rasgele(3), a = c.createLinearGradient(0, 0, 0, H); a.addColorStop(0, "#0b1640"); a.addColorStop(0.6, "#2a3f86"); a.addColorStop(1, "#6a6fb0"); c.fillStyle = a; c.fillRect(0, 0, W, H);
      for (let i = 0; i < 90; i++) { c.fillStyle = `rgba(255,255,255,${0.25 + r() * 0.7})`; c.beginPath(); c.arc(r() * W, r() * H * 0.68, 0.8 + r() * 1.7, 0, 7); c.fill(); }
      const ay = c.createRadialGradient(470, 128, 20, 470, 128, 150); ay.addColorStop(0, "rgba(230,238,255,0.55)"); ay.addColorStop(1, "rgba(230,238,255,0)"); c.fillStyle = ay; c.fillRect(300, 0, 340, 300); c.fillStyle = "#f6f3e2"; c.beginPath(); c.arc(470, 128, 46, 0, 7); c.fill(); c.fillStyle = "rgba(200,196,176,0.55)"; for (const [x, y, q] of [[455, 116, 10], [486, 138, 7], [468, 150, 5]]) { c.beginPath(); c.arc(x, y, q, 0, 7); c.fill(); }
      let x = -10; while (x < W) { const u = 34 + r() * 52, b = 60 + r() * 110; c.fillStyle = r() < 0.5 ? "#141b3c" : "#1a2247"; c.fillRect(x, H - b, u, b); for (let i = 8; i < u - 8; i += 13) for (let j = 12; j < b - 8; j += 17) if (r() < 0.36) { c.fillStyle = r() < 0.75 ? "#ffd58a" : "#9fc4ff"; c.fillRect(x + i, H - b + j, 6, 8); } x += u + r() * 8; } }, false);
    const cam = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ map: gece, toneMapped: false })); cam.position.z = -0.008; g.add(cam);
    for (const s of [-1, 1]) { P.koy(kutuGeo(0.045, h + 0.09, 0.05, 0.008), boyaU, { x: s * (w / 2 + 0.02), y: -h / 2 - 0.045, z: 0.005 }); P.koy(new THREE.BoxGeometry(w + 0.08, 0.045, 0.05), boyaU, { y: s * (h / 2 + 0.02), z: 0.005 }); }
    P.koy(new THREE.BoxGeometry(0.024, h, 0.03), boyaU, { z: 0.004 }); P.koy(new THREE.BoxGeometry(w, 0.022, 0.03), boyaU, { y: 0.06, z: 0.004 }); P.koy(kutuGeo(w + 0.2, 0.03, 0.11, 0.008), boyaU, { y: -h / 2 - 0.07, z: 0.045 });
    const cubuk = new THREE.CylinderGeometry(0.011, 0.011, w + 0.42, 10); cubuk.rotateZ(Math.PI / 2); P.koy(cubuk, ahsapK, { y: h / 2 + 0.075, z: 0.07 });
    for (const s of [-1, 1]) { const q = new THREE.PlaneGeometry(0.2, h + 0.36, 32, 1), p = q.attributes.position; for (let i = 0; i < p.count; i++) p.setZ(i, 0.018 * Math.sin((p.getX(i) / 0.2) * 5 * Math.PI * 2)); q.computeVertexNormals(); P.koy(q, malzeme(0xd9c9a8, 0.95, { side: THREE.DoubleSide }), { x: s * (w / 2 + 0.1), y: -0.11, z: 0.07 }); }
    P.bitir(g, false); }
  /* ayın yere düşen ışığı */
  const ayDoku = dokuYap(256, 256, (c, W) => { c.fillStyle = "#000"; c.fillRect(0, 0, W, W); c.filter = "blur(5px)"; c.fillStyle = "#fff"; for (const [a, b] of [[20, 20], [134, 20], [20, 122], [134, 122]]) c.fillRect(a, b, 102, b < 60 ? 90 : 114); }, false);
  const ayIz = new THREE.Mesh(new THREE.BufferGeometry(), new THREE.MeshBasicMaterial({ map: ayDoku, color: 0x7f9dff, transparent: true, opacity: 0.4, blending: THREE.AdditiveBlending, depthWrite: false }));
  ayIz.geometry.setAttribute("position", new THREE.Float32BufferAttribute([[262, 232], [336, 232], [206, 128], [290, 128]].flatMap(([x, y]) => [X(x), 0.008, Z(y)]), 3)); ayIz.geometry.setAttribute("uv", new THREE.Float32BufferAttribute([0, 1, 1, 1, 0, 0, 1, 0], 2)); ayIz.geometry.setIndex([0, 2, 1, 1, 2, 3]); ayIz.renderOrder = 1; ev.add(ayIz);

  /* çerçeve */
  { const d = dokuYap(640, 440, (c, W, H) => { const a = c.createLinearGradient(0, 0, W, H); a.addColorStop(0, "#10182c"); a.addColorStop(1, "#1b2745"); c.fillStyle = a; c.fillRect(0, 0, W, H); c.fillStyle = "#ff8a1f"; c.beginPath(); c.arc(W - 118, 112, 54, 0, 7); c.fill(); c.fillStyle = "#f4f6fb"; c.font = "800 118px 'Segoe UI', system-ui, sans-serif"; c.fillText("Bi’", 52, 196); c.fillText("Çalıştır", 52, 326); c.fillStyle = "#ff8a1f"; c.fillRect(56, 362, 150, 10); }, false);
    const g = new THREE.Group(), P = new Yapici(); g.position.set(X(100), 1.0, 0.002); dv.arka.add(g); P.koy(kutuGeo(0.76, 0.54, 0.024, 0.006), ahsapA, { y: -0.27 }); P.bitir(g, false); const m = new THREE.Mesh(new THREE.PlaneGeometry(0.7, 0.48), new THREE.MeshStandardMaterial({ map: d, roughness: 0.8 })); m.position.z = 0.0135; m.receiveShadow = true; g.add(m); }

  /* halı */
  { const d = dokuYap(768, 540, (c, W, H) => { c.fillStyle = "#24335e"; c.fillRect(0, 0, W, H); c.fillStyle = "#e7dcc4"; c.fillRect(22, 22, W - 44, H - 44); c.fillStyle = "#2f4377"; c.fillRect(36, 36, W - 72, H - 72); const s = 58; for (let i = 0; i * s < W - 100; i++) for (let j = 0; j * s < H - 100; j++) { const x = 50 + i * s + s / 2, y = 52 + j * s + s / 2, k = (i + j) % 3; c.fillStyle = ["#e7dcc4", "#c9764a", "#6d86c4"][k]; c.beginPath(); c.moveTo(x, y - 24); c.lineTo(x + 24, y); c.lineTo(x, y + 24); c.lineTo(x - 24, y); c.closePath(); c.fill(); c.fillStyle = "#2f4377"; c.beginPath(); c.moveTo(x, y - 12); c.lineTo(x + 12, y); c.lineTo(x, y + 12); c.lineTo(x - 12, y); c.closePath(); c.fill(); }
      const r = rasgele(8); for (let i = 0; i < 5200; i++) { c.fillStyle = `rgba(${r() < 0.5 ? "255,255,255" : "0,0,0"},${r() * 0.09})`; c.fillRect(r() * W, r() * H, 2, 5); } }, false);
    const m = new THREE.Mesh(new THREE.PlaneGeometry(1.86, 1.3), new THREE.MeshStandardMaterial({ map: d, roughness: 1 })); m.rotation.x = -Math.PI / 2; m.position.set(X(214), 0.005, Z(152)); m.receiveShadow = true; ev.add(m); }

  /* koltuk */
  { const { x, y, a, b } = ESYA.koltuk, w = (2 * a) / 100, d = (2 * b) / 100, k1 = malzeme(0x2f7f86, 0.95), k2 = malzeme(0x3b949a, 0.95), o = { x: X(x), z: Z(y) }, p = (en, boy, der, r, m, px, py, pz, rx = 0, rz = 0) => Y.koy(kutuGeo(en, boy, der, r), m, { x: o.x + px, y: py, z: o.z + pz, rx, rz });
    p(w, 0.26, d, 0.05, k1, 0, 0.002, 0); p(w - 0.1, 0.46, 0.2, 0.08, k1, 0, 0.22, -d / 2 + 0.11); for (const s of [-1, 1]) p(0.2, 0.44, d, 0.08, k1, s * (w / 2 - 0.1), 0.02, 0);
    for (const s of [-1, 1]) { p((w - 0.42) / 2 - 0.01, 0.15, d - 0.2, 0.06, k2, s * (w - 0.42) / 4, 0.25, 0.08); p((w - 0.44) / 2 - 0.02, 0.32, 0.15, 0.07, k2, s * (w - 0.42) / 4, 0.38, -0.12, -0.16); }
    p(0.32, 0.3, 0.12, 0.06, malzeme(0xe0a33a, 0.95), -0.42, 0.41, 0.02, -0.34, 0.12); }
  /* kitaplık: odaya (-x) bakar */
  { const { x, y, a, b } = ESYA.dolap, H = 1.02, D = (2 * a) / 100, U = (2 * b) / 100, cx = X(x), cz = Z(y), p = (en, boy, der, m, px, py, pz, r = 0.008) => Y.koy(kutuGeo(en, boy, der, r), m, { x: cx + px, y: py, z: cz + pz }), r = rasgele(21);
    p(D, 0.12, U, beyaz, 0, 0.001, 0); p(0.02, H, U, beyaz, D / 2 - 0.01, 0, 0); for (const s of [-1, 1]) p(D, H, 0.026, beyaz, 0, 0, s * (U / 2 - 0.013)); p(D, H, 0.02, beyaz, 0, 0, 0.12); for (const h of [0.41, 0.7, H]) p(D, 0.026, U, beyaz, 0, h, 0);
    const rk = [0xb5432a, 0xe0a030, 0x4f8f57, 0x6f8fb8, 0x7d5fa8, 0xe9e2d4, 0x2c5f8a, 0xc8745a].map((c) => malzeme(c, 0.8));
    for (const h of [0.122, 0.437, 0.727]) for (const [z0, z1] of [[-U / 2 + 0.04, 0.1], [0.145, U / 2 - 0.04]]) { let z = z0; while (z < z1 - 0.05) { if (r() < 0.1) { z += 0.09; continue; } const e = 0.018 + r() * 0.022, by = 0.17 + r() * 0.075; p(0.15 + r() * 0.05, by, e, rk[(r() * rk.length) | 0], -0.02, h, z + e / 2, 0.003); z += e + 0.0015; } }
    Y.koy(new THREE.SphereGeometry(0.1, 28, 20), malzeme(0x2f74b5, 0.45), { x: cx, y: H + 0.19, z: cz - 0.38 }); Y.koy(new THREE.CylinderGeometry(0.06, 0.07, 0.02, 24), ahsapK, { x: cx, y: H + 0.036, z: cz - 0.38 }); Y.koy(new THREE.TorusGeometry(0.115, 0.006, 8, 40, Math.PI * 1.15), pirincM, { x: cx, y: H + 0.19, z: cz - 0.38, rz: 2.2 });
    p(0.13, 0.17, 0.3, malzeme(0xc8553a, 0.6), 0, H + 0.026, 0.33, 0.03); for (const s of [-1, 1]) { const c = new THREE.CylinderGeometry(0.05, 0.05, 0.012, 24); c.rotateZ(Math.PI / 2); Y.koy(c, metal, { x: cx - 0.066, y: H + 0.11, z: cz + 0.33 + s * 0.08 }); } }
  /* sehpa: cam üst, dört ince ayak */
  const camM = new THREE.MeshPhysicalMaterial({ color: 0xbfe0f2, roughness: 0.06, metalness: 0, transparent: true, opacity: 0.2, depthWrite: false, envMapIntensity: 2.4 });
  { const { x, y, a, b, r } = SEHPA, h = 0.42, cx = X(x), cz = Z(y); for (const [u, v] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) Y.koy(new THREE.CylinderGeometry(r / 100, r / 100, h, 16), ahsapK, { x: cx + (u * a) / 100, y: h / 2, z: cz - (v * b) / 100 });
    for (const v of [-1, 1]) Y.koy(new THREE.BoxGeometry((2 * a) / 100, 0.03, 0.022), ahsapK, { x: cx, y: h - 0.018, z: cz + (v * b) / 100 }); for (const u of [-1, 1]) Y.koy(new THREE.BoxGeometry(0.022, 0.03, (2 * b) / 100), ahsapK, { x: cx + (u * a) / 100, y: h - 0.018, z: cz });
    const c = new THREE.Mesh(kutuGeo((2 * a) / 100 + 0.1, 0.014, (2 * b) / 100 + 0.1, 0.02), camM); c.position.set(cx, h, cz); c.renderOrder = 4; ev.add(c); const kn = new THREE.LineLoop(new THREE.BufferGeometry().setFromPoints([[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([u, v]) => new THREE.Vector3(cx + u * (a / 100 + 0.05), h + 0.012, cz + v * (b / 100 + 0.05)))), new THREE.LineBasicMaterial({ color: 0xcdeaff, transparent: true, opacity: 0.45 })); ev.add(kn);
    /* ince belli çay */
    const bardak = new THREE.LatheGeometry([[0, 0], [0.019, 0], [0.021, 0.012], [0.015, 0.036], [0.018, 0.058], [0.022, 0.074]].map(([p, q]) => new THREE.Vector2(p, q)), 24); Y.koy(bardak, malzeme(0xa8361a, 0.12, { emissive: 0x2a0800 }), { x: cx - 0.22, y: h + 0.024, z: cz + 0.08 }); Y.koy(new THREE.CylinderGeometry(0.045, 0.034, 0.009, 28), beyaz, { x: cx - 0.22, y: h + 0.019, z: cz + 0.08 });
    Y.koy(kutuGeo(0.17, 0.022, 0.23, 0.004), malzeme(0x7d5fa8, 0.8), { x: cx + 0.2, y: h + 0.015, z: cz - 0.03, ry: 0.4 }); }
  /* puf, saksı, lamba, kitaplar, terlikler */
  { const { x, y, r } = ESYA.puf, R = r / 100, p = [[0, 0.002], [R * 0.86, 0.002], [R * 0.98, 0.05], [R, 0.14], [R * 0.97, 0.24], [R * 0.84, 0.31], [R * 0.5, 0.335], [0.02, 0.33], [0, 0.325]], m = malzeme(0x8a4f79, 1); Y.koy(new THREE.LatheGeometry(p.map(([a, b]) => new THREE.Vector2(a, b)), 40), m, { x: X(x), z: Z(y) }); for (let i = 0; i < 8; i++) { const a = (i / 8) * Math.PI * 2, e = new THREE.CatmullRomCurve3([[R * 0.3, 0.337], [R * 0.84, 0.313], [R * 0.985, 0.24], [R * 1.01, 0.14], [R * 0.99, 0.05]].map(([q, h]) => new THREE.Vector3(Math.cos(a) * q, h, Math.sin(a) * q))); Y.koy(new THREE.TubeGeometry(e, 14, 0.005, 5), malzeme2, { x: X(x), z: Z(y) }); } }
  { const { x, y, r } = ESYA.saksi, R = r / 100, m = malzeme(0xd9d4c8, 0.7), yap = [malzeme(0x3f8a52, 0.7, { side: THREE.DoubleSide }), malzeme(0x2f7345, 0.7, { side: THREE.DoubleSide })], q = rasgele(13); Y.koy(new THREE.LatheGeometry([[0, 0.002], [R * 0.72, 0.002], [R, 0.26], [R * 0.93, 0.265], [R * 0.88, 0.22]].map(([a, b]) => new THREE.Vector2(a, b)), 32), m, { x: X(x), z: Z(y) }); Y.koy(new THREE.CylinderGeometry(R * 0.88, R * 0.88, 0.01, 24), malzeme(0x3a2a20, 1), { x: X(x), y: 0.225, z: Z(y) });
    for (let i = 0; i < 15; i++) { const a = i * 2.4 + q() * 0.5, u = 0.3 + q() * 0.34, eg = 0.25 + q() * 0.55, s = new THREE.Shape(); s.moveTo(0, 0); s.bezierCurveTo(0.055, u * 0.25, 0.05, u * 0.7, 0, u); s.bezierCurveTo(-0.05, u * 0.7, -0.055, u * 0.25, 0, 0); const g = new THREE.ShapeGeometry(s, 10), p = g.attributes.position; for (let k = 0; k < p.count; k++) { const v = p.getY(k) / u; p.setZ(k, 0.16 * v * v * u - 0.35 * Math.abs(p.getX(k))); } g.computeVertexNormals(); g.rotateX(eg); g.rotateY(a); Y.koy(g, yap[i % 2], { x: X(x) + 0.03 * Math.sin(a), y: 0.24, z: Z(y) + 0.03 * Math.cos(a) }); } }
  const abajur = new THREE.MeshStandardMaterial({ color: 0xf3dfb8, roughness: 1, emissive: 0xffa94f, emissiveIntensity: 0, side: THREE.DoubleSide });
  { const { x, y, r } = ESYA.lamba, R = r / 100, cx = X(x), cz = Z(y); Y.koy(new THREE.LatheGeometry([[0, 0.002], [R * 0.9, 0.002], [R, 0.03], [R, 0.11], [R * 0.86, 0.145], [0.03, 0.155], [0, 0.155]].map(([a, b]) => new THREE.Vector2(a, b)), 36), ahsapK, { x: cx, z: cz }); Y.koy(new THREE.CylinderGeometry(0.012, 0.012, 1.05, 12), metal, { x: cx, y: 0.66, z: cz }); const s = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.19, 0.27, 40, 1, true), abajur); s.position.set(cx, 1.24, cz); ev.add(s); }
  { const { x, y, aci } = ESYA.kitap, L = [[0.24, 0.036, 0.175, 0x2c5f8a, 0], [0.225, 0.028, 0.165, 0xc8553a, 0.12], [0.235, 0.04, 0.17, 0x4f8f57, -0.08], [0.2, 0.026, 0.15, 0xe0a030, 0.2]]; let h = 0.001; for (const [a, b, c, r, d] of L) { Y.koy(kutuGeo(a, b, c, 0.004), malzeme(r, 0.7), { x: X(x), y: h, z: Z(y), ry: aci * RAD + d }); Y.koy(kutuGeo(a - 0.012, b - 0.01, c + 0.001, 0.002), malzeme(0xf1ead8, 0.9), { x: X(x) + 0.004, y: h + 0.005, z: Z(y), ry: aci * RAD + d }); h += b; } }
  { const tm = malzeme(0xd67a92, 0.95), tb = malzeme(0xf3dfe4, 0.95); for (const t of [ESYA.terlik1, ESYA.terlik2]) { const g = { x: X(t.x), z: Z(t.y), ry: (t.aci || 0) * RAD }; Y.koy(kutuGeo(0.095, 0.022, 0.24, 0.045), tm, { ...g, y: 0.001 }); Y.koy(kutuGeo(0.08, 0.008, 0.215, 0.038), tb, { ...g, y: 0.021 }); const k = new THREE.SphereGeometry(1, 20, 12, 0, Math.PI * 2, 0, Math.PI / 2); k.scale(0.049, 0.045, 0.062); k.translate(0, 0.02, -0.055); Y.koy(k, tm, g); } }
  Y.bitir(ev);

  // ---------- araba, kedi ----------
  const A = arabaYap(); sahne.add(A.grup);
  const parla = dokuYap(128, 128, (g) => { const r = g.createRadialGradient(64, 64, 0, 64, 64, 64); r.addColorStop(0, "rgba(255,255,255,1)"); r.addColorStop(0.2, "rgba(255,255,255,0.5)"); r.addColorStop(0.55, "rgba(255,255,255,0.12)"); r.addColorStop(1, "rgba(255,255,255,0)"); g.fillStyle = r; g.fillRect(0, 0, 128, 128); }, false);
  const nokta = new THREE.BufferGeometry(), nokR = new THREE.BufferAttribute(new Float32Array(36), 3); { const p = []; for (let i = 0; i < 12; i++) { const a = Math.PI / 2 - (i / 12) * Math.PI * 2; p.push(Math.cos(a) * 2.6, Math.sin(a) * 2.6, 0.5); } nokta.setAttribute("position", new THREE.Float32BufferAttribute(p, 3)); nokta.setAttribute("color", nokR); }
  const isilti = new THREE.Points(nokta, new THREE.PointsMaterial({ size: 0.036, map: parla, vertexColors: true, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false })); isilti.renderOrder = 8; A.halka.add(isilti);
  const hale = new THREE.Sprite(new THREE.SpriteMaterial({ map: parla, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, opacity: 0, toneMapped: false })); hale.position.set(0, 0, 2.4); hale.renderOrder = 9; A.halka.add(hale);
  const huzme = new THREE.Mesh(new THREE.CylinderGeometry(3, 46, 95, 40, 1, true).translate(0, -47.5, 0).rotateX(-Math.PI / 2), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, uniforms: { renk: { value: new THREE.Color() }, guc: { value: 0 } },
    vertexShader: "varying float u, yk; varying vec3 n, v; void main(){ u = position.z / 95.0; yk = (modelMatrix * vec4(position, 1.0)).y; vec4 p = modelViewMatrix * vec4(position, 1.0); n = normalize(normalMatrix * normal); v = normalize(-p.xyz); gl_Position = projectionMatrix * p; }",
    fragmentShader: "varying float u, yk; varying vec3 n, v; uniform vec3 renk; uniform float guc; void main(){ float k = pow(abs(dot(normalize(n), normalize(v))), 1.6) * smoothstep(0.004, 0.07, yk); gl_FragColor = vec4(renk, guc * k * (1.0 - u) * (1.0 - u) * 0.34); }" })); huzme.renderOrder = 7; huzme.position.z = 0.4; A.halka.add(huzme);
  const kedi = kediYap(); kedi.grup.scale.setScalar(0.56); sahne.add(kedi.grup);

  // gözlerin gördüğü yer: her göz için dokuz ışınlık yelpaze
  const goz = [4.5, -4.5].map((yan) => { const g = new THREE.BufferGeometry(), p = new THREE.BufferAttribute(new Float32Array(30), 3), b = new THREE.BufferAttribute(new Float32Array(20), 2), ind = []; p.setUsage(THREE.DynamicDrawUsage); b.setUsage(THREE.DynamicDrawUsage); for (let i = 0; i < 8; i++) ind.push(0, i + 1, i + 2); g.setAttribute("position", p); g.setAttribute("b", b); g.setIndex(ind);
    const m = new THREE.Mesh(g, new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, uniforms: { renk: { value: new THREE.Color() }, guc: { value: 1 } }, vertexShader: "attribute vec2 b; varying vec2 v; void main(){ v = b; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }",
      fragmentShader: "varying vec2 v; uniform vec3 renk; uniform float guc; void main(){ float d = v.x; float a = 0.42 * pow(1.0 - d, 1.2) + 0.07 + v.y * (0.14 + 0.7 * smoothstep(0.955, 0.985, d)); gl_FragColor = vec4(renk, a * guc); }" })); m.frustumCulled = false; m.renderOrder = 6; sahne.add(m); return { yan, m, p, b }; });
  const gozRenk = { ac: new THREE.Color(0x2fd07a), orta: new THREE.Color(0xffa22e), yakin: new THREE.Color(0xff4a3d) };

  // geçtiği yol: turuncu şerit, 45 saniyede söner
  const IZ_N = 1600, izG = new THREE.BufferGeometry(), izP = new THREE.BufferAttribute(new Float32Array(IZ_N * 12), 3), izB = new THREE.BufferAttribute(new Float32Array(IZ_N * 8), 2); izP.setUsage(THREE.DynamicDrawUsage); izB.setUsage(THREE.DynamicDrawUsage);
  { const I = new Uint32Array(IZ_N * 6); for (let i = 0; i < IZ_N; i++) I.set([4 * i, 4 * i + 1, 4 * i + 2, 4 * i + 1, 4 * i + 3, 4 * i + 2], 6 * i); izG.setAttribute("position", izP); izG.setAttribute("b", izB); izG.setIndex(new THREE.BufferAttribute(I, 1)); for (let i = 0; i < IZ_N * 4; i++) izB.array[2 * i] = -1e6; }
  const izM = new THREE.Mesh(izG, new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, uniforms: { t: { value: 0 } }, vertexShader: "attribute vec2 b; varying vec2 v; uniform float t; void main(){ v = vec2(clamp(1.0 - (t - b.x) / 45.0, 0.0, 1.0), b.y); gl_Position = v.x <= 0.0 ? vec4(2.0, 2.0, 2.0, 1.0) : projectionMatrix * modelViewMatrix * vec4(position, 1.0); }",
    fragmentShader: "varying vec2 v; void main(){ float k = 1.0 - v.y * v.y; gl_FragColor = vec4(vec3(1.0, 0.50, 0.10) + vec3(0.4, 0.3, 0.1) * k * k, v.x * (0.12 + 0.62 * k)); }" })); izM.frustumCulled = false; izM.renderOrder = 2; sahne.add(izM);
  let izI = 0, izS = null;
  function izYaz(x, y, t) {
    if (!izS) { izS = { x, y, k: null }; return; } const dx = x - izS.x, dy = y - izS.y, u = Math.hypot(dx, dy); if (u < 1.1) return;
    if (u > 25) { izS = { x, y, k: null }; return; } const nx = (-dy / u) * 1.5, ny = (dx / u) * 1.5, k = [X(x + nx), Z(y + ny), X(x - nx), Z(y - ny)], o = izS.k || [X(izS.x + nx), Z(izS.y + ny), X(izS.x - nx), Z(izS.y - ny)], h = 0.0095;
    izP.array.set([o[0], h, o[1], o[2], h, o[3], k[0], h, k[1], k[2], h, k[3]], izI * 12); izB.array.set([izS.t ?? t, -1, izS.t ?? t, 1, t, -1, t, 1], izI * 8); izP.addUpdateRange(izI * 12, 12); izB.addUpdateRange(izI * 8, 8); izP.needsUpdate = izB.needsUpdate = true; izI = (izI + 1) % IZ_N; izS = { x, y, k, t };
  }

  // elle bırakılan karton kutular
  const kartonD = dokuYap(256, 256, (c, W) => { const r = rasgele(4); c.fillStyle = "#c79a63"; c.fillRect(0, 0, W, W); for (let i = 0; i < 1500; i++) { c.fillStyle = `rgba(${r() < 0.5 ? "255,240,210" : "90,55,20"},${r() * 0.12})`; c.fillRect(r() * W, r() * W, 14, 1.5); } c.fillStyle = "rgba(240,226,196,0.85)"; c.fillRect(W / 2 - 20, 0, 40, W); c.strokeStyle = "rgba(80,45,15,0.4)"; c.lineWidth = 3; c.strokeRect(1.5, 1.5, W - 3, W - 3); }, false), kartonM = new THREE.MeshStandardMaterial({ map: kartonD, roughness: 0.95 }), kartonG = new THREE.BoxGeometry(0.27, 0.19, 0.21), kutular = new Map();
  const kutuEkle = (c) => { const m = new THREE.Mesh(kartonG, kartonM); m.castShadow = m.receiveShadow = true; m.position.set(X(c.x), 1, Z(c.y)); m.rotation.y = (c.aci || 0) * RAD; m.userData = { h: 0.75, v: 0, sil: 0, c }; sahne.add(m); kutular.set(c, m); }, kutuCikar = (c) => { const m = kutular.get(c); if (m) m.userData.sil = 0.001; };

  // ---------- kamera ----------
  const K = { kip: "takip", az: -0.5, el: 0.62, yak: 1, tx: 0, tz: 0, uz: 6, g: 0, w: 1, h: 1, ust: 0, alt: 0, sol: 0, kay: 0 }, G = { az: -0.5, el: 0.62 }, v1 = new THREE.Vector3(), v2 = new THREE.Vector3(), q1 = new THREE.Quaternion(), q2 = new THREE.Quaternion(), m4 = new THREE.Matrix4(), yukari = new THREE.Vector3(0, 1, 0);
  const KOSE = [-1, 1].flatMap((x) => [-1, 1].flatMap((z) => [[(x * (EN + 14)) / 200, 0, (z * (BOY + 14)) / 200], [(x * (EN + 14)) / 200, 0.5, (z * (BOY + 14)) / 200]]));
  function sigdir(az, el) {                                         // odanın tamamı boş alana sığsın diye gereken uzaklık
    const T = Math.tan((34 * RAD) / 2), bos = kis((K.h - K.ust - K.alt) / K.h, 0.25, 1), mx = T * (K.w / K.h) * kis((K.w - K.sol) / K.w, 0.3, 1) * 0.97, my = T * bos * 0.96, ca = Math.cos(az), sa = Math.sin(az), ce = Math.cos(el), se = Math.sin(el); let d = 0;
    for (const [x, y, z] of KOSE) { const yy = y - 0.12, sag = x * ca - z * sa, geri = (x * sa + z * ca) * ce + yy * se, yuk = yy * ce - (x * sa + z * ca) * se; d = Math.max(d, Math.abs(sag) / mx + geri, Math.abs(yuk) / my + geri); }
    return d;
  }
  let oran = 1; const olc = { t: 0, n: 0, once: 0, kilit: false, eski: 0 };
  function oranYaz(o) { oran = o; cizer.setPixelRatio(o); cizer.setSize(K.w, K.h, false); }
  function hizBak(dt) {                                             // yavaş cihazda çözünürlüğü düşür; işe yaramazsa geri al
    if (olc.kilit || dt > 0.25) return; olc.t += dt; if (++olc.n < 50) return; const o = olc.t / olc.n; olc.t = olc.n = 0;
    if (olc.once) { const iyi = o < olc.once * 0.9; if (!iyi) { oranYaz(olc.eski); olc.kilit = true; return; } olc.once = 0; }
    if (o > 0.0235 && oran > 0.85) { olc.once = o; olc.eski = oran; oranYaz(Math.max(0.8, oran * kis(Math.sqrt(0.0165 / o), 0.5, 0.88))); }
  }

  const renkO = new THREE.Color(), lin = new THREE.Color(); let lamba = 0, t = 0, titre = 0, one = 0, sonV = 0, sonCarpma = 0, sars = 0;
  return {
    sahne, kamera, cizer, K,
    boyut(w, h, { ust, alt, sol }) { const ilk = K.w === 1, degisti = w !== K.w || h !== K.h; Object.assign(K, { w, h, ust, alt, sol }); if (degisti) oranYaz(ilk ? Math.min(window.devicePixelRatio || 1, 2) : oran); kamera.aspect = w / h; if (ilk) { G.az = K.az = w < h ? -0.62 : -0.46; G.el = K.el = w < h ? 0.78 : 0.62; K.uz = sigdir(K.az, K.el) * 1.12; } },
    kip(ad) { if (ad) { K.kip = ad; K.yak = 1; } return K.kip; },
    cevir(dx, dy) { G.az -= dx * 0.0062; G.el = kis(G.el + dy * 0.005, 0.12, 1.5); },
    yaklas(f) { K.yak = kis(K.yak * f, 0.28, 1.7); },
    /** Ekrandaki noktada ne var? */
    yerBul(px, py, d) {
      const I = new THREE.Raycaster(); I.setFromCamera(new THREE.Vector2((px / K.w) * 2 - 1, 1 - (py / K.h) * 2), kamera);
      const k = I.intersectObjects([...kutular.values()])[0], yakin = (x, y, h, r) => { v1.set(X(x), h, Z(y)); return I.ray.distanceToPoint(v1) < r; };
      if (yakin(d.kedi.x, d.kedi.y, 0.16, 0.17)) return { tur: "kedi" }; if (k) return { tur: "kutu", c: k.object.userData.c }; if (yakin(d.araba.x, d.araba.y, 0.08, 0.12)) return { tur: "araba" };
      const r = I.ray, u = -r.origin.y / r.direction.y; if (!(u > 0)) return null; const x = (r.origin.x + r.direction.x * u) * 100 + EN / 2, y = BOY / 2 - (r.origin.z + r.direction.z * u) * 100; return x > 0 && y > 0 && x < EN && y < BOY ? { tur: "yer", x, y } : null;
    },
    kutuEkle, kutuCikar,
    izSil() { for (let i = 0; i < IZ_N * 4; i++) izB.array[2 * i] = -1e6; izB.needsUpdate = true; izS = null; },

    ciz({ araba: a, kedi: k, led, lamba: yanik, ifade }, dt, bosta) {
      t += dt; if (!bosta) hizBak(dt); lamba += ((yanik ? 1 : 0) - lamba) * Math.min(1, dt * 7);
      /* ışıklar */
      gok.intensity = 0.4 + 0.8 * lamba; gok.color.setHex(0x8fa8ff).lerp(lin.setHex(0xffdcb0), lamba * 0.75); sahne.environmentIntensity = 0.17 + 0.43 * lamba; ana.intensity = 0.62 + 1.58 * lamba; ana.color.copy(AY.renk).lerp(SICAK.renk, lamba); ana.position.copy(AY.yer).lerp(SICAK.yer, lamba); lambaI.intensity = 2.6 * lamba; abajur.emissiveIntensity = 1.5 * lamba; ayIz.material.opacity = 0.42 * (1 - 0.8 * lamba); DOLGU.value = 0.1 + 0.1 * lamba;
      /* araba */
      const c = Math.cos(a.a), s = Math.sin(a.a), V = (a.vs + a.vg) / 2; one += (kis((V - sonV) * 0.02, -0.05, 0.05) - one) * Math.min(1, dt * 14); sonV += (V - sonV) * Math.min(1, dt * 9); titre = Math.abs(a.vs) + Math.abs(a.vg) > 3 ? 0.035 * Math.sin(t * 95) + 0.025 * Math.sin(t * 61) : 0;
      A.grup.position.set(X(a.x), 0.0005, Z(a.y)); A.grup.rotation.y = a.a + Math.PI / 2; A.govde.rotation.x = -one; A.govde.position.y = titre; A.teker[1].rotation.x = a.solTeker / 3.35; A.teker[0].rotation.x = a.sagTeker / 3.35;
      if (a.carpma > sonCarpma) sars = 1; sonCarpma = a.carpma; sars *= Math.exp(-7 * dt); A.govde.rotation.z = 0.05 * sars * Math.sin(t * 62);   // bir şeye değince gövde sarsılır; araba da bunu duyar
      /* halka: ışıkların kendisi, haresi ve odaya düşen ışık */
      let R = 0, Gn = 0, B = 0; for (let i = 0; i < 12; i++) { const [r, g, b] = led[i]; R += r; Gn += g; B += b; A.led[i].material.emissive.setRGB(r / 45, g / 45, b / 45); A.led[i].material.emissiveIntensity = 2.6; nokR.setXYZ(i, (r / 45) * 0.8, (g / 45) * 0.8, (b / 45) * 0.8); } nokR.needsUpdate = true;
      const en = Math.max(R, Gn, B, 1e-6), guc = Math.pow(en / 540, 0.8); renkO.setRGB(R / en, Gn / en, B / en); hale.material.color.copy(renkO); hale.material.opacity = 0.5 * guc; hale.scale.setScalar(26 + 10 * guc); huzme.material.uniforms.renk.value.copy(renkO); huzme.material.uniforms.guc.value = guc * (1 - 0.6 * lamba);
      const ox = a.x + 5.6 * c, oy = a.y + 5.6 * s; farI.position.set(X(ox), 0.115, Z(oy)); farI.target.position.set(X(ox + 100 * c), 0.0, Z(oy + 100 * s)); farI.color.copy(renkO); farI.intensity = 2.1 * guc; halkaI.position.set(X(ox + 7 * c), 0.13, Z(oy + 7 * s)); halkaI.color.copy(renkO); halkaI.intensity = 0.05 * guc; farI.shadow.autoUpdate = guc > 0.02; huzme.visible = hale.visible = isilti.visible = K.g < 0.4;
      /* gözler */
      const onG = K.kip === "goz" ? 0.35 : 1; for (const g of goz) {
        const x = a.x + a.on * c - g.yan * s, y = a.y + a.on * s + g.yan * c, mm = g.yan > 0 ? a.d.solMm : a.d.sagMm, h = 0.09, P = g.p.array; P.set([X(x), h, Z(y)], 0); g.b.setXY(0, 0, 0);
        for (let i = 0; i < 9; i++) { const q = a.a + (-12 + 3 * i) * RAD, u = Math.min(a.menzil, a.oda.isin(x, y, q)); P.set([X(x + Math.cos(q) * u), h, Z(y + Math.sin(q) * u)], 3 + 3 * i); g.b.setXY(i + 1, 1, u < a.menzil - 0.5 ? 1 : 0); }
        g.p.needsUpdate = g.b.needsUpdate = true; const f = mm >= 9999 ? 1 : kis((mm - 220) / 500, 0, 1); g.m.material.uniforms.renk.value.copy(gozRenk.yakin).lerp(gozRenk.orta, kis(f * 2, 0, 1)).lerp(gozRenk.ac, kis(f * 2 - 1, 0, 1)); g.m.material.uniforms.guc.value = (0.62 + 0.25 * lamba) * onG;
      }
      izM.material.uniforms.t.value = t; izYaz(a.x - 4 * c, a.y - 4 * s, t);
      /* kedi */
      kedi.grup.position.set(X(k.x), 0.004, Z(k.y)); kedi.grup.rotation.y = k.yon + Math.PI / 2; kedi.koy({ f: (k.adimlar / 23.5) * Math.PI * 2, g: kis(k.hiz / 30, 0, 1), t: k.t, bak: k.bak, ifade });
      /* kutular */
      for (const [q, m] of kutular) { const u = m.userData; if (u.sil) { u.sil += dt * 5; m.scale.setScalar(Math.max(0.01, 1 - u.sil)); if (u.sil >= 1) { sahne.remove(m); kutular.delete(q); } continue; } if (u.h > 0 || u.v > 0) { u.v -= 9.8 * dt; u.h += u.v * dt; if (u.h <= 0) { u.h = 0; u.v = u.v < -1 ? -u.v * 0.24 : 0; } } m.position.y = 0.096 + u.h; }
      /* kamera */
      const f = 1 - Math.exp(-dt * 9), fy = 1 - Math.exp(-dt * (t < 3.2 ? 1.5 : 4)), takip = K.kip === "takip", bos = (K.h - K.ust - K.alt) / K.h; K.az += (G.az - K.az) * f; K.el += (G.el - K.el) * f;
      const hx = takip ? kis(X(a.x), -1.5, 1.5) : 0, hz = takip ? kis(Z(a.y), -1.1, 1.1) : 0, hu = takip ? (K.w < K.h ? 1.45 : 1.2) / kis(bos * 1.35, 0.6, 1) : sigdir(K.az, K.el); K.tx += (hx - K.tx) * fy; K.tz += (hz - K.tz) * fy; K.uz += (hu * K.yak - K.uz) * fy;
      const ce = Math.cos(K.el); v1.set(K.tx + K.uz * Math.sin(K.az) * ce, 0.12 + K.uz * Math.sin(K.el), K.tz + K.uz * Math.cos(K.az) * ce); q1.setFromRotationMatrix(m4.lookAt(v1, v2.set(K.tx, 0.12, K.tz), yukari));
      K.g = kis(K.g + (K.kip === "goz" ? dt : -dt) / 0.7, 0, 1); const e = yum(K.g); let fov = 34;
      if (e > 0) { const gx = a.x + 6.2 * c, gy = a.y + 6.2 * s, yer = new THREE.Vector3(X(gx), 0.1, Z(gy)); q2.setFromRotationMatrix(m4.lookAt(yer, v2.set(X(gx + 100 * c), 0.075, Z(gy + 100 * s)), yukari)); v1.lerp(yer, e); q1.slerp(q2, e); fov = 34 + (K.w < K.h ? 40 : 30) * e; }
      kamera.position.copy(v1); kamera.quaternion.copy(q1); kamera.fov = fov; K.kay += ((K.alt - K.ust) / 2 - K.kay) * (t < 0.2 ? 1 : fy); kamera.setViewOffset(K.w, K.h, -K.sol / 2, K.kay, K.w, K.h); kamera.updateProjectionMatrix(); KALEM.uPx.value = (1.5 * 2 * Math.tan((fov * RAD) / 2)) / K.h;
      /* kameranın önünü kapatan duvarlar iner */
      for (const d of duvar) { const h = e > 0.5 ? 1 : yum((d.n[0] * Math.sin(K.az) + d.n[1] * Math.cos(K.az) + 0.02) * 9); d.k += (h - d.k) * Math.min(1, dt * 8); d.yuksek.visible = d.k > 0.02; d.yuksek.scale.y = Math.max(0.02, d.k); }
      cizer.render(sahne, kamera);
    },
  };
}
const pirincM = malzeme(0xd9a441, 0.35, { metalness: 0.7 }), malzeme2 = malzeme(0x6d3c5f, 1);
