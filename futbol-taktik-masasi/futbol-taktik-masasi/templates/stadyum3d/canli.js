// Canlı oda: 3D sahne konuşarak, yazarak, tuşla ve fareyle yönetilir (scripts/canli.py açar).
// Komutu sunucu çözer (soz_kamera.py); burası uygular: kamera uçar, oyun saati oynar, işaretler eklenir.
// Film sayfasıyla aynı motor: yalnız çekim listesi önceden yazılı değil, söylendikçe kurulur.
import * as THREE from "three";
import { filmKur } from "./film.js";

const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z), sik = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x)), el = (k) => document.getElementById(k), DR = Math.PI / 180, SON = 1e9;

/** Oyun saati: sayfa saniyesi → oyun saniyesi. Kurallar soz_kamera.Saat ile aynıdır. */
class Saat {
  constructor(oda) { this.olay = oda.olay; this.alt = oda.alt; this.ust = oda.ust; this.g = oda.bas; this.t = 0; this.hiz = null; this.lim = null; this.yol = null; this.gecmis = [[0, oda.bas]]; }
  hizi(g) { if (!this.hiz) return 0; const o = this.olay; return this.hiz[!o || g < o.vurusG - 0.02 - 1e-6 ? 0 : g < o.temasG + 0.05 - 1e-6 ? 1 : 2]; }
  yurur() { return !!this.yol || this.hizi(this.g) !== 0; }
  ilerle(t) {
    let k = t - this.t; this.t = t; const o = this.olay;
    for (let i = 0; i < 12 && k > 1e-6; i++) {
      if (this.yol) { const y = this.yol, kalan = y.t1 - (t - k); if (k >= kalan) { this.g = y.g1; this.hiz = y.hiz; this.lim = y.lim; this.yol = null; k -= Math.max(0, kalan); continue; } this.g = y.g0 + (y.g1 - y.g0) * (t - y.t0) / (y.t1 - y.t0); break; }
      const h = this.hizi(this.g); if (!h) break;
      const uc = h < 0 ? this.alt : this.lim ?? this.ust, s = h < 0 ? uc : Math.min(uc, ...(o ? [o.vurusG - 0.02, o.temasG + 0.05] : []).filter((x) => x > this.g + 1e-6)), dk = (s - this.g) / h;
      if (dk <= 1e-6) { this.hiz = null; break; }
      if (k < dk) { this.g += h * k; break; }
      this.g = s; k -= dk; if (Math.abs(s - uc) < 1e-6) this.hiz = null;
    }
    this.gecmis.push([t, this.g]); while (this.gecmis.length > 2 && this.gecmis[0][0] < t - 1.6) this.gecmis.shift();
  }
  /** Geçmiş kayıttan, gelecek şimdiki hızdan: top kamerasının yumuşatması iki yana da bakar. */
  oku(t) {
    if (t >= this.t) { const y = this.yol; if (y) return y.g0 + (y.g1 - y.g0) * sik((t - y.t0) / (y.t1 - y.t0)); return sik(this.g + this.hizi(this.g) * (t - this.t), this.alt, this.lim ?? this.ust); }
    const L = this.gecmis; for (let i = L.length - 1; i > 0; i--) if (t >= L[i - 1][0]) return L[i - 1][1] + (L[i][1] - L[i - 1][1]) * (t - L[i - 1][0]) / Math.max(1e-6, L[i][0] - L[i - 1][0]);
    return L[0][1];
  }
  git(g1, sure, hiz = null, lim = null) { if (sure < 0.02) { this.g = g1; this.hiz = hiz; this.lim = lim; this.yol = null; return; } this.yol = { g0: this.g, g1, t0: this.t, t1: this.t + sure, hiz, lim }; }
  komut(hiz) {                                                                  // hiz null = dur
    this.lim = null; if (!hiz) { this.yol = null; this.hiz = null; return; }
    if (hiz[0] > 0 && this.g >= this.ust - 0.02) this.git(this.alt, 0.35, hiz); else { this.yol = null; this.hiz = hiz; }                    // sonda "oynat": önce başa sarar
  }
}

export async function canliKur({ veri: S, varlik, oda }) {
  const film = await filmKur({ veri: S, varlik }), yn = film.yonetmen, F = S.film, olay = oda.olay, saat = new Saat(oda), kisi = new Map(S.oyuncular.map((o) => [String(o.id), o]));
  let T = 0, son = film.ciz(0, { altKare: 1 }), sonZaman = null, ortam = false, ortamEk = 0, ekler = [], cizili = [], serbest = null, fotoda = !!S.foto, uygulanan = 0;
  for (const k of oda.katman) film.katmanEkle({ ...k, kalici: true }, 0);

  // ───────────── çekim
  const bak = () => { if (son.h) return son.h.clone(); const d = V(0, 0, -1).applyQuaternion(son.q); return son.p.clone().addScaledVector(d, d.y < -0.03 ? Math.min(-son.p.y / d.y, 90) : 25); };
  const kapat = (L, t) => { for (const q of L) { q.t1 = Math.min(q.t1, t); if (q.t0 > t) q.t0 = q.t1 = -1; } };
  /** Yeni çekim: ekrandaki kameradan kesmeden uçar. c.isaret / c.katman çekim boyunca kalır (zamanları 0'dan başlar). */
  function cek(c, gecis, yay = 0) {
    const h = son.h ? son.h.clone() : null; kapat(ekler, T + 0.3); ekler = []; serbest = null; ["foto", "cerceve"].forEach((a) => kapat(F[a], T)); if (F.arka) F.arka.t1 = Math.min(F.arka.t1, T); if (F.ser) F.ser.t1 = Math.min(F.ser.t1, T + 0.3); if (F.tara) F.tara = null;
    yn.L = [{ ad: "sabit", i: 0, t0: T - 1, t1: T, sure: 1, g: 0, kam: { tur: "sabit", p: son.p.clone(), q: son.q.clone(), fov: son.fov, h } }, { ...c, i: 1, t0: T, t1: SON, sure: c.sure || 6, gecis, yay, g: (x) => saat.oku(x) }];
    for (const k of c.isaret || []) { const q = { ...k, t0: T + k.t0, t1: SON }; film.isaret.ekle(q); ekler.push(q); }
    for (const k of c.katman || []) ekler.push(film.katmanEkle({ ...k, t0: T + k.t0, t1: k.kisa ? T + k.t1 : SON }, T));
  }
  const parla = (t) => { F.flas = [t]; };
  /** "Üç boyuta çevir": çizgiler taranır, fotoğraf erir, aynı kadrajda 3D sahne kalır. */
  function acil() {
    const c = oda.cekim.tara, t = T; cek({ ...c, kam: { tur: "foto", olcek: [oda.s0, oda.s0 * 1.35] }, sure: 5 }, 0);
    F.foto.push({ t0: t - 9, t1: t + 2.75, cik: 0.95 }); F.arka = { t0: t - 9, t1: t + 2.95, cik: 1.1 }; F.cerceve.push({ t0: t + 1.6, t1: t + 3.2, gir: 0.4, cik: 0.4 }); F.tara = { t0: t + 0.05, sure: 1.45, cizgiSon: t + 2.9, kutuSon: t + 2.7 }; parla(t + 1.8); fotoda = false;
  }
  function kamera(k) {
    const ad = k.ad, foto = !!S.foto; if (ad === "acil") { if (foto && fotoda) acil(); return foto; }
    if ((ad === "don" || ad === "ser") && !foto) return ad === "don" ? kamera({ ...k, ad: "yayin" }) : false;
    const kim = String(k.kim ?? (ad === "goz" ? oda.es.kaleci : ad === "omuz" ? oda.es.vuran : oda.es.odak)), grup = oda.cekim[ad], tek = grup && grup.kam ? grup : (grup || {})[kim]; if (ad !== "don" && !tek) return false;
    if (ad === "ofsayt" && !S._ofsayt) return false;
    const gecis = ad === "ser" ? tek.gecis : ad === "don" || ad === "ofsayt" ? 1.9 : fotoda ? 2.0 : 1.25, onceFoto = fotoda;
    if (ad === "don") { cek({ kam: { tur: "foto", olcek: oda.s0 }, sure: 6 }, gecis, 3); saat.git(0, gecis); sonZaman = null; F.foto.push({ t0: T + gecis + 0.05, t1: SON, gir: 0.55 }); F.cerceve.push({ t0: T + gecis - 0.2, t1: SON, gir: 0.3 }); fotoda = true; return true; }
    const c = { ...tek, kam: { ...tek.kam } };
    if (ad === "yorunge") {                                                     // en kısa yoldan yanaşır, sonra durmadan döner
      const p = yn.kisiYer(kim, saat.g), a = Math.atan2(son.p.z - p.z, son.p.x - p.x) / DR; c.kam = { ...c.kam, aci0: a, hiz: 24 * (k.ters ? -1 : 1) }; delete c.kam.aci;
    }
    cek(c, gecis, onceFoto && ad !== "ser" ? 2 : ad === "yorunge" ? 0.8 : 0); if (onceFoto) { parla(T); fotoda = false; }
    if (ad === "ser") { const sil = Math.max(gecis + 0.3, Math.min(c.sure - 1.9, gecis + 1)); F.ser = { t0: T + (onceFoto ? -0.9 : gecis * 0.35), t1: T + sil + 1, gir: 0.3, cik: 1 }; saat.git(0, gecis); return true; }
    if (ad === "ofsayt") { saat.git(0, Math.abs(saat.g) < 0.03 ? 0 : gecis * 0.6); sonZaman = null; return true; }                          // çizgi yalnız fotoğraf anında anlamlı
    // kendi başına oynayan çekimler: "dur" denmediyse vuruşu gösterir (soz_kamera.cekimlere_cevir ile aynı kural)
    const topta = olay && ad === "top"; saat.alt = topta ? olay.vurusG - 0.25 : oda.alt; saat.ust = topta ? olay.temasG - 0.005 : oda.ust;
    if (olay && oda.oynar.includes(ad) && (!saat.yurur() || (topta ? saat.g > olay.vurusG : ad !== "yayin" && saat.g > olay.temasG - 0.1))) {
      const bas = Math.max(oda.alt, olay.vurusG + (topta ? -0.25 : ad === "kale" ? -0.1 : -0.75));
      if (sonZaman === "dur") { if (topta && !(olay.vurusG < saat.g && saat.g < olay.temasG)) saat.git(foto ? 0 : olay.vurusG + 0.35 * (olay.temasG - olay.vurusG), gecis); }
      else { const bit = olay.temasG - (topta ? 0.005 : 0), h = (bit - bas) / 3.0; saat.git(bas, gecis, [h, h, h], bit); }
    }
    return true;
  }

  // ───────────── komut
  const yagmur = () => { const L = S.yagmurYol; if (!L) return 0; const [a, b] = L; return a[1] + (b[1] - a[1]) * sik((T - a[0]) / (b[0] - a[0])); };
  function uygula(k) {
    uygulanan++; el("oda-yardim").classList.add("gizli");
    if (k.tur === "zaman") { if (fotoda && k.ad !== "dur") { acil(); sonZaman = k.ad; saat.git(saat.g, 2.3, oda.hizlar[k.ad]); return true; } saat.komut(oda.hizlar[k.ad][0] === 0 ? null : oda.hizlar[k.ad]); sonZaman = k.ad; if (k.ad === "dur") ortam = false; return true; }
    if (k.tur === "sahne") {
      if (fotoda) acil();
      if (k.ad === "cosku") { S.coskuYol = [[T, 0], [T + 0.6, 1], [T + 6, 1], [T + 8, 0]]; ortam = true; } else { S.yagmurYol = [[T, yagmur()], [T + 2, k.ad === "yagmur" ? 1 : 0]]; if (k.ad === "yagmur") ortam = true; }
      return true;
    }
    if (k.tur === "cizim") {
      if (k.ad === "temizle" || k.ad === "isim_gizle") { const L = cizili.filter((q) => k.ad === "temizle" || q.grup === "isim"); kapat(L, T + 0.3); cizili = cizili.filter((q) => !L.includes(q)); if (k.ad === "temizle") kapat(ekler.filter((q) => q.tur === "ofsayt" || q.tur === "karar" || q.ofsayt !== undefined), T + 0.3); return true; }
      if (fotoda) acil();
      for (const q of k.cizim.isaret) { const y = { ...q, t0: T, t1: SON }; film.isaret.ekle(y); cizili.push(y); }
      for (const q of k.cizim.katman) cizili.push(film.katmanEkle({ ...q, t0: T, t1: SON }, T));
      return true;
    }
    return kamera(k);
  }

  // ───────────── döngü
  let onceki = performance.now(), elle = false; const olcum = [];
  function adim(dt) {
    T += dt; saat.ilerle(T); if (ortam && !saat.yurur()) ortamEk += dt; S.ortamYol = [[0, ortamEk]];
    if (serbest && serbest.itme) { serbest.az += serbest.itme[0] * dt; serbest.el = sik(serbest.el + serbest.itme[1] * dt, 1.5, 88); serbest.itme = serbest.itme.map((v) => v * Math.exp(-dt * 4)); if (Math.hypot(...serbest.itme) < 0.5) serbest.itme = null; serbestKur(); }
    son = film.ciz(T, { altKare: 1 });
  }
  function dongu(simdi) { requestAnimationFrame(dongu); if (elle) return; const dt = sik((simdi - onceki) / 1000, 0, 0.1); onceki = simdi; if (dt > 0) { olcum.push(dt); if (olcum.length > 90) olcum.shift(); adim(dt); } }

  // ───────────── fare: sürükle = etrafında gez, teker = yaklaş
  function serbestKur() {
    const s = serbest, a = s.az * DR, e = s.el * DR, p = V(s.h.x + Math.cos(e) * Math.cos(a) * s.r, s.h.y + Math.sin(e) * s.r, s.h.z + Math.cos(e) * Math.sin(a) * s.r); p.y = Math.max(0.2, p.y);
    yn.L = [{ ad: "serbest", i: 0, t0: -1, t1: SON, sure: 6, g: (x) => saat.oku(x), kam: { tur: "sabit", p, q: yn.bakQ(p, s.h), fov: s.fov, h: s.h, kes: 0.5 } }];
  }
  function serbestAl() { if (serbest) return; if (fotoda) { fotoda = false; parla(T); } const h = bak(), d = son.p.clone().sub(h), r = Math.max(0.8, d.length()); cek({ kam: { tur: "sabit", p: son.p, q: son.q, fov: son.fov, h } }, 0); serbest = { h, r, az: Math.atan2(d.z, d.x) / DR, el: sik(Math.asin(sik(d.y / r, -1, 1)) / DR, 1.5, 88), fov: sik(son.fov, 24, 64), itme: null }; if (son.fov < 24) serbest.r *= Math.tan(son.fov * DR / 2) / Math.tan(12 * DR); }
  const kok = el("root"); let tut = null;
  kok.addEventListener("pointerdown", (e) => { if (e.button || e.target.closest("#oda-basla, #oda-yaz")) return; tut = { x: e.clientX, y: e.clientY, t: e.timeStamp, h: [0, 0], oynadi: false }; kok.setPointerCapture(e.pointerId); });
  kok.addEventListener("pointermove", (e) => {
    if (!tut) return; const dx = e.clientX - tut.x, dy = e.clientY - tut.y; if (!tut.oynadi && Math.hypot(dx, dy) < 4) return; tut.oynadi = true; serbestAl(); const dt = Math.max(1, e.timeStamp - tut.t) / 1000, a = [dx * 0.22, dy * 0.16];
    serbest.az += a[0]; serbest.el = sik(serbest.el + a[1], 1.5, 88); serbest.itme = null; tut.h = a.map((v, i) => tut.h[i] * 0.6 + 0.4 * v / dt); Object.assign(tut, { x: e.clientX, y: e.clientY, t: e.timeStamp }); serbestKur();
  });
  const birak = (e) => { if (tut && tut.oynadi && serbest && e.timeStamp - tut.t < 60) serbest.itme = tut.h.map((v) => sik(v, -240, 240)); tut = null; };
  kok.addEventListener("pointerup", birak); kok.addEventListener("pointercancel", birak);
  kok.addEventListener("wheel", (e) => { e.preventDefault(); serbestAl(); serbest.r = sik(serbest.r * Math.exp(e.deltaY * 0.0011), 1.2, 95); serbestKur(); }, { passive: false });

  // ───────────── ekran üstü
  let yaziSon = 0; const alt = el("oda-altyazi");
  function yaz(kelime, sure, not) { alt.replaceChildren(...kelime.flatMap(([w, sari]) => { const s = document.createElement("span"); if (sari) s.className = "sari"; s.textContent = w; return [s, " "]; })); if (not) { const s = document.createElement("span"); s.className = "not"; s.textContent = not; alt.append(s); } alt.style.opacity = kelime.length ? 1 : 0; clearTimeout(yaziSon); yaziSon = setTimeout(() => { alt.style.opacity = 0; }, 1000 * (sure ?? Math.max(2.6, kelime.length * 0.42))); }
  function gelen(o) { if (o.kelime) yaz(o.kelime, undefined, o.not); let n = 0; for (const k of o.komut || []) if (uygula(k)) n++; return n; }
  const mik = el("oda-mik"), mikY = mik.querySelector("span"), mikI = mik.querySelector("i"); let acik = false;
  const durum = (m, s = 0) => { mikY.textContent = m; mikI.style.transform = `scale(${(1 + sik(s * 9, 0, 1.3)).toFixed(2)})`; };

  // ───────────── mikrofon → sunucu (küçük parçalar; yanıtta varsa çözülen cümleler)
  const sira = []; let mesgul = false, sonOlay = 0, akis = null, ctx = null;
  async function gonder(b) {
    sira.push(b); if (mesgul) return; mesgul = true;
    while (sira.length) {
      const P = sira.splice(0, 16), B = new Int16Array(P.reduce((n, p) => n + p.length, 0)); let i = 0; for (const p of P) { B.set(p, i); i += p.length; }
      try { const c = await (await fetch(`/ses?sr=${ctx.sampleRate}&son=${sonOlay}`, { method: "POST", body: B })).json(); if (c.hata) { sira.length = 0; if (acik) await mikrofon(); durum(c.hata + " · YAZMAK İÇİN ENTER"); break; } if (!c.hazir) durum("SES MODELİ YÜKLENİYOR", c.seviye); else durum(c.cozuyor ? "ANLIYORUM…" : c.konusuyor ? "DUYUYORUM" : "DİNLİYORUM", c.seviye); mik.classList.toggle("isik", !!(c.konusuyor || c.cozuyor)); for (const o of c.olay) { sonOlay = Math.max(sonOlay, o.id); gelen(o); } } catch { durum("BAĞLANTI YOK"); await new Promise((r) => setTimeout(r, 600)); }
    }
    mesgul = false;
  }
  async function mikrofon() {
    if (acik) { akis.getTracks().forEach((t) => t.stop()); await ctx.close(); acik = false; mik.classList.remove("acik", "isik"); durum("MİKROFON KAPALI · M"); return; }
    akis = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: false, noiseSuppression: false, autoGainControl: false } }); ctx = new AudioContext(); await ctx.resume();
    const kod = `class Al extends AudioWorkletProcessor{constructor(){super();this.b=new Int16Array(4096);this.n=0}process(g){const x=g[0][0];if(x)for(let i=0;i<x.length;i++){this.b[this.n++]=Math.max(-1,Math.min(1,x[i]))*32767;if(this.n===4096){this.port.postMessage(this.b.slice());this.n=0}}return true}}registerProcessor("al",Al)`, url = URL.createObjectURL(new Blob([kod], { type: "text/javascript" }));
    await ctx.audioWorklet.addModule(url); URL.revokeObjectURL(url); const d = new AudioWorkletNode(ctx, "al"), sus = ctx.createGain(); sus.gain.value = 0; d.port.onmessage = (e) => gonder(e.data); ctx.createMediaStreamSource(akis).connect(d).connect(sus).connect(ctx.destination); acik = true; mik.classList.add("acik"); durum("DİNLİYORUM");
  }
  async function soyle(metin) { const c = await (await fetch("/yazi", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ metin }) })).json(); return gelen(c); }

  // ───────────── tuşlar
  const yazKutu = el("oda-yaz"), girdi = yazKutu.querySelector("input"), TUS = { 1: "don", 2: "yorunge", 3: "goz", 4: "top", 5: "tepe", 6: "kale", 7: "omuz", 8: "yayin", 9: "ser", 0: "ofsayt" };
  yazKutu.addEventListener("submit", (e) => { e.preventDefault(); const m = girdi.value.trim(); girdi.value = ""; yazKutu.classList.add("gizli"); girdi.blur(); if (m) soyle(m); });
  window.addEventListener("keydown", (e) => {
    if (document.activeElement === girdi) { if (e.key === "Escape") { yazKutu.classList.add("gizli"); girdi.blur(); } return; } if (e.ctrlKey || e.altKey || e.metaKey) return;
    const t = e.key.toLowerCase(); if (el("oda-basla") && !el("oda-basla").classList.contains("gizli")) return;
    if (t === " ") { e.preventDefault(); uygula({ tur: "zaman", ad: saat.yurur() ? "dur" : "oynat" }); } else if (TUS[t]) uygula({ tur: "kamera", ad: TUS[t] === "don" && fotoda ? "acil" : TUS[t] });
    else if (t === "r") uygula({ tur: "zaman", ad: "geri" }); else if (t === "y") uygula({ tur: "sahne", ad: yagmur() > 0.5 ? "yagmur_dur" : "yagmur" }); else if (t === "t") uygula({ tur: "sahne", ad: "cosku" });
    else if (t === "h") el("oda-yardim").classList.toggle("gizli"); else if (t === "g") document.body.classList.toggle("temiz"); else if (t === "m") mikrofon().catch((h) => durum("MİKROFON AÇILAMADI: " + h.message)); else if (t === "f") (document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen()).catch(() => {});
    else if (t === "enter") { e.preventDefault(); yazKutu.classList.remove("gizli"); girdi.focus(); }
  });

  // ───────────── pencereye sığdır, başla
  const sigdir = () => { const o = Math.min(innerWidth / S.genislik, innerHeight / S.yukseklik); kok.style.transform = `translate(${((innerWidth - S.genislik * o) / 2).toFixed(1)}px, ${((innerHeight - S.yukseklik * o) / 2).toFixed(1)}px) scale(${o.toFixed(5)})`; }; addEventListener("resize", sigdir); sigdir();
  async function basla(ses) { el("oda-basla").classList.add("gizli"); mik.classList.remove("gizli"); if (ses) try { await mikrofon(); } catch (h) { durum("MİKROFON AÇILAMADI · YAZMAK İÇİN ENTER"); console.warn(h); } else durum("MİKROFON KAPALI · M"); }
  el("oda-sesli").addEventListener("click", () => basla(true)); el("oda-sessiz").addEventListener("click", () => basla(false)); el("oda-basla").classList.add("hazir");
  requestAnimationFrame(dongu);
  return { film, saat, uygula, soyle, basla, mikrofon, kare: () => { const L = [...olcum].sort((a, b) => a - b); return L.length ? { ortanca: +(L[L.length >> 1] * 1000).toFixed(1), enKotu: +(L[L.length - 1] * 1000).toFixed(1) } : null; }, get t() { return T; }, get son() { return son; }, get uygulanan() { return uygulanan; }, kisi,
    /** Sınama: döngüyü durdurup sahneyi elle ilerletir. */
    ilerlet: (sn, kare = 30) => { elle = true; for (let i = 0; i < Math.round(sn * kare); i++) adim(1 / kare); } };
}
