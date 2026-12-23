// Stadyum: çim, stat, seyirci, kaleler, panolar, ışık. Her şey t'nin saf fonksiyonu; indirilen hiçbir şey yok.
// Dünya: metre, y yukarı, saha merkezi (0,0,0), uzunluk x (±52,5), genişlik z (±34).

// ───────────────────────── Ortak ölçüler ─────────────────────────
const SAHA = { X: 52.5, Z: 34 };
// Tribün planı: köşeleri yuvarlatılmış dikdörtgen. d = tribün ön duvarından dışarı uzaklık (içeri eksi).
const PLAN = { MX: 49, MZ: 29, R: 12 };             // d=0'da x=±61, z=±41
const PANO_D = -2.7, PANO_Y = 0.92, PANO_BOSLUK = 21; // +z kenarında |x|<21 boş: yedek kulübeleri
const ALT = { satir: 22, d0: 1.25, y0: 0.85, en: 0.8, artis: (i) => 0.30 + i * 0.006 };
const UST = { satir: 24, d0: 17.6, y0: 12.3, en: 0.8, artis: (i) => 0.43 + i * 0.0025 };
const CATI = { icD: 3.0, icY: 34.2, disD: 39.5, disY: 29.5 };

function uretec(a) { return () => { a |= 0; a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
const karis = (a, b, k) => a + (b - a) * k, sik = (v, a, b) => Math.max(a, Math.min(b, v)), puruz = (a, b, v) => { v = sik((v - a) / (b - a), 0, 1); return v * v * (3 - 2 * v); };

// Çanağın sekiz parçası: 0 +x düz, 1 köşe(+x+z), 2 +z düz, 3 köşe(−x+z), 4 −x düz, 5 köşe(−x−z), 6 −z düz, 7 köşe(+x−z)
function plan(p, f, d) {
  const r = PLAN.R + d, { MX, MZ } = PLAN;
  switch (p) {
    case 0: return [MX + r, -MZ + 2 * MZ * f, 1, 0];
    case 2: return [MX - 2 * MX * f, MZ + r, 0, 1];
    case 4: return [-MX - r, MZ - 2 * MZ * f, -1, 0];
    case 6: return [-MX + 2 * MX * f, -MZ - r, 0, -1];
  }
  const a = (((p - 1) / 2) + f) * Math.PI / 2, c = Math.cos(a), s = Math.sin(a);
  const mx = p === 1 || p === 7 ? MX : -MX, mz = p === 1 || p === 3 ? MZ : -MZ;
  return [mx + c * r, mz + s * r, c, s];
}
const planBoy = (p, d) => (p % 2 ? (PLAN.R + d) * Math.PI / 2 : p % 4 === 0 ? 2 * PLAN.MZ : 2 * PLAN.MX);
function planS(p, f, d) { let s = 0; for (let i = 0; i < p; i++) s += planBoy(i, d); return s + f * planBoy(p, d); }

// ───────────────────────── Ortak GLSL ─────────────────────────
const G_PLAN = /* glsl */ `
const vec2 PLAN_M = vec2(${PLAN.MX}., ${PLAN.MZ}.); const float PLAN_R = ${PLAN.R}.;
float planSdf(vec2 p){ vec2 q = abs(p) - PLAN_M; return length(max(q, 0.)) + min(max(q.x, q.y), 0.) - PLAN_R; }
vec2 planNorm(vec2 p){ vec2 q = max(abs(p) - PLAN_M, 0.); float L = length(q); if(L < 1e-4){ vec2 a = abs(p) - PLAN_M; return a.x > a.y ? vec2(sign(p.x),0.) : vec2(0.,sign(p.y)); } return q / L * sign(p); }
// pano bandı boyunca uzunluk (JS planS ile aynı)
float panoS(vec2 p){ const float r = PLAN_R + float(${PANO_D}); const float hc = r * 1.5707963; vec2 M = PLAN_M;
  if(abs(p.y) <= M.y && abs(p.x) > M.x*.5 || abs(p.x) - M.x > abs(p.y) - M.y && abs(p.y) <= M.y) return p.x > 0. ? p.y + M.y : 2.*M.y + 2.*hc + 2.*M.x + (M.y - p.y);
  if(abs(p.x) <= M.x) return p.y > 0. ? 2.*M.y + hc + (M.x - p.x) : 4.*M.y + 3.*hc + 2.*M.x + (p.x + M.x);
  vec2 q = p - sign(p) * M; float a = atan(q.y, q.x); if(a < 0.) a += 6.2831853;
  float k = floor(a / 1.5707963); float once = 2.*M.y + (k > .5 ? hc + 2.*M.x : 0.) + (k > 1.5 ? hc + 2.*M.y : 0.) + (k > 2.5 ? hc + 2.*M.x : 0.);
  return once + (a - k * 1.5707963) * r; }
`;
const G_ORTAK = /* glsl */ `
uniform float uGece, uZaman, uPusYog, uGorusAc, uPiksel, uIslak, uBayrakUzak, uBulut, uAlaca, uAlacaL; uniform vec2 uBatYon; uniform vec3 uGunYon, uGunRenk, uGokRenk, uPusRenk, uIsikRenk; uniform vec2 uGolgeKay; uniform vec4 uGizleT, uGizleU, uGizleC;
uniform vec4 uIsikYon[4];
${G_PLAN}
float kar1(float n){ return fract(sin(n * 12.9898) * 43758.5453); }
float kar2(vec2 p){ vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float gur2(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.-2.*f); return mix(mix(kar2(i), kar2(i+vec2(1,0)), f.x), mix(kar2(i+vec2(0,1)), kar2(i+vec2(1,1)), f.x), f.y); }
// Güneş için çözümsel çatı gölgesi: 1 güneşte, 0 gölgede. Yarı gölge çatı uzaklığıyla açılır.
float gunesGolge(vec3 P){
  float s = max((float(${CATI.icY}) - P.y) / uGunYon.y, 0.); vec2 Q = P.xz + uGunYon.xz * s + uGolgeKay;
  float w = .12 + s * .0055; float g = 1. - smoothstep(-w, w, planSdf(Q) - float(${CATI.icD}));
  if(P.y < 11.){ float s2 = (11. - P.y) / uGunYon.y; vec2 Q2 = P.xz + uGunYon.xz * s2; g *= 1. - smoothstep(-.2, .2, planSdf(Q2) - 16.4); }
  return g; }
int kenar(vec2 p){ vec2 a = abs(p) - PLAN_M; return a.x > a.y ? (p.x > 0. ? 0 : 1) : (p.y > 0. ? 2 : 3); }
// Kameranın sahayı görmesini engelleyen tribün parçası çizilmez (tribündeki kamera, dışarıdan bakan kamera).
bool gorusKapatir(vec3 P, float pay){
  if(uGorusAc < .5) return false; vec3 C = cameraPosition;
  if(planSdf(C.xz) < -1.) return false;
  if(distance(P, C) < 2.6 && P.y > C.y - 1.6) return true;
  if(P.y > C.y + 1.) return false;
  // Kameradan P'ye giden düşey düzlem sahaya nerede giriyor? P, o noktaya inen bakış çizgisinin üstündeyse önü kapatıyordur
  vec2 D = P.xz - C.xz; D += vec2(lessThan(abs(D), vec2(1e-4)))*2e-4; vec2 h = vec2(52.5, 34.) + pay, a = (-h*sign(D) - C.xz)/D, b = (h*sign(D) - C.xz)/D;
  float k0 = max(a.x, a.y), k1 = min(b.x, b.y); if(k1 < k0 || k0 <= 1.) return false;
  return P.y > C.y*(1. - 1./k0); }
// Tribündeki kamera: önündeki sıralar, bakış çizgisinin altında kalacak kadar aşağı kayar (basamak, koltuk ve kişi birlikte).
float siraY(float d){ if(d < 16.3){ float i = max((d - float(${ALT.d0}))/.8, 0.); return d < 1.2 ? .55 : float(${ALT.y0}) + .30*i + .003*i*(i-1.); } float i = clamp((d - float(${UST.d0}))/.8, 0., 23.); return float(${UST.y0}) + .43*i + .00125*i*(i-1.); }
// Bakış hattı: tribündeki kameradan p yönünde sahaya inen çizginin p'deki yüksekliği (1e4 = sınır yok)
float hat(vec2 p){ if(uGorusAc < .5) return 1e4; vec3 C = cameraPosition; float dC = planSdf(C.xz), d = planSdf(p); if(dC < -1. || d < 0.) return 1e4;
  vec2 D = p - C.xz; D += vec2(lessThan(abs(D), vec2(1e-3)))*2e-3; vec2 h = vec2(56.5, 37.2), a = (-h*sign(D) - C.xz)/D, b = (h*sign(D) - C.xz)/D; float k0 = max(a.x,a.y), k1 = min(b.x,b.y);
  if(k1 > k0) return k0 <= 1. ? 1e4 : C.y*(1. - 1./k0);
  // sahayı ıskalayan bakış: köşeye en çok yaklaştığı yerdeki tribünün başlarına iner. Kesintisiz olmalı; yoksa sıralar kameranın yanında duvar gibi dikilir
  float L = dot(D, D), m = 1e9, k = 0.; for(int i = 0; i < 4; i++){ vec2 q = vec2(i < 2 ? h.x : -h.x, (i == 0 || i == 2) ? h.y : -h.y) - C.xz; float u = abs(q.x*D.y - q.y*D.x); if(u < m){ m = u; k = dot(q, D)/L; } }
  if(k <= 1.) return C.y; float dq = planSdf(C.xz + D*k); return C.y + (min(dq < 0. ? 0. : (siraY(dq) + 1.62)*smoothstep(0., 1.5, dq), C.y) - C.y)/k; }
float cokme(vec2 p){ float y = hat(p); if(y > 9e3) return 0.; float dC = planSdf(cameraPosition.xz), d = planSdf(p);
  return max(siraY(d) + 1.62 - y, 0.) * smoothstep(-1., 2.5, dC) * (1. - smoothstep(dC - .6, dC + 1.6, d)); }
vec3 pusla(vec3 c, vec3 P){ float d = distance(P, cameraPosition) * uPusYog; return mix(uPusRenk, c, exp(-d*d)); }
// Tribünün aldığı ışık: gece karşı çatının ışığı (aşağıda güçlü, yukarı/arkaya doğru söner), gündüz güneş + gök
vec3 tribunIsigi(vec3 P, vec3 N, float ao){
  float d = planSdf(P.xz); vec3 c = vec3(0.);
  if(uGece > .5){
    vec3 L = normalize(vec3(-P.x*.85, 36. - P.y, -P.z*.85)); float nl = max(dot(N, L)*.75 + .25, 0.);
    float guc = mix(1., .34, smoothstep(2., 26., P.y)) * mix(1., .55, smoothstep(0., 14., d) * step(P.y, 11.));
    c = uIsikRenk * nl * guc * .46;
    c += vec3(.10,.15,.055) * max(-N.y*.5+.5, 0.) * exp(-max(d,0.)*.05) * .55;
    c += vec3(.050,.058,.075) * (.6 + .4*N.y);
    c += uGokRenk * (.55 + .45*N.y) * mix(1., .42, smoothstep(-6., 26., d));
    c *= ao;
  } else {
    float g = gunesGolge(P + N*.05), acik = mix(1., .42, smoothstep(-6., 26., d));
    c = uGunRenk * max(dot(N, uGunYon), 0.) * g * smoothstep(0., .6, ao);
    c += uGokRenk * (.55 + .45*N.y) * acik * ao;
    c += vec3(.20,.24,.10) * (.5 - .5*N.y) * ao * mix(1.,.4,smoothstep(0.,30.,d));
  }
  return c; }
// Gece dört yönün gölgesi tek tek soluk kalır; oranı üsle açarak oyuncuyu çime oturt
vec3 golgeAc(vec3 dogrudan, vec3 renk){ vec3 tam = vec3(0.); for(int i=0;i<4;i++) tam += uIsikYon[i].w*max(uIsikYon[i].y,0.)*vec3(1.); float o = clamp(dot(dogrudan,vec3(1.))/max(dot(renk*tam,vec3(1.)),1e-4),0.,1.05); return uGece > .5 ? dogrudan*pow(o,1.15) : dogrudan; }
bool gizli(vec3 P, vec4 G){ return G[kenar(P.xz)] > .5; }
// Çatıya yukarıdan bakan kamera: çatı kalkar, altındaki tribün görünür. Kamera çatının düzleminden geçerken düzlem ince bir çizgidir; sıçrama görünmez.
bool catiUstten(vec3 P){ vec2 n = planNorm(P.xz); return uGorusAc > .5 && cameraPosition.y > 30. && dot(vec3(n.x*.1288, 1., n.y*.1288), cameraPosition - P) > .3; }
`;

// Saha çizgileri: çözümsel uzaklık + kutu süzgeç → her uzaklıkta net, uzakta doğru incelen çizgi
const G_CIM = /* glsl */ `
uniform sampler2D uCimDoku, uGurultu; uniform float uDesen, uCimYas; uniform vec3 uCimOrt, uCimCarpan, uCimGolge;
float kapla(float d, float h, float f){ return clamp((d+h)/f+.5,0.,1.) - clamp((d-h)/f+.5,0.,1.); }
float aralik(float v, float a, float b, float f){ return clamp((v-a)/f+.5,0.,1.) * clamp((b-v)/f+.5,0.,1.); }
float cizgiler(vec2 p, vec2 dx, vec2 dy){
  vec2 a = abs(p); vec2 f = max(sqrt(dx*dx + dy*dy), vec2(.003)); const float h = .06; float c = 0.;
  c = max(c, kapla(a.x-52.44,h,f.x) * aralik(a.y,-1.,34.,f.y));
  c = max(c, kapla(a.y-33.94,h,f.y) * aralik(a.x,-1.,52.5,f.x));
  c = max(c, kapla(p.x,h,f.x) * aralik(a.y,-1.,34.,f.y));
  c = max(c, kapla(a.x-36.06,h,f.x) * aralik(a.y,-1.,20.16,f.y));
  c = max(c, kapla(a.y-20.10,h,f.y) * aralik(a.x,36.,52.5,f.x));
  c = max(c, kapla(a.x-47.06,h,f.x) * aralik(a.y,-1.,9.16,f.y));
  c = max(c, kapla(a.y-9.10,h,f.y) * aralik(a.x,47.,52.5,f.x));
  float r = length(p); vec2 n = p/max(r,1e-3); float fr = max(length(vec2(dot(dx,n),dot(dy,n))),.003);
  c = max(c, kapla(r-9.09,h,fr));
  vec2 q = vec2(a.x-41.5, p.y), s = vec2(sign(p.x),1.); r = length(q); n = q/max(r,1e-3)*s; fr = max(length(vec2(dot(dx,n),dot(dy,n))),.003);
  c = max(c, kapla(r-9.09,h,fr) * clamp((36.-a.x)/f.x+.5,0.,1.));
  float fn = max(max(f.x,f.y),.003);
  c = max(c, clamp((.115-r)/fr+.5,0.,1.)*min(1.,.05/(fn*fn)));
  c = max(c, clamp((.115-length(p))/fn+.5,0.,1.)*min(1.,.05/(fn*fn)));
  q = a - vec2(52.5,34.); r = length(q); n = q/max(r,1e-3)*sign(p); fr = max(length(vec2(dot(dx,n),dot(dy,n))),.003);
  c = max(c, kapla(r-.94,h,fr) * step(a.x,52.5) * step(a.y,34.));
  return c; }
// Biçme: her şeritte yaprak bir yöne yatık. Sonuç: yatıklık vektörü (xz) ve işareti
float bant(float v, float sinir, float w1, float w2, float f){ float a = abs(v); float g = a < sinir ? a/w1 : 6. + (a-sinir)/w2; float i = floor(g), k = fract(g); float w = a < sinir ? w1 : w2;
  float e = min(k, 1.-k)*w; float s = (mod(i,2.)*2.-1.) * (v < 0. ? -1. : 1.); return s * clamp(e/(.05+f*.5),0.,1.); }
float bantZ(float v, float f){ float g = v/5.6667; float i = floor(g), k = fract(g); return (mod(i,2.)*2.-1.) * clamp(min(k,1.-k)*5.6667/(.05+f*.5),0.,1.); }
// p: yer, V: kameradan noktaya birim yön. Dönen: çim yansıtırlığı; kirec: çizgi oranı
vec3 cimRengi(vec2 p, vec3 V, vec2 dx, vec2 dy, out float kirec, out vec2 yatik){
  float fw = max(length(dx), length(dy));
  vec4 n1 = texture2D(uGurultu, p/41.), n2 = texture2D(uGurultu, p/9.7+.37), n3 = texture2D(uGurultu, p/1.9+.11);
  vec2 pe = p + (n3.xy - .5)*.35;
  float sx = bant(pe.x, 36., 6., 5.5, fw), sz = bantZ(pe.y, fw);
  float kx = uDesen < .5 ? 1. : uDesen < 1.5 ? .72 : 0., kz = uDesen < .5 ? 0. : uDesen < 1.5 ? .62 : 0.;
  yatik = vec2(sz*kz, sx*kx);
  float bak = dot(yatik, V.xz);                       // yaprak bakıştan uzağa yatıksa parlak, bize yatıksa koyu
  float ton = .20*bak + .080*(sx*kx + sz*kz);
  vec3 koyu = vec3(.036,.088,.017), acik = vec3(.098,.186,.032);
  vec3 c = mix(koyu, acik, clamp(.5 + ton*1.25, 0., 1.));
  float buyuk = (n1.r-.5)*.8 + (n2.g-.5)*.55; c *= 1. + buyuk*.30;
  c = mix(c, c*vec3(1.42,1.06,.78), clamp((n1.b-.45)*1.2 + (n2.r-.5)*.8,0.,1.)*.5);
  c *= 1. + (n3.b-.5)*.34;
  // Alçak bakışta yaprak uçları görünür: açık ve sarımtırak
  float egik = pow(1.-abs(V.y), 3.); c *= mix(vec3(.93), vec3(1.20,1.13,1.0), egik);
  // Yıpranma: kale önü, penaltı noktası, orta nokta, yan hakem yolu
  vec2 a = abs(p); float y = 0.; vec2 q = (a - vec2(51.2,0.))/vec2(1.9,3.4); y = max(y, exp(-dot(q,q))*1.05);
  q = (a - vec2(47.2,0.))/vec2(1.2,2.8); y = max(y, exp(-dot(q,q))*.45);
  q = a - vec2(41.5,0.); y = max(y, exp(-dot(q,q)*2.6)*.9); y = max(y, exp(-dot(p,p)*1.8)*.55);
  y = max(y, exp(-pow((a.y-35.)/.45,2.))*.38*step(p.x*sign(p.y),0.));
  y = max(y, exp(-pow((a.x-54.2)/.8,2.))*.4*exp(-pow(a.y/9.,2.)));
  y = clamp(y*(.45+1.5*n3.r*n2.b*1.6) - .10, 0., 1.)*uCimYas;
  c = mix(c, vec3(.120,.098,.040)*(.7+.6*n3.g), y*.72);
  // İnce kelleşme benekleri
  float ben = smoothstep(.66,.80,n3.a*.55+n2.a*.45); c = mix(c, c*vec3(1.25,1.02,.8), ben*.35);
  kirec = cizgiler(p + (n3.rg-.5)*.012, dx, dy) * (.90 - .16*n3.b - .25*y);
  c *= uGece < .5 ? vec3(1.22,1.02,1.25) : vec3(1.50,1.19,1.42);   // fotoğraflardaki ton: 80-84°, gece projektör altında açık ve sarıya yakın
  c *= uCimCarpan; return c; }
`;

// ───────────────────────── Geometri yığıcısı ─────────────────────────
function yiginYap(THREE) {
  const kon = [], nor = [], ren = [], oz = [], uv = [], ind = [];
  const o = {
    // o.: { r:[r,g,b], tur, ao, em } köşe başına ao dizisi verilebilir; uvs köşe başına [s,h]
    dort(a, b, c, d, m, uvs) {
      const ux = b[0] - a[0], uy = b[1] - a[1], uz = b[2] - a[2], vx = d[0] - a[0], vy = d[1] - a[1], vz = d[2] - a[2];
      let nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx; const L = Math.hypot(nx, ny, nz) || 1; nx /= L; ny /= L; nz /= L;
      const i0 = kon.length / 3, ks = [a, b, c, d];
      for (let k = 0; k < 4; k++) {
        kon.push(...ks[k]); nor.push(nx, ny, nz); ren.push(m.r[0], m.r[1], m.r[2]);
        oz.push(m.tur || 0, Array.isArray(m.ao) ? m.ao[k] : m.ao ?? 1, m.em || 0);
        if (uvs) uv.push(uvs[k][0], uvs[k][1]); else uv.push(ks[k][0] + ks[k][2], ks[k][1]);
      }
      ind.push(i0, i0 + 1, i0 + 2, i0, i0 + 2, i0 + 3);
    },
    // İki nokta arası dikdörtgen kesitli çubuk
    cubuk(a, b, w, h, m, kapak) {
      let dx = b[0] - a[0], dy = b[1] - a[1], dz = b[2] - a[2]; const L = Math.hypot(dx, dy, dz) || 1; dx /= L; dy /= L; dz /= L;
      let sx = -dz, sy = 0, sz = dx; let l = Math.hypot(sx, sz); if (l < 1e-3) { sx = 1; sz = 0; l = 1; } sx /= l; sz /= l;
      const ux = sy * dz - sz * dy, uy = sz * dx - sx * dz, uz = sx * dy - sy * dx; w /= 2; h /= 2;
      const K = (p, i, j) => [p[0] + sx * w * i + ux * h * j, p[1] + sy * w * i + uy * h * j, p[2] + sz * w * i + uz * h * j];
      const c = [[-1, -1], [1, -1], [1, 1], [-1, 1]];
      for (let k = 0; k < 4; k++) { const [i, j] = c[k], [i2, j2] = c[(k + 1) % 4]; o.dort(K(a, i, j), K(b, i, j), K(b, i2, j2), K(a, i2, j2), m, [[0, 0], [L, 0], [L, w * 2], [0, w * 2]]); }
      if (kapak) { o.dort(...c.map(([i, j]) => K(a, i, j)), m); o.dort(...c.map(([i, j]) => K(b, i, j)), m); }
    },
    // Yerel eksenli kutu: merkez (x,y,z), yön (tx,tz) boyunca en, dik derinlik
    kutu(x, y, z, tx, tz, en, boy, der, m) {
      const nx = -tz, nz = tx, P = (i, j, k) => [x + tx * en / 2 * i + nx * der / 2 * k, y + boy / 2 * j, z + tz * en / 2 * i + nz * der / 2 * k];
      const U = (g, h) => [[0, 0], [g, 0], [g, h], [0, h]];
      o.dort(P(-1, -1, -1), P(1, -1, -1), P(1, 1, -1), P(-1, 1, -1), m, U(en, boy)); o.dort(P(-1, -1, 1), P(1, -1, 1), P(1, 1, 1), P(-1, 1, 1), m, U(en, boy));
      o.dort(P(-1, -1, -1), P(-1, -1, 1), P(-1, 1, 1), P(-1, 1, -1), m, U(der, boy)); o.dort(P(1, -1, -1), P(1, -1, 1), P(1, 1, 1), P(1, 1, -1), m, U(der, boy));
      o.dort(P(-1, 1, -1), P(1, 1, -1), P(1, 1, 1), P(-1, 1, 1), m, U(en, der)); o.dort(P(-1, -1, -1), P(1, -1, -1), P(1, -1, 1), P(-1, -1, 1), m, U(en, der));
    },
    // Profili (d,y noktaları) çanak boyunca süpür. bol(p): o parçanın f bölme listesi; atla(p, fOrta, k): o dilimi çizme
    supur(profil, m, bol, atla) {
      for (let p = 0; p < 8; p++) {
        const F = bol ? bol(p) : Array.from({ length: (p % 2 ? 20 : p % 4 ? 30 : 18) + 1 }, (_, i, ) => i / (p % 2 ? 20 : p % 4 ? 30 : 18));
        for (let i = 0; i < F.length - 1; i++) for (let k = 0; k < profil.length - 1; k++) {
          if (atla && atla(p, (F[i] + F[i + 1]) / 2, k)) continue;
          const [d0, y0, a0 = 1] = profil[k], [d1, y1, a1 = 1] = profil[k + 1];
          const A = plan(p, F[i], d0), B = plan(p, F[i + 1], d0), C = plan(p, F[i + 1], d1), D = plan(p, F[i], d1);
          const s0 = planS(p, F[i], 10), s1 = planS(p, F[i + 1], 10), h0 = d0 + y0, h1 = d1 + y1, ao = m.ao ?? 1;
          o.dort([A[0], y0, A[1]], [B[0], y0, B[1]], [C[0], y1, C[1]], [D[0], y1, D[1]], { ...m, ao: [a0 * ao, a0 * ao, a1 * ao, a1 * ao] }, [[s0, h0], [s1, h0], [s1, h1], [s0, h1]]);
        }
      }
    },
    bitir() {
      const g = new THREE.BufferGeometry();
      g.setAttribute("position", new THREE.BufferAttribute(new Float32Array(kon), 3)); g.setAttribute("normal", new THREE.BufferAttribute(new Float32Array(nor), 3));
      g.setAttribute("aRenk", new THREE.BufferAttribute(new Float32Array(ren), 3)); g.setAttribute("aOz", new THREE.BufferAttribute(new Float32Array(oz), 3)); g.setAttribute("aUv", new THREE.BufferAttribute(new Float32Array(uv), 2));
      g.setIndex(ind); return g;
    },
  };
  return o;
}

// ───────────────────────── Seyirci atlası (yer tutucu) ─────────────────────────
// 2048×2048, 16 kişi × 4 duruş (üst satır 0: oturan, 1 ayakta, 2 kollar havada, 3 alkış); üst yarı önden, alt yarı arkadan. 128 px = 1 m; taban hücrenin alt ortası.
// Basit 3B insanlar bir kez, düz izdüşümle ve önden yumuşak ışıkla çizilir. Dönen iki doku ön çarpımlı alfalıdır.
function seyirciAtlasiKur(THREE, renderer, tohum) {
  const ras = uretec(tohum), sahne = new THREE.Scene(), atik = [];
  const kap = new THREE.CapsuleGeometry(1, 1, 5, 12), kure = new THREE.SphereGeometry(1, 18, 14); atik.push(kap, kure);
  // Gövde: bel, göğüs, omuz kesiti; z'de yassı
  const govdeGeo = (bel, gog, omuz) => { const g = new THREE.LatheGeometry([[0, -.02], [bel * 1.02, 0], [bel, .10], [gog * .97, .28], [gog, .40], [omuz, .48], [omuz * .80, .535], [omuz * .42, .575], [.055, .60], [0, .61]].map(([x, y]) => new THREE.Vector2(x, y)), 24); atik.push(g); return g; };
  const paylas = { uMaske: { value: 0 } };
  const malz = (renk, tur, kiv = 1) => { const c = new THREE.Color(renk); const m = new THREE.ShaderMaterial({ uniforms: { ...paylas, uR: { value: c }, uT: { value: tur }, uK: { value: kiv }, uF: { value: ras() * 50 } },
    vertexShader: `varying vec3 vN, vP; void main(){ vN = normalize(normalMatrix*normal); vec4 w = modelMatrix*vec4(position,1.); vP = w.xyz; gl_Position = projectionMatrix*viewMatrix*w; }`,
    fragmentShader: `varying vec3 vN, vP; uniform vec3 uR; uniform float uT, uK, uF, uMaske;
      float k2(vec3 p){ p = fract(p*.3183099+.1); p *= 17.; return fract(p.x*p.y*p.z*(p.x+p.y+p.z)); }
      float g3(vec3 x){ vec3 i=floor(x),f=fract(x); f=f*f*(3.-2.*f); return mix(mix(mix(k2(i),k2(i+vec3(1,0,0)),f.x),mix(k2(i+vec3(0,1,0)),k2(i+vec3(1,1,0)),f.x),f.y),mix(mix(k2(i+vec3(0,0,1)),k2(i+vec3(1,0,1)),f.x),mix(k2(i+vec3(0,1,1)),k2(i+vec3(1,1,1)),f.x),f.y),f.z); }
      void main(){ if(uMaske > .5){ gl_FragColor = vec4(uT > .5 && uT < 1.5 ? 1. : 0., uT > 1.5 ? 1. : 0., 0., 1.); return; }
        vec3 N = normalize(vN); vec3 q = vP*vec3(13.,5.,13.) + uF; float a = g3(q), bx = g3(q+vec3(.35,0,0)), by = g3(q+vec3(0,.35,0)); N = normalize(N + vec3(a-bx, a-by, 0.)*.42*uK);
        vec3 L = normalize(vec3(-.42,.80,.52)); float d = max(dot(N,L)*.72+.28,0.); float kenar = pow(1.-max(N.z,0.),2.5);
        float gok = .5+.5*N.y; vec3 c = uR*(d*d*1.05 + .26*gok + .05) ; c *= 1.-.45*kenar; c *= 1.+(a-.5)*.08*uK; float s = pow(max(dot(N,normalize(L+vec3(0,0,1))),0.), 24.)*.06; gl_FragColor = vec4(c + s, 1.); }` }); atik.push(m); return m; };
  const YON = new THREE.Vector3(0, 1, 0), A = new THREE.Vector3(), B = new THREE.Vector3();
  const TEN = ["#d9a582", "#c98f68", "#b57a54", "#e2b493", "#9a643f", "#6d4329", "#d19b77", "#4a2e1f"], SAC = ["#15100d", "#241812", "#33221a", "#0d0c0c", "#4a311c", "#7a5c36", "#6b6866", "#1c1411"], PAN = ["#8c8c8c", "#a8a8a8", "#9a9a9a", "#7c7c7c"];
  for (let s = 0; s < 16; s++) {
    const kadin = ras() < .36, sapka = ras() < .24, atki = ras() < .36, sakal = !kadin && ras() < .45, kisa = ras() < .4, kapson = ras() < .3, en = karis(.92, 1.13, ras()) * (kadin ? .88 : 1), olc = karis(.95, 1.05, ras()) * (kadin ? .95 : 1);
    const mTen = malz(TEN[Math.floor(ras() * 8)], 0, .15), mSac = malz(SAC[Math.floor(ras() * 8)], 0, 1.4), mPan = malz(PAN[Math.floor(ras() * 4)], 2, 1.1), mTis = malz("#c4c4c4", 1, 1.25), mTis2 = malz("#8f8f8f", 1, 1.25), mAk = malz("#262626", 0, .3), mGoz = malz("#0a0807", 0, 0), mAtki = malz("#efefef", 1, 1.8), mDudak = malz("#7a3f33", 0, 0);
    const gG = govdeGeo(.155 * en, .185 * en, .205 * en);
    for (let d = 0; d < 4; d++) {
      const kok = new THREE.Group(); kok.position.set(s + .5, (3 - d) * 2 + .012, 0); kok.scale.setScalar(olc); sahne.add(kok);
      const ek = (g, m, p, o, r = [0, 0, 0]) => { const q = new THREE.Mesh(g, m); q.position.set(...p); q.scale.set(...o); q.rotation.set(...r); kok.add(q); return q; };
      const uzuv = (a, b, w, m, w2 = w) => { A.set(...a); B.set(...b); const L = A.distanceTo(B), q = new THREE.Mesh(kap, m); q.position.copy(A).add(B).multiplyScalar(.5); q.scale.set((w + w2) / 2, L / 1.0 * .5 + 0, (w + w2) / 2); q.quaternion.setFromUnitVectors(YON, B.clone().sub(A).normalize()); q.scale.y = (L + w) / 3; kok.add(q); ek(kure, m, a, [w, w, w]); ek(kure, m, b, [w2, w2, w2]); return q; };
      const otur = d === 0, kalca = otur ? .50 : .93, omuz = kalca + .50, eg = (ras() - .5) * .10, bas = kalca + .75;
      const kay = (y) => eg * (y - kalca);
      for (const k of [-1, 1]) {
        if (otur) { const dz = karis(.13, .20, ras()); uzuv([k * .09, kalca + .02, .05], [k * dz, .50, .48], .078, mPan, .062); uzuv([k * dz, .47, .48], [k * (dz - .01), .09, .42], .058, mPan, .045); ek(kure, mAk, [k * dz, .045, .50], [.048, .045, .11]); }
        else { const a = karis(.07, .13, ras()); uzuv([k * .085, kalca, 0], [k * (a + .01), .50, .03], .082, mPan, .062); uzuv([k * (a + .01), .50, .03], [k * a, .10, -.01], .060, mPan, .046); ek(kure, mAk, [k * a, .045, .05], [.05, .045, .12]); }
      }
      ek(gG, mTis, [0, kalca - .01, 0], [1, 1, .66], [0, 0, -eg]);
      if (kapson) ek(kure, mTis2, [kay(omuz + .08), omuz + .09, -.05], [.125, .075, .10]);
      const kolM = kisa ? mTen : mTis, OM = (k) => [k * .185 * en + kay(omuz), omuz - .035, 0];
      const kol = (k, dir, el) => { uzuv(OM(k), dir, .058, mTis, .049); uzuv(dir, el, kisa ? .038 : .045, kolM, kisa ? .030 : .030); ek(kure, mTen, [el[0], el[1], el[2] + .035], [.042, .046, .040]); };
      if (otur) { const a = ras(); if (a < .55) { kol(-1, [-.27 * en, kalca + .22, .10], [-.06, kalca + .10, .36]); kol(1, [.27 * en, kalca + .22, .10], [.07, kalca + .11, .36]); } else if (a < .8) { kol(-1, [-.26 * en, kalca + .24, .14], [.10, kalca + .27, .22]); kol(1, [.26 * en, kalca + .23, .14], [-.10, kalca + .23, .22]); } else { kol(-1, [-.27 * en, kalca + .22, .10], [-.13, kalca + .06, .40]); kol(1, [.24 * en, kalca + .22, .20], [.06, kalca + .62, .16]); } }
      if (d === 1) { const a = ras(); if (a < .45) { kol(-1, [-.26 * en, omuz - .30, .02], [-.24 * en, omuz - .56, .08]); kol(1, [.26 * en, omuz - .30, .02], [.25 * en, omuz - .56, .08]); } else if (a < .75) { kol(-1, [-.26 * en, omuz - .27, .10], [.10, omuz - .25, .20]); kol(1, [.26 * en, omuz - .27, .10], [-.10, omuz - .29, .20]); } else { kol(-1, [-.25 * en, omuz - .29, .02], [-.12, omuz - .50, .14]); kol(1, [.29 * en, omuz - .18, .16], [.18, omuz + .12, .24]); } }
      if (d === 2) { const a = (ras() - .5) * .10, b = (ras() - .5) * .10; kol(-1, [-.29 * en, omuz + .20, .06], [-.25 + a, omuz + .47, .06]); kol(1, [.29 * en, omuz + .20, .06], [.25 + b, omuz + .47, .06]); }
      if (d === 3) { kol(-1, [-.29 * en, omuz - .20, .14], [-.028, omuz - .02, .30]); kol(1, [.29 * en, omuz - .20, .14], [.030, omuz - .01, .30]); }
      const bx = kay(bas) + (ras() - .5) * .02, dn = (ras() - .5) * .5;
      uzuv([kay(omuz + .05), omuz + .05, 0], [bx, bas - .08, .01], .054, mTen); const kf = new THREE.Group(); kf.position.set(bx, bas, .01); kf.rotation.set(.05, dn, 0); kok.add(kf);
      const ekb = (g, m, p, o) => { const q = new THREE.Mesh(g, m); q.position.set(...p); q.scale.set(...o); kf.add(q); };
      ekb(kure, mTen, [0, 0, 0], [.076, .108, .09]); ekb(kure, mTen, [0, -.055, .02], [.055, .058, .062]); ekb(kure, mTen, [0, -.012, .092], [.012, .022, .014]);
      if (kadin) { ekb(kure, mSac, [0, .022, -.022], [.094, .112, .092]); ekb(kure, mSac, [0, -.09, -.055], [.088, .13, .05]); } else ekb(kure, mSac, [0, .032, -.018], [.084, .092, .090]);
      if (!kadin || ras() < .5) ekb(kure, mSac, [0, .075, .030], [.066, .038, .055]);
      for (const k of [-1, 1]) { ekb(kure, mGoz, [k * .029, .008, .083], [.0125, .008, .006]); ekb(kure, mSac, [k * .030, .026, .082], [.018, .0045, .007]); ekb(kure, mTen, [k * .078, -.005, -.005], [.012, .024, .016]); }
      if (d >= 2) ekb(kure, mGoz, [0, -.058, .074], [.020, .020, .010]); else ekb(kure, mDudak, [0, -.052, .080], [.022, .0055, .006]);
      if (sakal) ekb(kure, mSac, [0, -.066, .018], [.061, .052, .060]);
      if (sapka) { ekb(kure, mTis2, [0, .058, -.005], [.090, .068, .098]); ekb(kure, mTis2, [0, .040, .09], [.062, .010, .055]); }
      if (atki) { ek(kure, mAtki, [kay(omuz + .07), omuz + .075, .012], [.115, .052, .100]); uzuv([.05 + kay(omuz), omuz + .04, .125], [.07, omuz - .28, .150], .040, mAtki); }
    }
  }
  const eskiH = renderer.getRenderTarget(), eskiC = new THREE.Color(), eskiA = renderer.getClearAlpha(); renderer.getClearColor(eskiC); renderer.setClearColor(0, 0);
  const kam = new THREE.OrthographicCamera(0, 16, 8, 0, .1, 10); kam.position.z = 5; kam.updateMatrixWorld();
  // Arkadan: aynı kişiler kendi sütununda kalsın diye x ekseni aynalanır (ön yüz yönü ters döner, malzemeler çift yüzlü)
  const ark = new THREE.OrthographicCamera(16, 0, 8, 0, .1, 10); ark.position.z = -5; ark.rotation.y = Math.PI; ark.left = -16; ark.right = 0; ark.updateProjectionMatrix(); ark.updateMatrixWorld();
  const arkaCiz = () => { sahne.children.forEach((k, i) => { k.userData.x = k.position.x; k.position.x = 16 - k.position.x; }); ark.position.x = 0; renderer.render(sahne, ark); sahne.children.forEach((k) => { k.position.x = k.userData.x; }); };
  const sonuc = [0, 1].map((mk) => { const rt = new THREE.WebGLRenderTarget(2048, 2048, { type: THREE.HalfFloatType, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter, anisotropy: 4, samples: 4 }); paylas.uMaske.value = mk; const oto = renderer.autoClear; renderer.autoClear = false; renderer.setRenderTarget(rt); renderer.clear(); rt.viewport.set(0, 0, 2048, 1024); renderer.setRenderTarget(rt); arkaCiz(); rt.viewport.set(0, 1024, 2048, 1024); renderer.setRenderTarget(rt); renderer.render(sahne, kam); rt.viewport.set(0, 0, 2048, 2048); renderer.autoClear = oto; return rt; });
  renderer.setRenderTarget(eskiH); renderer.setClearColor(eskiC, eskiA); atik.forEach((x) => x.dispose()); return sonuc;
}

// ───────────────────────── Ana kurulum ─────────────────────────
export async function stadyumKur({ THREE, renderer, scene, secenek = {}, varlik = {} }) {
  const S = { isik: "gece", gunes: { azimut: 220, yukseklik: 38 }, takimlar: {}, seyirci: {}, pano: ["FUTBOL TAKTİK MASASI"], cim: {}, gizle: [], kalite: "yuksek", tohum: 7, gorusAc: true, file: "altigen", islak: null, bayrakUzak: 6, bulut: 0, alaca: 0, yagmur: 0, yagmurHazir: false, ...secenek };
  S.gunes = { azimut: 220, yukseklik: 38, ...secenek.gunes }; S.seyirci = { doluluk: .93, deplasman: "kuzeydogu", ...secenek.seyirci }; S.cim = { desen: "serit", yipranma: 1, ...secenek.cim };
  const TA = { renk: "#c8102e", renk2: "#ffffff", ...S.takimlar.a }, TB = { renk: "#1d4fa8", renk2: "#ffffff", ...S.takimlar.b };
  const gece = S.isik !== "gunduz", K = { yuksek: 2, orta: 1, dusuk: 0 }[S.kalite] ?? 2;
  const ras = uretec(S.tohum), kok = new THREE.Group(); kok.name = "stadyum"; scene.add(kok);
  const cop = []; const sakla = (x) => (cop.push(x), x);
  const lin = (h) => { const c = new THREE.Color(h); return [c.r, c.g, c.b]; };

  // Ortak değişkenler: tek nesne, bütün malzemeler paylaşır
  const az = S.gunes.azimut * Math.PI / 180, yu = Math.max(8, S.gunes.yukseklik) * Math.PI / 180;
  // Hava. bulut (0…1): gündüz güneş dağılır, ışık tepeden ve yumuşak gelir; gece bulutlar görünür. alaca (0…1): projektörler yanarken göğün kalan ışığı
  // (0 = gece, .5 = güneş ufukta, 1 = güneş 12° yukarıda). yagmur (0…1): damlalar + ıslak zemin.
  const bulut = sik(S.bulut || 0, 0, 1), alaca = gece ? sik(S.alaca || 0, 0, 1) : 0, yagmur = sik(S.yagmur || 0, 0, 1), alacaL = alaca > .001 ? .015 * Math.exp(4.05 * alaca) : 0;
  // gündüz ışığının buluta bağlı değerleri: kurulumda ve yagmurAyarla'da (yağmurla bulut da gelir) aynı
  const gun01 = sik((S.gunes.yukseklik - 8) / 40, 0, 1), gunduzIsik = (b, ys = 0) => { const kr = karis(1, .66, ys), kis = (a) => a.map((q) => q * kr); /* yağmurda gün kararır */ return { yon: new THREE.Vector3(Math.cos(az) * Math.cos(yu), Math.sin(yu), Math.sin(az) * Math.cos(yu)).lerp(new THREE.Vector3(.16, 1, .10), b * .985).normalize(),
    gun: kis([karis(3.7, 1.42, b), karis(karis(2.7, 3.35, gun01), 1.45, b), karis(karis(1.5, 2.6, gun01), 1.50, b)]), gok: kis([karis(.62, .98, b), karis(.74, 1.03, b), karis(.92, 1.10, b)]), pus: kis([karis(.50, .60, b), karis(.58, .63, b), karis(.68, .67, b)]), titreme: karis(.0045, .30, b * b), yumusak: karis(1.4, 7, b), ortam: karis(2.25, 3.3, b) * kr }; };                    // ortam: iki gündüz fotoğrafında formaların parlaklığına göre ölçüldü
  const GI = gunduzIsik(gece ? 0 : bulut, yagmur), gunYon = GI.yon;
  const batYon = new THREE.Vector2(Math.cos(az), Math.sin(az)), gokTon = [0, 1, 2].map((i) => karis(karis([.34, .52, 1.0][i], [.62, .74, .92][i], sik(alaca * 1.6 - .5, 0, 1)), [.82, .87, .95][i], bulut * .75));
  const V3 = (x, y, z) => ({ value: new THREE.Vector3(x, y, z) });
  const O = {
    uGece: { value: gece ? 1 : 0 }, uZaman: { value: 0 }, uPusYog: { value: gece ? 1 / 420 : 1 / 620 }, uGorusAc: { value: S.gorusAc === false ? 0 : 1 },
    uGolgeKay: { value: new THREE.Vector2(...(S.gunes.golgeKay || [0, 0])) }, // çatı gölgesini fotoğraftaki çizgiye kaydırır (m)
    uGunYon: { value: gunYon }, uGunRenk: V3(...GI.gun), uGokRenk: gece ? V3(...gokTon.map((q) => q * alacaL * 1.15)) : V3(...GI.gok),
    uBulut: { value: bulut }, uAlaca: { value: alaca }, uAlacaL: { value: alacaL }, uBatYon: { value: batYon },
    uPusRenk: gece ? V3(...[.030, .037, .050].map((q, i) => q + gokTon[i] * alacaL * .55)) : V3(...GI.pus), uIsikRenk: V3(1.0, 1.03, 1.08),
    uGizleT: { value: new THREE.Vector4() }, uGizleU: { value: new THREE.Vector4() }, uGizleC: { value: new THREE.Vector4() },
    uIsikYon: { value: [0, 1, 2, 3].map(() => new THREE.Vector4()) },
    uCoskuA: { value: 0 }, uCoskuB: { value: 0 }, uLamba: { value: 1 }, uOrtam: { value: 0 }, uPiksel: { value: .001 }, uIslak: { value: sik(S.islak ?? Math.max(gece ? .3 : 0, yagmur * .95), 0, 1) }, uBayrakUzak: { value: Math.max(.01, S.bayrakUzak) },
  };
  const YAN = ["+x", "-x", "+z", "-z"], E = ["x", "y", "z", "w"];
  function gizleAyarla(liste) {
    for (const u of [O.uGizleT, O.uGizleU, O.uGizleC]) u.value.set(0, 0, 0, 0);
    for (const g of liste) YAN.forEach((y, i) => {
      if (g === "tribun" + y || g === "tribun") { O.uGizleT.value[E[i]] = 1; O.uGizleU.value[E[i]] = 1; }
      if (g === "ust" + y || g === "ust") O.uGizleU.value[E[i]] = 1;
      if (g === "cati" + y || g === "cati") O.uGizleC.value[E[i]] = 1;
    });
  }
  gizleAyarla(S.gizle);
  const gizle = (ad) => S.gizle.includes(ad);

  // ── Gürültü dokusu: 512² tekrarlanabilir, 4 bağımsız kanal ──
  const gurultu = sakla((() => {
    const N = 512, v = new Uint8Array(N * N * 4), r = uretec(S.tohum * 101 + 5);
    for (let k = 0; k < 4; k++) {
      const top = new Float32Array(N * N); let agT = 0;
      for (let o = 0, per = 4 + k; o < 6; o++, per *= 2) {
        const ag = Math.pow(.56, o); agT += ag; const kar = new Float32Array(per * per).map(() => r());
        const ix = new Int32Array(N), ix1 = new Int32Array(N), fx = new Float32Array(N); for (let i = 0; i < N; i++) { const u = i / N * per, a = Math.floor(u); ix[i] = a % per; ix1[i] = (a + 1) % per; const f = u - a; fx[i] = f * f * (3 - 2 * f); }
        for (let y = 0; y < N; y++) { const a = ix[y] * per, b = ix1[y] * per, fy = fx[y]; for (let x = 0; x < N; x++) { const f = fx[x], p = kar[a + ix[x]], q = kar[a + ix1[x]], s = kar[b + ix[x]], t = kar[b + ix1[x]]; const u = p + (q - p) * f, w = s + (t - s) * f; top[y * N + x] += (u + (w - u) * fy) * ag; } }
      }
      for (let i = 0; i < N * N; i++) v[i * 4 + k] = sik((top[i] / agT - .5) * 1.9 + .5, 0, 1) * 255;
    }
    const d = new THREE.DataTexture(v, N, N, THREE.RGBAFormat); d.wrapS = d.wrapT = THREE.RepeatWrapping; d.minFilter = THREE.LinearMipmapLinearFilter; d.magFilter = THREE.LinearFilter; d.generateMipmaps = true; d.anisotropy = 4; d.needsUpdate = true; return d;
  })());

  // ── Çim dokusu: gerçek yaprakların tepeden görüntüsü (GPU'da bir kez çizilir) ──
  const CIM_KARO = 1.5;
  const cimDokusu = sakla(new THREE.WebGLRenderTarget(K > 1 ? 2048 : 1024, K > 1 ? 2048 : 1024, { generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter, wrapS: THREE.RepeatWrapping, wrapT: THREE.RepeatWrapping, anisotropy: Math.min(16, renderer.capabilities.getMaxAnisotropy()), depthBuffer: true, samples: 4 }));
  (() => {
    const n = 26000, r = uretec(S.tohum + 31), kon = [], ren = [], ind = [];
    for (let i = 0; i < n; i++) {
      const x = r() * CIM_KARO, z = r() * CIM_KARO, a = r() * 6.2832, boy = karis(.022, .050, r()), w = karis(.0016, .0031, r()), h = r(), par = karis(.42, 1, Math.pow(r(), .8)) * (r() < .04 ? 1.35 : 1), ton = r(), kivrim = (r() - .5) * .9;
      const dx = Math.cos(a), dz = Math.sin(a), ex = Math.cos(a + kivrim), ez = Math.sin(a + kivrim), mx = x + dx * boy * .55, mz = z + dz * boy * .55, tx = mx + ex * boy * .45, tz = mz + ez * boy * .45, i0 = kon.length / 3;
      kon.push(x - dz * w * .5, z + dx * w * .5, h * .5, x + dz * w * .5, z - dx * w * .5, h * .5, mx - dz * w * .5, mz + dx * w * .5, h * .5 + .3, mx + dz * w * .5, mz - dx * w * .5, h * .5 + .3, tx, tz, h * .5 + .45);
      const p0 = par * .42, p1 = par * .85; ren.push(p0, ton, 0, p0 * .8, ton, 0, p1, ton, .5, p1 * .82, ton, .5, par, ton, 1);
      ind.push(i0, i0 + 1, i0 + 2, i0 + 1, i0 + 3, i0 + 2, i0 + 2, i0 + 3, i0 + 4);
    }
    const g = new THREE.InstancedBufferGeometry(); g.setAttribute("position", new THREE.BufferAttribute(new Float32Array(kon), 3)); g.setAttribute("aR", new THREE.BufferAttribute(new Float32Array(ren), 3)); g.setIndex(ind);
    const kay = []; for (let i = -1; i < 2; i++) for (let j = -1; j < 2; j++) kay.push(i, j); g.setAttribute("aK", new THREE.InstancedBufferAttribute(new Float32Array(kay), 2)); g.instanceCount = 9;
    const m = new THREE.ShaderMaterial({ side: THREE.DoubleSide, vertexShader: `attribute vec3 aR; attribute vec2 aK; varying vec3 vR; void main(){ vR = aR; vec2 p = position.xy/${CIM_KARO.toFixed(2)} + aK; gl_Position = vec4(p*2.-1., 1. - position.z*1.6, 1.); }`, fragmentShader: `varying vec3 vR; void main(){ gl_FragColor = vec4(vR.x*.72, vR.y, vR.z, 1.); }` });
    const o = new THREE.Mesh(g, m); o.frustumCulled = false; const sc = new THREE.Scene(); sc.add(o);
    const eski = renderer.getRenderTarget(), er = new THREE.Color(), ea = renderer.getClearAlpha(); renderer.getClearColor(er);
    renderer.setRenderTarget(cimDokusu); renderer.setClearColor(new THREE.Color(.13, .5, 0), 1); renderer.clear(); renderer.render(sc, new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1));
    renderer.setRenderTarget(eski); renderer.setClearColor(er, ea); g.dispose(); m.dispose();
  })();
  const CIM_U = { uCimDoku: { value: cimDokusu.texture }, uGurultu: { value: gurultu }, uDesen: { value: { serit: 0, dama: 1, duz: 2 }[S.cim.desen] ?? 0 }, uCimYas: { value: S.cim.yipranma }, uCimCarpan: V3(...(S.cim.carpan || [1, 1, 1])), uCimGolge: V3(...(S.cim.golge || [1, 1, 1])), uCimOrt: gece ? V3(...[.30, .33, .36].map((q, i) => q + O.uGokRenk.value.getComponent(i) * [1.45, 1.32, 1.05][i])) : V3(karis(.95, 1.28, bulut), karis(1.0, 1.28, bulut), karis(1.0, 1.10, bulut)) };

  // ── Pano yazıları ──
  const yazi = S.yaziTipi || `"Bahnschrift", "Segoe UI Black", "Arial Black", "Arial Narrow", Impact, sans-serif`;
  // Her satır tek yazı (iki kez). Saha kenarında 29 m'lik bölümler sırayla değişir; üst şeritte bütün çevre aynı yazıyı gösterir.
  const PANO_N = sik(S.pano.length, 1, 8), PANO_SAT = 128, PANO_W = 4096, PANO_HAM = PANO_W / PANO_SAT * PANO_Y;
  // Bir turun metre uzunluğu: çevre tam kat olsun ki şerit başladığı yerde dikişsiz kapansın
  const panoCevre = planS(8, 0, PANO_D), PANO_TUR = Math.round(panoCevre / PANO_HAM), PANO_BOY = panoCevre / PANO_TUR;
  const panoDoku = sakla((() => {
    const h = PANO_SAT, c = document.createElement("canvas"); c.width = PANO_W; c.height = h * PANO_N; const x = c.getContext("2d");
    const tak = [["#05070d", "#ffd21f", "#ffffff"], ["#0b2a6b", "#ffffff", "#7fd0ff"], ["#0d5c3a", "#eafff2", "#ffd21f"], ["#101114", "#ffffff", "#ff4d3d"], ["#5b0f1b", "#ffffff", "#ffd21f"]];
    for (let s = 0; s < PANO_N; s++) for (let i = 0; i < 2; i++) {
      const [zemin, on, vurgu] = tak[s % tak.length], w = PANO_W / 2, x0 = i * w, y0 = s * h, egik = (a, en, al) => { x.globalAlpha = al; x.beginPath(); x.moveTo(x0 + a + 36, y0); x.lineTo(x0 + a + en + 36, y0); x.lineTo(x0 + a + en, y0 + h); x.lineTo(x0 + a, y0 + h); x.fill(); x.globalAlpha = 1; };
      x.save(); x.beginPath(); x.rect(x0, y0, w, h); x.clip(); x.fillStyle = zemin; x.fillRect(x0, y0, w, h);
      x.fillStyle = vurgu; for (const [a, en, al] of [[w * .5 - 960, 26, .16], [w * .5 - 910, 40, .32], [w * .5 - 846, 58, .85], [w * .5 + 752, 58, .85], [w * .5 + 834, 40, .32], [w * .5 + 898, 26, .16]]) egik(a, en, al);
      const yz = S.pano[s] || ""; let b = 104; x.textBaseline = "middle"; x.textAlign = "center"; do { x.font = `900 ${b}px ${yazi}`; b -= 2; } while (x.measureText(yz).width > 1500 && b > 20);
      x.fillStyle = on; x.fillText(yz, x0 + w / 2, y0 + h * .54); x.restore();
    }
    const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.wrapS = THREE.RepeatWrapping; t.wrapT = THREE.ClampToEdgeWrapping; t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter; t.anisotropy = 8; return t;
  })());
  const PANO_U = { uPano: { value: panoDoku }, uPanoGuc: { value: gece ? 1.55 : 1.75 } };
  // s metre, v 0..1 → pano rengi. Yazılar her 9 saniyede bir yukarı kayarak değişir. ust = 1: üst kat şeridi (tek yazı, sırası kaydırılmış)
  const G_PANO = /* glsl */ `uniform sampler2D uPano; uniform float uPanoGuc;
    vec2 panoUv(float s, float v, float ust, float pay){ float tur = uZaman/9. + 3. + ust*.5, i = floor(tur), k = smoothstep(0.,.07,fract(tur)), u = (s - uZaman*.9)/${PANO_BOY.toFixed(6)};
      float bol = ust > .5 ? ${(PANO_N >> 1).toFixed(1)} : mod(floor(u), ${PANO_TUR.toFixed(1)}); float vk = v + k; float sira = mod(bol + i - 1. + step(1., vk), ${PANO_N.toFixed(1)}); vk = clamp(fract(vk), pay, 1. - pay);
      return vec2(u, 1. - (sira + 1. - vk)/${PANO_N.toFixed(1)}); }
    vec3 panoRengi(float s, float v, float lod){ return textureLod(uPano, panoUv(s, clamp(v,.03,.97), 0., .02), min(lod, 5.5)).rgb; }
    vec3 panoDoku(float s, float v, float ust){ float u = s/${PANO_BOY.toFixed(6)}; vec2 q = panoUv(s, v, ust, .01); if(ust > .5 && mod(floor(q.x*2.), 2.) > .5) q.x = .004; /* üst şeritte her ikinci bölüm düz renk */ return textureGrad(uPano, q, vec2(dFdx(u), dFdx(v)/${PANO_N.toFixed(1)}), vec2(dFdy(u), dFdy(v)/${PANO_N.toFixed(1)})).rgb; }`;

  // ── Işıklar ──
  const isiklar = [], golge = { x: 38, z: 0, r: 45, elle: false };
  const isikEkle = (yon, guc, renk, boyut, titreme, yumusak) => {
    const L = new THREE.DirectionalLight(renk, guc); L.castShadow = true; L.shadow.mapSize.set(boyut, boyut); L.shadow.camera.near = 1; L.shadow.camera.far = 260; L.shadow.normalBias = .03; L.shadow.bias = -.0004; L.shadow.radius = yumusak;
    L.userData.yon = yon.clone().normalize(); L.userData.titreme = titreme; L.target.position.set(0, 0, 0); kok.add(L, L.target); isiklar.push(L); return L;
  };
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFShadowMap;
  if (gece) {
    const b = [1024, 2048, 2048][K];
    isikEkle(new THREE.Vector3(-.62, .70, .74), 2.95, 0xf4f8ff, b, .030, 2.4); isikEkle(new THREE.Vector3(.72, .72, .60), 2.0, 0xf6f9ff, b, .030, 2.4);
    isikEkle(new THREE.Vector3(-.74, .72, -.60), 1.75, 0xf2f7ff, b, .030, 2.4); isikEkle(new THREE.Vector3(.58, .70, -.76), 2.45, 0xf5f9ff, b, .030, 2.4);
    isiklar.forEach((L, i) => O.uIsikYon.value[i].set(L.userData.yon.x, L.userData.yon.y, L.userData.yon.z, L.intensity / Math.PI));
  } else {
    const L = isikEkle(gunYon, 1, 0xffffff, [2048, 4096, 4096][K], GI.titreme, GI.yumusak); const g = O.uGunRenk.value, m = Math.max(g.x, g.y, g.z); L.color.setRGB(g.x / m, g.y / m, g.z / m); L.intensity = m * Math.PI;
    O.uIsikYon.value[0].set(gunYon.x, gunYon.y, gunYon.z, m);
  }
  function golgeKur() {
    for (const L of isiklar) {
      const y = L.userData.yon, r = golge.r, kam = L.shadow.camera; kam.left = -r; kam.right = r; kam.top = r; kam.bottom = -r; kam.updateProjectionMatrix();
      // Hedefi doku adımına oturt: odak kayarken gölge kenarı titremesin
      const sag = new THREE.Vector3(0, 1, 0).cross(y).normalize(), ust = y.clone().cross(sag), adim = 2 * r / L.shadow.mapSize.x, p = new THREE.Vector3(golge.x, 0, golge.z);
      const a = p.dot(sag), b = p.dot(ust); p.addScaledVector(sag, Math.round(a / adim) * adim - a).addScaledVector(ust, Math.round(b / adim) * adim - b);
      L.target.position.copy(p); L.position.copy(p).addScaledVector(y, 130); L.target.updateMatrixWorld(); L.updateMatrixWorld();
    }
  }
  golgeKur();
  scene.fog = new THREE.FogExp2(new THREE.Color(O.uPusRenk.value.x, O.uPusRenk.value.y, O.uPusRenk.value.z), O.uPusYog.value);

  // ── Zemin: çim + ıslak kenar bandı + beton yürüme payı ──
  const zeminMalz = sakla(new THREE.MeshLambertMaterial({ color: 0xffffff }));
  // 5 yerine 12 örnek: dört yönden gelen yumuşak gölge yakında da pürüzsüz
  const G_GOLGE12 = (g) => g.replace("shadow = (", "shadow = (" + Array.from({ length: 12 }, (_, q) => `texture( shadowMap, vec3( shadowCoord.xy + vogelDiskSample( ${q}, 12, phi ) * radius * 1.5, shadowCoord.z ) )`).join(" + ") + ") / 12.; vec4 bos_ = vec4(").replace(/vec4 bos_ = vec4\([\s\S]*?\) \* 0\.2;/, "");
  zeminMalz.onBeforeCompile = (sh) => {
    Object.assign(sh.uniforms, O, CIM_U, PANO_U);
    sh.vertexShader = sh.vertexShader.replace("#include <common>", "#include <common>\nvarying vec3 vD;").replace("#include <begin_vertex>", "#include <begin_vertex>\nvD = (modelMatrix * vec4(position,1.)).xyz;");
    sh.fragmentShader = sh.fragmentShader
      .replace("#include <common>", `#include <common>\nvarying vec3 vD; uniform float uOrtam;\n${G_ORTAK}\n${G_CIM}\n${G_PANO}\nvec3 ekIsik;`)
      .replace("#include <shadowmap_pars_fragment>", G_GOLGE12(THREE.ShaderChunk.shadowmap_pars_fragment))
      .replace("#include <color_fragment>", /* glsl */ `
        vec2 p = vD.xz, dx = dFdx(p), dy = dFdy(p); vec3 V = normalize(vD - cameraPosition); float uz = distance(vD, cameraPosition), fw = max(length(dx),length(dy));
        float kirec; vec2 yatik; vec3 c = cimRengi(p, V, dx, dy, kirec, yatik);
        // Yaprak ayrıntısı: iki dönük karo, gürültüyle karışık (tekrar görünmesin); uzakta kendiliğinden ortalamaya iner
        vec4 kg = texture2D(uGurultu, p/3.1); mat2 dn = mat2(.8,.6,-.6,.8);
        vec4 d1 = texture2D(uCimDoku, p/${CIM_KARO.toFixed(2)}), d2 = texture2D(uCimDoku, dn*p/${(CIM_KARO * 1.23).toFixed(3)} + .31); vec4 d = mix(d1, d2, smoothstep(.42,.58,kg.r));
        float ort = textureLod(uCimDoku, vec2(.5), 12.).r; float ay = d.r/ort;
        float yakin = 1. - smoothstep(.55, 1., uz/uYaprakUzak);       // yaprakların olduğu yerde zemin, yaprak altı gölgesine iner
        float orta = textureLod(uCimDoku, p/${(CIM_KARO * 7.3).toFixed(2)}, max(0., log2(fw*${(2048 / CIM_KARO / 7.3).toFixed(1)}))).r/ort;
        c *= mix(1., ay, .92) * mix(1., orta, .55); c = mix(c, c*vec3(1.22,1.02,.7), (d.g-.5)*.7);
        c *= mix(1., .42, yakin*uYaprakVar);
        vec3 kr = vec3(.80,.82,.78) * mix(1., ay, .42*(1.-yakin*uYaprakVar*.6)); float ko = clamp(kirec * mix(1., .55 + .5*ay, .6), 0., 1.);
        c = mix(c, kr*mix(1.,.6,yakin*uYaprakVar), ko);
        float sd = planSdf(p); ekIsik = vec3(0.);
        // Çimin bittiği yer: ıslak kauçuk bant, sonra beton
        float cimBit = smoothstep(-4.42,-4.38 + fw, sd + (kg.g-.5)*.05);
        if(sd > -4.7){
          vec4 gz = texture2D(uGurultu, p/2.7), gi = texture2D(uGurultu, p*3.1);
          float beton = smoothstep(${(PANO_D + .15).toFixed(2)}, ${(PANO_D + .2).toFixed(2)}, sd);
          vec3 z = mix(vec3(.026,.050,.018)*(.08 + 1.05*ay), vec3(.128,.124,.115), beton) * (.80 + .4*gi.r) * (.86+.28*gz.b);
          z = mix(z, vec3(.55), kapla(sd + 4.30, .04, max(fwidth(sd),.004))*.0);
          float leke = smoothstep(.2,.9, gz.r*.6 + gz.g*.4), islak = leke * mix(.7,.6,beton) * uIslak * 2.;
          z *= mix(1., .82, leke) * mix(1., .62, clamp(islak,0.,1.)); islak = clamp(islak,0.,1.);
          c = mix(c, z, cimBit);
          // Yansıma: pano ışığı ve gök/çatı
          vec3 R = reflect(V, normalize(vec3((gi.g-.5)*.05*(1.4-islak), 1., (gi.b-.5)*.05*(1.4-islak)))); vec2 n = planNorm(p); float yk = dot(R.xz, n);
          float fr = .03 + .97*pow(1.-max(-V.y,0.),5.); float guc = mix(.02 + .10*uIslak, .8, islak*.8) * fr * mix(.22, 1., beton); // sentetik çim ayna gibi yansıtmaz
          if(yk > .02 && sd < float(${PANO_D})){ float u = (float(${PANO_D}) - sd)/yk; vec3 Q = vD + R*u; if(Q.y < ${PANO_Y.toFixed(2)} && !(Q.z > 0. && abs(Q.x) < ${PANO_BOSLUK.toFixed(1)})) ekIsik += panoRengi(panoS(Q.xz), Q.y/${PANO_Y.toFixed(2)}, 2.5 + 2.*(1.-islak)) * uPanoGuc * guc * cimBit; else ekIsik += (uGece > .5 ? vec3(.10,.11,.13) + uGokRenk*.8 : uGokRenk*.8) * guc * cimBit; }
          else ekIsik += (uGece > .5 ? vec3(.10,.11,.13) + uGokRenk*.8 : uGokRenk*.8) * guc * cimBit;
        }
        // LED panonun çime vurduğu renkli ışık
        float pu = float(${PANO_D}) - sd; if(pu > 0. && pu < 16. && !(p.y > 0. && abs(p.x) < ${PANO_BOSLUK.toFixed(1)})) { vec3 pi = panoRengi(panoS(p), .5, 6.5); ekIsik += c * pi * uPanoGuc * (uGece > .5 ? .62 : .10) / (1. + pu*pu*.22) * smoothstep(0.,.5,pu); }
        if(pu < 0.) c *= mix(.45, 1., smoothstep(0., 1.6, -pu)) ; // panonun arkası gölgeli
        c *= 1. - .55*smoothstep(-1.2, 0., sd);
        c = mix(c, vec3(dot(c, vec3(.30,.59,.11))), uOrtam);  // ortam haritası çekilirken: yerden seken ışık teni ve topu limon yeşiline boyamasın
        // Çim parıltısı: ışığa karşı bakınca yaprak yüzeyi parlar
        { vec3 sp = vec3(0.); for(int i=0;i<4;i++){ vec4 L = uIsikYon[i]; if(L.w > 0.){ vec3 H = normalize(L.xyz - V); vec3 Nn = normalize(vec3(-yatik.x*.10 + (d.g-.5)*.8, 1., -yatik.y*.10 + (d.b-.5)*.5)); sp += pow(max(dot(H,Nn),0.), uGece > .5 ? 22. : 12.) * L.w; } }
          ekIsik += sp * (c + .006) * (1.-cimBit) * mix(1.,ay,.8) * (uGece > .5 ? .40 : .22*gunesGolge(vD)); }
        ekIsik += c * uCimOrt * (uGece > .5 ? vec3(1.) : mix(.62, 1., smoothstep(4., -26., sd)) * mix(vec3(1.17,1.02,.80)*uCimGolge, vec3(1.), gunesGolge(vD)));  // gölgede gök mavisi çimi buz yeşiline çevirmesin
        diffuseColor.rgb = c;`)
      .replace("#include <lights_fragment_end>", `#include <lights_fragment_end>\n if(uGece < .5) reflectedLight.directDiffuse *= gunesGolge(vD); float eskiD = dot(reflectedLight.directDiffuse, vec3(1.)); reflectedLight.directDiffuse = golgeAc(reflectedLight.directDiffuse, diffuseColor.rgb); reflectedLight.indirectDiffuse += ekIsik * (uGece > .5 ? mix(.45, 1., clamp(dot(reflectedLight.directDiffuse, vec3(1.))/max(eskiD,1e-4),0.,1.)) : 1.);`)
      .replace("uniform vec3 diffuse;", "uniform vec3 diffuse; uniform float uYaprakUzak, uYaprakVar;");
    Object.assign(sh.uniforms, YAP_U);
  };
  const YAP_U = { uYaprakUzak: { value: 20 }, uYaprakVar: { value: 0 }, uKam: { value: new THREE.Vector3() }, uYakinlik: { value: 1 }, uRuzgar: { value: 1 } };
  const zemin = new THREE.Mesh(sakla(new THREE.PlaneGeometry(172, 132, 1, 1).rotateX(-Math.PI / 2)), zeminMalz); zemin.receiveShadow = true; zemin.name = "zemin"; kok.add(zemin);

  { const m = sakla(new THREE.ShaderMaterial({ uniforms: { ...O, uGurultu: { value: gurultu } }, vertexShader: `varying vec3 vP; void main(){ vP = position; gl_Position = projectionMatrix*viewMatrix*vec4(position,1.); }`,
      fragmentShader: `varying vec3 vP; uniform sampler2D uGurultu; ${G_ORTAK} void main(){ if(planSdf(vP.xz) < 30.) discard; vec4 g = texture2D(uGurultu, vP.xz/90.), h = texture2D(uGurultu, vP.xz/7.); vec3 c = vec3(.10,.102,.105)*(.6+.5*g.r)*(.8+.4*h.g); vec2 q = abs(fract(vP.xz/vec2(2.6,11.))-.5); c = mix(c, vec3(.4), step(.47,q.x)*step(planSdf(vP.xz),110.)*step(60.,planSdf(vP.xz))*.6);
        vec2 k = fract(vP.xz/26.)-.5; vec3 i = uGece > .5 ? vec3(.05) + uGokRenk + vec3(1.,.72,.42)*exp(-dot(k,k)*26.)*.9 : uGunRenk*uGunYon.y + uGokRenk; gl_FragColor = vec4(pusla(c*i, vP), 1.); }` }));
    const o = new THREE.Mesh(sakla(new THREE.CircleGeometry(650, 48).rotateX(-Math.PI / 2)), m); o.position.y = 0; o.name = "disZemin"; o.geometry.translate(0, -.4, 0); o.frustumCulled = false; kok.add(o); }

  // ── Çim yaprakları: kameranın çevresinde hücre hücre, üç ayrıntı düzeyi ──
  const HALKA = [
    { hucre: .5, yaprak: [900, 1500, 2100][K], bolum: 3, r0: 0, r1: 3.2, en: .0030 },
    { hucre: 1, yaprak: [900, 1500, 2300][K], bolum: 2, r0: 3.2, r1: 9.5, en: .0042 },
    { hucre: 2, yaprak: [900, 1500, 2400][K], bolum: 1, r0: 9.5, r1: 26, en: .0150 },
  ];
  const yaprakMalz = sakla(new THREE.MeshLambertMaterial({ color: 0xffffff, side: THREE.DoubleSide }));
  yaprakMalz.onBeforeCompile = (sh) => {
    Object.assign(sh.uniforms, O, CIM_U, YAP_U);
    sh.vertexShader = sh.vertexShader.replace("#include <common>", `#include <common>
      uniform vec3 uKam;\n#define cameraPosition uKam\n${G_ORTAK}\n${G_CIM}\nfloat karis_(float a, float b, float k){ return mix(a,b,k); }
      attribute vec4 aKok, aRas, aHucre; uniform float uYaprakUzak, uYakinlik, uRuzgar; varying vec3 vC; varying float vBoy, vTs; varying vec3 vD;`)
      .replace("#include <beginnormal_vertex>", /* glsl */ `
        float hc = aHucre.z; vec2 yer = aKok.xy; float hr = kar2(aHucre.xy*1.37 + 5.1); if(hr > .5) yer = yer.yx; if(fract(hr*7.) > .5) yer.x = 1.-yer.x; if(fract(hr*13.) > .5) yer.y = 1.-yer.y;
        vec2 kp = aHucre.xy + yer*hc; float yan = aKok.z, yk = aKok.w; vec3 Pk = vec3(kp.x, 0., kp.y);
        vec3 Vk = normalize(Pk - uKam); float uz = distance(Pk, uKam); float kirec; vec2 yatik; vec3 cr = cimRengi(kp, Vk, vec2(.004,0.), vec2(0.,.004), kirec, yatik);
        vec2 hr2 = (hc < .75 ? vec2(0.,3.2) : hc < 1.5 ? vec2(3.2,9.5) : vec2(9.5,1e3)) * uYakinlik;   // halkalar üst üste biner, biri kısalırken öbürü uzar
        float sonme = (1. - smoothstep(.55, 1., uz/uYaprakUzak + (aRas.x-.5)*.25)) * smoothstep(hr2.x*.84, hr2.x*1.16 + .001, uz) * (1. - smoothstep(hr2.y*.84, hr2.y*1.16, uz));
        float gurk = texture2D(uGurultu, kp/1.3).g; float boy = karis_(.021,.034,aRas.y) * (.72 + .6*gurk) * sonme; if(planSdf(kp) > -4.40) boy = 0.;
        float aci = aRas.z*6.2832; vec2 yn = normalize(vec2(cos(aci),sin(aci))*.75 + yatik*.95 + .001); float egil = mix(.35, 1.05, aRas.w);
        yn = normalize(yn + vec2(sin(uZaman*1.7 + kp.x*1.9 + kp.y*.7), cos(uZaman*1.3 + kp.y*1.7))*.06*uRuzgar);
        float ne = max(aHucre.w*mix(.75,1.3,aRas.x), uz*uPiksel*.75); vec2 dk = vec2(-yn.y, yn.x);
        // Yaprağın yüzü biraz kameraya dönsün ki yandan bakınca kaybolmasın
        vec2 kb = normalize(vec2(-Vk.z, Vk.x) + 1e-4); dk = normalize(mix(dk, kb*sign(dot(dk,kb)+1e-4), .55));
        float yay = yk*yk; vec3 Y = Pk + vec3(yn.x*egil*boy*yay, boy*yk*(1. - .28*egil*yay), yn.y*egil*boy*yay) + vec3(dk.x,0.,dk.y)*yan*ne*(1. - yk*yk*.92)*.5*step(1e-5,boy);
        vec3 objectNormal = normalize(vec3(dk.y*.0 + yn.x*.35*yk, 1., yn.y*.35*yk));
        vBoy = yk; float ts = 1. - smoothstep(.10,.5,uz/uYaprakUzak); float rk = mix(1.0, mix(.70,1.34,fract(aRas.y*7.31+aRas.z)), .22 + .78*ts); vTs = ts; cr = mix(cr, cr*vec3(1.35,1.05,.62), step(.86,fract(aRas.x*5.7))*.8); float ko = step(aRas.w*.55+.12, kirec);
        cr *= rk*1.42; vC = mix(cr, vec3(.86,.88,.84)*mix(.82,1.08,aRas.y), ko*mix(.72,1.,yk)); vD = Pk; vD.y = ko;`)
      .replace("#include <begin_vertex>", "vec3 transformed = Y;");
    sh.fragmentShader = sh.fragmentShader.replace("#include <common>", `#include <common>\n${G_ORTAK}\nuniform vec3 uCimOrt, uCimGolge; varying vec3 vC; varying float vBoy, vTs; varying vec3 vD;`)
      .replace("#include <normal_fragment_begin>", "vec3 normal = normalize(vNormal); vec3 nonPerturbedNormal = normal;")
      .replace("#include <color_fragment>", "float kok_ = mix(mix(.45,.16,vTs), mix(1.0,1.12,vTs), smoothstep(0.,.95,vBoy)); diffuseColor.rgb = vC * kok_;")
      .replace("#include <lights_fragment_end>", /* glsl */ `#include <lights_fragment_end>
        float gg = uGece < .5 ? gunesGolge(vec3(vD.x,0.,vD.z)) : 1.; vec3 Vv = normalize(vec3(vD.x,0.,vD.z) - cameraPosition); float gec = 0.; for(int i=0;i<4;i++) gec += uIsikYon[i].w*pow(max(dot(Vv,uIsikYon[i].xyz)*.5+.5,0.),4.);
        reflectedLight.directDiffuse = golgeAc(reflectedLight.directDiffuse*gg, diffuseColor.rgb); reflectedLight.indirectDiffuse += diffuseColor.rgb*uCimOrt*mix(vec3(1.17,1.02,.80)*uCimGolge, vec3(1.), gg) + diffuseColor.rgb*vec3(1.1,1.15,.5)*gec*gg*.30*vBoy;`);
  };
  yaprakMalz.customProgramCacheKey = () => "yaprak";
  const EN_HUCRE = 2400;
  const halkalar = HALKA.map((h, no) => {
    const g = new THREE.InstancedBufferGeometry(), r = uretec(S.tohum * 7 + no), kokA = [], rs = [], ind = [];
    for (let i = 0; i < h.yaprak; i++) {
      const x = r(), z = r(), a = [r(), r(), r(), r()], i0 = kokA.length / 4;
      for (let k = 0; k <= h.bolum; k++) { const v = k / h.bolum, uc = k === h.bolum; for (const y of uc ? [0] : [-1, 1]) { kokA.push(x, z, y, v); rs.push(...a); } if (k < h.bolum) { const b = i0 + k * 2; if (k === h.bolum - 1) ind.push(b, b + 1, b + 2); else ind.push(b, b + 1, b + 2, b + 1, b + 3, b + 2); } }
    }
    g.setAttribute("position", new THREE.BufferAttribute(new Float32Array(kokA.length / 4 * 3), 3)); g.setAttribute("normal", new THREE.BufferAttribute(new Float32Array(kokA.length / 4 * 3), 3));
    g.setAttribute("aKok", new THREE.BufferAttribute(new Float32Array(kokA), 4)); g.setAttribute("aRas", new THREE.BufferAttribute(new Float32Array(rs), 4)); g.setIndex(ind);
    const at = new THREE.InstancedBufferAttribute(new Float32Array(4 * EN_HUCRE), 4); at.setUsage(THREE.DynamicDrawUsage); g.setAttribute("aHucre", at); g.instanceCount = 0; sakla(g);
    const o = new THREE.Mesh(g, yaprakMalz); o.frustumCulled = false; o.receiveShadow = true; o.visible = false; o.name = "yaprak" + no; kok.add(o); return { ...h, o, at };
  });
  const olcuV = new THREE.Vector2(), frus = new THREE.Frustum(), pm = new THREE.Matrix4(), kure = new THREE.Sphere();
  function yaprakGuncelle(kam) {
    const C = kam.getWorldPosition(new THREE.Vector3()), tanF = Math.tan((kam.fov || 40) * Math.PI / 360), buyut = sik(.45 / tanF, .8, 5);
    const enUzak = HALKA[2].r1 * buyut, varM = C.y < enUzak * .62 && !gizle("yaprak"); YAP_U.uYaprakVar.value = varM ? 1 : 0; YAP_U.uYaprakUzak.value = enUzak; YAP_U.uKam.value.copy(C); YAP_U.uYakinlik.value = buyut;
    O.uPiksel.value = 2 * tanF / (kam.userData.cizimYuk || renderer.getDrawingBufferSize(olcuV).y || 1080);
    if (!varM) { halkalar.forEach((h) => { h.o.visible = false; }); return; }
    kam.updateMatrixWorld(); frus.setFromProjectionMatrix(pm.multiplyMatrices(kam.projectionMatrix, kam.matrixWorldInverse.copy(kam.matrixWorld).invert()));
    for (const h of halkalar) {
      const r0 = h.r0 * buyut * .84, r1 = h.r1 * buyut * (h.hucre < 2 ? 1.16 : 1), c = h.hucre, a = h.at.array, yari = c * .7072, yatay = r1 > C.y ? Math.sqrt(r1 * r1 - C.y * C.y) + c : 0; let n = 0;
      if (yatay > 0) for (let i = Math.floor((C.x - yatay) / c); i * c < C.x + yatay; i++) for (let j = Math.floor((C.z - yatay) / c); j * c < C.z + yatay; j++) {
        const x = (i + .5) * c, z = (j + .5) * c; if (Math.abs(x) > 57.5 || Math.abs(z) > 37.6) continue;
        // Hücrenin herhangi bir yeri halkaya giriyorsa çizilir; tam sınırı yaprak boyu (gölgelendirici) belirler
        const yt = Math.hypot(x - C.x, z - C.z); if (Math.hypot(yt + yari, C.y) < r0 || Math.hypot(Math.max(0, yt - yari), C.y) >= r1) continue;
        kure.center.set(x, 0, z); kure.radius = c * .78 + .1; if (!frus.intersectsSphere(kure)) continue;
        if (n >= EN_HUCRE) break; a[n * 4] = i * c; a[n * 4 + 1] = j * c; a[n * 4 + 2] = c; a[n * 4 + 3] = h.en; n++;
      }
      h.o.geometry.instanceCount = n; h.o.visible = n > 0; h.at.needsUpdate = true;
    }
  }

  // ── Tribün yapısı ──
  const Y = yiginYap(THREE);
  const BETON = [.30, .295, .285], BETON2 = [.20, .197, .19], KOYU = [.030, .032, .036], METAL = [.42, .44, .46], BEYAZ = [.72, .74, .75];
  const satirlar = (T) => { const L = []; let y = T.y0; for (let i = 0; i < T.satir; i++) { L.push({ d: T.d0 + i * T.en, y }); y += T.artis(i); } return L; };
  const altS = satirlar(ALT), ustS = satirlar(UST), altSon = altS.at(-1), ustSon = ustS.at(-1);
  // Merdivenler (parça başına f) ve koridor ağızları
  const esit = (n) => Array.from({ length: n + 1 }, (_, i) => i / n);
  const merdiven = { alt: (p) => (p % 2 ? esit(3) : p % 4 === 0 ? esit(5) : esit(9)), ust: (p) => (p % 2 ? esit(5) : p % 4 === 0 ? esit(5) : esit(9)) };
  const AGIZ_EN = 2.9, agizlar = { alt: [], ust: [] };
  for (const [ad, r0, n] of [["alt", 9, 6], ["ust", 3, 5]]) for (const p of [0, 2, 4, 6]) { const F = merdiven[ad](p); for (let i = 1; i < F.length - 1; i += 2) agizlar[ad].push({ p, f: F[i], r0, r1: r0 + n, yf: AGIZ_EN / 2 / planBoy(p, 0) }); }
  const agizVar = (ad, p, f, satir) => agizlar[ad].some((a) => a.p === p && satir > a.r0 && satir <= a.r1 && Math.abs(f - a.f) < a.yf);
  const bolAd = (ad) => (p) => { const F = p % 2 ? esit(18) : p % 4 ? esit(30) : esit(18); for (const a of agizlar[ad]) if (a.p === p) F.push(a.f - a.yf, a.f + a.yf); return F.sort((a, b) => a - b).filter((v, i, d) => !i || v - d[i - 1] > 1e-6); };
  function basamaklar(ad, L, T, aoF) {
    L.forEach((s, i) => {
      const onc = i ? L[i - 1].y : s.y - T.artis(0), a = aoF(i);
      Y.supur([[s.d, onc, a * .55], [s.d, s.y, a * .95]], { r: BETON2 }, bolAd(ad), (p, f) => agizVar(ad, p, f, i));
      Y.supur([[s.d, s.y, a * .95], [s.d + T.en, s.y, a * .55]], { r: BETON }, bolAd(ad), (p, f) => agizVar(ad, p, f, i));
    });
  }
  basamaklar("alt", altS, ALT, (i) => karis(1, .55, puruz(14, 22, i))); basamaklar("ust", ustS, UST, (i) => karis(1, .7, i / 24));
  // Merdiven yarım basamakları + orta korkuluk
  for (const [ad, L, T] of [["alt", altS, ALT], ["ust", ustS, UST]]) for (let p = 0; p < 8; p++) for (const f of merdiven[ad](p)) {
    if (f === 1) continue; let onceki = null;
    L.forEach((s, i) => {
      const [x, z, nx, nz] = plan(p, f, s.d + .2), h = T.artis(i) / 2, cik = agizVar(ad, p, f, i);
      if (!cik && i < L.length - 1) { const [bx, bz] = plan(p, f, s.d + T.en - .2); Y.kutu(bx, s.y + h / 2, bz, -nz, nx, 1.12, h, .4, { r: [.46, .45, .42], ao: .9 }); const [sx, sz] = plan(p, f, s.d + T.en - .385); Y.kutu(sx, s.y + h + .006, sz, -nz, nx, 1.12, .012, .05, { r: [.75, .60, .10], tur: 1 }); }
      if (i % 3 === 1 && !cik) { const ust = [x, s.y + .95, z]; Y.cubuk([x, s.y, z], ust, .04, .04, { r: METAL, tur: 1 }); if (onceki && i - onceki.i === 3) Y.cubuk(onceki.u, ust, .045, .045, { r: METAL, tur: 1 }); onceki = { i, u: ust }; } else if (cik) onceki = null;
    });
  }
  // Koridor ağızları
  for (const [ad, L, T] of [["alt", altS, ALT], ["ust", ustS, UST]]) for (const a of agizlar[ad]) {
    const s0 = L[a.r0], s1 = L[a.r1], d0 = s0.d + T.en, d1 = s1.d + T.en - .04, y0 = s0.y, y1 = s1.y + .95, w = AGIZ_EN / 2;
    const [cx, cz, nx, nz] = plan(a.p, a.f, 0), tx = -nz, tz = nx, P = (t, d, y) => [cx + tx * t + nx * d, y, cz + tz * t + nz * d], DV = { r: [.40, .395, .38], ao: .85 };
    Y.dort(P(-w, d0 - T.en, y0 + .01), P(w, d0 - T.en, y0 + .01), P(w, d1, y0 + .01), P(-w, d1, y0 + .01), { r: BETON2, ao: .6 });
    for (const k of [-1, 1]) for (const g of [0, .16]) Y.dort(P(k * (w + g), d0 - .1, y0 - .3), P(k * (w + g), d1, y0 - .3), P(k * (w + g), d1, y1), P(k * (w + g), d0 - .1, y0 + 1.15), DV);
    for (const k of [-1, 1]) { Y.dort(P(k * w, d0 - .1, y0 + 1.15), P(k * w, d1, y1), P(k * (w + .16), d1, y1), P(k * (w + .16), d0 - .1, y0 + 1.15), DV); Y.dort(P(k * w, d0 - .1, y0), P(k * (w + .16), d0 - .1, y0), P(k * (w + .16), d0 - .1, y0 + 1.15), P(k * w, d0 - .1, y0 + 1.15), DV); Y.cubuk(P(k * (w + .08), d0 - .1, y0 + 1.4), P(k * (w + .08), d1, y1 + .25), .05, .05, { r: BEYAZ, tur: 1 }); }
    Y.dort(P(-w, d1, y0), P(-1, d1, y0), P(-1, d1, y1), P(-w, d1, y1), DV); Y.dort(P(1, d1, y0), P(w, d1, y0), P(w, d1, y1), P(1, d1, y1), DV); Y.dort(P(-1, d1, y0 + 2.05), P(1, d1, y0 + 2.05), P(1, d1, y1), P(-1, d1, y1), DV);
    Y.dort(P(-1, d1 + .02, y0), P(1, d1 + .02, y0), P(1, d1 + 2.6, y0), P(-1, d1 + 2.6, y0), { r: [.25, .24, .22], ao: .8 }); Y.dort(P(-1, d1 + 2.6, y0), P(1, d1 + 2.6, y0), P(1, d1 + 2.6, y0 + 2.05), P(-1, d1 + 2.6, y0 + 2.05), { r: [.85, .74, .55], tur: 5, em: gece ? .20 : .22, ao: [.08, .08, .9, .9] });
    for (const k of [-1, 1]) Y.dort(P(k, d1, y0), P(k, d1 + 2.6, y0), P(k, d1 + 2.6, y0 + 2.05), P(k, d1, y0 + 2.05), { r: [.62, .56, .45], tur: 5, em: gece ? .16 : .18, ao: [.2, .05, .4, 1] });
    Y.dort(P(-1.25, d1 - .04, y1 - .42), P(1.25, d1 - .04, y1 - .42), P(1.25, d1 - .04, y1 - .04), P(-1.25, d1 - .04, y1 - .04), { r: [.05, .42, .38], tur: 5, em: gece ? .55 : .5 });
    Y.dort(P(-w - .16, d1 - .06, y1), P(w + .16, d1 - .06, y1), P(w + .16, d1 + .2, y1), P(-w - .16, d1 + .2, y1), DV);
  }
  // Alt katın ön duvarı, yürüme yolu, korkuluk
  Y.supur([[0, 0, .6], [0, 1.32], [.14, 1.32], [.14, .55, .8]], { r: [.34, .335, .32] }); Y.supur([[.14, .55, .8], [ALT.d0, .55, .8]], { r: BETON2 });
  const ray = (d, y, w, m, dir, aralik) => { for (let p = 0; p < 8; p++) { const n = Math.max(1, Math.round(planBoy(p, d) / aralik)); let onc = null; for (let i = 0; i <= n; i++) { const [x, z] = plan(p, i / n, d), u = [x, y, z]; if (dir != null && i < n) Y.cubuk([x, dir, z], u, w * .9, w * .9, m); if (onc) Y.cubuk(onc, u, w, w, m); onc = u; } } };
  ray(.07, 1.95, .05, { r: BEYAZ, tur: 1 }, 1.32, 2.4); ray(.07, 1.64, .035, { r: BEYAZ, tur: 1 }, null, 4.8);
  // Alt katın arkası: dolaşım alanı, localar, üst katın altı
  const kD = altSon.d + ALT.en, kY = altSon.y, uOnD = UST.d0 - 1.25, uOnY = UST.y0 - .35;
  Y.supur([[kD, kY, .5], [24.5, kY, .3]], { r: BETON2 }); Y.supur([[kD + .05, kY, .8], [kD + .05, kY + 1.0]], { r: [.24, .24, .245] });
  Y.supur([[24.5, kY], [24.5, kY + 2.7], [24.5, kY + 5.2]], { r: [.05, .055, .065], tur: 3 });
  Y.supur([[uOnD, uOnY - .95, .8], [uOnD + 3, uOnY - .75, .55], [24.5, kY + 5.2, .3]], { r: [.17, .17, .175], tur: 1 });
  for (const d of [18.6, 21.4]) Y.supur([[d, uOnY - .74 + (d - uOnD - 3) * .27], [d + .5, uOnY - .72 + (d - uOnD - 3) * .27]], { r: [1, .93, .80], tur: 5, em: gece ? .95 : .6 });
  // Üst katın ön parapeti (şerit pano ayrı çizilir)
  Y.supur([[uOnD, uOnY - .95], [uOnD, uOnY + 1.28], [uOnD + .16, uOnY + 1.28], [uOnD + .16, uOnY, .7]], { r: [.12, .125, .135], tur: 1 }, (p) => esit(p % 2 ? 48 : 30)); Y.supur([[uOnD + .16, uOnY, .7], [UST.d0, uOnY, .7]], { r: BETON2 }); Y.supur([[UST.d0, uOnY, .6], [UST.d0, UST.y0, .8]], { r: BETON2 });
  ray(uOnD + .08, uOnY + 1.62, .05, { r: BEYAZ, tur: 1 }, uOnY + 1.28, 2.4);
  // Üst katın arka duvarı ve çatı altı şerit
  const aD = ustSon.d + UST.en + 1.2, aY = ustSon.y; Y.supur([[ustSon.d + UST.en, aY, .6], [aD, aY, .5]], { r: BETON2 });
  Y.supur([[aD, aY, .6], [aD, aY + 2.6, .7]], { r: [.16, .165, .175], tur: 2 }); Y.supur([[aD, aY + 2.6], [aD, aY + 5]], { r: gece ? [.02, .024, .032] : [.62, .72, .85], tur: gece ? 3 : 5, em: gece ? 0 : .85 }); Y.supur([[aD, aY + 5, .5], [aD, CATI.disY + .6, .4]], { r: [.10, .10, .11], tur: 1 });
  // Çatı: alt yüz (oluklu sac), iç kenarda yarı saydam bant, alın, üst yüz, dış cephe
  const catiY = (d) => karis(CATI.icY, CATI.disY, (d - CATI.icD) / (CATI.disD - CATI.icD));
  const CT = 10; // tür + 10 = çatı (gizle: cati)
  Y.supur([[CATI.icD, catiY(CATI.icD)], [10, catiY(10), .85]], { r: gece ? [.085, .09, .10] : [.55, .62, .70], tur: CT + (gece ? 2 : 5), em: gece ? 0 : .55 });
  Y.supur([[10, catiY(10), .8], [24, catiY(24), .5], [CATI.disD, CATI.disY, .35]], { r: [.115, .12, .13], tur: CT + 2 });
  Y.supur([[CATI.icD, catiY(CATI.icD) - 1.3], [CATI.icD - .12, catiY(CATI.icD) + .75], [CATI.icD, catiY(CATI.icD) + 1.25], [CATI.disD + .8, CATI.disY + 1.4]], { r: [.19, .20, .215], tur: CT + 1 });
  Y.supur([[CATI.disD + .8, CATI.disY + 1.4], [CATI.disD + 1.1, 16], [CATI.disD - 1.5, 0, .7]], { r: [.30, .32, .35], tur: CT + 6 });
  // Makaslar
  const MK = { r: [.33, .345, .36], tur: CT + 1 }, MK2 = { r: [.26, .27, .285], tur: CT + 1, ao: .8 };
  for (let p = 0; p < 8; p++) { const n = p % 2 ? 4 : p % 4 === 0 ? 5 : 8; for (let i = 0; i < n; i++) {
    const f = (i + (p % 2 ? .5 : .5)) / n, N = (d, y) => { const [x, z] = plan(p, f, d); return [x, y, z]; }, ust = (d) => catiY(d) - .25, alt = (d) => catiY(d) - karis(.9, 3.1, puruz(3, 26, d));
    const D = [3.2, 7, 11, 15.5, 20, 25, 30, 35, aD]; for (let k = 0; k < D.length - 1; k++) { Y.cubuk(N(D[k], alt(D[k])), N(D[k + 1], alt(D[k + 1])), .22, .22, MK); Y.cubuk(N(D[k], ust(D[k])), N(D[k + 1], ust(D[k + 1])), .18, .18, MK2); Y.cubuk(N(D[k], alt(D[k])), N(D[k + 1], ust(D[k + 1])), .11, .11, MK2); Y.cubuk(N(D[k], ust(D[k])), N(D[k], alt(D[k])), .11, .11, MK2); }
    Y.cubuk(N(aD - .2, aY), N(aD - .2, ust(aD)), .45, .45, MK);
  } }
  for (const d of [3.2, 11, 20, 30]) ray(d, catiY(d) - .32, .14, MK2, null, 6);
  for (const y of [.80, 1.32]) ray(CATI.icD - .10, CATI.icY - y, .07, MK2, null, 6);
  // Yedek kulübeleri (+z kenarı)
  for (const k of [-1, 1]) {
    const x0 = k * 12.5, z0 = 39.45, W = 8.6, H = 2.15;
    Y.kutu(x0, .06, z0, 1, 0, W, .12, 1.9, { r: BETON2 }); Y.kutu(x0, H / 2, z0 + .9, 1, 0, W, H, .06, { r: [.03, .035, .045], tur: 7 });
    for (let i = 0; i < 6; i++) { const a0 = i / 6 * 1.25, a1 = (i + 1) / 6 * 1.25, Q = (a) => [z0 + .9 - Math.sin(a) * 1.75, H + .05 + Math.sin(a) * .22 - (1 - Math.cos(a)) * .25]; const [za, ya] = Q(a0), [zb, yb] = Q(a1); Y.dort([x0 - W / 2, ya, za], [x0 + W / 2, ya, za], [x0 + W / 2, yb, zb], [x0 - W / 2, yb, zb], { r: [.035, .04, .05], tur: 7 }); }
    for (const e of [-1, 1]) { Y.dort([x0 + e * W / 2, .1, z0 + .9], [x0 + e * W / 2, .1, z0 - .35], [x0 + e * W / 2, H - .1, z0 - .7], [x0 + e * W / 2, H, z0 + .9], { r: [.05, .06, .07], tur: 7 }); }
    for (let i = 0; i <= 6; i++) { const x = x0 - W / 2 + i * W / 6; Y.cubuk([x, .1, z0 + .94], [x, H, z0 + .94], .06, .05, { r: BEYAZ, tur: 1 }); for (let j = 0; j < 6; j++) { const Q = (a) => [x, H + .075 + Math.sin(a) * .22 - (1 - Math.cos(a)) * .25, z0 + .9 - Math.sin(a) * 1.75]; Y.cubuk(Q(j / 6 * 1.25), Q((j + 1) / 6 * 1.25), .06, .04, { r: BEYAZ, tur: 1 }); } }
    for (const y of [.12, H / 2, H]) Y.cubuk([x0 - W / 2, y, z0 + .945], [x0 + W / 2, y, z0 + .945], .05, .05, { r: BEYAZ, tur: 1 }); Y.cubuk([x0 - W / 2, H + .10, z0 - .76], [x0 + W / 2, H + .10, z0 - .76], .06, .06, { r: BEYAZ, tur: 1 });
    for (let i = 0; i < 13; i++) { const x = x0 - W / 2 + .5 + i * .63; Y.kutu(x, .48, z0 + .35, 1, 0, .52, .14, .5, { r: k < 0 ? lin(TA.renk) : lin(TB.renk), tur: 1 }); Y.kutu(x, .92, z0 + .62, 1, 0, .52, .85, .12, { r: k < 0 ? lin(TA.renk) : lin(TB.renk), tur: 1 }); }
  }
  // Panoların arka iskeleti
  for (let p = 0; p < 8; p++) { const n = Math.round(planBoy(p, PANO_D) / 2); for (let i = 0; i < n; i++) { const [x, z, nx, nz] = plan(p, (i + .5) / n, PANO_D + .28); if (z > 0 && p === 2 && Math.abs(x) < PANO_BOSLUK + .5) continue; const [xo, zo] = plan(p, (i + .5) / n, PANO_D + .06); Y.cubuk([xo, .85, zo], [x + nx * .3, .02, z + nz * .3], .05, .05, { r: [.10, .10, .11], tur: 1 }); } }

  const yapiMalz = sakla(new THREE.ShaderMaterial({
    side: THREE.DoubleSide, uniforms: { ...O, uGurultu: { value: gurultu } },
    vertexShader: /* glsl */ `attribute vec3 aRenk, aOz; attribute vec2 aUv; varying vec3 vP, vN, vR, vO; varying vec2 vU; varying float vY; ${G_ORTAK} void main(){ vP = position; vY = position.y; if(aOz.x < 9.5) vP.y -= cokme(position.xz); vN = normal; vR = aRenk; vO = aOz; vU = aUv; gl_Position = projectionMatrix * viewMatrix * vec4(vP, 1.); }`,
    fragmentShader: /* glsl */ `varying vec3 vP, vN, vR, vO; varying vec2 vU; varying float vY; uniform sampler2D uGurultu; ${G_ORTAK}
      void main(){
        float tur = vO.x; bool cati = tur > 9.5; if(cati) tur -= 10.; float d = planSdf(vP.xz);
        if(d > -.05){ if(cati ? gizli(vP,uGizleC) : (vY > 10.7 && d > 16. ? gizli(vP,uGizleU) : gizli(vP,uGizleT))) discard; if(cati ? gorusKapatir(vP, 2.5) || catiUstten(vP) : (uGorusAc > .5 && distance(vP,cameraPosition) < 2.2)) discard; 
          if(cati && tur > 5.5 && uGorusAc > .5 && planSdf(cameraPosition.xz) > 33.5 && distance(vP, cameraPosition) < 90.) discard; // kamera dış cephenin dibinde ya da dışında: cephe sahayı kapatmasın
          if(!cati && d > 37.4 && uGorusAc > .5 && planSdf(cameraPosition.xz) > 35. && distance(vP, cameraPosition) < 45.) discard; } // kamera en arka duvarın gerisinde: duvar önünü kapatmasın
        vec3 V = normalize(cameraPosition - vP), N = normalize(vN); if(dot(N,V) < 0.) N = -N;
        vec3 c = vR * (uGece < .5 && tur < .5 ? .74 : 1.); float ao = vO.y; vec3 em = vec3(0.); float parlak = 0., puru = 24.;
        vec2 yz = abs(N.y) > .5 ? vP.xz : vec2(vU.x, vP.y); vec4 g1 = texture2D(uGurultu, yz/5.3), g2 = texture2D(uGurultu, yz*1.7);
        float fu = fwidth(vU.x);
        if(tur < .5){ // beton
          c *= (.72 + .5*g1.r) * (.84 + .32*g2.g); if(abs(N.y) < .5){ float ak = texture2D(uGurultu, vec2(vU.x*.9, vP.y*.05)).b; c *= mix(.62,1.12,ak); }
          float ek = abs(fract(vU.x/6.)-.5)*6.; c *= mix(.55, 1., smoothstep(.0,.03+fu, 3.-ek) ); parlak = .04 + .10*smoothstep(.55,.75,g1.g)*step(.5,N.y); }
        else if(tur < 1.5){ c *= .9 + .2*g1.r; parlak = .22; puru = 40.; }
        else if(tur < 2.5){ float w = vU.x*6.2832/.32; float gr = 1. - smoothstep(.06,.24,fu); N = normalize(N + vec3(-planNorm(vP.xz).y, 0., planNorm(vP.xz).x)*cos(w)*.22*gr); c *= .82 + .3*g1.r; parlak = .20; puru = 18.; }
        else if(tur < 3.5){ // loca camı: pencere düzeni, içeride ılık ışık
          vec2 q = vec2(vU.x/1.5, (vU.y)/1.75); vec2 h = floor(q), f = fract(q); float cer = smoothstep(.015,.03+fu*.3,f.x)*smoothstep(.985,.97-fu*.3,f.x)*smoothstep(.02,.06,f.y)*smoothstep(.98,.94,f.y); float r = kar2(h+3.);
          float ob = kar2(floor(vec2(vU.x/9., vU.y/5.))+9.); float ic = (uGece > .5 ? 1. : .35) * (ob < .55 ? .10 + .45*r : r < .12 ? .3 : .015); vec3 ii = mix(vec3(1.,.72,.42), vec3(.8,.9,1.), step(.40,ob)) * ic; ii *= .35 + .75*smoothstep(.0,1.,f.y)*(.6+.4*texture2D(uGurultu, vec2(vU.x/7., vU.y/3.)).r) + .5*smoothstep(.86,.92,f.y)*step(f.y,.97); c = mix(vec3(.16,.165,.175), vec3(.01), cer); em = ii*cer*.42; parlak = .5*cer; puru = 90.; }
        else if(tur < 4.5){ c *= .85 + .3*g1.g; }
        else if(tur < 5.5){ em = c*vO.z*ao; c *= .3*ao; }
        else if(tur < 6.5){ float k = abs(fract(vU.x/3.)-.5); c *= mix(.45,1.,smoothstep(.04,.06+fu,k)); float kat = smoothstep(.35,.4,abs(fract(vP.y/5.2)-.5)); c *= mix(1.,.55,kat); if(uGece > .5) em = vec3(.9,.6,.3)*.10*(1.-kat)*step(.5,kar2(floor(vec2(vU.x/3.,vP.y/5.2)))); parlak = .15; }
        else { c = vec3(.012,.015,.019); parlak = .75; puru = 160.; }
        vec3 isik = tribunIsigi(vec3(vP.x,vY,vP.z), N, ao);
        if(cati && uGece > .5){ isik = (N.y > .3 ? uGokRenk : uGokRenk*.18) + vec3(.055,.062,.075)*ao*(1. + .6*max(-N.y,0.)) + vec3(.30,.34,.24)*max(-N.y*.6+.4,0.)*exp(-max(d,0.)*.055)*ao*.62; }
        if(cati && uGece < .5 && N.y > .3) isik = uGunRenk*max(dot(N,uGunYon),0.) + uGokRenk;
        vec3 s = vec3(0.);
        if(uGece > .5){ vec3 L = normalize(vec3(-vP.x*.8, 36.-vP.y, -vP.z*.8)); s = uIsikRenk*pow(max(dot(N,normalize(L+V)),0.),puru)*.9; } else s = uGunRenk*pow(max(dot(N,normalize(uGunYon+V)),0.),puru)*gunesGolge(vP);
        float fr = parlak*(.25 + .75*pow(1.-max(dot(N,V),0.),4.)); float yG = tur > 6.5 ? mix(.10, .75, smoothstep(.25,.9,reflect(-V,N).y)) : .6; vec3 yans = uGece > .5 ? vec3(.05,.065,.07) + uGokRenk*yG : uGokRenk*yG;
        vec3 o = c*isik + s*parlak*ao + yans*fr*ao + em;
        gl_FragColor = vec4(pusla(o, vP), 1.); }`,
  }));
  const yapi = new THREE.Mesh(sakla(Y.bitir()), yapiMalz); yapi.name = "tribun"; yapi.frustumCulled = false; kok.add(yapi);

  // Gündüz: çatının oyuncuya da gölge düşürmesi için görünmez gölge atan halka
  if (!gece) {
    const C = yiginYap(THREE); C.supur([[CATI.icD, CATI.icY], [CATI.disD, CATI.disY], [CATI.disD, 14]], { r: [0, 0, 0] });
    const o = new THREE.Mesh(sakla(C.bitir()), sakla(new THREE.MeshBasicMaterial({ colorWrite: false, depthWrite: false, side: THREE.DoubleSide, shadowSide: THREE.DoubleSide }))); o.castShadow = true; o.frustumCulled = false; o.name = "catiGolge"; if (S.gunes.golgeKay) o.position.set(-S.gunes.golgeKay[0], 0, -S.gunes.golgeKay[1]); kok.add(o);
  }

  // ── LED panolar: saha kenarı + üst kat şeridi ──
  (() => {
    const kon = [], uv = [], ind = [], ek = [], ustCevre = planS(8, 0, uOnD - .06), ustKat = Math.round(ustCevre * .92 / PANO_BOY) * PANO_BOY / ustCevre;
    const serit = (d, y0, y1, egim, atla, kat) => { for (let p = 0; p < 8; p++) { const L = planBoy(p, d), n = Math.max(1, Math.round(L / .96)); for (let i = 0; i < n; i++) {
      const f0 = i / n, f1 = (i + 1) / n, A = plan(p, f0, d), B = plan(p, f1, d), At = plan(p, f0, d + egim), Bt = plan(p, f1, d + egim); if (atla && atla(p, (A[0] + B[0]) / 2)) continue;
      const s0 = planS(p, f0, d), s1 = planS(p, f1, d), i0 = kon.length / 3; kon.push(A[0], y0, A[1], B[0], y0, B[1], Bt[0], y1, Bt[1], At[0], y1, At[1]); uv.push(s0, 0, s1, 0, s1, 1, s0, 1); ek.push(kat, y1 - y0, kat, y1 - y0, kat, y1 - y0, kat, y1 - y0); ind.push(i0, i0 + 1, i0 + 2, i0, i0 + 2, i0 + 3);
      if (kat === 0) { const a = plan(p, f0, d + egim + .1), b = plan(p, f1, d + egim + .1); const j = kon.length / 3; kon.push(At[0], y1, At[1], Bt[0], y1, Bt[1], b[0], y1, b[1], a[0], y1, a[1], a[0], y1, a[1], b[0], y1, b[1], b[0], 0, b[1], a[0], 0, a[1]); for (let q = 0; q < 8; q++) { uv.push(q % 4 === 1 || q % 4 === 2 ? s1 : s0, 0); ek.push(2, 1); } ind.push(j, j + 1, j + 2, j, j + 2, j + 3, j + 4, j + 5, j + 6, j + 4, j + 6, j + 7); }
    } } };
    if (!gizle("panolar")) serit(PANO_D, 0.02, PANO_Y, .07, (p, x) => p === 2 && Math.abs(x) < PANO_BOSLUK, 0);
    serit(uOnD - .06, uOnY - .72, uOnY + .22, 0, null, 1);
    const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.BufferAttribute(new Float32Array(kon), 3)); g.setAttribute("uv", new THREE.BufferAttribute(new Float32Array(uv), 2)); g.setAttribute("aEk", new THREE.BufferAttribute(new Float32Array(ek), 2)); g.setIndex(ind); sakla(g);
    const m = sakla(new THREE.ShaderMaterial({ side: THREE.DoubleSide, uniforms: { ...O, ...PANO_U }, vertexShader: `attribute vec2 aEk; varying vec2 vU, vE; varying vec3 vP; ${G_ORTAK} void main(){ vU = uv; vE = aEk; vP = position; if(aEk.x > .5 && aEk.x < 1.5) vP.y -= cokme(position.xz + planNorm(position.xz)*.4); gl_Position = projectionMatrix*viewMatrix*vec4(vP,1.); }`,
      fragmentShader: /* glsl */ `varying vec2 vU, vE; varying vec3 vP; ${G_ORTAK} ${G_PANO}
        void main(){ if(vE.x > .5 && vE.x < 1.5 && gizli(vP,uGizleU)) discard;
          vec3 V = normalize(cameraPosition - vP); vec2 n = planNorm(vP.xz); bool on = dot(V.xz, n) < 0.;
          vec3 led = panoDoku(vU.x*(vE.x > .5 ? ${ustKat.toFixed(6)} : 1.), vU.y, step(.5, vE.x)); float fs = fwidth(vU.x);
          vec3 kasa = vec3(.020,.021,.024) * (uGece > .5 ? 1.6 : 6.) * (.7+.3*step(.03, fract(vU.x/.96)));
          if(vE.x > 1.5 || !on){ gl_FragColor = vec4(pusla(kasa, vP), 1.); return; }
          float yk = 1.-smoothstep(.0012,.005,fs); vec2 h = fract(vec2(vU.x, vU.y*vE.y)/.0125)-.5; float nokta = mix(1., 2.1*smoothstep(.46,.20,length(h)), yk);
          float ek = smoothstep(0.,.004+fs, abs(fract(vU.x/.96+.5)-.5)*.96); float aci = pow(max(abs(dot(V.xz,n)),0.), .35);
          vec3 c = led*uPanoGuc*nokta*mix(.72,1.,ek)*mix(.55,1.,aci)*(vE.x > .5 ? .50 : 1.) + kasa*.5; float cer = smoothstep(.0,.025,vU.y)*smoothstep(1.,.975,vU.y); c = mix(kasa, c, cer);
          gl_FragColor = vec4(pusla(c, vP), 1.); }` }));
    const o = new THREE.Mesh(g, m); o.name = "pano"; o.frustumCulled = false; kok.add(o);
  })();

  // ── Seyirci atlası: ön çarpımlı alfayla süzülür (uzakta kenar kararmasın) ──
  // Hazır atlas iki biçimde gelebilir: 2:1 (yalnız önden) ya da 1:1 (üst yarı önden, alt yarı arkadan). Yalnız önden gelirse arka görüntü ondan türetilir:
  // yüz saç rengine, gövdenin önündeki eller giysi rengine döner.
  const olcu = (t) => [t.image?.width || 2048, t.image?.height || 1024], arkali = varlik.seyirciRenk ? olcu(varlik.seyirciRenk)[1] / olcu(varlik.seyirciRenk)[0] > .75 : false;
  const atlasPisir = (kaynak, maske, tur) => {
    const en = Math.min(3072, tur ? Math.round(olcu(varlik.seyirciRenk)[0] / (arkali ? 2 : 1)) : olcu(kaynak)[0]);
    const rt = sakla(new THREE.WebGLRenderTarget(en, en, { type: THREE.UnsignedByteType, colorSpace: tur ? THREE.NoColorSpace : THREE.SRGBColorSpace, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter, anisotropy: 4, depthBuffer: false }));
    const m = new THREE.ShaderMaterial({ uniforms: { t: { value: varlik.seyirciRenk }, u: { value: maske }, uTur: { value: tur }, uArkali: { value: arkali ? 1 : 0 } }, depthTest: false, depthWrite: false, vertexShader: `varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy,0.,1.); }`,
      fragmentShader: /* glsl */ `uniform sampler2D t, u; uniform float uTur, uArkali; varying vec2 vUv; void main(){ vec2 q = vUv; bool ark = false; if(uArkali < .5){ ark = q.y < .5; q.y = fract(q.y*2.); }
        vec4 r = texture2D(t,q); vec3 c = r.rgb, m = texture2D(u,q).rgb; float a = r.a; m.g *= 1. - m.r;
        if(ark){ float sutun = floor(q.x*16.), satir = 3. - floor(q.y*4.), y = fract(q.y*4.)*2., x = fract(q.x*16.) - .5, ten = clamp(1. - m.r*1.6 - m.g*1.6, 0., 1.);
          float ense = satir < .5 ? 1.01 : 1.31; vec3 sac = mix(vec3(.018,.012,.009), vec3(.12,.075,.040), pow(fract(sin(sutun*12.9898 + 3.)*43758.5453), 3.));
          float bas = ten*step(abs(x), .16)*smoothstep(ense, ense + .05, y)*(satir > 1.5 && satir < 2.5 ? step(y, 1.86) : 1.);
          if(y < ense - .06 && y > (satir < .5 ? .34 : .80) && abs(x) < .24){ m.r = mix(m.r, 1., ten); c = mix(c, vec3(.42), ten); }
          c = mix(c, sac*(.7 + 1.4*dot(c, vec3(.33))), bas*.95); c *= mix(1., .80, m.r); }
        gl_FragColor = vec4((uTur > .5 ? m : c)*a, a); }` });
    const o = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), m), sc = new THREE.Scene(); sc.add(o); const e = renderer.getRenderTarget(); renderer.setRenderTarget(rt); renderer.render(sc, new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1)); renderer.setRenderTarget(e); o.geometry.dispose(); m.dispose(); return rt.texture;
  };
  let atlasR, atlasM;
  if (varlik.seyirciRenk && varlik.seyirciMaske) { atlasR = atlasPisir(varlik.seyirciRenk, varlik.seyirciMaske, 0); atlasM = atlasPisir(varlik.seyirciMaske, varlik.seyirciMaske, 1); varlik.seyirciRenk.dispose(); varlik.seyirciMaske.dispose(); }
  else { const [a, b] = seyirciAtlasiKur(THREE, renderer, S.tohum + 4); sakla(a); sakla(b); atlasR = a.texture; atlasM = b.texture; }

  // ── Koltuklar ve seyirciler ──
  const kisiler = [], koltuklar = [], bayraklar = [], telefonlar = [];
  const PALET = [["#17191f", 20], ["#1d2333", 15], ["#2b2d33", 14], ["#3d3f45", 11], ["#5a5d66", 8], ["#77797f", 6], ["#cfcdc6", 6], ["#a3a19b", 6], ["#5c2529", 3], ["#2d4766", 4], ["#34463a", 4], ["#75603f", 4], ["#a88f4c", 1.2], ["#a9b4bf", 3], ["#9a5a3c", 1.2], ["#64485a", 1.2]].map(([h, w]) => [lin(h), w]);
  const palTop = PALET.reduce((a, p) => a + p[1], 0), palet = () => { let k = ras() * palTop; for (const [c, w] of PALET) if ((k -= w) <= 0) return c; return PALET[0][0]; };
  const PANT = ["#101218", "#161a28", "#22242a", "#2a3348", "#3b3a38", "#0c0d10"].map(lin);
  const cA = lin(TA.renk), cA2 = lin(TA.renk2), cB = lin(TB.renk), cB2 = lin(TB.renk2);
  const kabart = (() => { const n = 64, v = Array.from({ length: n * 64 }, () => ras()); return (s, r) => { s = ((s % 384) + 384) % 384 / 6; r = r / 3.2; const i = Math.floor(s), j = Math.floor(r), f = s - i, g = r - j, q = (a, b) => v[((a % n) + n) % n + (((b % 64) + 64) % 64) * n], u = f * f * (3 - 2 * f), w = g * g * (3 - 2 * g); return karis(karis(q(i, j), q(i + 1, j), u), karis(q(i, j + 1), q(i + 1, j + 1), u), w); }; })();
  const deplasmanda = (p, f) => { const d = S.seyirci.deplasman || "kuzeydogu"; const kose = { kuzeydogu: 7, guneydogu: 1, guneybati: 3, kuzeybati: 5 }[d] ?? 7; return p === kose || (p === (kose + 7) % 8 && f > .86) || (p === (kose + 1) % 8 && f < .14); };
  for (const [ad, L, T] of [["alt", altS, ALT], ["ust", ustS, UST]]) for (let p = 0; p < 8; p++) { const F = merdiven[ad](p); L.forEach((s, i) => { for (let b = 0; b < F.length - 1; b++) {
    const dK = s.d + .52, Lp = planBoy(p, dK), u0 = F[b] * Lp + .62, u1 = F[b + 1] * Lp - .62, n = Math.floor((u1 - u0) / .535), ad0 = (u1 - u0) / n;
    for (let k = 0; k < n; k++) {
      const f = (u0 + (k + .5) * ad0) / Lp; if (agizlar[ad].some((a) => a.p === p && i > a.r0 - 1 && i <= a.r1 && Math.abs(f - a.f) * Lp < AGIZ_EN / 2 + .42)) continue;
      const [x, z, nx, nz] = plan(p, f, dK), sG = planS(p, f, 10), dep = deplasmanda(p, f), kum = kabart(sG, i + (ad === "ust" ? 40 : 0)), yer = S.seyirci.doluluk; let dol = yer + (1 - yer) * .75; if (kum < (1 - yer) * 3.1 + .02) dol = yer * .38; if (ad === "ust" && i > 20) dol *= .9;
      const dolu = ras() < dol; koltuklar.push(x, s.y, z, nx, nz, dep ? 1 : 0, ras(), dolu ? 1 : 0);
      if (!dolu) continue;
      const ucta = p === 0 || p === 4, pay = dep ? .46 : ucta ? .36 : .19, kumR = kabart(sG * 1.7 + 90, i * 1.4 + 7); let rT; const kk = ras();
      // Takım rengi kümeler halinde toplanır; kumaşın solgunluğu ve koyuluğu kişiden kişiye değişir
      if (kk < pay * (.25 + 1.5 * puruz(.25, .75, kumR))) { const c = ras() < .82 ? (dep ? cB : cA) : dep ? cB2 : cA2, g = c[0] * .3 + c[1] * .55 + c[2] * .15, dy = karis(.48, .92, ras()), ko = karis(.45, 1.0, ras()); rT = c.map((v) => Math.min(.60, (g + (v - g) * dy) * ko)); } else { const k = karis(.6, 1.25, ras()), c = palet(); rT = c.map((v) => Math.min(.60, v * k * karis(.94, 1.06, ras()))); }
      const pt = PANT[Math.floor(ras() * PANT.length)], o = karis(-.03, .03, ras());
      kisiler.push([x - nx * .16 + -nz * o, s.y, z - nz * .16 + nx * o, nx, nz, Math.floor(ras() * 16), ras(), ras(), dep ? 1 : 0, ...rT, ...pt]);
      if (ras() < (gece ? .035 : .0)) telefonlar.push([x - nx * .45, s.y + karis(1.15, 1.45, ras()), z - nz * .45, ras(), ras(), 0]);
      if (ras() < .05) telefonlar.push([x - nx * .4, s.y + 1.35, z - nz * .4, ras(), ras(), 1]);
      if (ras() < (dep ? .012 : ucta ? .010 : .0025)) bayraklar.push([x - nx * .3, s.y + 1.0, z - nz * .3, ras(), ras() < .12 ? 1 : 0, dep ? 1 : 0, ras()]);
    }
  } }); }
  const oturan = kisiler.length;
  // Dolaşım alanında ayakta duranlar, saha kenarında yelekli görevliler ve fotoğrafçılar (takım 2: coşkuya katılmaz)
  const SARI = lin("#d8ff1f"), TURUNCU = lin("#ff6a1a");
  for (let p = 0; p < 8; p++) for (let k = 0; k < 22; k++) { if (ras() < .45) continue; const f = ras(), d = karis(19.6, 22, ras()), [x, z, nx, nz] = plan(p, f, d); kisiler.push([x, kY, z, nx, nz, Math.floor(ras() * 16), 0, ras(), 3, ...palet(), ...PANT[0]]); }
  for (let p = 0; p < 8; p++) { const n = p % 2 ? 2 : 9; for (let k = 0; k < n; k++) { const f = (k + .3 + ras() * .4) / n, [x, z, nx, nz] = plan(p, f, -1.0 + ras() * .5); if (z > 0 && Math.abs(x) < PANO_BOSLUK) continue; kisiler.push([x, 0, z, nx, nz, Math.floor(ras() * 16), 0, ras(), 3, ...(ras() < .7 ? SARI : TURUNCU), ...PANT[0]]); } }
  for (const p of [0, 4]) for (let k = 0; k < 16; k++) { const f = .5 + (k < 8 ? -1 : 1) * karis(.12, .42, ras()), [x, z, nx, nz] = plan(p, f, -2.0); kisiler.push([x, 0, z, nx, nz, Math.floor(ras() * 16), 0, ras(), 2, ...(ras() < .5 ? lin("#20242c") : lin("#7c8794")), ...PANT[1]]); }

  const kisiGeo = sakla(new THREE.InstancedBufferGeometry()); kisiGeo.setAttribute("position", new THREE.BufferAttribute(new Float32Array([-.5, 0, 0, .5, 0, 0, .5, 1, 0, -.5, 1, 0]), 3)); kisiGeo.setIndex([0, 1, 2, 0, 2, 3]);
  { const n = kisiler.length, a = new Float32Array(n * 4), b = new Float32Array(n * 4), c = new Float32Array(n * 4), e = new Float32Array(n * 3); kisiler.forEach((k, i) => { a.set([k[0], k[1], k[2], k[5]], i * 4); b.set([k[3], k[4], k[6], k[7]], i * 4); c.set([k[9], k[10], k[11], k[8]], i * 4); e.set([k[12], k[13], k[14]], i * 3); });
    kisiGeo.setAttribute("aA", new THREE.InstancedBufferAttribute(a, 4)); kisiGeo.setAttribute("aB", new THREE.InstancedBufferAttribute(b, 4)); kisiGeo.setAttribute("aC", new THREE.InstancedBufferAttribute(c, 4)); kisiGeo.setAttribute("aE", new THREE.InstancedBufferAttribute(e, 3)); kisiGeo.instanceCount = n; }
  const G_KALK = /* glsl */ `uniform float uCoskuA, uCoskuB; float coskuAl(float tk){ return tk < .5 ? uCoskuA : tk < 1.5 ? uCoskuB : 0.; } float kalkma(float cs, float es){ return smoothstep(es*.72, es*.72 + .14, cs); }`;
  const kisiMalz = sakla(new THREE.ShaderMaterial({
    side: THREE.DoubleSide, alphaToCoverage: true, uniforms: { ...O, uAt: { value: atlasR }, uMk: { value: atlasM }, uHazir: { value: varlik.seyirciRenk && varlik.seyirciMaske && !arkali ? 1 : 0 } },
    vertexShader: /* glsl */ `attribute vec4 aA, aB, aC; attribute vec3 aE; varying vec2 vUv, vUv2, vH; varying vec3 vIs, vTs, vPn, vW; varying float vArka, vGec, vOtur; ${G_ORTAK} ${G_KALK}
      float durusSec(float adim, float sd){ float h = kar1(adim*.37 + sd*91.); return h < .16 ? 1. : h < .70 ? 2. : 3.; }
      void main(){
        float tk = aC.w, cs = coskuAl(tk), es = aB.z, sd = aB.w; float k = kalkma(cs, es);
        // İki görüntü birden taşınır (A → B, vGec): oturuştan kalkış, duruş değişimi ve önden arkaya geçiş yumuşak olur
        float du0, du1, gec = 0.; float tt = uZaman*(1.1 + .7*sd) + sd*9., adim = floor(tt);
        if(tk > 2.5) du0 = du1 = 1.; else if(tk > 1.5) du0 = du1 = 0.; else { float dd = es > .965 ? 1. : 0.;
          if(k < .70){ du0 = dd; du1 = durusSec(adim, sd); gec = smoothstep(.30, .70, k); } else { du0 = durusSec(adim, sd); du1 = durusSec(adim + 1., sd); gec = smoothstep(.72, 1., fract(tt)); } if(du0 == du1) gec = 0.; }
        float yak = distance(cameraPosition, aA.xyz); if(tk < 1.5 && yak < 5. && uGorusAc > .5 && planSdf(cameraPosition.xz) > -1.){ du0 = du1 = 0.; gec = 0.; }
        float zip = k*cs*abs(sin(uZaman*(5.6 + es*1.6) + sd*6.283))*.30; float ge = (k < .5 ? k : (1.-k)*-.6)*.25;
        float olc = mix(.93,1.06,fract(sd*7.7)); vec3 P0 = aA.xyz; float cok = tk > 1.5 && tk < 2.5 ? 0. : cokme(P0.xz); P0.y -= cok;
        vec3 K = cameraPosition - (P0 + vec3(0.,.9,0.)); vec3 sag = normalize(vec3(K.z, 0., -K.x)); float dik = clamp(K.y/length(K),0.,1.); vec3 on = normalize(vec3(K.x,0.,K.z));
        vec3 yk = normalize(mix(vec3(0.,1.,0.), vec3(0.,1.,0.) - on*1.2, smoothstep(.45,.98,dik)));
        float kol = mix(du0 > 1.5 && du0 < 2.5 ? 1. : 0., du1 > 1.5 && du1 < 2.5 ? 1. : 0., gec); // havadaki kollar sallanır
        float sal = sin(uZaman*(.7+sd*.6) + sd*20.)*.018*(1.+cs*2.)*position.y + kol*sin(uZaman*(4.2+sd*1.8) + sd*40.)*.11*position.y*position.y;
        vec3 W = P0 + sag*(position.x*olc + sal) + yk*(position.y*2.*olc) + vec3(0., zip + ge, 0.);
        bool yok = false; if(tk < 1.5 || tk > 2.5){ float dd = planSdf(P0.xz); if(dd > 0.){ yok = aA.y > 10.7 ? gizli(P0,uGizleU) : gizli(P0,uGizleT); } } if(length(K) < 1.9) yok = true;
        // Kişi sahaya bakar: kamera arkasındaysa atlasın alt yarısı (arkadan görüntü)
        float ar = smoothstep(-.06, .06, dot(on.xz, aB.xy) + .16 + (fract(sd*5.3)-.5)*.16); vArka = ar; float ar0 = step(.5, ar), ar1 = ar0; if(gec == 0. && ar > .001 && ar < .999){ ar0 = 0.; ar1 = 1.; gec = ar; } vGec = gec; vOtur = mix(du0 < .5 ? 1. : 0., du1 < .5 ? 1. : 0., gec);
        float ux = (aA.w + .5 + position.x*.97*(fract(sd*3.3) > .5 ? 1. : -1.))/16., uy = 1. - mix(.006,.994,position.y); vUv = vec2(ux, 1. - (du0 + 4.*ar0 + uy)/8.); vUv2 = vec2(ux, 1. - (du1 + 4.*ar1 + uy)/8.); vH = vec2(position.x, position.y);
        vec3 N = normalize(vec3(-aB.x*.8, .62, -aB.y*.8)); vec3 Pi = aA.xyz + vec3(0.,1.1,0.); vIs = tribunIsigi(Pi, N, 1.);
        // Arkadan bakınca sahaya dönük yüzün ışığı değil, tepeden ve çevreden gelen ışık görünür
        vec3 isA = uGece > .5 ? vIs*.42 + vec3(.085,.090,.10) : uGunRenk*uGunYon.y*.55*gunesGolge(Pi) + uGokRenk*.42;
        vIs = mix(vIs*(uGece > .5 ? 1.58 : .66) + (uGece > .5 ? vec3(0.) : uGokRenk*.12), isA, ar) * mix(.62,1.18,fract(sd*17.3));
        if(planSdf(P0.xz) < 0.) vIs = uGece > .5 ? vec3(1.05) + uGokRenk*.6 : uGunRenk*.6*gunesGolge(P0+vec3(0.,1.,0.)) + uGokRenk;
        vTs = aC.rgb; vPn = aE; vW = W;
        gl_Position = yok ? vec4(2.,2.,2.,1.) : projectionMatrix*viewMatrix*vec4(W,1.); }`,
    fragmentShader: /* glsl */ `uniform sampler2D uAt, uMk; uniform float uHazir; varying vec2 vUv, vUv2, vH; varying vec3 vIs, vTs, vPn, vW; varying float vArka, vGec, vOtur; ${G_ORTAK}
      void main(){ vec2 gx = dFdx(vUv), gy = dFdy(vUv); vec4 t = textureGrad(uAt, vUv, gx, gy), m = textureGrad(uMk, vUv, gx, gy); if(vGec > .002){ t = mix(t, textureGrad(uAt, vUv2, gx, gy), vGec); m = mix(m, textureGrad(uMk, vUv2, gx, gy), vGec); }
        float a = t.a; float es = .40; float ka = clamp((a - es)/max(fwidth(a),.02) + .5, 0., 1.); if(ka < .04) discard;
        vec3 c = t.rgb/max(a,.02); vec3 mk = m.rgb/max(m.a,.02); float gc = mix(1.,2.2,uHazir), tis = clamp(mk.r*gc,0.,1.), pan = clamp(mk.g*gc,0.,1.-tis);
        vec3 o = c*mix(vec3(1.), vTs*1.55, tis); vec3 pc = mix(c, vec3(.07 + 5.*dot(c, vec3(.3,.5,.2))), uHazir); o = mix(o, pc*vPn*1.8 + .004, pan); // tek yüzlü hazır atlasın koyu pantolonu griye çekilip boyanır
        // Sıkışık sırada alt gövdeye az ışık düşer; oturanlarda karartma daha yukarı çıkar
        o = o + vec3(.004,.0042,.005); o *= vIs * mix(mix(.42,.34,vOtur), 1., smoothstep(.02, mix(.40,.56,vOtur), vH.y));
        gl_FragColor = vec4(pusla(o, vW), ka); }`,
  }));
  const kisiO = new THREE.Mesh(kisiGeo, kisiMalz); kisiO.frustumCulled = false; kisiO.name = "seyirci"; kok.add(kisiO);

  // Koltuklar: sırt + oturak (12 üçgen)
  { const g = sakla(new THREE.InstancedBufferGeometry()), kon = [], nor = [], ind = []; const ku = (x0, x1, y0, y1, z0, z1, eg) => { const q = (a, n) => { const i = kon.length / 3; a.forEach((v) => { kon.push(v[0], v[1], v[2] + (v[1] - y0) * eg); nor.push(...n); }); ind.push(i, i + 1, i + 2, i, i + 2, i + 3); };
      q([[x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]], [0, .2, 1]); q([[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0]], [0, 0, -1]); q([[x0, y1, z0], [x1, y1, z0], [x1, y1, z1], [x0, y1, z1]], [0, 1, 0]); };
    ku(-.225, .225, .40, .82, -.30, -.25, -.16); ku(-.215, .215, .36, .43, -.25, .12, 0);
    g.setAttribute("position", new THREE.BufferAttribute(new Float32Array(kon), 3)); g.setAttribute("normal", new THREE.BufferAttribute(new Float32Array(nor), 3)); g.setIndex(ind); const n = koltuklar.length / 8;
    const a = new Float32Array(n * 4), b = new Float32Array(n * 4); for (let i = 0; i < n; i++) { const k = koltuklar.slice(i * 8, i * 8 + 8); a.set([k[0], k[1], k[2], k[6]], i * 4); b.set([k[3], k[4], k[5], k[7]], i * 4); }
    g.setAttribute("aA", new THREE.InstancedBufferAttribute(a, 4)); g.setAttribute("aB", new THREE.InstancedBufferAttribute(b, 4)); g.instanceCount = n;
    const m = sakla(new THREE.ShaderMaterial({ side: THREE.DoubleSide, uniforms: { ...O, uR1: V3(...cA), uR2: V3(...cA.map((v, i) => karis(v, cA2[i], .82))), uR3: V3(...cB) },
      vertexShader: /* glsl */ `attribute vec4 aA, aB; uniform vec3 uR1, uR2, uR3; varying vec3 vI, vP, vC; ${G_ORTAK} void main(){ vec3 n = vec3(aB.x,0.,aB.y), t = vec3(-aB.y,0.,aB.x); bool bos = aB.w < .5; vec3 q = position; if(bos && q.y < .44){ float o = q.z + .25; q = vec3(q.x, .40 + o*.95, -.24 + (q.y-.36)*1.1 + .05); }
          vec3 W = aA.xyz - vec3(0.,cokme(aA.xz),0.) + t*q.x - n*q.z + n*.06; vec3 N = normalize(t*normal.x - n*normal.z + vec3(0.,normal.y,0.)); vP = W; vI = tribunIsigi(aA.xyz, N, bos ? .95 : .5); float u = planS_(aA.xz); vC = mix(uR1, uR2, step(.86, aA.w)); if(aB.z > .5) vC = uR1; vC = vC*mix(.45,.72,fract(aA.w*9.));
          bool yok = aA.y > 10.7 ? gizli(aA.xyz,uGizleU) : gizli(aA.xyz,uGizleT); if(uGorusAc > .5 && distance(W, cameraPosition) < 1.2) yok = true; if(!bos && distance(cameraPosition, W) > 48.) yok = true; gl_Position = yok ? vec4(2.,2.,2.,1.) : projectionMatrix*viewMatrix*vec4(W,1.); }`.replace("float u = planS_(aA.xz); ", ""),
      fragmentShader: `varying vec3 vI, vP, vC; ${G_ORTAK} void main(){ gl_FragColor = vec4(pusla(vC*vI*(gl_FrontFacing ? 1. : .8) + vI*.012, vP), 1.); }` }));
    const o = new THREE.Mesh(g, m); o.frustumCulled = false; o.name = "koltuk"; kok.add(o); }

  // ── Bayraklar: tribün + köşe bayrakları ──
  { const k = []; const DS = [[cA, cA2], [cB, cB2]];
    bayraklar.forEach(([x, y, z, s, buyuk, tk, s2]) => k.push({ p: [x, y, z], w: buyuk ? 3.4 : karis(1.0, 1.6, s2), h: buyuk ? 2.3 : karis(.7, 1.05, s2), direk: buyuk ? 3.6 : karis(1.5, 2.1, s), s, tk, r1: DS[tk][0], r2: DS[tk][1], ds: Math.floor(s2 * 4) }));
    for (const sx of [-1, 1]) for (const sz of [-1, 1]) k.push({ p: [sx * 52.5, 0, sz * 34], w: .42, h: .32, direk: 1.55, s: .3 + sx * .1 + sz * .05, tk: 4, r1: cA, r2: [.9, .75, .05], ds: 5 });
    const g = sakla(new THREE.InstancedBufferGeometry()), kon = [], ind = []; const nx = 14; for (let i = 0; i <= nx; i++) for (let j = 0; j <= 4; j++) kon.push(i / nx, j / 4, 0); for (let i = 0; i < nx; i++) for (let j = 0; j < 4; j++) { const a = i * 5 + j; ind.push(a, a + 5, a + 6, a, a + 6, a + 1); }
    const b0 = kon.length / 3; kon.push(-.5, 0, 1, .5, 0, 1, .5, 1, 1, -.5, 1, 1); ind.push(b0, b0 + 1, b0 + 2, b0, b0 + 2, b0 + 3); g.setAttribute("position", new THREE.BufferAttribute(new Float32Array(kon), 3)); g.setIndex(ind);
    const n = k.length, A = new Float32Array(n * 4), B = new Float32Array(n * 4), C = new Float32Array(n * 4), D = new Float32Array(n * 4); k.forEach((q, i) => { A.set([...q.p, q.s], i * 4); B.set([q.w, q.h, q.direk, q.tk], i * 4); C.set([...q.r1, q.ds], i * 4); D.set([...q.r2, 0], i * 4); });
    [["aA", A], ["aB", B], ["aC", C], ["aD", D]].forEach(([ad, v]) => g.setAttribute(ad, new THREE.InstancedBufferAttribute(v, 4))); g.instanceCount = n;
    const m = sakla(new THREE.ShaderMaterial({ side: THREE.DoubleSide, uniforms: { ...O }, vertexShader: /* glsl */ `attribute vec4 aA, aB, aC, aD; varying vec3 vP, vI, vR1, vR2; varying vec4 vU; ${G_ORTAK} ${G_KALK}
        void main(){ float cs = coskuAl(aB.w), s = aA.w; bool kose = aB.w > 3.5; float t = uZaman; float hiz = kose ? 1.6 : mix(1.2,3.6,cs); float sal = kose ? 0. : sin(t*hiz + s*20.)*mix(.18,.62,cs); vec2 yy = kose ? normalize(vec2(.8,.45)) : vec2(cos(s*50.),sin(s*50.));
          vec3 dir = normalize(vec3(sal*yy.y*.8, 1., -sal*yy.x*.8)); vec3 A0 = aA.xyz - vec3(0., kose ? 0. : cokme(aA.xz), 0.); vec3 tepe = A0 + dir*aB.z; vec3 W; float yakinB = kose ? 1. : smoothstep(.7, 1.3, distance(tepe, cameraPosition)/(uBayrakUzak*(aB.x > 2.5 ? 2.4 : 1.))); float dal = 0.;
          if(position.z > .5){ vec3 K = cameraPosition - A0; vec3 sg = normalize(vec3(K.z,0.,-K.x)); float ww = max(kose ? .03 : .028, length(K)*uPiksel*1.0); W = A0 + dir*position.y*aB.z + sg*position.x*ww; vU = vec4(0.,position.y,2.,0.); }
          else { float u = position.x, v = position.y; dal = sin(u*6.5 - t*6.*(.7+.5*cs) + s*30. + v*1.2)*.16*u + sin(u*12. - t*9. + s*9.)*.05*u; vec3 e = normalize(vec3(yy.x, -.16 - .12*(1.-cs), yy.y)); vec3 dk = vec3(-yy.y,0.,yy.x); W = tepe - dir*(1.-v)*aB.y + e*u*aB.x + dk*dal*aB.x; vU = vec4(u,v,aC.w,dal); }
          W = mix(A0, W, yakinB); // kameranın önünden geçen bayrak iner
          vP = W; vR1 = aC.rgb; vR2 = aD.rgb; vec3 N = normalize(vec3(-yy.y,.35,yy.x) + vec3(yy.x,0.,yy.y)*cos(position.x*6.5 - t*6. + s*30.)*.6); if(planSdf(aA.xz) < -1.) vI = uGece > .5 ? vec3(1.15) + uGokRenk*.6 : uGunRenk*.6*gunesGolge(W) + uGokRenk; else vI = (tribunIsigi(W, N, 1.) + tribunIsigi(W, -N, 1.))*.75; vI *= .82 + .9*dal/.2*.35;
          bool yok = false; if(planSdf(aA.xz) > 0.){ yok = aA.y > 10.7 ? gizli(aA.xyz,uGizleU) : gizli(aA.xyz,uGizleT); if(gorusKapatir(tepe, 2.)) yok = true; } gl_Position = yok ? vec4(2.,2.,2.,1.) : projectionMatrix*viewMatrix*vec4(W,1.); }`,
      fragmentShader: /* glsl */ `varying vec3 vP, vI, vR1, vR2; varying vec4 vU; ${G_ORTAK} void main(){ vec3 c; float u = vU.x, v = vU.y; int d = int(vU.z + .5); if(vU.z > 1.5 && vU.z < 2.5 && vU.x == 0. && vU.w == 0.) c = vec3(.5);
          else if(d == 0) c = mix(vR1, vR2, step(.333,v)*step(v,.667)); else if(d == 1) c = mix(vR1, vR2, step(.5,v)); else if(d == 3) c = mix(vR1, vR2, step(.5,fract(u*2.5))); else if(d == 5) c = mix(vR1, vR2, step(.5, fract(floor(u*2.)*.5 + floor(v*2.)*.5))); else c = vR1; if(vU.z > 1.5 && vU.z < 2.5 && !(vU.x == 0. && vU.w == 0.)) c = mix(vR1, vR2, smoothstep(-fwidth(v), fwidth(v), max(.5-u*.75,0.) - abs(v-.5)*1.1));
          gl_FragColor = vec4(pusla(c*vI*.95, vP), 1.); }` }));
    const o = new THREE.Mesh(g, m); o.frustumCulled = false; o.name = "bayrak"; kok.add(o); }

  // ── Kaleler ──
  const direkMalz = [], agU = { uVur: { value: new THREE.Vector4(0, 0, 0, 0) }, uVur2: { value: new THREE.Vector4(0, 0, 0, 0) } };
  const KALE = { G: 7.32, H: 2.44, derinUst: 1.75, derinAlt: 2.15 };
  { const beyaz = sakla(new THREE.MeshStandardMaterial({ color: 0xf2f4f5, roughness: .32, metalness: .0 })), siyah = sakla(new THREE.MeshStandardMaterial({ color: 0x15171a, roughness: .55 })), ip = sakla(new THREE.MeshStandardMaterial({ color: 0xd9dcde, roughness: .9 }));
    direkMalz.push(beyaz, ip);
    const cy = sakla(new THREE.CylinderGeometry(1, 1, 1, 24, 1)), dirsek = sakla(new THREE.SphereGeometry(.06, 20, 14)), Yk = new THREE.Vector3(0, 1, 0);
    const boru = (a, b, r, m, golgeli = true) => { const A = new THREE.Vector3(...a), B = new THREE.Vector3(...b), o = new THREE.Mesh(cy, m), d = B.clone().sub(A), L = d.length(); o.position.copy(A).addScaledVector(d, .5); o.scale.set(r, L, r); o.quaternion.setFromUnitVectors(Yk, d.normalize()); o.castShadow = golgeli; o.receiveShadow = true; kok.add(o); return o; };
    const kon = [], uv = [], ag = [], ind = [];
    for (const k of [1, -1]) {
      const X = (x) => k * (52.5 + x), W = KALE.G / 2 + .06, H = KALE.H + .06;
      for (const s of [-1, 1]) { boru([X(-.06), 0, s * W], [X(-.06), H, s * W], .06, beyaz); { const q = new THREE.Mesh(dirsek, beyaz); q.position.set(X(-.06), H, s * W); q.castShadow = true; kok.add(q); } boru([X(3.3), 0, s * 4.35], [X(3.3), 2.75, s * 4.35], .055, siyah); boru([X(KALE.derinUst), H - .02, s * W], [X(3.3), 2.70, s * 4.35], .007, ip, false); boru([X(.05), .03, s * W], [X(KALE.derinAlt), .03, s * W], .03, beyaz); boru([X(.02), H, s * W], [X(.30), H, s * W], .02, beyaz, false); }
      boru([X(-.06), H, -W], [X(-.06), H, W], .06, beyaz); boru([X(KALE.derinAlt), .03, -W], [X(KALE.derinAlt), .03, W], .03, beyaz);
      // Ağ panelleri: konum (x,y,z), uv metre, ag: (serbestlik, dış yön türü)
      const izgara = (nu, nv, fn) => { const i0 = kon.length / 3; for (let i = 0; i <= nu; i++) for (let j = 0; j <= nv; j++) { const q = fn(i / nu, j / nv); kon.push(...q.p); uv.push(...q.u); ag.push(...q.a); } for (let i = 0; i < nu; i++) for (let j = 0; j < nv; j++) { const a = i0 + i * (nv + 1) + j; ind.push(a, a + nv + 1, a + nv + 2, a, a + nv + 2, a + 1); } };
      const sB = (v) => Math.sin(Math.PI * v), kenar = (u) => Math.min(1, .25 + sB(u) * 3), arkaX = (v) => karis(KALE.derinAlt, KALE.derinUst, v), sar = (v) => .10 * sB(v) + .16 * Math.exp(-v * 7) * (1 - Math.exp(-v * 40));
      izgara(56, 26, (u, v) => ({ p: [X(arkaX(v) + sar(v) * (0.5 + .5 * Math.sin(u * 9 + 1) * .4) * Math.min(1, sB(u) * 4)), v * (H - .02) - .10 * sB(u) * v * v, karis(-W, W, u)], u: [u * 2 * W, v * 2.5], a: [Math.min(1, v * 6) * (v > .97 ? .75 : 1) * kenar(u), k] }));
      izgara(56, 14, (u, v) => { const x = v * KALE.derinUst; return { p: [X(x), H - .02 - (.05 * sB(v) + .10 * v * v * sB(u) + .05 * sB(v) * sB(u) + .02 * sB(v) * Math.sin(u * 40)), karis(-W, W, u)], u: [u * 2 * W, x + 7.1], a: [v * v * .75 * kenar(u), k] }; });
      // arka üst kenarın ipi: ağla birlikte sarkar ve sallanır (uv altıgenin çizgisinde sabit: dolu renk)
      for (const [dx, dy] of [[.007, 0], [0, .007]]) izgara(56, 1, (u, v) => ({ p: [X(KALE.derinUst + (v * 2 - 1) * dx), H - .02 - .10 * sB(u) + (v * 2 - 1) * dy, karis(-W, W, u)], u: [0, .09959], a: [.75 * kenar(u), k] }));
      for (const s of [-1, 1]) izgara(16, 22, (u, v) => { const x = u * arkaX(v); return { p: [X(x), v * (H - .02) - .05 * sB(u) * v, s * (W + (.05 * sB(u) + .02 * Math.sin(v * 9)) * sB(v * .9 + .05))], u: [x + 11.3, v * 2.5], a: [u * u * Math.min(1, v * 6), k] }; });
    }
    const g = sakla(new THREE.BufferGeometry()); g.setAttribute("position", new THREE.BufferAttribute(new Float32Array(kon), 3)); g.setAttribute("uv", new THREE.BufferAttribute(new Float32Array(uv), 2)); g.setAttribute("aAg", new THREE.BufferAttribute(new Float32Array(ag), 2)); g.setIndex(ind);
    const m = sakla(new THREE.ShaderMaterial({ side: THREE.DoubleSide, transparent: true, depthWrite: false, uniforms: { ...O, ...agU, uHex: { value: S.file === "kare" ? 0 : 1 } },
      vertexShader: /* glsl */ `attribute vec2 aAg; varying vec2 vU; varying vec3 vP; uniform vec4 uVur, uVur2; // uVur: x (kale), y, z, itme(m); uVur2: dalga genliği, dalga evresi, yarıçap, -
        void main(){ vec3 P = position; float ruz = sin(uZaman_*1.3 + P.z*1.1 + P.y*2.)*.006*aAg.x; P.x += ruz*aAg.y;
          if(uVur.x*aAg.y > .5){ vec3 M = vec3(aAg.y*(52.5 + mix(2.15,1.75,clamp(uVur.y/2.5,0.,1.))), uVur.y, uVur.z); vec3 D = P - M; float r = length(D*vec3(.8,1.,1.)); float s = uVur2.z; float b = exp(-r*r/(2.*s*s)); float sv = 1./(1.+pow(r/(s*1.6),2.));
            float it = uVur.w*(b*.72 + sv*.28)*aAg.x; float dl = uVur2.x*sin(r*5.5 - uVur2.y)*exp(-r*.75)*aAg.x*smoothstep(0.,.5,r); P.x += aAg.y*(it + dl); P.yz -= D.yz*(b*.30*uVur.w)*aAg.x; P.y = max(P.y,.01); }
          vU = uv; vP = P; gl_Position = projectionMatrix*viewMatrix*vec4(P,1.); }`.replace(/uZaman_/g, "uZamanA"),
      fragmentShader: /* glsl */ `varying vec2 vU; varying vec3 vP; uniform float uHex; ${G_ORTAK}
        float kapla(float d, float h, float f){ return clamp((d+h)/f+.5,0.,1.) - clamp((d-h)/f+.5,0.,1.); }
        void main(){ const float C = .115, hw = .0021; vec2 px = vec2(length(vec2(dFdx(vU.x),dFdy(vU.x))), length(vec2(dFdx(vU.y),dFdy(vU.y)))); float f = max(max(px.x,px.y),1e-4), kap, e;
          if(uHex > .5){ vec2 s = vec2(1.,1.7320508), p = vU/C; vec4 hC = floor(vec4(p, p - vec2(.5,1.))/s.xyxy) + .5; vec4 h = vec4(p - hC.xy*s, p - (hC.zw + .5)*s); vec2 q = dot(h.xy,h.xy) < dot(h.zw,h.zw) ? h.xy : h.zw; q = abs(q); e = (.5 - max(dot(q, s*.5), q.x))*C; kap = kapla(e, hw, f); }
          else { vec2 p = abs(fract(vU/C) - .5); p = (.5 - p)*C; e = min(p.x,p.y); kap = max(kapla(p.x,hw,max(px.x,1e-4)), kapla(p.y,hw,max(px.y,1e-4))); }
          float ort = 4.4*hw/C; kap = mix(kap, ort, smoothstep(C*.35, C*1.1, f));
          vec3 Ng = normalize(cross(dFdx(vP), dFdy(vP))), V = normalize(cameraPosition - vP); float egik = clamp(1./max(abs(dot(Ng,V)),.25), 1., 3.2); kap = clamp(kap*mix(1.15, 1.15*egik, smoothstep(C*.02,C*.5,f)), 0., .92);
          vec3 is = uGece > .5 ? vec3(.92,.95,1.) + uGokRenk*.5 : uGunRenk*.42*gunesGolge(vP) + uGokRenk*.95; float si = mix(sqrt(max(1. - e*e/(hw*hw),.12)), .82, smoothstep(hw*.4,hw*2.,f));
          vec3 c = vec3(.80,.82,.83)*is*si; if(kap < .004) discard; gl_FragColor = vec4(pusla(c, vP), kap); }` }));
    m.vertexShader = m.vertexShader.replace("attribute vec2 aAg;", "attribute vec2 aAg; uniform float uZaman;").replace("uZamanA", "uZaman");
    const o = new THREE.Mesh(g, m); o.name = "file"; o.renderOrder = 5; o.frustumCulled = false; kok.add(o); }
  // Ağın t anındaki çukuru (metre): t'nin saf fonksiyonu. Hızlı dolar, sönümlü salınır.
  function agCukuru(t, v) { if (!v) return 0; const y = t - v.t0; if (y <= 0) return 0; const G = .30 + .75 * sik(v.guc ?? .7, 0, 1.3), dol = .12; return y < dol ? G * Math.sin(y / dol * Math.PI / 2) : G * (.82 * Math.exp(-(y - dol) * 2.6) * Math.cos((y - dol) * 8.2) + .18 * Math.exp(-(y - dol) * .9)); }

  // ── Gök ──
  { const m = sakla(new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false, uniforms: { ...O, uGurultu: { value: gurultu } }, vertexShader: `varying vec3 vY; void main(){ vY = position; vec4 p = projectionMatrix*viewMatrix*vec4(position*1. + cameraPosition, 1.); gl_Position = p.xyww; }`,
      fragmentShader: /* glsl */ `varying vec3 vY; uniform sampler2D uGurultu; ${G_ORTAK} void main(){ vec3 d = normalize(vY); float h = max(d.y, 0.); vec3 c;
        if(uGece > .5){ c = mix(vec3(.022,.028,.044), vec3(.0045,.0060,.0125), smoothstep(0.,.7,h)); vec2 q = d.xz/(h+.25); float b = texture2D(uGurultu, q*.10).r*.6 + texture2D(uGurultu, q*.31+.2).g*.4; c += vec3(.022,.021,.024)*smoothstep(mix(.45,.20,uBulut),.85,b)*(1.-h*.6)*smoothstep(.0,.22,d.y)*(1.+uBulut);
          if(uAlaca > .001){ float bat = .5 + .5*dot(d.xz/max(length(d.xz),1e-3), uBatYon), gun = smoothstep(.45,.95,uAlaca);   // batıya doğru sıcak, tepede derin mavi
            vec3 tepe = mix(vec3(.20,.46,1.22), vec3(.46,.70,1.10), gun), ufuk = mix(mix(vec3(.46,.62,1.05), vec3(3.0,1.25,.46), bat*bat*bat), mix(vec3(.95,1.,1.1), vec3(1.8,1.35,.95), bat*bat), gun);
            vec3 a = mix(ufuk, tepe, pow(smoothstep(-.02,.62,h), .7)); vec2 q2 = d.xz/(h+.16); float bk = texture2D(uGurultu, q2*.055+.13).r*.58 + texture2D(uGurultu, q2*.19+.4).g*.29 + texture2D(uGurultu, q2*.6).b*.13;
            vec3 bAlt = mix(mix(vec3(.34,.50,.86), vec3(.66,.72,.84), gun), mix(vec3(1.9,.88,.52), vec3(1.05,1.02,1.), gun), bat*bat*bat*(1.-h)*.9)*mix(.55,1.15,smoothstep(.30,.75,bk));   // bulutun altı batıdan ısınır
            a = mix(a, bAlt, smoothstep(mix(.60,.18,uBulut), mix(.80,.46,uBulut), bk)*mix(.55,.96,uBulut)); c += a*uAlacaL; } }
        else { float s = max(dot(d,uGunYon),0.); c = mix(vec3(.62,.72,.85), vec3(.12,.27,.62), pow(h,.55)); c += vec3(1.,.8,.5)*pow(s,8.)*.16; vec2 q = d.xz/(h+.12); float b = texture2D(uGurultu, q*.07).r*.62 + texture2D(uGurultu, q*.23+.4).g*.26 + texture2D(uGurultu, q*.7).b*.12; float bl = smoothstep(.50,.74,b)*smoothstep(.0,.18,h); c = mix(c, vec3(1.05,1.05,1.06)*mix(1.,.72,smoothstep(.6,.9,b)) + pow(s,6.)*.4, bl*.85); c += vec3(60.,54.,44.)*smoothstep(.99955,.9998,s); c *= 1.05;
          if(uBulut > .001){ vec2 q3 = d.xz/(h+.18); float b3 = texture2D(uGurultu, q3*.045+.21).r*.56 + texture2D(uGurultu, q3*.15+.4).g*.28 + texture2D(uGurultu, q3*.47).b*.16;
            vec3 g = mix(vec3(.90,.92,.94), vec3(.70,.74,.80), pow(h,.6))*mix(.72,1.16,smoothstep(.28,.72,b3)); c = mix(c, g, smoothstep(0.,.75,uBulut)*mix(1.,smoothstep(.34,.52,b3),1.-uBulut)); } }
        c = mix(vec3(.016,.019,.025)*(uGece > .5 ? 1. : 2.4), c, smoothstep(-.05,-.01,d.y));   // ufkun altı: dikey kadrajda tribünün dibinden gök görünmesin
        gl_FragColor = vec4(c, 1.); }` }));
    const o = new THREE.Mesh(sakla(new THREE.SphereGeometry(200, 32, 20)), m); o.frustumCulled = false; o.renderOrder = -10; o.name = "gok"; kok.add(o); }

  // ── Çatı ışıkları: armatür + parıltı + hüzme; telefon ışıkları ve flaşlar ──
  { const lam = []; const LD = CATI.icD - .32, LY = CATI.icY - .42; // alın bandının sahaya bakan yüzünde, iki sıra
    for (let p = 0; p < 8; p++) { const L = planBoy(p, LD), n = Math.round(L / 2.05); for (let i = 0; i < n; i++) { if (p % 2 === 0 ? i % 11 >= 9 : i % 5 >= 2) continue; const [x, z, nx, nz] = plan(p, (i + .5) / n, LD); lam.push([x, LY + (i % 2) * .0, z, nx, nz, ras()]); if (p % 2 === 0) lam.push([x + nx * .06, LY - .72, z + nz * .06, nx, nz, ras()]); } }
    const Lb = yiginYap(THREE); lam.forEach(([x, y, z, nx, nz]) => { const e = .52, h = .42; const u = [nx * .55, .83, nz * .55], o = [-nx * .83, -.55, -nz * .83], P = (a, b, c) => [x - nz * a + u[0] * b + o[0] * c, y + u[1] * b + o[1] * c, z + nx * a + u[2] * b + o[2] * c];
      Lb.dort(P(-e, -h, 0), P(e, -h, 0), P(e, h, 0), P(-e, h, 0), { r: [1, 1, 1], tur: 1 }, [[-1, -1], [1, -1], [1, 1], [-1, 1]]); const K0 = { r: [.10, .10, .11], tur: 0 }; Lb.dort(P(-e, -h, -.22), P(e, -h, -.22), P(e, h, -.22), P(-e, h, -.22), K0); Lb.dort(P(-e, h, 0), P(e, h, 0), P(e, h, -.22), P(-e, h, -.22), K0); Lb.dort(P(-e, -h, 0), P(e, -h, 0), P(e, -h, -.22), P(-e, -h, -.22), K0); });
    const m = sakla(new THREE.ShaderMaterial({ side: THREE.DoubleSide, uniforms: { ...O }, vertexShader: `attribute vec3 aOz; attribute vec2 aUv; varying vec3 vP, vN; varying float vT; varying vec2 vU; void main(){ vP = position; vN = normal; vT = aOz.x; vU = aUv; gl_Position = projectionMatrix*viewMatrix*vec4(position,1.); }`,
      fragmentShader: `varying vec3 vP, vN; varying float vT; varying vec2 vU; uniform float uLamba; ${G_ORTAK} void main(){ if(gizli(vP,uGizleC) || gorusKapatir(vP, 2.5) || catiUstten(vP)) discard; vec3 V = normalize(cameraPosition - vP); vec2 n = planNorm(vP.xz); vec3 c = vec3(.03); if(vT > .5){ float a = max(dot(V, normalize(vec3(-n.x*.83,-.55,-n.y*.83))),0.); float g = smoothstep(1.25,.2,length(max(abs(vU)-vec2(.35),0.))*1.6); c = uGece > .5 ? vec3(1.,1.02,1.06)*(1.5 + 13.*pow(a,1.5))*g*uLamba + .05 : vec3(.10,.11,.125); } gl_FragColor = vec4(pusla(c, vP),1.); }` }));
    const o = new THREE.Mesh(sakla(Lb.bitir()), m); o.frustumCulled = false; o.name = "lamba"; kok.add(o);
    if (gece) {
      // Parıltı: her armatürde kameraya dönük yumuşak hale + ince yıldız. Hüzme: ışık kümelerinden sahaya soluk koniler
      const g = sakla(new THREE.InstancedBufferGeometry()); g.setAttribute("position", new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0]), 3)); g.setIndex([0, 1, 2, 0, 2, 3]);
      const a = new Float32Array(lam.length * 4), b = new Float32Array(lam.length * 2); lam.forEach((l, i) => { a.set([l[0] - l[3] * .3, l[1] - .15, l[2] - l[4] * .3, l[5]], i * 4); b.set([l[3], l[4]], i * 2); }); g.setAttribute("aA", new THREE.InstancedBufferAttribute(a, 4)); g.setAttribute("aB", new THREE.InstancedBufferAttribute(b, 2)); g.instanceCount = lam.length;
      const mh = sakla(new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, uniforms: { ...O }, vertexShader: `attribute vec4 aA; attribute vec2 aB; uniform float uLamba; varying vec2 vU; varying float vG; ${G_ORTAK} void main(){ vec3 K = cameraPosition - aA.xyz; float L = length(K); K /= L; vec3 s = normalize(vec3(K.z,0.,-K.x)), u = cross(K, s); float a = max(dot(K, normalize(vec3(-aB.x*.83,-.55,-aB.y*.83))),0.); vG = pow(a,1.7)*uLamba; float r = mix(1.1,2.2,a)*(1. + L*.012); if(gizli(aA.xyz,uGizleC) || catiUstten(aA.xyz)) r = 0.; vU = position.xy; gl_Position = projectionMatrix*viewMatrix*vec4(aA.xyz + K*.6 + (s*position.x + u*position.y)*r, 1.); }`,
        fragmentShader: `varying vec2 vU; varying float vG; void main(){ float r = length(vU); if(r > 1.) discard; float h = pow(1.-r,3.)*.55 + .05*pow(1.-r,1.2); float y = max(0.,1.-abs(vU.x*vU.y)*160.)*pow(1.-r,2.5)*.22; gl_FragColor = vec4(vec3(.86,.93,1.05)*(h*.62 + y)*vG, 1.); }` }));
      const oh = new THREE.Mesh(g, mh); oh.frustumCulled = false; oh.renderOrder = 20; oh.name = "hale"; kok.add(oh);
      const kume = []; for (let p = 0; p < 8; p++) { const n = p % 2 ? 1 : p % 4 === 0 ? 4 : 6; for (let i = 0; i < n; i++) { const f = (i + .5) / n, [x, z, nx, nz] = plan(p, f, LD); kume.push([x, LY, z, x - nx * 34, 2, z - nz * 34, planBoy(p, LD) / n * .5]); } }
      const gk = sakla(new THREE.InstancedBufferGeometry()); gk.setAttribute("position", new THREE.BufferAttribute(new Float32Array([-1, 0, 0, 1, 0, 0, 1, 1, 0, -1, 1, 0]), 3)); gk.setIndex([0, 1, 2, 0, 2, 3]); const c1 = new Float32Array(kume.length * 4), c2 = new Float32Array(kume.length * 3); kume.forEach((q, i) => { c1.set([q[0], q[1], q[2], q[6]], i * 4); c2.set([q[3], q[4], q[5]], i * 3); }); gk.setAttribute("aA", new THREE.InstancedBufferAttribute(c1, 4)); gk.setAttribute("aB", new THREE.InstancedBufferAttribute(c2, 3)); gk.instanceCount = kume.length;
      const mk = sakla(new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, uniforms: { ...O }, vertexShader: `attribute vec4 aA; attribute vec3 aB; uniform float uLamba; varying vec2 vU; varying float vG; ${G_ORTAK} void main(){ vec3 e = normalize(aB - aA.xyz); vec3 M = mix(aA.xyz,aB,.4); vec3 K = normalize(cameraPosition - M); vec3 s = normalize(cross(e,K)); float y = position.y; float w = mix(aA.w*.55, 15., y); vU = vec2(position.x, y); vG = uLamba*(1.-pow(abs(dot(e,K)),3.)) * smoothstep(3.,20.,distance(cameraPosition,M)); if(gizli(aA.xyz,uGizleC) || catiUstten(aA.xyz)) vG = 0.; gl_Position = projectionMatrix*viewMatrix*vec4(mix(aA.xyz,aB,y) + s*position.x*w, 1.); }`,
        fragmentShader: `varying vec2 vU; varying float vG; void main(){ float a = exp(-vU.x*vU.x*4.5)*smoothstep(1.,.86,abs(vU.x)); float b = pow(clamp(1.-vU.y,0.,1.),1.6)*smoothstep(0.,.03,vU.y); gl_FragColor = vec4(vec3(.62,.74,.95)*a*b*max(vG,0.)*.034, 1.); }` }));
      const ok = new THREE.Mesh(gk, mk); ok.frustumCulled = false; ok.renderOrder = 19; ok.name = "huzme"; kok.add(ok);
    }
    // Telefon (0) ve flaş (1)
    const gt = sakla(new THREE.InstancedBufferGeometry()); gt.setAttribute("position", new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0]), 3)); gt.setIndex([0, 1, 2, 0, 2, 3]); const nt = telefonlar.length, a = new Float32Array(nt * 4), b = new Float32Array(nt * 2); telefonlar.forEach((q, i) => { a.set(q.slice(0, 4), i * 4); b.set([q[4], q[5]], i * 2); }); gt.setAttribute("aA", new THREE.InstancedBufferAttribute(a, 4)); gt.setAttribute("aB", new THREE.InstancedBufferAttribute(b, 2)); gt.instanceCount = nt;
    const mt = sakla(new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, uniforms: { ...O }, vertexShader: `attribute vec4 aA; attribute vec2 aB; uniform float uCoskuA, uCoskuB, uLamba; varying vec2 vU; varying vec3 vC; ${G_ORTAK} void main(){ vec3 P = aA.xyz; float yk0 = P.y; P.y -= cokme(P.xz); vec3 K = cameraPosition - P; float L = length(K); K /= L; vec3 s = normalize(vec3(K.z,0.,-K.x)), u = cross(K,s); float cs = max(uCoskuA,uCoskuB); float g, r; vec2 n = planNorm(P.xz); float a = max(dot(K.xz,-n),0.); P += vec3(-n.x,0.,-n.y)*.15; P.y += cs*.35*abs(sin(uZaman*4. + aA.w*30.));
          if(aB.y < .5){ g = step(aB.x, .30 + .6*cs)*(.7+.3*sin(uZaman*2. + aA.w*40.))*1.7*a; r = .055 + L*.0011; vC = vec3(.85,.93,1.05); }
          else { float per = mix(.55,.14,cs); float tk = uZaman/per + aA.w*37.; float i = floor(tk), f = fract(tk)*per; float yan = step(kar1(i*.71 + aA.w*113.), mix(.0035,.045,cs)); g = yan*exp(-f*26.)*(uGece > .5 ? 8. : 4.)*a; r = .10 + L*.0036; vC = vec3(1.,1.02,1.08); }
          if((yk0 > 11. ? gizli(P,uGizleU) : gizli(P,uGizleT)) || L < 3.) g = 0.; if(g < .002) r = 0.; vC *= g*uLamba; vU = position.xy; gl_Position = projectionMatrix*viewMatrix*vec4(P + K*.25 + (s*position.x + u*position.y)*r, 1.); }`,
      fragmentShader: `varying vec2 vU; varying vec3 vC; void main(){ float r = length(vU); if(r > 1.) discard; gl_FragColor = vec4(vC*(pow(1.-r,5.)*.45 + exp(-r*r*70.)*1.2 + pow(max(0.,1.-abs(vU.x*vU.y)*60.),2.)*pow(1.-r,3.)*.25), 1.); }` }));
    const ot = new THREE.Mesh(gt, mt); ot.frustumCulled = false; ot.renderOrder = 18; ot.name = "telefon"; kok.add(ot); }

  // ── Yağmur: kamerayı izleyen kutuda dolaşan damlalar. Oyun zamanıyla düşer; zaman donunca havada asılı kalır ──
  let yagU = null, yagO = null;                                                  // yagmurHazir: damlalar kurulu ama görünmez bekler; yagmurAyarla(0…1) açar
  if (yagmur > .001 || S.yagmurHazir) {
    const n = Math.round([4000, 9000, 16000][K] * karis(.35, 1, S.yagmurHazir ? 1 : yagmur)), r = uretec(S.tohum * 17 + 3), a = new Float32Array(n * 4); for (let i = 0; i < n * 4; i++) a[i] = r();
    const g = sakla(new THREE.InstancedBufferGeometry()); g.setAttribute("position", new THREE.BufferAttribute(new Float32Array([-1, 0, 0, 1, 0, 0, 1, 1, 0, -1, 1, 0]), 3)); g.setIndex([0, 1, 2, 0, 2, 3]); g.setAttribute("aA", new THREE.InstancedBufferAttribute(a, 4)); g.instanceCount = n;
    const m = sakla(new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, uniforms: { ...O, uYagG: { value: karis(.45, 1, yagmur) } }, vertexShader: `attribute vec4 aA; uniform float uYagG; varying vec2 vU; varying float vG; ${G_ORTAK} void main(){
        float uzak = step(.62, aA.w), w = fract(aA.w*7.3); vec3 B = mix(vec3(26., 15., 26.), vec3(92., 44., 92.), uzak), hiz = vec3(.9, -8.2 - w*1.8, .5), C = cameraPosition;  /* %38'i geniş kutuda: uzak çekimde de yağmur görünsün */ vec3 P = C + (fract(aA.xyz + (hiz*uZaman - C)/B) - .5)*B; vec3 y = normalize(hiz), K = C - P; float L = length(K); K /= max(L,1e-3);
        vec3 s = normalize(cross(y, K)); float en = max(.0016, L*uPiksel*mix(.55,.70,uzak)); float d = planSdf(P.xz); vG = uYagG*mix(smoothstep(2.2,5.5,L)*exp(-L/13.)*min(1., .0016/en*1.9), smoothstep(12.,26.,L)*exp(-L/75.)*.16, uzak)*(d > 3. ? 0. : 1.)*step(.02, P.y)*(uGece > .5 ? 1.9 : .8);
        vU = position.xy; gl_Position = projectionMatrix*viewMatrix*vec4(P + s*position.x*en + y*position.y*mix(.26 + .16*w, 1.3, uzak), 1.); }`,
      fragmentShader: `varying vec2 vU; varying float vG; ${G_ORTAK} void main(){ gl_FragColor = vec4((uGece > .5 ? vec3(.80,.88,1.) : uGokRenk*1.5)*vG*max(0.,1.-vU.x*vU.x)*smoothstep(0.,.25,vU.y)*smoothstep(1.,.75,vU.y)*.85, 1.); }` }));
    const o = new THREE.Mesh(g, m); o.name = "yagmur"; o.frustumCulled = false; o.renderOrder = 21; o.visible = yagmur > .001; kok.add(o); yagU = m.uniforms.uYagG; yagO = o;
  }

  // ── Ortam haritası: sahnenin kendisinden ──
  if (!gizle("ortam")) {
    const kup = new THREE.WebGLCubeRenderTarget(256, { type: THREE.HalfFloatType, generateMipmaps: false }), kc = new THREE.CubeCamera(.3, 500, kup); kc.position.set(20, 1.6, 0); scene.add(kc);
    O.uLamba.value = .12; O.uOrtam.value = .6; const oynak = scene.children.filter((c) => c !== kok && c !== kc && c.visible); oynak.forEach((c) => { c.visible = false; }); const gz = O.uGorusAc.value; O.uGorusAc.value = 0;
    kc.update(renderer, scene); O.uLamba.value = 1; O.uOrtam.value = 0; O.uGorusAc.value = gz; oynak.forEach((c) => { c.visible = true; }); scene.remove(kc);
    const pg = new THREE.PMREMGenerator(renderer), ort = sakla(pg.fromCubemap(kup.texture)); scene.environment = ort.texture; direkMalz.forEach((m) => { m.envMap = ort.texture; m.envMapIntensity = gece ? .35 : karis(.45, 1.05, bulut); m.needsUpdate = true; }); /* çimin yeşili beyaz direği boyamasın */ scene.environmentIntensity = gece ? .85 : GI.ortam; pg.dispose(); kup.dispose();
  }

  // ───────────────────────── Dışa verilen ─────────────────────────
  const arayuz = {
    isiklar, kok, agCukuru, sayilar: { seyirci: oturan, koltuk: koltuklar.length / 8 },
    guncelle(t, kamera, durum = {}) {
      O.uZaman.value = t; O.uCoskuA.value = sik(durum.coskuA || 0, 0, 1); O.uCoskuB.value = sik(durum.coskuB || 0, 0, 1);
      const v = durum.agVurus; if (v && t > v.t0) { const y = t - v.t0; agU.uVur.value.set(v.kale || 1, v.y, v.z, agCukuru(t, v)); agU.uVur2.value.set(.075 * (v.guc ?? .7) * Math.exp(-y * 2.2), y * 17, .42 + .22 * (v.guc ?? .7), 0); } else { agU.uVur.value.set(0, 0, 0, 0); agU.uVur2.value.set(0, 0, 1, 0); }
      // golgeOdagi() çağrıldıysa o geçerlidir; çağrılmadıysa her karede durum.odak (yoksa başlangıç değeri): önceki kareye bağlı kalmaz
      if (!golge.elle) { golge.x = durum.odak ? durum.odak[0] : 38; golge.z = durum.odak ? durum.odak[2] : 0; golge.r = sik(durum.odakYaricap ?? 45, 4, 80); }
      golgeKur(); if (kamera) yaprakGuncelle(kamera);
    },
    golgeOdagi(x, z, r = 45) { if (x == null) { golge.elle = false; return; } golge.x = x; golge.z = z; golge.r = sik(r, 4, 80); golge.elle = true; golgeKur(); },
    gizleAyarla,
    /** Yağmuru açar / kapatır (0…1): damlalar, ıslak zemin; gündüz bulut da gelir, güneş ve gölgeler dağılır. t'nin saf fonksiyonu gibi her karede çağrılabilir. */
    yagmurAyarla(v) {
      if (!yagO) return; v = sik(v, 0, 1); yagO.visible = v > .001; yagU.value = v * karis(.45, 1, v); O.uIslak.value = sik(Math.max(gece ? .3 : 0, v * .95), 0, 1); const b = Math.max(bulut, v * .94);
      if (gece) return; const g = gunduzIsik(b, v), m = Math.max(...g.gun), L = isiklar[0]; O.uBulut.value = b; O.uGunYon.value.copy(g.yon); O.uGunRenk.value.set(...g.gun); O.uGokRenk.value.set(...g.gok); O.uPusRenk.value.set(...g.pus);
      L.userData.yon.copy(g.yon); L.userData.titreme = g.titreme; L.shadow.radius = g.yumusak; L.color.setRGB(...g.gun.map((q) => q / m)); L.intensity = m * Math.PI; O.uIsikYon.value[0].set(g.yon.x, g.yon.y, g.yon.z, m); scene.fog.color.setRGB(...g.pus); scene.environmentIntensity = g.ortam;
    },
    cimAyarla({ carpan, golge }) { if (carpan) CIM_U.uCimCarpan.value.set(...carpan); if (golge) CIM_U.uCimGolge.value.set(...golge); }, // çim rengi çarpanları: bütün saha ve yalnız gölgedeki çim
    yokEt() { scene.remove(kok); if (scene.environment) scene.environment = null; scene.fog = null; isiklar.forEach((L) => L.shadow.map?.dispose()); cop.forEach((x) => x.dispose?.()); },
  };
  return arayuz;
}
