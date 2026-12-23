// Son görüntü: birikimli çizim (hareket bulanıklığı + alan derinliği + kenar yumuşatma), parlama, ton eşleme, renk, vinyet, gren.
// three eklentisi (jsm) kullanmaz.
//
// ciz({ t, anCiz, altKare, enstantane, odakMesafe, diyafram, parlama, pozlama, vinyet, ton, karart })
//   t           saniye. anCiz(tAlt) sahneyi + kamerayı o ana getirir (stadyum.guncelle de orada çağrılır).
//   altKare     1…64. 1 = canlı kullanım (yalnız MSAA). 16+ = film karesi.
//   enstantane  saniye; örtücünün açık kaldığı süre (1/60 varsayılan). Alt anlar t'nin iki yanına yayılır.
//   odakMesafe  metre; kamera düzlemine dik uzaklık.
//   diyafram    metre; merceğin yarıçapı (0 = her yer net, 0.02 hafif, 0.08 belirgin). altKare < 4 iken uygulanmaz.
//   parlama     0…2 (1 = varsayılan), pozlama çarpan, vinyet 0…1, karart 0…1 (1 = siyah)
//   ton         "mac" (canlı yayın), "film" (sıcak ışık / soğuk gölge), "notr"

const TAM_EKRAN = /* glsl */ `varying vec2 vUv; void main(){ vUv = position.xy * .5 + .5; gl_Position = vec4(position.xy, 0., 1.); }`;

export function islemeKur({ THREE, renderer, scene, kamera, gen, yuk }) {
  const gl = renderer.getContext();
  const tamKayan = !!gl.getExtension("EXT_float_blend") && !!gl.getExtension("EXT_color_buffer_float");
  const ORNEK = Math.min(4, renderer.capabilities.maxSamples || 4);
  let G = gen, Y = yuk, sahneRT, toplamRT, piramit = [];

  const ucgen = new THREE.BufferGeometry();
  ucgen.setAttribute("position", new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 3, -1, 0, -1, 3, 0]), 3));
  const orgu = new THREE.Mesh(ucgen, null); orgu.frustumCulled = false;
  const ekranSahne = new THREE.Scene(); ekranSahne.add(orgu); ekranSahne.matrixWorldAutoUpdate = false;
  const ekranKam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);

  const malzeme = (frag, uniforms, ek = {}) => new THREE.ShaderMaterial({ vertexShader: TAM_EKRAN, fragmentShader: frag, uniforms, depthTest: false, depthWrite: false, toneMapped: false, ...ek });

  const mTopla = malzeme(/* glsl */ `varying vec2 vUv; uniform sampler2D uD; uniform float uA;
    void main(){ vec3 c = texture2D(uD, vUv).rgb; c = clamp(c, 0., 60.); gl_FragColor = vec4(c * uA, uA); }`,
    { uD: { value: null }, uA: { value: 1 } }, { blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, blendEquation: THREE.AddEquation, transparent: true });

  // 13 örnekli küçültme, 9 örnekli çadır büyütme
  const mKucult = malzeme(/* glsl */ `varying vec2 vUv; uniform sampler2D uD; uniform vec2 uP; uniform float uIlk;
    vec3 o(vec2 k){ vec3 c = texture2D(uD, vUv + k * uP).rgb; return min(c, vec3(40.)); }
    float ag(vec3 c){ return uIlk > .5 ? 1. / (1. + max(c.r, max(c.g, c.b)) * .25) : 1.; }
    void main(){
      vec3 a=o(vec2(-2,2)),b=o(vec2(0,2)),c=o(vec2(2,2)),d=o(vec2(-2,0)),e=o(vec2(0)),f=o(vec2(2,0)),g=o(vec2(-2,-2)),h=o(vec2(0,-2)),i=o(vec2(2,-2));
      vec3 j=o(vec2(-1,1)),k=o(vec2(1,1)),l=o(vec2(-1,-1)),m=o(vec2(1,-1));
      vec3 q0=(j+k+l+m)*.25,q1=(a+b+d+e)*.25,q2=(b+c+e+f)*.25,q3=(d+e+g+h)*.25,q4=(e+f+h+i)*.25;
      float w0=.5*ag(q0),w1=.125*ag(q1),w2=.125*ag(q2),w3=.125*ag(q3),w4=.125*ag(q4);
      vec3 s=(q0*w0+q1*w1+q2*w2+q3*w3+q4*w4)/(w0+w1+w2+w3+w4);
      if(uIlk>.5){ float L=max(s.r,max(s.g,s.b)); s*=smoothstep(.55,2.2,L)*.96+.04; }
      gl_FragColor=vec4(s,1.); }`, { uD: { value: null }, uP: { value: new THREE.Vector2() }, uIlk: { value: 0 } });
  const mBuyut = malzeme(/* glsl */ `varying vec2 vUv; uniform sampler2D uD; uniform vec2 uP; uniform float uA;
    vec3 o(float x,float y){ return texture2D(uD, vUv + vec2(x,y)*uP).rgb; }
    void main(){ vec3 s = o(0.,0.)*4. + (o(1.,0.)+o(-1.,0.)+o(0.,1.)+o(0.,-1.))*2. + o(1.,1.)+o(-1.,1.)+o(1.,-1.)+o(-1.,-1.);
      gl_FragColor = vec4(s/16.*uA, 1.); }`, { uD: { value: null }, uP: { value: new THREE.Vector2() }, uA: { value: 1 } },
    { blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, blendEquation: THREE.AddEquation, transparent: true });

  const mSon = malzeme(/* glsl */ `varying vec2 vUv; uniform sampler2D uD, uB; uniform vec2 uBoy; uniform float uParlama, uPoz, uVin, uKarart, uTon, uTohum;
    // Uchimura eğrisi: orta tonları korur, tepe ışığı yumuşak toplar
    vec3 egri(vec3 x){ const float P=1.,a=1.02,m=.21,l=.38,c=1.28,b=0.;
      float l0=((P-m)*l)/a, S0=m+l0, S1=m+a*l0, C2=(a*P)/(P-S1), CP=-C2/P;
      vec3 w0=1.-smoothstep(0.,m,x), w2=step(m+l0,x), w1=1.-w0-w2;
      vec3 T=m*pow(x/m,vec3(c))+b, S=P-(P-S1)*exp(CP*(x-S0)), L=m+a*(x-m);
      return T*w0+L*w1+S*w2; }
    float kar(vec2 p){ vec3 q=fract(vec3(p.xyx)*.1031); q+=dot(q,q.yzx+33.33); return fract((q.x+q.y)*q.z); }
    void main(){
      vec3 c = texture2D(uD, vUv).rgb;
      #ifdef KESKIN
      // Hafif keskinleştirme (yalnız parlaklıkta, taşmayı kısan)
      vec2 p = 1. / uBoy; vec3 k = (texture2D(uD,vUv+vec2(p.x,0.)).rgb+texture2D(uD,vUv-vec2(p.x,0.)).rgb+texture2D(uD,vUv+vec2(0.,p.y)).rgb+texture2D(uD,vUv-vec2(0.,p.y)).rgb)*.25;
      float L0=dot(c,vec3(.25,.6,.15)), L1=dot(k,vec3(.25,.6,.15)); float d=(L0-L1)/(L0+L1+.05); c*=1.+clamp(d*.55,-.10,.14);
      #endif
      vec3 b = texture2D(uB, vUv).rgb;
      c = c + b * .030 * uParlama;
      vec2 q = (vUv - .5) * vec2(uBoy.x/uBoy.y, 1.) / 1.02;
      c *= mix(1., pow(1./(1.+dot(q,q)*.62), 2.2), uVin);
      c *= uPoz;
      // Parlak doygun renk beyaza kaysın
      float Lm = max(c.r,max(c.g,c.b)); c = mix(c, vec3(Lm), smoothstep(1.2,9.,Lm)*.55);
      c = egri(c);
      float L = dot(c, vec3(.2126,.7152,.0722));
      if(uTon < .5){ c = mix(vec3(L), c, 1.07); c = mix(c, c*c*(3.-2.*c), .12); c += vec3(-.003,.0,.007)*(1.-smoothstep(0.,.25,L)); }
      else if(uTon < 1.5){ c = mix(vec3(L), c, .94); c = mix(c, c*c*(3.-2.*c), .38);
        c *= mix(vec3(.93,1.0,1.08), vec3(1.05,1.0,.93), smoothstep(.05,.7,L)); }
      c = clamp(c, 0., 1.);
      c = mix(c*12.92, 1.055*pow(max(c,vec3(1e-5)),vec3(1./2.4))-.055, step(.0031308,c));
      float g = kar(gl_FragCoord.xy + uTohum*vec2(37.,17.)) + kar(gl_FragCoord.xy + 91.7 + uTohum*vec2(11.,53.)) - 1.;
      c += g * mix(.014,.006,L);
      gl_FragColor = vec4(c * (1. - uKarart), 1.); }`,
    { uD: { value: null }, uB: { value: null }, uBoy: { value: new THREE.Vector2() }, uParlama: { value: 1 }, uPoz: { value: 1 }, uVin: { value: .4 }, uKarart: { value: 0 }, uTon: { value: 0 }, uTohum: { value: 0 } });
  mSon.defines = { KESKIN: 1 };

  function hedefler() {
    sahneRT?.dispose(); toplamRT?.dispose(); piramit.forEach((r) => r.dispose()); piramit = [];
    const ort = { type: THREE.HalfFloatType, format: THREE.RGBAFormat, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, generateMipmaps: false, colorSpace: THREE.LinearSRGBColorSpace };
    sahneRT = new THREE.WebGLRenderTarget(G, Y, { ...ort, samples: ORNEK, depthBuffer: true });
    toplamRT = new THREE.WebGLRenderTarget(G, Y, { ...ort, type: tamKayan ? THREE.FloatType : THREE.HalfFloatType, depthBuffer: false, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter });
    if (tamKayan && !gl.getExtension("OES_texture_float_linear")) { toplamRT.texture.minFilter = toplamRT.texture.magFilter = THREE.NearestFilter; }
    let g = G, y = Y;
    for (let i = 0; i < 7 && Math.min(g, y) > 12; i++) { g = Math.max(1, g >> 1); y = Math.max(1, y >> 1); piramit.push(new THREE.WebGLRenderTarget(g, y, { ...ort, depthBuffer: false })); }
  }
  hedefler();

  function gecis(m, hedef, temizle) {
    orgu.material = m; renderer.setRenderTarget(hedef);
    if (temizle) { renderer.setClearColor(0x000000, 0); renderer.clear(true, true, false); }
    renderer.render(ekranSahne, ekranKam);
  }

  // R2 dizisi: az örnekte bile düzgün dağılır
  const r2 = (i) => [(0.5 + i * 0.7548776662466927) % 1, (0.5 + i * 0.5698402909980532) % 1];
  const eskiRenk = new THREE.Color(), sag = new THREE.Vector3(), ust = new THREE.Vector3(), yon = new THREE.Vector3();

  function ciz({ t = 0, anCiz, altKare = 1, enstantane = 1 / 60, odakMesafe = 20, diyafram = 0, parlama = 1, pozlama = 1, vinyet = .4, ton = "mac", karart = 0 } = {}) {
    odakMesafe = Math.max(.3, odakMesafe || 20); kamera.userData.cizimYuk = Y; // çim ve direk inceliği çizilen yüksekliğe göre ayarlanır
    const N = Math.max(1, Math.min(64, Math.round(altKare) || 1));
    const eskiHedef = renderer.getRenderTarget(), eskiOto = renderer.autoClear, eskiAlfa = renderer.getClearAlpha(); renderer.getClearColor(eskiRenk);
    renderer.autoClear = false;
    const isiklar = []; scene.traverse((o) => { if (o.isDirectionalLight && o.userData.titreme) isiklar.push(o); });
    if (N > 1) { renderer.setRenderTarget(toplamRT); renderer.setClearColor(0, 0); renderer.clear(true, false, false); }
    for (let i = 0; i < N; i++) {
      const tAlt = N === 1 ? t : t + ((i + .5) / N - .5) * enstantane;
      anCiz?.(tAlt, i);
      kamera.updateProjectionMatrix();
      const P = kamera.projectionMatrix.elements, konumYedek = kamera.position.clone(), izdYedek = kamera.projectionMatrix.clone();
      const yedekIsik = [];
      if (N > 1) {
        const [a, b] = r2(i);
        P[8] += (a - .5) * 2.0 / G; P[9] += (b - .5) * 2.0 / Y;
        // Örnek sırası karıştırılır ki zaman ile mercek noktası birbirine bağlı olmasın
        const j = (i * 7 + 3) % N, r = Math.sqrt((j + .5) / N), aci = j * 2.399963229728653;
        if (diyafram > 0 && N >= 4) {
          const lx = Math.cos(aci) * r * diyafram, ly = Math.sin(aci) * r * diyafram;
          kamera.updateMatrixWorld(true);
          sag.setFromMatrixColumn(kamera.matrixWorld, 0); ust.setFromMatrixColumn(kamera.matrixWorld, 1);
          kamera.position.addScaledVector(sag, lx).addScaledVector(ust, ly);
          P[8] -= P[0] * lx / odakMesafe; P[9] -= P[5] * ly / odakMesafe;
        }
        const k = (i * 5 + 1) % N, ir = Math.sqrt((k + .5) / N), ia = k * 2.399963229728653 + 1.7;
        for (const L of isiklar) {
          yedekIsik.push(L.position.clone());
          yon.copy(L.position).sub(L.target.position); const boy = yon.length(); yon.normalize();
          sag.set(-yon.z, 0, yon.x).normalize(); ust.crossVectors(yon, sag);
          L.position.addScaledVector(sag, Math.cos(ia) * ir * L.userData.titreme * boy).addScaledVector(ust, Math.sin(ia) * ir * L.userData.titreme * boy);
        }
      }
      kamera.projectionMatrixInverse.copy(kamera.projectionMatrix).invert();
      renderer.setRenderTarget(sahneRT); renderer.setClearColor(0, 1); renderer.clear(true, true, true);
      renderer.render(scene, kamera);
      kamera.position.copy(konumYedek); kamera.projectionMatrix.copy(izdYedek); kamera.projectionMatrixInverse.copy(izdYedek).invert(); kamera.updateMatrixWorld(true);
      isiklar.forEach((L, n) => { if (yedekIsik[n]) L.position.copy(yedekIsik[n]); });
      if (N > 1) { mTopla.uniforms.uD.value = sahneRT.texture; mTopla.uniforms.uA.value = 1 / N; gecis(mTopla, toplamRT, false); }
    }
    const kaynak = N > 1 ? toplamRT : sahneRT;
    let onc = kaynak, og = G, oy = Y;
    piramit.forEach((r, i) => { mKucult.uniforms.uD.value = onc.texture; mKucult.uniforms.uP.value.set(1 / og, 1 / oy); mKucult.uniforms.uIlk.value = i === 0 ? 1 : 0; gecis(mKucult, r, false); onc = r; og = r.width; oy = r.height; });
    const AG = [1, 1, 1.05, 1.1, 1.05, .9, .8];
    for (let i = piramit.length - 1; i > 0; i--) { mBuyut.uniforms.uD.value = piramit[i].texture; mBuyut.uniforms.uP.value.set(1 / piramit[i].width, 1 / piramit[i].height); mBuyut.uniforms.uA.value = AG[i]; gecis(mBuyut, piramit[i - 1], false); }
    const u = mSon.uniforms;
    u.uD.value = kaynak.texture; u.uB.value = piramit[0].texture; u.uBoy.value.set(G, Y); u.uParlama.value = parlama; u.uPoz.value = pozlama; u.uVin.value = vinyet; u.uKarart.value = karart;
    u.uTon.value = ton === "notr" ? 2 : ton === "film" ? 1 : 0; u.uTohum.value = Math.round(t * 60) % 997;
    gecis(mSon, eskiHedef, false);
    renderer.autoClear = eskiOto; renderer.setClearColor(eskiRenk, eskiAlfa); renderer.setRenderTarget(eskiHedef);
  }

  return {
    boyut(g, y) { if (g === G && y === Y) return; G = g; Y = y; hedefler(); },
    ciz,
    yokEt() { sahneRT.dispose(); toplamRT.dispose(); piramit.forEach((r) => r.dispose()); [mTopla, mKucult, mBuyut, mSon].forEach((m) => m.dispose()); ucgen.dispose(); },
  };
}
