// Ofsayt çizgisi: fotoğraf anında (g = 0) kaleye en yakın ikinci savunmacının hizası. Vücudun en öndeki noktası sayılır; kol ve el sayılmaz.
//
// S.ofsayt = { savunan: "a" | "b", yon: 1 | -1, sapma: { "<id>": metre }, gorunmez: 0 | 1, elle: ["<id>"] }        sahne3d.py yazar
//   yon       savunulan kale: 1 = +x, -1 = -x
//   sapma     fotoğraftan okunan yerin payı: ayak noktası birkaç piksel kaysa oyuncu kaç metre kayar
//   elle      ayak noktasına elle bakılmış oyuncular; çizgiyi belirleyen iki kişiden biri burada yoksa ekranda söylenir
//   gorunmez  kadrajda olmayan savunmacı sayısı (kaleci görünmüyorsa 1: en geride o sayılır)
// S.ofsayt yoksa çizgi çizilmez: yerlerin temsili olduğu sahnede (gol tekrarı) ofsayt aranmaz.
import * as THREE from "three";

const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z), sik = (x, a, b) => Math.max(a, Math.min(b, x)), DR = Math.PI / 180;
// [kemik, kemik ekseninde nokta, o yerdeki yarıçap]
const PARCA = [["kafa", [0, 0.09, 0.02], 0.1], ["ustkolR", [0, 0, 0], 0.05], ["ustkolL", [0, 0, 0], 0.05], ["uylukR", [0, 0, 0], 0.1], ["uylukL", [0, 0, 0], 0.1], ["baldirR", [0, 0, 0], 0.06], ["baldirL", [0, 0, 0], 0.06], ["ayakR", [0, -0.05, -0.05], 0.03], ["ayakL", [0, -0.05, -0.05], 0.03], ["burunR", [0, -0.02, 0.07], 0.02], ["burunL", [0, -0.02, 0.07], 0.02]];
export const metre = (d) => `${Math.abs(d) < 9.95 ? Math.abs(d).toFixed(1).replace(".", ",") : Math.round(Math.abs(d))} m`;

/** oyun.kur(0) çağrılmış olmalı. x'ler savunulan kaleye doğru büyüyecek yönde değil, dünya ekseninde döner. */
export function ofsaytBul(oyun, S, fotoK) {
  const A = S.ofsayt; if (!A) return null; const s = A.yon || 1, sav = [], huc = [], v = V();
  for (const p of oyun.kisiler) {
    const t = p.o.takim; if (t === "h") continue; p.grup.updateMatrixWorld(true); let u = null;
    for (const [k, n, r] of PARCA) { p.kemik[k].localToWorld(v.set(...n)); const on = v.x * s + r * p.olcek; if (!u || on > u.on) u = { on, y: Math.max(0.02, v.y), z: v.z }; }
    (t === A.savunan || t === "k" + A.savunan ? sav : huc).push({ id: String(p.o.id), kaleci: t[0] === "k", ...u, x: u.on * s, yer: [p.yer.x, p.yer.z] });
  }
  sav.sort((a, b) => b.on - a.on); const son = sav[1 - (A.gorunmez || 0)]; if (!son || !huc.length) return null;
  const top = oyun.topYeri(0, V()), topOn = A.topsuz ? -99 : top.x * s + 0.11, on = Math.max(son.on, topOn, 0), pay0 = (id) => A.sapma?.[id] ?? 0.3;
  // topu oynayan kendi pasında ofsayta düşmez: topa en yakın hücumcu 1,3 m'den yakınsa sayılmaz
  const oynayan = huc.map((q) => [Math.hypot(q.yer[0] - top.x, q.yer[1] - top.z), q.id]).sort((a, b) => a[0] - b[0])[0], L = [];
  for (const q of huc) { if (q.kaleci || (!A.topsuz && oynayan[0] < 1.3 && q.id === oynayan[1])) continue; const d = q.on - on, pay = Math.hypot(pay0(q.id), on === son.on ? pay0(son.id) : 0.1) + 0.15; L.push({ ...q, d, pay, karar: d > pay ? "ileri" : d > -pay ? "sinir" : "geri" }); }
  L.sort((a, b) => b.d - a.d); const ilk = L[0] || null, onde = !ilk ? [] : ilk.karar === "geri" ? (ilk.d > -7 ? [ilk] : []) : L.filter((q) => q.karar === ilk.karar).slice(0, ilk.karar === "ileri" ? 3 : 2);      // işaretlenenler: önde olan varken sınırdakiler gösterilmez; kimse önde değilse en yakını
  // kamera: çizginin tam hizasında, saha kenarında; fotoğrafın çekildiği yanda yer varsa o yanda
  const bak = [son, ...onde], zs = bak.map((q) => q.z), zc = sik((Math.min(...zs) + Math.max(...zs)) / 2, -30, 30); let yan = Math.sign((fotoK ? fotoK.z : 1) - zc * 0.2) || 1; if (37.5 - yan * zc < 19) yan = -yan;
  const uzak = Math.min(31, 37.5 - yan * zc), en = Math.max(3.4, ...bak.map((q) => Math.min(13, Math.abs(q.on - on)) + 2.3));
  const uc = [0, ...bak.map((q) => sik(q.on - on, -13, 13) * s)], orta = (Math.min(...uc) + Math.max(...uc)) / 2, yari = Math.max(2.4, (Math.max(...uc) - Math.min(...uc)) / 2 + 1.7);      // dikey kadraj dar: çizgi ortada durmaz, ikisi birden sığar
  const karar = !ilk || ilk.karar === "geri" ? "geri" : ilk.karar, bakildi = !A.elle || [son, ilk].every((q) => !q || A.elle.includes(q.id));
  const yazi = karar === "ileri" ? `OFSAYT POZİSYONU: ${metre(ilk.d)}` : karar === "sinir" ? "KIL PAYI: BU KAREDEN SÖYLENMEZ" : "OFSAYT POZİSYONU YOK";
  return { x: on * s, yon: s, son, topta: on === topOn && on > son.on, onde, ilk, karar, yazi, alt: (karar === "geri" && ilk ? `En öndeki hücumcu ${metre(ilk.d)} geride. ` : "") + `Pas bu andaysa. Ölçüm payı ±${metre(ilk ? ilk.pay : 0.5)}${bakildi ? "" : ". Yerler otomatik bulundu"}`, renk: { ileri: "#FF4B4B", sinir: "#FFD542", geri: "#3DDC84" }[karar], zc, yan, uzak, en, orta, yari };
}

/** Çizginin hizasına inen kamera: önce yandan bakar, sonra tam hizaya oturur (perde o an tek çizgiye iner), oturunca ağır ağır yaklaşır. u, v: 0 → 1. */
export function ofsaytKamera(O, u, oran, v = 0) {
  const dik = oran < 1, kay = -O.yon * 12 * (1 - u), tam = Math.max(2 * Math.atan((dik ? O.yari / oran : O.en / oran) / O.uzak) / DR, 11), k = 1 - u;
  return { p: V(O.x + kay, 3.1 + 4.4 * k, O.zc + O.yan * (O.uzak * (1 - 0.16 * v) - 5 * k)), h: V(O.x + O.yon * 1.2 * k + (dik ? O.orta * u : 0), 0.95, O.zc), fov: tam + (Math.max(tam, 34) - tam) * k };
}
