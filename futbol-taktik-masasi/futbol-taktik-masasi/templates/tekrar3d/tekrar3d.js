// Futbol Taktik Masası v1.7 · 3D yayın tekrarı motoru (tek sahne).
// Sahne bilgisi sayfadaki <script type="application/json" id="tekrar3d-veri"> içinden gelir; onu
// scripts/tekrar3d.py maç dosyasından yazar. Bu dosya yalnız çizer: koreografiye dokunmaz.
// HyperFrames sözleşmesi: kurulum bitince window.__tekrar3dHazir() çağrılır, kareler hf-seek ile çizilir.
import * as THREE from "./three.module.js";

try {
  const VERI = JSON.parse(document.getElementById("tekrar3d-veri").textContent);
  const W = VERI.genislik, H = VERI.yukseklik;
  const S = VERI.olcek;                  // figür ölçeği (okunabilirlik için hafif büyük)
  const U2X = (u) => (u / 100 - 0.5) * 105;
  const V2Z = (v) => (v / 100 - 0.5) * 68;
  const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
  const lerp = (a, b, f) => a + (b - a) * f;
  const EASE = {
    lin: (x) => clamp(x, 0, 1),
    io: (x) => { x = clamp(x, 0, 1); return x * x * (3 - 2 * x); },
    in: (x) => { x = clamp(x, 0, 1); return x * x; },
    out: (x) => { x = clamp(x, 0, 1); return 1 - (1 - x) * (1 - x); },
  };
  const io = EASE.io;

  // Oyun zamanı: şut anında oyun durur (oynat, dur, anlat), sonra şut oynar, kesmeden sonra yavaş tekrar.
  // orta: pasın çıkışı, alim: golcünün topu alması (gelişine vuruşta varis ile aynı), varis: şut.
  const Z = VERI.zaman;
  const T_ORTA = Z.orta, T_ALIM = Z.alim, T_VARIS = Z.varis, T_DEVAM = Z.devam, T_SUT_SURE = Z.sut_sure, T_KESME = Z.kesme;
  const T_TEKRAR_BAS = T_VARIS - Z.tekrar_on;
  const TEKRAR_HIZ = Z.tekrar_hiz;
  const oyunZamani = (t) =>
    t < T_VARIS ? t
    : t < T_DEVAM ? T_VARIS
    : t < T_KESME ? T_VARIS + (t - T_DEVAM)
    : T_TEKRAR_BAS + (t - T_KESME) * TEKRAR_HIZ;
  const GOL_ANLARI = [T_DEVAM + T_SUT_SURE, T_KESME + (T_VARIS + T_SUT_SURE - T_TEKRAR_BAS) / TEKRAR_HIZ];

  // Kaynaklı şut: konum ve kale izdüşümü (gol her zaman +x kalesine)
  const SUT = { x: U2X(VERI.sut.u), z: V2Z(VERI.sut.v) };
  const HEDEF = { x: 52.5, z: Math.min(Math.max(V2Z(VERI.hedef.goal_y), -3.5), 3.5), y: Math.min(Math.max((VERI.hedef.goal_z / 100) * 2.44, 0.11), 2.3) };
  const KAFA = !!VERI.kafa;

  // ---------- Renderer, sahne, kamera ----------
  const canvas = document.getElementById("sahne");
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true, powerPreference: "high-performance" });
  renderer.setPixelRatio(1);
  renderer.setSize(W, H, false);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;

  const scene = new THREE.Scene();
  scene.background = new THREE.Color("#0B1114");
  scene.fog = new THREE.Fog("#0B1114", 110, 240);
  const camera = new THREE.PerspectiveCamera(VERI.kamera.fov, W / H, 0.5, 600);

  scene.add(new THREE.HemisphereLight("#d6ecff", "#1c2b1d", 1.5));
  const key = new THREE.DirectionalLight("#fff0da", 2.4);
  key.position.set(-30, 70, 45);
  scene.add(key);
  const rim = new THREE.DirectionalLight("#9fd8ff", 0.9);
  rim.position.set(40, 30, -60);
  scene.add(rim);

  // ---------- Saha dokusu (çizgiler dokuya çizilir) ----------
  function sahaDokusu() {
    const PX = 4096 / 105, Wp = 4096, Hp = Math.round(68 * PX);
    const c = document.createElement("canvas");
    c.width = Wp; c.height = Hp;
    const g = c.getContext("2d");
    const SER = 16;
    for (let i = 0; i < SER; i++) {
      g.fillStyle = i % 2 ? "#2f8a40" : "#2a7a39";
      g.fillRect((i * Wp) / SER, 0, Wp / SER + 1, Hp);
    }
    const m = (x) => x * PX;
    const X = (x) => m(x + 52.5);
    const Zp = (z) => m(z + 34);
    g.strokeStyle = "rgba(255,255,255,0.93)";
    g.lineWidth = m(0.12);
    g.fillStyle = "rgba(255,255,255,0.93)";
    const rect = (x0, z0, x1, z1) => g.strokeRect(X(x0), Zp(z0), m(x1 - x0), m(z1 - z0));
    const circ = (x, z, r, a0 = 0, a1 = Math.PI * 2) => { g.beginPath(); g.arc(X(x), Zp(z), m(r), a0, a1); g.stroke(); };
    const nokta = (x, z, r) => { g.beginPath(); g.arc(X(x), Zp(z), m(r), 0, Math.PI * 2); g.fill(); };
    rect(-52.4, -33.9, 52.4, 33.9);
    g.beginPath(); g.moveTo(X(0), Zp(-33.9)); g.lineTo(X(0), Zp(33.9)); g.stroke();
    circ(0, 0, 9.15); nokta(0, 0, 0.22);
    for (const s of [-1, 1]) {
      const gx = 52.4 * s;
      rect(Math.min(gx, gx - s * 16.5), -20.16, Math.max(gx, gx - s * 16.5), 20.16);
      rect(Math.min(gx, gx - s * 5.5), -9.16, Math.max(gx, gx - s * 5.5), 9.16);
      nokta(gx - s * 11, 0, 0.2);
      const ac = Math.acos(5.5 / 9.15);
      if (s > 0) circ(gx - 11, 0, 9.15, Math.PI - ac, Math.PI + ac);
      else circ(gx + 11, 0, 9.15, -ac, ac);
      circ(gx, -33.9, 1, s > 0 ? Math.PI / 2 : 0, s > 0 ? Math.PI : Math.PI / 2);
      circ(gx, 33.9, 1, s > 0 ? Math.PI : -Math.PI / 2, s > 0 ? Math.PI * 1.5 : 0);
    }
    const t = new THREE.CanvasTexture(c);
    t.colorSpace = THREE.SRGBColorSpace;
    t.anisotropy = renderer.capabilities.getMaxAnisotropy();
    return t;
  }
  const saha = new THREE.Mesh(new THREE.PlaneGeometry(105, 68), new THREE.MeshStandardMaterial({ map: sahaDokusu(), roughness: 0.95 }));
  saha.rotation.x = -Math.PI / 2;
  scene.add(saha);
  const kenar = new THREE.Mesh(new THREE.PlaneGeometry(127, 90), new THREE.MeshStandardMaterial({ color: "#256f33", roughness: 1 }));
  kenar.rotation.x = -Math.PI / 2; kenar.position.y = -0.02;
  scene.add(kenar);
  const zemin = new THREE.Mesh(new THREE.PlaneGeometry(600, 600), new THREE.MeshStandardMaterial({ color: "#0d1712", roughness: 1 }));
  zemin.rotation.x = -Math.PI / 2; zemin.position.y = -0.05;
  scene.add(zemin);

  // Tribünler (tohumlu seyirci dokusu) ve LED panolar
  function mulberry32(a) { return function () { a |= 0; a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
  function seyirciDokusu() {
    const rnd = mulberry32(VERI.tohum);
    const c = document.createElement("canvas"); c.width = 2048; c.height = 256;
    const g = c.getContext("2d");
    g.fillStyle = "#121a20"; g.fillRect(0, 0, 2048, 256);
    const renkler = VERI.seyirci_renkleri;
    for (let sira = 0; sira < 22; sira++) {
      const y = 14 + sira * 11;
      g.fillStyle = "rgba(255,255,255,0.035)"; g.fillRect(0, y + 5, 2048, 2);
      for (let x = 4; x < 2048; x += 6) {
        if (rnd() < 0.18) continue;
        g.fillStyle = renkler[Math.floor(rnd() * renkler.length)];
        g.globalAlpha = 0.35 + rnd() * 0.4;
        g.fillRect(x + rnd() * 2, y + rnd() * 2, 3, 4);
      }
      g.globalAlpha = 1;
    }
    const t = new THREE.CanvasTexture(c);
    t.colorSpace = THREE.SRGBColorSpace;
    t.anisotropy = 4;
    return t;
  }
  const tribunMat = new THREE.MeshStandardMaterial({ color: "#141d24", roughness: 0.9 });
  const seyirciMat = new THREE.MeshStandardMaterial({ map: seyirciDokusu(), roughness: 0.95 });
  const tribunMatler = [tribunMat, tribunMat, tribunMat, tribunMat, seyirciMat, seyirciMat];
  // Ana kamera +z tarafındadır: o taraftaki tribün ve ışıklar sahanın önünü kapatmasın, yalnız ters açıda çizilir
  const yakinTaraf = new THREE.Group(); scene.add(yakinTaraf);
  const tribun = (w, d, x, z, ry) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(w, 16, d), tribunMatler);
    m.position.set(x, 6, z); m.rotation.y = ry; (z > 0 ? yakinTaraf : scene).add(m);
  };
  tribun(160, 14, 0, -58, 0); tribun(160, 14, 0, 58, 0); tribun(110, 14, -76, 0, Math.PI / 2); tribun(110, 14, 76, 0, Math.PI / 2);
  const ledMat = new THREE.MeshStandardMaterial({ color: "#10303b", emissive: "#1d6f86", emissiveIntensity: 0.55, roughness: 0.5 });
  const led = (w, x, z, ry) => { const m = new THREE.Mesh(new THREE.BoxGeometry(w, 0.9, 0.2), ledMat); m.position.set(x, 0.45, z); m.rotation.y = ry; scene.add(m); };
  // Gol kalesinin (+x) arkasındaki panolar kısa: ters açıda kadraja girmesin
  led(105, 0, -38.5, 0); led(105, 0, 38.5, 0); led(30, -58, -20, Math.PI / 2); led(30, -58, 20, Math.PI / 2); led(10, 58, -27, Math.PI / 2); led(10, 58, 27, Math.PI / 2);
  const lambaMat = new THREE.MeshBasicMaterial({ color: "#fff6e0" });
  for (const [x, z] of [[-60, -64], [-20, -64], [20, -64], [60, -64], [-60, 64], [-20, 64], [20, 64], [60, 64]]) {
    const m = new THREE.Mesh(new THREE.BoxGeometry(6, 1.2, 0.6), lambaMat);
    m.position.set(x, 26, z); (z > 0 ? yakinTaraf : scene).add(m);
  }

  // ---------- Kaleler ----------
  const fileler = [];
  function kale(s) {
    const gx = 52.5 * s, D = 2.0, Y = 2.44, Zw = 3.66;
    const direkMat = new THREE.MeshStandardMaterial({ color: "#ffffff", emissive: "#ffffff", emissiveIntensity: 0.25, roughness: 0.4 });
    const silindir = (len, x, y, z, rx, rz) => {
      const m = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, len, 12), direkMat);
      m.position.set(x, y, z); m.rotation.set(rx, 0, rz); scene.add(m);
    };
    silindir(Y, gx, Y / 2, -Zw, 0, 0); silindir(Y, gx, Y / 2, Zw, 0, 0);
    silindir(Zw * 2, gx, Y, 0, Math.PI / 2, 0);
    const p = [];
    const bx = gx + s * D;
    for (let z = -Zw; z <= Zw + 1e-6; z += 0.3) { p.push(bx, 0, z, bx, Y * 0.8, z); p.push(gx, Y, z, bx, Y * 0.8, z); }
    for (let y = 0; y <= Y * 0.8 + 1e-6; y += 0.3) p.push(bx, y, -Zw, bx, y, Zw);
    for (let f = 0; f <= 1.0001; f += 0.15) { const x = lerp(gx, bx, f), y = lerp(Y, Y * 0.8, f); p.push(x, y, -Zw, x, y, Zw); }
    for (const zz of [-Zw, Zw]) {
      for (let f = 0; f <= 1.0001; f += 0.15) { const x = lerp(gx, bx, f); p.push(x, 0, zz, x, lerp(Y, Y * 0.8, f), zz); }
      for (let y = 0; y <= Y + 1e-6; y += 0.3) p.push(gx, y, zz, bx, Math.min(y, Y * 0.8), zz);
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.Float32BufferAttribute(p, 3));
    const mat = new THREE.LineBasicMaterial({ color: "#e8eef2", transparent: true, opacity: 0.45 });
    scene.add(new THREE.LineSegments(geo, mat));
    fileler.push(mat);
  }
  kale(1); kale(-1);

  // Köşe bayrakları
  {
    const direk = new THREE.MeshStandardMaterial({ color: "#f2f5f7", roughness: 0.5 });
    const bez = new THREE.MeshStandardMaterial({ color: VERI.vurgu, emissive: VERI.vurgu, emissiveIntensity: 0.25, roughness: 0.7, side: THREE.DoubleSide });
    const ucgen = new THREE.BufferGeometry();
    ucgen.setAttribute("position", new THREE.Float32BufferAttribute([0, 1.7, 0, 0, 1.28, 0, 0.62, 1.49, 0], 3));
    ucgen.computeVertexNormals();
    for (const sx of [-1, 1]) for (const sz of [-1, 1]) {
      const m = new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.035, 1.7, 8), direk);
      m.position.set(52.4 * sx, 0.85, 33.9 * sz); scene.add(m);
      const b = new THREE.Mesh(ucgen, bez);
      b.position.set(52.4 * sx, 0, 33.9 * sz); b.rotation.y = sx > 0 ? Math.PI * 0.9 : Math.PI * 0.1; scene.add(b);
    }
  }

  // ---------- Formalar ----------
  const TAKIM = VERI.takimlar;
  const KALECI = VERI.kaleci_renk;
  function formaDokusu(takim, no, kaleci) {
    const c = document.createElement("canvas");
    c.width = 512; c.height = 256;
    const g = c.getContext("2d");
    const T = TAKIM[takim];
    if (kaleci) { g.fillStyle = KALECI[takim]; g.fillRect(0, 0, 512, 256); }
    else if (T.desen === "stripes") {
      for (let i = 0; i < 10; i++) { g.fillStyle = i % 2 ? T.renk2 : T.renk; g.fillRect((i * 512) / 10, 0, 512 / 10 + 1, 256); }
    } else if (T.desen === "halves") {
      g.fillStyle = T.renk2; g.fillRect(0, 0, 256, 256);
      g.fillStyle = T.renk; g.fillRect(256, 0, 256, 256);
    } else if (T.desen === "hoops") {
      for (let i = 0; i < 6; i++) { g.fillStyle = i % 2 ? T.renk2 : T.renk; g.fillRect(0, (i * 256) / 6, 512, 256 / 6 + 1); }
    } else if (T.desen === "sash") {
      g.fillStyle = T.renk; g.fillRect(0, 0, 512, 256);
      g.fillStyle = T.renk2;
      for (const ox of [0, 256]) { g.beginPath(); g.moveTo(ox + 40, 0); g.lineTo(ox + 110, 0); g.lineTo(ox + 216, 256); g.lineTo(ox + 146, 256); g.closePath(); g.fill(); }
    } else {
      g.fillStyle = T.renk; g.fillRect(0, 0, 512, 256);
    }
    // Sırt numarası (u = 0,5 sırtın ortası)
    g.font = "900 150px Arial, sans-serif";
    g.textAlign = "center"; g.textBaseline = "middle";
    g.lineWidth = 14; g.strokeStyle = "rgba(11,17,20,0.85)";
    g.strokeText(String(no), 256, 132);
    g.fillStyle = "#FFFFFF";
    g.fillText(String(no), 256, 132);
    const t = new THREE.CanvasTexture(c);
    t.colorSpace = THREE.SRGBColorSpace;
    t.anisotropy = 4;
    return t;
  }

  const tenMatler = ["#e3c09e", "#c89670", "#a8724e", "#7b5035", "#d9ae88", "#b98760"].map((c) => new THREE.MeshStandardMaterial({ color: c, roughness: 0.72 }));
  const sacMatler = ["#1b1411", "#3b2a1e", "#5a3c23", "#a9844e", "#121212", "#2c211a"].map((c) => new THREE.MeshStandardMaterial({ color: c, roughness: 0.85 }));
  const kramponMat = new THREE.MeshStandardMaterial({ color: "#111418", roughness: 0.5 });
  const golgeDokusu = (() => {
    const c = document.createElement("canvas"); c.width = 128; c.height = 128;
    const g = c.getContext("2d");
    const gr = g.createRadialGradient(64, 64, 0, 64, 64, 64);
    gr.addColorStop(0, "rgba(0,0,0,0.55)"); gr.addColorStop(0.6, "rgba(0,0,0,0.25)"); gr.addColorStop(1, "rgba(0,0,0,0)");
    g.fillStyle = gr; g.fillRect(0, 0, 128, 128);
    return new THREE.CanvasTexture(c);
  })();
  const golgeMat = new THREE.MeshBasicMaterial({ map: golgeDokusu, transparent: true, depthWrite: false });

  // Gerçek oranlı sade manken: boy ~1,82 m (S ile ölçeklenir), kalça 0,92 m, diz ve dirsek eklemli.
  // Yerel ileri yön +z. Sağ taraf -x (dizilerde 0 = sağ, 1 = sol).
  function figur(takim, no, kaleci, i) {
    const T = TAKIM[takim];
    const kok = new THREE.Group();
    const tenM = tenMatler[(i * 5 + 2) % tenMatler.length];
    const sacM = sacMatler[(i * 7 + 3) % sacMatler.length];
    const formaRenk = kaleci ? KALECI[takim] : T.renk;
    const govdeMat = new THREE.MeshStandardMaterial({ map: formaDokusu(takim, no, kaleci), roughness: 0.62 });
    const kolMat = new THREE.MeshStandardMaterial({ color: formaRenk, roughness: 0.62 });
    const sortMat = new THREE.MeshStandardMaterial({ color: kaleci ? "#1a1f24" : T.sort, roughness: 0.7 });
    const corapMat = new THREE.MeshStandardMaterial({ color: kaleci ? "#1a1f24" : T.corap, roughness: 0.7 });

    const ust = new THREE.Group(); ust.position.y = 0.92; kok.add(ust);
    const govde = new THREE.Mesh(new THREE.CylinderGeometry(0.205, 0.155, 0.56, 24, 1), govdeMat);
    govde.position.y = 0.32; govde.scale.z = 0.68; ust.add(govde);
    for (const sx of [-1, 1]) {
      const om = new THREE.Mesh(new THREE.SphereGeometry(0.075, 12, 10), kolMat);
      om.position.set(sx * 0.2, 0.56, 0); om.scale.set(1, 0.8, 0.85); ust.add(om);
    }
    const boyun = new THREE.Mesh(new THREE.CylinderGeometry(0.047, 0.055, 0.1, 10), tenM);
    boyun.position.y = 0.645; ust.add(boyun);
    const kafa = new THREE.Mesh(new THREE.SphereGeometry(0.1, 20, 16), tenM);
    kafa.position.y = 0.78; kafa.scale.set(0.9, 1.12, 1.0); ust.add(kafa);
    const sac = new THREE.Mesh(new THREE.SphereGeometry(0.104, 20, 10, 0, Math.PI * 2, 0, Math.PI * 0.5), sacM);
    sac.position.set(0, 0.795, -0.01); sac.scale.set(0.93, 1.1, 1.04); sac.rotation.x = -0.38; ust.add(sac);

    const kollar = [], dirsekler = [];
    for (const sx of [-1, 1]) {
      const omuz = new THREE.Group(); omuz.position.set(sx * 0.215, 0.54, 0); omuz.rotation.z = sx * 0.1; ust.add(omuz);
      const pazu = new THREE.Mesh(new THREE.CapsuleGeometry(0.047, 0.16, 4, 10), kolMat); pazu.position.y = -0.11; omuz.add(pazu);
      const dirsek = new THREE.Group(); dirsek.position.y = -0.26; omuz.add(dirsek);
      const onkol = new THREE.Mesh(new THREE.CapsuleGeometry(0.04, 0.18, 4, 10), kaleci ? kolMat : tenM); onkol.position.y = -0.12; dirsek.add(onkol);
      const el = new THREE.Mesh(new THREE.SphereGeometry(0.043, 10, 8), kaleci ? kramponMat : tenM); el.position.y = -0.25; dirsek.add(el);
      kollar.push(omuz); dirsekler.push(dirsek);
    }
    const sort = new THREE.Mesh(new THREE.CylinderGeometry(0.17, 0.185, 0.22, 18), sortMat);
    sort.position.y = 0.9; sort.scale.z = 0.8; kok.add(sort);

    const bacaklar = [], dizler = [];
    for (const sx of [-1, 1]) {
      const kalca = new THREE.Group(); kalca.position.set(sx * 0.095, 0.9, 0); kok.add(kalca);
      const uyluk = new THREE.Mesh(new THREE.CapsuleGeometry(0.066, 0.3, 4, 10), tenM); uyluk.position.y = -0.21; kalca.add(uyluk);
      const diz = new THREE.Group(); diz.position.y = -0.44; kalca.add(diz);
      const incik = new THREE.Mesh(new THREE.CapsuleGeometry(0.054, 0.3, 4, 10), corapMat); incik.position.y = -0.2; diz.add(incik);
      const krampon = new THREE.Mesh(new THREE.BoxGeometry(0.09, 0.06, 0.24), kramponMat); krampon.position.set(0, -0.43, 0.05); diz.add(krampon);
      bacaklar.push(kalca); dizler.push(diz);
    }
    kok.scale.setScalar(S * (0.96 + ((i * 37) % 9) / 100));
    scene.add(kok);
    const golge = new THREE.Mesh(new THREE.CircleGeometry(0.45 * S, 24), golgeMat);
    golge.rotation.x = -Math.PI / 2; golge.position.y = 0.015;
    scene.add(golge);
    return { kok, ust, kollar, dirsekler, bacaklar, dizler, golge };
  }

  // ---------- Hareket yolları (temsili; tekrar3d.py yazar) ----------
  function yolHazirla(k) {
    const seg = []; let toplam = 0;
    for (let i = 0; i < k.length - 1; i++) {
      const a = k[i], b = k[i + 1];
      const ax = U2X(a[1]), az = V2Z(a[2]), bx = U2X(b[1]), bz = V2Z(b[2]);
      const L = Math.hypot(bx - ax, bz - az);
      seg.push({ g0: a[0], g1: b[0], ax, az, bx, bz, L, d0: toplam, e: EASE[b[3] || "io"] });
      toplam += L;
    }
    return seg;
  }
  function yolKonum(seg, g) {
    if (g <= seg[0].g0) return { x: seg[0].ax, z: seg[0].az, d: 0 };
    for (const q of seg) {
      if (g <= q.g1) {
        const f = q.e((g - q.g0) / (q.g1 - q.g0));
        return { x: lerp(q.ax, q.bx, f), z: lerp(q.az, q.bz, f), d: q.d0 + q.L * f };
      }
    }
    const q = seg[seg.length - 1];
    return { x: q.bx, z: q.bz, d: q.d0 + q.L };
  }
  const oyuncular = VERI.oyuncular.map((o, i) => ({ ...o, seg: yolHazirla(o.y), f: figur(o.t, o.no, !!o.k, i) }));
  const byId = Object.fromEntries(oyuncular.map((o) => [o.id, o]));
  const GOLCU = byId[VERI.golcu];
  const ASISTCI = VERI.asistci ? byId[VERI.asistci] : null;

  function hiz(o, g, d = 0.04) {
    const a = yolKonum(o.seg, g - d), b = yolKonum(o.seg, g + d);
    return { vx: (b.x - a.x) / (2 * d), vz: (b.z - a.z) / (2 * d) };
  }

  // ---------- Top ----------
  const top = new THREE.Mesh(new THREE.SphereGeometry(0.17, 20, 16), new THREE.MeshStandardMaterial({ color: "#ffffff", emissive: "#ffffff", emissiveIntensity: 0.6, roughness: 0.35 }));
  scene.add(top);
  const topGolge = new THREE.Mesh(new THREE.CircleGeometry(0.32, 16), golgeMat);
  topGolge.rotation.x = -Math.PI / 2; topGolge.position.y = 0.012;
  scene.add(topGolge);

  function ayakOnu(o, g, uzak) {
    const p = yolKonum(o.seg, g), v = hiz(o, g, 0.15);
    const n = Math.max(Math.hypot(v.vx, v.vz), 1.5);          // oyuncu dönerken top ayağının öbür yanına sıçramasın
    return new THREE.Vector3(p.x + (v.vx / n) * uzak, 0.14, p.z + (v.vz / n) * uzak);
  }
  // Topun iki sabit noktası: vuruş (SUT_BAS) ve pasın ulaştığı yer (ORTA_SON). Golcü topu alıp sürüyorsa
  // ikisi ayrıdır; gelişine vuruyorsa aynıdır. Duran topta top, vuruşa kadar noktasında bekler.
  const DURAN = !!VERI.top.duran, SURER = T_ALIM < T_VARIS - 0.01, UZAK = 0.8 * S;
  const DURAN_SUT = DURAN && !ASISTCI;                        // penaltı, direkt serbest vuruş
  const SUT_BAS = KAFA ? new THREE.Vector3(SUT.x, 1.95 * S, SUT.z)
    : DURAN_SUT ? new THREE.Vector3(SUT.x, 0.14, SUT.z) : ayakOnu(GOLCU, T_VARIS, 0.3);
  const ORTA_SON = SURER ? ayakOnu(GOLCU, T_ALIM, UZAK) : SUT_BAS;
  const ORTA_BAS = ASISTCI ? new THREE.Vector3(U2X(VERI.top.bas[0]), 0.14, V2Z(VERI.top.bas[1])) : null;
  let ortaEgri = null;
  if (ASISTCI) {
    const yon = ORTA_SON.clone().sub(ORTA_BAS).setY(0).normalize();
    let dik = new THREE.Vector3(-yon.z, 0, yon.x);
    if (dik.x > 0) dik.multiplyScalar(-1);                    // kavis kaleden uzağa
    const orta = ORTA_BAS.clone().lerp(ORTA_SON, 0.5);
    const ORTA_KONTROL = orta.add(dik.multiplyScalar(VERI.pas.kavis)).add(yon.multiplyScalar(-VERI.pas.geri));
    ORTA_KONTROL.y = VERI.pas.yukseklik;
    ortaEgri = new THREE.QuadraticBezierCurve3(ORTA_BAS, ORTA_KONTROL, ORTA_SON);
  }
  // Şut: top kale çizgisini kaynaktaki izdüşüm noktasında (CIZGI) geçer, sonra aynı yönde filenin içine girer
  const CIZGI = new THREE.Vector3(HEDEF.x, HEDEF.y, HEDEF.z);
  const yana = clamp((CIZGI.z - SUT_BAS.z) / Math.max(CIZGI.x - SUT_BAS.x, 0.5) * 0.9, -1.2, 1.2);
  const SUT_SON = new THREE.Vector3(HEDEF.x + 0.9, Math.min(HEDEF.y, 2), clamp(HEDEF.z + yana, -3.4, 3.4));
  const CIZGI_ORAN = SUT_BAS.distanceTo(CIZGI) / (SUT_BAS.distanceTo(CIZGI) + CIZGI.distanceTo(SUT_SON));
  let sutEgri = null;
  if (VERI.top.yay) {                                         // serbest vuruş: barajın üstünden
    const orta = SUT_BAS.clone().lerp(CIZGI, 0.5);
    orta.y = VERI.top.yay.yukseklik; orta.z += VERI.top.yay.kavis;
    sutEgri = new THREE.QuadraticBezierCurve3(SUT_BAS, orta, CIZGI);
  }
  function sutKonum(x) {
    const f = x * (1.3 - 0.3 * x);                            // vuruşta hızlı, kaleye varırken biraz yavaş
    if (f > CIZGI_ORAN) return CIZGI.clone().lerp(SUT_SON, (f - CIZGI_ORAN) / (1 - CIZGI_ORAN));
    return sutEgri ? sutEgri.getPoint(f / CIZGI_ORAN) : SUT_BAS.clone().lerp(CIZGI, f / CIZGI_ORAN);
  }

  // Top [bas, son] arasında oyuncunun ayağında; sonda vuruş noktasına (hedef) oturur, vuruşta sıçrama olmaz
  function ayakta(o, g, bas, son, hedef) {
    const p = ayakOnu(o, g, UZAK), w = Math.min(0.35, son - bas);
    p.y = 0.14 + Math.abs(Math.sin((yolKonum(o.seg, g).d / 2.6) * Math.PI)) * 0.05;
    return p.lerp(hedef, io((g - (son - w)) / w));
  }
  function topKonum(g) {
    if (g < T_VARIS) {
      if (ASISTCI && g < T_ORTA) return DURAN ? ORTA_BAS.clone() : ayakta(ASISTCI, g, 0, T_ORTA, ORTA_BAS);
      if (ASISTCI && g < T_ALIM) return ortaEgri.getPoint(EASE.lin((g - T_ORTA) / (T_ALIM - T_ORTA)));
      return DURAN_SUT ? SUT_BAS.clone() : ayakta(GOLCU, g, ASISTCI ? T_ALIM : 0, T_VARIS, SUT_BAS);
    }
    if (g < T_VARIS + T_SUT_SURE) return sutKonum((g - T_VARIS) / T_SUT_SURE);
    const f = EASE.out((g - T_VARIS - T_SUT_SURE) / 0.6);
    return new THREE.Vector3(lerp(SUT_SON.x, HEDEF.x + 1.4, f), lerp(SUT_SON.y, 0.14, f), SUT_SON.z);
  }

  // ---------- Çizimler: pas şeridi, şut hunisi, halkalar ----------
  const ORTA_SEG = 80, RAD = 10;
  let ortaGeo = null, ortaMat = null, ortaSerit = null;
  if (ortaEgri) {
    ortaGeo = new THREE.TubeGeometry(ortaEgri, ORTA_SEG, 0.09, RAD, false);
    ortaMat = new THREE.MeshBasicMaterial({ color: VERI.vurgu, transparent: true, opacity: 0.9, depthWrite: false });
    ortaSerit = new THREE.Mesh(ortaGeo, ortaMat);
    scene.add(ortaSerit);
  }
  const sutBas = new THREE.Vector3(SUT_BAS.x, KAFA ? SUT_BAS.y : 0.3, SUT_BAS.z);
  const sutHedef = new THREE.Vector3(HEDEF.x, Math.max(0.9, HEDEF.y), HEDEF.z);
  const sutL = sutHedef.clone().sub(sutBas).length();
  const huniMat = new THREE.MeshBasicMaterial({ color: VERI.vurgu, transparent: true, opacity: 0, side: THREE.DoubleSide, depthWrite: false, blending: THREE.AdditiveBlending });
  const huni = new THREE.Mesh(new THREE.ConeGeometry(1.25, sutL, 32, 1, true), huniMat);
  huni.position.copy(sutBas.clone().add(sutHedef).multiplyScalar(0.5));
  huni.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), sutBas.clone().sub(sutHedef).normalize());
  scene.add(huni);

  const halkaMat = new THREE.MeshBasicMaterial({ color: VERI.vurgu, transparent: true, opacity: 0, depthWrite: false, side: THREE.DoubleSide });
  const halka = new THREE.Mesh(new THREE.RingGeometry(0.95, 1.2, 56), halkaMat);
  halka.rotation.x = -Math.PI / 2; halka.position.y = 0.03;
  scene.add(halka);
  const halka2Mat = new THREE.MeshBasicMaterial({ color: "#F2F5F7", transparent: true, opacity: 0, depthWrite: false, side: THREE.DoubleSide });
  const halka2 = new THREE.Mesh(new THREE.RingGeometry(0.85, 1.02, 56), halka2Mat);
  halka2.rotation.x = -Math.PI / 2; halka2.position.y = 0.03;
  scene.add(halka2);

  // ---------- Kamera ----------
  const v3 = (a) => new THREE.Vector3(a[0], a[1], a[2]);
  const KAM_A = VERI.kamera.a.map((k) => ({ t: k.t, p: v3(k.p), l: v3(k.l) }));
  const KAM_B = VERI.kamera.b.map((k) => ({ t: k.t, p: v3(k.p), l: v3(k.l) }));
  function kamera(t) {
    const K = t < T_KESME ? KAM_A : KAM_B;
    let a = K[0], b = K[K.length - 1];
    for (let i = 0; i < K.length - 1; i++) if (t >= K[i].t && t <= K[i + 1].t) { a = K[i]; b = K[i + 1]; break; }
    const f = b.t > a.t ? io((t - a.t) / (b.t - a.t)) : 1;
    camera.position.copy(a.p).lerp(b.p, f);
    camera.lookAt(a.l.clone().lerp(b.l, f));
  }

  // ---------- Etiketler, skor, flaş ----------
  const lblAsist = document.getElementById("lbl-asist");
  const lblGolcu = document.getElementById("lbl-golcu");
  const skorOnce = document.getElementById("skor-once");
  const skorSonra = document.getElementById("skor-sonra");
  const flas = document.getElementById("flas");
  const tekrarCip = document.getElementById("tekrar-cip");
  const pencere = (t, a, b, s = 0.25) => clamp(Math.min((t - a) / s, (b - t) / s), 0, 1);
  function etiket(el, o, g, alfa) {
    const p = yolKonum(o.seg, g);
    const v = new THREE.Vector3(p.x, 1.95 * S, p.z).project(camera);
    const x = (v.x + 1) / 2 * W, y = (1 - v.y) / 2 * H;
    // Kadraj kenarında etiket içeride kalır, oku oyuncuyu gösterir; oyuncu kadrajdan çıkınca söner
    const yari = (el.offsetWidth || 220) / 2, xi = clamp(x, yari + 24, W - yari - 24);
    el.style.left = xi.toFixed(1) + "px";
    el.style.top = y.toFixed(1) + "px";
    el.querySelector("i").style.transform = `translateX(${clamp(x - xi, 16 - yari, yari - 16).toFixed(1)}px)`;
    el.style.opacity = (v.z < 1 ? alfa * clamp(Math.min(x, W - x, H - y) / 40, 0, 1) : 0).toFixed(3);
  }

  // ---------- Bir kare ----------
  function renderAt(t) {
    const g = oyunZamani(t);
    const topP = topKonum(g);
    for (const o of oyuncular) {
      const p = yolKonum(o.seg, g), v = hiz(o, g);
      const sp = Math.hypot(v.vx, v.vz);
      const amp = clamp(sp / 6.5, 0, 1);
      const faz = (p.d / (2.6 * S)) * Math.PI * 2;
      const F = o.f;
      F.kok.position.set(p.x, Math.abs(Math.sin(faz)) * 0.05 * amp, p.z);
      F.kok.rotation.y = sp > 0.6 ? Math.atan2(v.vx, v.vz) : Math.atan2(topP.x - p.x, topP.z - p.z);
      // Koşu: uyluk salınır (artı = geri), diz bacak geriden öne gelirken bükülür, kollar karşı salınır
      const sw = Math.sin(faz) * 0.72 * amp;
      F.bacaklar[0].rotation.x = sw; F.bacaklar[1].rotation.x = -sw;
      F.dizler[0].rotation.x = 0.06 + amp * (0.2 + 1.05 * Math.max(0, Math.sin(faz - 0.4)));
      F.dizler[1].rotation.x = 0.06 + amp * (0.2 + 1.05 * Math.max(0, Math.sin(faz + Math.PI - 0.4)));
      F.kollar[0].rotation.x = -sw * 0.85; F.kollar[1].rotation.x = sw * 0.85;
      F.dirsekler[0].rotation.x = F.dirsekler[1].rotation.x = -(0.3 + 1.0 * amp);
      F.ust.rotation.x = amp * 0.14;
      F.golge.position.set(p.x + 0.2, 0.015, p.z + 0.16);
    }
    // Vuruşlar: pasçı pas anında, golcü varışta. Donmuş karede golcü vuruşa hazırlanıyor.
    const vurus = (F, ayak, t0) => {
      if (g < t0 - 0.12 || g >= t0 + 0.45) return;
      const f = EASE.io(clamp((g - (t0 - 0.12)) / 0.3, 0, 1));
      const diger = 1 - ayak;
      F.bacaklar[ayak].rotation.x = lerp(0.75, -0.95, f);
      F.dizler[ayak].rotation.x = lerp(1.35, 0.12, Math.min(1, f * 1.4));
      F.bacaklar[diger].rotation.x = 0.12; F.dizler[diger].rotation.x = 0.22;
      F.kollar[diger].rotation.x = -0.5; F.kollar[ayak].rotation.x = 0.35;
    };
    const kafaVurus = (F, t0) => {
      if (g < t0 - 0.3 || g >= t0 + 0.5) return;
      const f = clamp((g - (t0 - 0.3)) / 0.8, 0, 1);
      F.kok.position.y += Math.sin(f * Math.PI) * 0.42;
      F.ust.rotation.x = lerp(-0.25, 0.45, EASE.io(clamp((g - (t0 - 0.12)) / 0.25, 0, 1)));
      F.bacaklar[0].rotation.x = F.bacaklar[1].rotation.x = 0.15;
      F.dizler[0].rotation.x = F.dizler[1].rotation.x = 0.55;
      F.kollar[0].rotation.x = F.kollar[1].rotation.x = -0.9;
    };
    if (ASISTCI) vurus(ASISTCI.f, VERI.ayak.asistci, T_ORTA);
    if (KAFA) kafaVurus(GOLCU.f, T_VARIS); else if (VERI.vurus) vurus(GOLCU.f, VERI.ayak.golcu, T_VARIS);
    top.position.copy(topP);
    topGolge.position.set(topP.x + 0.12, 0.012, topP.z + 0.1);

    // Pas şeridi: top ilerledikçe çizilir, şuttan sonra söner
    if (ortaSerit) {
      const of = clamp((g - T_ORTA) / (T_ALIM - T_ORTA), 0, 1);
      ortaGeo.setDrawRange(0, Math.floor(of * ORTA_SEG) * RAD * 6);
      ortaMat.opacity = 0.9 * (1 - clamp((t - (T_DEVAM + 0.15)) / 0.4, 0, 1));
      ortaSerit.visible = of > 0 && ortaMat.opacity > 0.001;
    }

    // Donmuş karede şut hunisi ve halkalar
    huniMat.opacity = 0.22 * clamp((t - (T_VARIS + 0.5)) / 0.45, 0, 1) * (1 - clamp((t - (T_DEVAM + 0.35)) / 0.35, 0, 1));
    huni.visible = huniMat.opacity > 0.001;
    const mp = yolKonum(GOLCU.seg, g);
    const nabiz = 1 + 0.07 * Math.sin((t - 5) * Math.PI * 3);
    halka.position.set(mp.x, 0.03, mp.z); halka.scale.setScalar(nabiz);
    halkaMat.opacity = 0.95 * pencere(t, T_VARIS + 0.05, T_DEVAM + 0.15, 0.25);
    halka.visible = halkaMat.opacity > 0.001;
    if (ASISTCI) {
      const bp = yolKonum(ASISTCI.seg, g);
      halka2.position.set(bp.x, 0.03, bp.z);
      halka2Mat.opacity = 0.85 * pencere(t, T_VARIS + 0.2, T_DEVAM + 0.05, 0.25);
    }
    halka2.visible = halka2Mat.opacity > 0.001;

    // Gol: top fileye girdiği anda (ilk oynatma ve tekrar) file parlar
    const gol = Math.max(...GOL_ANLARI.map((a) => clamp((t - a) / 0.1, 0, 1) * (1 - clamp((t - a - 0.15) / 0.9, 0, 1))));
    fileler[0].opacity = 0.45 + 0.5 * gol;
    fileler[0].color.set(gol > 0.02 ? "#fff3c4" : "#e8eef2");

    kamera(t);
    yakinTaraf.visible = t >= T_KESME;
    renderer.render(scene, camera);

    if (lblAsist && ASISTCI) etiket(lblAsist, ASISTCI, g, pencere(t, T_ORTA - 0.45, T_DEVAM + 0.05, 0.3));
    etiket(lblGolcu, GOLCU, g, Math.max(pencere(t, ASISTCI ? T_ORTA + 0.15 : 0.7, T_KESME - 0.1, 0.3), pencere(t, T_KESME + 0.3, VERI.sure + 0.6, 0.3)));
    tekrarCip.style.opacity = pencere(t, T_KESME + 0.15, VERI.sure + 0.6, 0.3).toFixed(3);
    const skorF = t >= T_KESME ? 1 : 0;
    skorOnce.style.opacity = String(1 - skorF);
    skorSonra.style.opacity = String(skorF);
    const fl = Math.max(0, 1 - Math.abs(t - T_KESME) / 0.32);
    flas.style.opacity = (0.55 * fl * fl).toFixed(3);
  }

  window.addEventListener("hf-seek", (e) => renderAt(e.detail.time));

  (async () => {
    await renderer.compileAsync(scene, camera);
    renderAt(0);
    const gl = renderer.getContext();
    const px = new Uint8Array(4);
    gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px);
    window.__tekrar3dHazir();
  })().catch((err) => window.__tekrar3dHata(err));
} catch (err) {
  window.__tekrar3dHata(err);
}
