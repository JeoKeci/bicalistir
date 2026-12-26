// Sayfadaki öneri cümlelerini gerçek beyinle dener (Video 17, 25 Aralık 2026, Claude): node denetle/oneri.mjs ["cümle" ...]
import { readFileSync } from "node:fs";
import { modelKur, sozlukKur } from "../src/llama2.js";
import { anlaHemen } from "../src/anla.js";
const K = new URL("../../cip/main/", import.meta.url);
const oku = (ad) => { const b = readFileSync(new URL(ad, K)); return b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength); };
const model = modelKur(oku("arabakomut.bin")), sozluk = sozlukKur(oku("arabakomut_tok.bin"), 512);
const L = process.argv.slice(2);
for (const c of L) { const r = anlaHemen({ model, sozluk }, c); console.log(`${c}  =>  ${r.komut}`); }
