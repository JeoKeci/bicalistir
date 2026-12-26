// Tarayıcıdaki karar kodu ile arabadaki C kodu aynı kararı veriyor mu? (Video 17, 25 Aralık 2026, Claude)
// Kullanım: python -X utf8 denetle/hareket_kayit.py <klasör>  ->  node denetle/hareket.mjs <klasör>
// C kodunun gördüğü her an (sensörler) sırayla çeviriye verilir; motor gücü ve olaylar karşılaştırılır.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { hareketAdim, hareketBaslat, hareketDur, hareketElle, hareketKur, hareketOlayAl, hareketVarsayilan } from "../src/hareket.js";
import { kalipCoz } from "../src/kalip.js";

const K = process.argv[2], ham = readFileSync(join(K, "hareket.bin")), V = new Float64Array(ham.buffer.slice(ham.byteOffset, ham.byteOffset + ham.length)), G = JSON.parse(readFileSync(join(K, "hareket.json"), "utf-8"));
const ALAN = ["us", "solTakili", "sagTakili", "solMm", "sagMm", "anahtarVar", "onSol", "onSag", "arka", "aciVar", "aci", "aciHizi", "yolVar", "yolCm", "akimVar", "akimMa", "pilV", "devrik", "carpti"], N = ALAN.length;
const duyu = (a, o = 0) => Object.fromEntries(ALAN.map((ad, i) => [ad, a[o + i]]));

let an = 0, farkli = 0, enCok = 0, olay = 0, olayFark = 0, bozuk = 0, kayma = 0;
for (const g of G) {
  const h = hareketKur({ ...hareketVarsayilan(), sikismaMa: g.sikisma_ma }), olan = []; let e = 0, f = 0;
  for (let i = 0; i < g.n; i++) {
    for (; e < g.emir.length && g.emir[e][0] === i; e++) {
      const [, tur, a, hal] = g.emir[e], d = duyu(hal);
      if (tur === "k") hareketBaslat(h, kalipCoz(a[0]).p, d); else if (tur === "dur") hareketDur(h, d, a[0]); else hareketElle(h, d, ...a);
    }
    const o = (g.ilk + i) * (N + 3), m = hareketAdim(h, duyu(V, o)), b = Math.max(Math.abs(m.sol - V[o + N]), Math.abs(m.sag - V[o + N + 1]), Math.abs(m.fren - V[o + N + 2]) * 100);
    an++; if (b) { f++; enCok = Math.max(enCok, b); }
    for (let y; (y = hareketOlayAl(h)); ) olan.push([i, y.kod, y.a, y.b, y.metin]);
  }
  farkli += f; olay += g.olan.length;
  const y = (l) => l.map((o) => `${o[1]}|${o[4]}`).join("\n");
  if (y(olan) !== y(g.olan)) { olayFark++; const j = g.olan.findIndex((o, i) => !olan[i] || olan[i][1] !== o[1] || olan[i][4] !== o[4]); if (olayFark < 6) console.log(`deneme ${g.no}: olaylar ayrıldı\n   C :`, g.olan[j], "\n   JS:", olan[j]); }
  else for (let i = 0; i < olan.length; i++) kayma = Math.max(kayma, Math.abs(olan[i][0] - g.olan[i][0]));
  if (f > g.n * 0.001) { bozuk++; if (bozuk < 6) console.log(`deneme ${g.no}: ${g.n} anın ${f} tanesinde motor farklı`); }
}
console.log(`${G.length} deneme, ${an} an: motor kararı ${an - farkli} anda aynı (%${((100 * (an - farkli)) / an).toFixed(4)}), en büyük fark ${enCok}`);
console.log(`${olay} olay: ${G.length - olayFark}/${G.length} denemede hepsi aynı sırada ve aynı yazıyla, en çok ${kayma} an (${kayma * 10} ms) kaymayla`);
process.exit(olayFark || bozuk ? 1 : 0);
