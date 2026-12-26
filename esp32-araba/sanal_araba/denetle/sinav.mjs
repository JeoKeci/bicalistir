// Sınavın 100 cümlesini sayfadaki beyne sorar, beklenen komutla karşılaştırır (Video 17, 26 Aralık 2026, Claude): node denetle/sinav.mjs
// Doğru sayılması için komut, beklenenle aynı adımları aynı sırayla vermeli. Yalnız yazılış farkları eşittir: ölçüsüz sağ ve sol 90 derecedir;
// birden çok adımın sonundaki "dur" ile başındaki "hiz normal" sayılmaz, çünkü araba zaten normal hızda başlar ve son adımda durur.
import { readFileSync } from "node:fs";
import { modelKur, sozlukKur } from "../src/llama2.js";
import { anlaHemen } from "../src/anla.js";
import { kalipCoz, KALIP, IS, BR, HIZ } from "../src/kalip.js";

const K = new URL("../../cip/main/", import.meta.url), S = new URL("../../egitim/sinav/beklenen.jsonl", import.meta.url);
const oku = (ad) => { const b = readFileSync(new URL(ad, K)); return b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength); };
const beyin = { model: modelKur(oku("arabakomut.bin")), sozluk: sozlukKur(oku("arabakomut_tok.bin"), 512) };

function esitle(komut) {
  const { kod, p } = kalipCoz(komut);
  if (kod !== KALIP.TAMAM) return `geçersiz: ${komut}`;
  let a = p.map((x) => ((x.is === IS.SAG || x.is === IS.SOL) && x.birim === BR.YOK ? [x.is, BR.DERECE, 90] : [x.is, x.birim, x.deger]));
  if (a.length > 1 && a.at(-1)[0] === IS.DUR) a = a.slice(0, -1);
  if (a.length > 1 && a[0][0] === IS.HIZ && a[0][2] === HIZ.NORMAL) a = a.slice(1);
  return JSON.stringify(a);
}

const AD = { kullanici: "kanalın cümleleri", ajan: "Gemini'nin cümleleri" }, sayim = {};
let dogru = 0, n = 0;
for (const satir of readFileSync(S, "utf8").split("\n").filter((x) => x.trim())) {
  const { kaynak, komut: cumle, beklenen } = JSON.parse(satir), cevap = anlaHemen(beyin, cumle).komut, tamam = esitle(cevap) === esitle(beklenen);
  const k = (sayim[kaynak] ??= [0, 0]); k[1]++; n++;
  if (tamam) { k[0]++; dogru++; } else console.log(`YANLIŞ  ${cumle}\n        beklenen: ${beklenen}\n        cevap:    ${cevap}`);
}
for (const [k, [d, t]] of Object.entries(sayim)) console.log(`${AD[k] ?? k}: ${d}/${t}`);
console.log(`toplam: ${dogru}/${n}`);
