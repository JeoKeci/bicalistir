// Tekir Araba'nın üç boyutlu hâli, gerçeğinin fotoğraflarına bakılarak (Video 17, 25 Aralık 2026, Claude).
// Ölçüler cm; ön +z, teker ekseni z = 0, zemin y = 0. Fizikteki gövdeyle aynı boy: önde 5, arkada 12,5, yanlarda 7,5 cm.
import * as THREE from "three";
import { kutuGeo, malzeme, rasgele, Yapici } from "./yapi.js";

function plaka(kalin) {                                             // kırmızı pleksi kat: önü ve arkası daralan levha
  const s = new THREE.Shape(), n = [[3.2, 4.6], [4.9, 2.2], [5.1, -8.6], [3.6, -12.2]];
  s.moveTo(-n[0][0], n[0][1]); s.lineTo(n[0][0], n[0][1]); for (const [x, z] of n.slice(1)) s.lineTo(x, z); for (const [x, z] of n.slice(1).reverse()) s.lineTo(-x, z); s.closePath();
  const g = new THREE.ExtrudeGeometry(s, { depth: kalin, bevelEnabled: true, bevelSize: 0.12, bevelThickness: 0.08, bevelSegments: 2 });
  g.rotateX(Math.PI / 2); return g;                                 // şeklin y'si +z olur, kalınlık aşağı
}

function tekerYap(siyah, sari, koyu) {
  const g = new THREE.Group(), Y = new Yapici(), R = 3.35, W = 1.25;
  const lastik = new THREE.LatheGeometry([[2.35, -W], [3.0, -W], [3.25, -W * 0.82], [R, -W * 0.45], [R, W * 0.45], [3.25, W * 0.82], [3.0, W], [2.35, W]].map(([r, y]) => new THREE.Vector2(r, y)), 40); lastik.rotateZ(Math.PI / 2);
  Y.koy(lastik, siyah);
  for (let i = 0; i < 22; i++) { const a = (i / 22) * Math.PI * 2; Y.koy(new THREE.BoxGeometry(2.0, 0.16, 0.34), siyah, { y: Math.cos(a) * R, z: Math.sin(a) * R, rx: a }); }   // lastiğin dişleri
  const gobek = new THREE.CylinderGeometry(2.4, 2.4, 1.5, 32); gobek.rotateZ(Math.PI / 2); Y.koy(gobek, koyu);
  for (const x of [-0.95, 0.95]) {
    const h = new THREE.TorusGeometry(2.15, 0.3, 10, 36); h.rotateY(Math.PI / 2); Y.koy(h, sari, { x });
    const o = new THREE.CylinderGeometry(0.75, 0.75, 0.6, 20); o.rotateZ(Math.PI / 2); Y.koy(o, sari, { x });
    for (let i = 0; i < 5; i++) { const a = (i / 5) * Math.PI * 2; Y.koy(kutuGeo(0.5, 1.7, 0.72, 0.12), sari, { x, y: Math.cos(a) * 0.5, z: Math.sin(a) * 0.5, rx: a }); }
  }
  Y.bitir(g); return g;
}

export function arabaYap() {
  const grup = new THREE.Group(), govde = new THREE.Group(), Y = new Yapici(); grup.scale.setScalar(0.01); grup.add(govde);
  const kir = malzeme(0xd8202b, 0.42, { clearcoat: 0.35, clearcoatRoughness: 0.3, envMapIntensity: 0.55 }), siyah = malzeme(0x14161b, 0.82), koyu = malzeme(0x20242d, 0.6), sari = malzeme(0xf6c21a, 0.42), pirinc = malzeme(0xd9a441, 0.3, { metalness: 0.75 }), gumus = malzeme(0xcfd6df, 0.28, { metalness: 0.8 });
  const beyaz = malzeme(0xf2f0ea, 0.7), kart = malzeme(0x10251c, 0.55), mor = malzeme(0x32245e, 0.5);
  Y.koy(plaka(0.3), kir, { y: 4.3 }); Y.koy(plaka(0.3), kir, { y: 8.2 });
  for (const [x, z] of [[-3.4, 3.2], [3.4, 3.2], [-4.2, -7.8], [4.2, -7.8], [-2.6, -11.2], [2.6, -11.2]]) { Y.koy(new THREE.CylinderGeometry(0.28, 0.28, 3.7, 6), pirinc, { x, y: 6.15, z }); Y.koy(new THREE.CylinderGeometry(0.34, 0.34, 0.24, 12), gumus, { x, y: 8.42, z }); }
  for (const s of [-1, 1]) { Y.koy(kutuGeo(1.9, 2.2, 6.6, 0.25), sari, { x: s * 3.7, y: 1.75, z: -2 }); const mil = new THREE.CylinderGeometry(0.3, 0.3, 2.6, 10); mil.rotateZ(Math.PI / 2); Y.koy(mil, beyaz, { x: s * 5.2, y: 3.35, z: 0 }); }   // motorlar
  /* arkada sarhoş bilye */
  Y.koy(new THREE.CylinderGeometry(1.45, 1.6, 0.9, 20), gumus, { y: 2.2, z: -10.3 }); Y.koy(new THREE.SphereGeometry(1.15, 20, 14), gumus, { y: 1.15, z: -10.3 }); for (const s of [-1, 1]) Y.koy(new THREE.CylinderGeometry(0.2, 0.2, 1.6, 6), pirinc, { x: s * 1.5, y: 3.2, z: -10.3 });
  /* iki katın arası: önde pil kutusu, arkada AA pil yuvası */
  const tup = new THREE.CylinderGeometry(1.72, 1.72, 9.2, 28); tup.rotateX(Math.PI / 2); Y.koy(tup, koyu, { y: 6.1, z: -0.4 }); Y.koy(kutuGeo(6.2, 1.7, 5.6, 0.25), siyah, { y: 4.4, z: -8.3 });
  /* üst kat: iki beyaz breadboard, eğik duran kart */
  for (const x of [-1.95, 1.95]) { Y.koy(kutuGeo(3.5, 0.95, 4.7, 0.12), beyaz, { x, y: 8.3, z: -7.6 }); for (let i = 0; i < 6; i++) Y.koy(new THREE.BoxGeometry(2.7, 0.03, 0.16), malzemeDelik, { x, y: 9.27, z: -9.3 + i * 0.68 }); }
  const esp = new THREE.Group(); esp.position.set(1.7, 10.4, 0.2); esp.rotation.set(0.52, 0.12, -0.3); govde.add(esp);
  { const E = new Yapici(); E.koy(kutuGeo(2.7, 0.22, 6.2, 0.08), kart); E.koy(kutuGeo(1.8, 0.34, 2.3, 0.06), gumus, { y: 0.2, z: 1.7 }); E.koy(kutuGeo(0.9, 0.36, 0.7, 0.08), gumus, { x: -0.6, y: 0.18, z: -2.9 }); E.koy(kutuGeo(0.9, 0.36, 0.7, 0.08), gumus, { x: 0.6, y: 0.18, z: -2.9 }); for (const s of [-1, 1]) E.koy(kutuGeo(0.26, 0.9, 5.4, 0.05), siyah, { x: s * 1.18, y: -0.85 }); E.bitir(esp); }
  const yesil = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.14, 0.3), new THREE.MeshBasicMaterial({ color: 0x66ffa6, toneMapped: false })); yesil.position.set(0.5, 0.3, -0.6); esp.add(yesil);
  /* iki lazer göz: üst katın önünde küçük mor kartlar */
  for (const s of [-1, 1]) { Y.koy(kutuGeo(1.9, 1.4, 0.18, 0.05), mor, { x: s * 3.55, y: 8.35, z: 3.6, ry: s * 0.04 }); Y.koy(kutuGeo(0.72, 0.42, 0.22, 0.05), siyah, { x: s * 3.55, y: 8.85, z: 3.76 }); Y.koy(new THREE.SphereGeometry(0.13, 10, 8), malzemeCam, { x: s * 3.55 - 0.16, y: 9.06, z: 3.97 }); Y.koy(new THREE.SphereGeometry(0.13, 10, 8), malzemeCam, { x: s * 3.55 + 0.16, y: 9.06, z: 3.97 }); }
  /* ön halka: 12 ışık, ortasında pil kutusunun mavi ışığı */
  const halka = new THREE.Group(); halka.position.set(0, 6.15, 4.72); govde.add(halka);
  { const h = new THREE.RingGeometry(1.95, 3.25, 48, 1), E = new Yapici(); E.koy(h, malzemeHalka, { z: 0.16 }); const ks = new THREE.CylinderGeometry(3.25, 3.25, 0.16, 48, 1, true); ks.rotateX(Math.PI / 2); E.koy(ks, siyah, { z: 0.08 }); for (let i = 0; i < 12; i++) { const a = ((i + 0.5) / 12) * Math.PI * 2; E.koy(new THREE.BoxGeometry(0.26, 0.42, 0.02), pirinc, { x: Math.cos(a) * 2.6, y: Math.sin(a) * 2.6, z: 0.17, rz: a }); } E.bitir(halka); }
  const led = [];
  for (let i = 0; i < 12; i++) { const a = Math.PI / 2 - (i / 12) * Math.PI * 2, d = new THREE.Mesh(kutuGeo(0.68, 0.68, 0.2, 0.1), new THREE.MeshStandardMaterial({ color: 0xe9e4d8, roughness: 0.5, emissive: 0x000000 })); d.rotation.z = a - Math.PI / 2; d.position.set(Math.cos(a) * 2.26, Math.sin(a) * 2.26, 0.12); halka.add(d); led.push(d); }
  const orta = new THREE.Mesh(new THREE.CircleGeometry(1.55, 32), new THREE.MeshStandardMaterial({ color: 0x0d1330, roughness: 0.4 })); orta.position.z = 0.05; halka.add(orta);
  const mavi = new THREE.Mesh(new THREE.CircleGeometry(0.62, 24), new THREE.MeshBasicMaterial({ color: 0x4d7dff, toneMapped: false })); mavi.position.z = 0.1; halka.add(mavi);
  /* kablo yumağı */
  const r = rasgele(41), renk = [0xe5483d, 0x3b7ff0, 0xf4c118, 0x24a35c, 0xf3f5f8, 0x8d4be0, 0x1b1e26, 0xf08a2c].map((c) => malzeme(c, 0.55));
  for (let i = 0; i < 17; i++) {
    const s = r() < 0.5 ? -1 : 1, x = s * (0.7 + r() * 2.8), z = -9.2 + r() * 3.4, x2 = 0.9 + r() * 1.9, z2 = -1.6 + r() * 3.6, y = 13 + r() * 5, dis = 1.4 + r() * 1.5;
    const e = new THREE.CatmullRomCurve3([[x, 9.1, z], [x * 1.12, 11.4, z], [x * dis, y, z * 0.72 - 0.4], [(x + x2) * 0.62 * dis, y + 0.6 - r() * 2, (z + z2) * 0.5], [x2 * dis * 0.9, 11.6 + r() * 1.5, z2 + 0.8], [x2 * 0.8, 9.7, z2]].map((p) => new THREE.Vector3(...p)));
    Y.koy(new THREE.TubeGeometry(e, 26, 0.115, 5), renk[i % renk.length]);
  }
  { const e = new THREE.CatmullRomCurve3([[0.2, 6.4, 5.0], [1.4, 6.2, 7.0], [3.6, 7.6, 7.2], [4.2, 10.6, 5.4], [3.1, 12.2, 3.2]].map((p) => new THREE.Vector3(...p))); Y.koy(new THREE.TubeGeometry(e, 26, 0.2, 7), siyah); }   // karta giden kalın güç kablosu
  Y.bitir(govde);
  const teker = [-1, 1].map((s) => { const t = tekerYap(siyah, sari, koyu); t.position.set(s * 6.2, 3.35, 0); govde.add(t); return t; });
  return { grup, govde, teker, led, mavi, halka };          // teker[0]: x < 0, yani arabanın sağı (+z'ye bakarken sağ -x)
}
const malzemeDelik = malzeme(0xb9b6ae, 0.9), malzemeCam = malzeme(0x7fb2ff, 0.1), malzemeHalka = malzeme(0x101218, 0.55);
