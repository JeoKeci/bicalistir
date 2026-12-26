// Dil modeli: arabadaki main/llama2.c'nin (kısıtlı üretim) çevirisi (Video 17, 25 Aralık 2026, Claude).
// Özgün kod: https://github.com/karpathy/llama2.c (run.c), MIT Lisansı, Copyright (c) 2023 Andrej Karpathy.
// Aynı model dosyasını okur (arabakomut.bin, arabakomut_tok.bin). Üretim adım adım yürür (generator): sayfa donmaz.

export function modelKur(tampon) {
  const [dim, hidden, L, H, KV, vs, seq] = new Int32Array(tampon, 0, 7), vocab = Math.abs(vs), hs = dim / H, kv = (dim * KV) / H;
  const f = new Float32Array(tampon, 28);
  let o = 0; const al = (n) => f.subarray(o, (o += n));
  const w = { emb: al(vocab * dim), rmsAtt: al(L * dim), wq: al(L * dim * dim), wk: al(L * dim * kv), wv: al(L * dim * kv), wo: al(L * dim * dim), rmsFfn: al(L * dim),
    w1: al(L * dim * hidden), w2: al(L * hidden * dim), w3: al(L * dim * hidden), rmsSon: al(dim) };
  al(seq * hs);                                                     // eski RoPE tabloları (artık hesaplanıyor)
  w.cls = vs > 0 ? w.emb : al(vocab * dim);
  if (o !== f.length) throw new Error("model dosyası bozuk");
  const rope = new Float32Array(seq * hs);
  for (let p = 0; p < seq; p++) for (let i = 0; i < hs; i += 2) { const v = p * (1 / 10000 ** (i / hs)); rope[p * hs + i] = Math.cos(v); rope[p * hs + i + 1] = Math.sin(v); }
  const F = (n) => new Float32Array(n);
  return { dim, hidden, L, H, KV, vocab, seq, hs, kv, w, rope, s: { x: F(dim), xb: F(dim), xb2: F(dim), hb: F(hidden), hb2: F(hidden), q: F(dim), att: F(seq), lo: F(vocab), kc: F(L * seq * kv), vc: F(L * seq * kv) } };
}

function rms(o, x, w, wo, n) {
  let ss = 0;
  for (let j = 0; j < n; j++) ss += x[j] * x[j];
  ss = 1 / Math.sqrt(ss / n + 1e-5);
  for (let j = 0; j < n; j++) o[j] = w[wo + j] * (ss * x[j]);
}

function carp(o, oo, x, w, wo, n, d) {                              // W (d,n) @ x (n) -> o (d)
  for (let i = 0; i < d; i++) {
    let v = 0; const r = wo + i * n;
    for (let j = 0; j < n; j++) v += w[r + j] * x[j];
    o[oo + i] = v;
  }
}

function ileri(m, token, pos, cikis) {
  const { dim, hidden, L, H, KV, seq, hs, kv, w, rope, s } = m, { x, xb, xb2, hb, hb2, q, att, lo, kc, vc } = s, kat = H / KV, kok = Math.sqrt(hs);
  x.set(w.emb.subarray(token * dim, token * dim + dim));
  for (let l = 0; l < L; l++) {
    rms(xb, x, w.rmsAtt, l * dim, dim);
    const loff = l * seq * kv, ko = loff + pos * kv;
    carp(q, 0, xb, w.wq, l * dim * dim, dim, dim);
    carp(kc, ko, xb, w.wk, l * dim * kv, dim, kv);
    carp(vc, ko, xb, w.wv, l * dim * kv, dim, kv);
    for (let i = 0; i < dim; i += 2) {                              // RoPE
      const c = rope[pos * hs + (i % hs)], n = rope[pos * hs + (i % hs) + 1];
      let a = q[i], b = q[i + 1]; q[i] = a * c - b * n; q[i + 1] = a * n + b * c;
      if (i < kv) { a = kc[ko + i]; b = kc[ko + i + 1]; kc[ko + i] = a * c - b * n; kc[ko + i + 1] = a * n + b * c; }
    }
    for (let h = 0; h < H; h++) {                                   // çok başlı dikkat
      const qo = h * hs, bo = ((h / kat) | 0) * hs;
      let en = -Infinity, top = 0;
      for (let t = 0; t <= pos; t++) { const k = loff + t * kv + bo; let p = 0; for (let i = 0; i < hs; i++) p += q[qo + i] * kc[k + i]; att[t] = p / kok; if (att[t] > en) en = att[t]; }
      for (let t = 0; t <= pos; t++) { att[t] = Math.exp(att[t] - en); top += att[t]; }
      for (let i = 0; i < hs; i++) xb[qo + i] = 0;
      for (let t = 0; t <= pos; t++) { const v = loff + t * kv + bo, a = att[t] / top; for (let i = 0; i < hs; i++) xb[qo + i] += a * vc[v + i]; }
    }
    carp(xb2, 0, xb, w.wo, l * dim * dim, dim, dim);
    for (let i = 0; i < dim; i++) x[i] += xb2[i];
    rms(xb, x, w.rmsFfn, l * dim, dim);
    carp(hb, 0, xb, w.w1, l * dim * hidden, dim, hidden);
    carp(hb2, 0, xb, w.w3, l * dim * hidden, dim, hidden);
    for (let i = 0; i < hidden; i++) { const v = hb[i]; hb[i] = (v * (1 / (1 + Math.exp(-v)))) * hb2[i]; }   // SiLU
    carp(xb, 0, hb, w.w2, l * dim * hidden, hidden, dim);
    for (let i = 0; i < dim; i++) x[i] += xb[i];
  }
  if (!cikis) return null;
  rms(x, x, w.rmsSon, 0, dim);
  carp(lo, 0, x, w.cls, 0, dim, m.vocab);
  return lo;
}

/* ---- kelime parçalayıcı (BPE). Sade cümle ve komutlar yalnız ASCII: her harf bir bayt. */
export function sozlukKur(tampon, vocab) {
  const g = new DataView(tampon), bayt = new Uint8Array(tampon), ad = [], puan = new Float32Array(vocab), no = new Map();
  let o = 4;
  for (let i = 0; i < vocab; i++) {
    puan[i] = g.getFloat32(o, true); const l = g.getInt32(o + 4, true); o += 8;
    let s = ""; for (let j = 0; j < l; j++) s += String.fromCharCode(bayt[o + j]);
    o += l; ad.push(s); if (!no.has(s)) no.set(s, i);
  }
  return { ad, puan, no };
}

export function parcala(t, metin) {
  const p = [1];
  if (metin) p.push(t.no.get(" ") ?? -1);
  for (const c of metin) { const id = t.no.get(c); p.push(id !== undefined ? id : c.charCodeAt(0) + 3); }
  for (;;) {
    let en = -1e10, id = -1, yer = -1;
    for (let i = 0; i < p.length - 1; i++) { const k = t.no.get(t.ad[p[i]] + t.ad[p[i + 1]]); if (k !== undefined && t.puan[k] > en) { en = t.puan[k]; id = k; yer = i; } }
    if (yer < 0) return p;
    p.splice(yer, 2, id);
  }
}

function yazi(t, onceki, token) {
  let s = t.ad[token];
  if (onceki === 1 && s[0] === " ") s = s.slice(1);
  const b = /^<0x([0-9A-Fa-f]{2})>/.exec(s);
  return b ? String.fromCharCode(parseInt(b[1], 16)) : s;
}

/** Kısıtlı üretim: her adımda, eklendiğinde metin hâlâ geçerli bir kalıbın başı olan en olası parça seçilir.
 *  Her parçadan sonra durur (yield): { okunan, toplam, metin }. Sonuç: { metin, token }. */
export function* uretKisitli(m, t, istem, enCok, onek, n = 128) {
  const it = parcala(t, istem), ni = it.length;
  let metin = "", token = it[0], uretilen = 0;
  for (let pos = 0; pos < ni - 1 + enCok && pos < m.seq; pos++) {
    const uretiyor = pos >= ni - 1, lo = ileri(m, token, pos, uretiyor);
    if (!uretiyor) { token = it[pos + 1]; yield { okunan: pos + 1, toplam: ni, metin }; continue; }
    let sec = -1;
    for (let k = 0; k < m.vocab && sec < 0; k++) {
      let e = 0; for (let i = 1; i < m.vocab; i++) if (lo[i] > lo[e]) e = i;
      if (lo[e] <= -1e30) break;
      if (e === 1) { if (onek(metin) === 2) sec = 1; }              // bitiş yalnız metin tam komutken
      else if (e > 2) {
        let p = yazi(t, token, e);
        if (!metin && p[0] === " ") p = p.slice(1);
        if (p && metin.length + p.length < n && onek(metin + p)) { metin += p; sec = e; }
      }
      if (sec < 0) lo[e] = -1e31;
    }
    uretilen++;
    yield { okunan: ni, toplam: ni, metin };
    if (sec < 0 || sec === 1) break;
    token = sec;
  }
  return { metin, token: ni + uretilen };
}
