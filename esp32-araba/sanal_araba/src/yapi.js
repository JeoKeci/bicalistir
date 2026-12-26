// Üç boyutlu parçalar için küçük yardımcılar (Video 17, 25 Aralık 2026, Claude); çoğu oda radarı videosunun ev3d.js'inden.
import * as THREE from "three";
import { rasgele } from "./fizik.js";
export { rasgele };

export const malzeme = (renk, puruz = 0.85, ek = {}) => new (ek.clearcoat ? THREE.MeshPhysicalMaterial : THREE.MeshStandardMaterial)({ color: renk, roughness: puruz, metalness: 0, ...ek });

const bellek = new Map();
export function kutuGeo(w, h, d, r) {                               // kenarları yumuşak kutu; tabanı y = 0'da
  const ad = [w, h, d, r].map((v) => v.toFixed(3)).join();
  if (bellek.has(ad)) return bellek.get(ad);
  r = Math.min(r, w / 2.01, d / 2.01, h / 2.01);
  const b = r * 0.6, a = new THREE.Shape(), x = w / 2 - b, z = d / 2 - b, k = r;
  a.moveTo(-x + k, -z); a.lineTo(x - k, -z); a.quadraticCurveTo(x, -z, x, -z + k); a.lineTo(x, z - k); a.quadraticCurveTo(x, z, x - k, z);
  a.lineTo(-x + k, z); a.quadraticCurveTo(-x, z, -x, z - k); a.lineTo(-x, -z + k); a.quadraticCurveTo(-x, -z, -x + k, -z);
  const g = new THREE.ExtrudeGeometry(a, { depth: h - 2 * b, bevelEnabled: true, bevelSize: b, bevelThickness: b, bevelSegments: 2, curveSegments: 3 });
  g.rotateX(-Math.PI / 2); g.translate(0, b, 0); bellek.set(ad, g); return g;
}

/** Aynı malzemeli parçaları tek ağda toplar: telefonda çizim sayısı az kalsın. */
export class Yapici {
  constructor() { this.m = new Map(); }
  koy(geo, mat, { x = 0, y = 0, z = 0, rx = 0, ry = 0, rz = 0, s = [1, 1, 1] } = {}) {
    const g = geo.index ? geo.toNonIndexed() : geo.clone();
    g.applyMatrix4(new THREE.Matrix4().compose(new THREE.Vector3(x, y, z), new THREE.Quaternion().setFromEuler(new THREE.Euler(rx, ry, rz)), new THREE.Vector3(...s)));
    if (!this.m.has(mat)) this.m.set(mat, []);
    this.m.get(mat).push(g); return g;
  }
  bitir(ust, golge = true) {
    const cikan = [];
    for (const [mat, L] of this.m) {
      const n = L.reduce((t, g) => t + g.attributes.position.count, 0), P = new Float32Array(n * 3), N = new Float32Array(n * 3), U = new Float32Array(n * 2); let o = 0;
      for (const g of L) { const c = g.attributes.position.count; P.set(g.attributes.position.array.subarray(0, c * 3), o * 3); N.set(g.attributes.normal.array.subarray(0, c * 3), o * 3); if (g.attributes.uv) U.set(g.attributes.uv.array.subarray(0, c * 2), o * 2); o += c; g.dispose(); }
      const b = new THREE.BufferGeometry(); b.setAttribute("position", new THREE.BufferAttribute(P, 3)); b.setAttribute("normal", new THREE.BufferAttribute(N, 3)); b.setAttribute("uv", new THREE.BufferAttribute(U, 2));
      const k = new THREE.Mesh(b, mat); k.castShadow = golge && !mat.transparent; k.receiveShadow = true; ust.add(k); cikan.push(k);
    }
    this.m.clear(); return cikan;
  }
}

export function dokuYap(en, boy, ciz, tekrar = true) {
  const c = document.createElement("canvas"); c.width = en; c.height = boy; ciz(c.getContext("2d"), en, boy);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; if (tekrar) t.wrapS = t.wrapT = THREE.RepeatWrapping; return t;
}

export function ahsapDoku(renkler, tohum) {                         // parke
  return dokuYap(1024, 1024, (g, W, H) => {
    const r = rasgele(tohum), n = 8, h = H / n;
    for (let i = 0; i < n; i++) {
      let x = -r() * 300;
      while (x < W) {
        const u = 260 + r() * 260; g.fillStyle = renkler[(r() * renkler.length) | 0]; g.fillRect(x, i * h, u, h);
        g.strokeStyle = "rgba(60,28,8,0.13)"; g.lineWidth = 1.6;
        for (let j = 0; j < 7; j++) { const y = i * h + 6 + r() * (h - 12); g.beginPath(); g.moveTo(x + 4, y); g.bezierCurveTo(x + u / 3, y + 9 * (r() - 0.5), x + (2 * u) / 3, y + 11 * (r() - 0.5), x + u - 4, y); g.stroke(); }
        if (r() < 0.35) { const bx = x + u * (0.3 + r() * 0.4), by = i * h + h / 2; for (let k = 1; k < 4; k++) { g.beginPath(); g.ellipse(bx, by, 16 * k, 5.5 * k, 0, 0, 7); g.stroke(); } }   // budak
        g.fillStyle = "rgba(30,14,4,0.5)"; g.fillRect(x + u - 1.4, i * h, 2.8, h); x += u;
      }
      g.fillStyle = "rgba(30,14,4,0.5)"; g.fillRect(0, i * h - 1.4, W, 2.8);
    }
  });
}
