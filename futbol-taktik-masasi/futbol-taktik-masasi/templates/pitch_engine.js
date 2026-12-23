/* ============================================================================
   futbol-taktik-masasi — Deterministik Taktik Masasi Motoru (pitch_engine.js)
   - %100 saf zaman fonksiyonu: renderAt(t) (sifir timer, sifir Math.random)
   - HyperFrames (GSAP timeline) ve tarayici onizleyici (onizleme.html) ayni motoru kullanir
   - 3 tema: dark-cockpit | tactical-notebook | isometric-25d (+ chroma)
   - Aksiyonlar: place_player, place_team, set_formation, run_arrow, move_player,
     highlight_zone (+ clear_opponents), pass_ball, link_players, callout,
     camera_focus, phase_banner, clear_overlays
   - v1.2 (17 Aralik): isik ve yumusak golge (filtre yok, gradyan), forma desenleri,
     otomatik odak (anlatilan oyuncu parlar, digerleri soner), parlayan oklar,
     yayli pas izi, alan taramasi, faz banner silme gecisi
   ============================================================================ */

(function (global) {
  "use strict";

  const SVG_NS = "http://www.w3.org/2000/svg";

  function clamp(x, a, b) { return x < a ? a : (x > b ? b : x); }
  function lerp(a, b, t) { return a + (b - a) * t; }
  function easeOutCubic(t) { return 1 - Math.pow(1 - clamp(t, 0, 1), 3); }
  function easeInOutCubic(t) {
    t = clamp(t, 0, 1);
    return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
  }
  function easeOutBack(t) {
    t = clamp(t, 0, 1);
    const c1 = 1.70158, c3 = c1 + 1;
    return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2);
  }

  function svgEl(tag, attrs, parent) {
    const el = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      for (const k in attrs) {
        if (attrs[k] !== undefined && attrs[k] !== null) {
          el.setAttribute(k, String(attrs[k]));
        }
      }
    }
    if (parent) parent.appendChild(el);
    return el;
  }

  // Deterministik sozde-rastgele (el cizimi defter temasi icin)
  function detHash(n) {
    const s = Math.sin(n * 12.9898 + 78.233) * 43758.5453;
    return s - Math.floor(s);
  }

  function roleGroupOf(slot, u) {
    if (slot === "GK") return "gk";
    if (["LB", "LCB", "CB", "RCB", "RB", "LWB", "RWB"].includes(slot)) return "def";
    if (["CDM", "LCDM", "RCDM", "LCM", "CM", "RCM", "LM", "RM", "CAM", "LCAM", "RCAM"].includes(slot)) return "mid";
    if (["LW", "RW", "ST", "LST", "RST", "SS"].includes(slot)) return "att";
    if (u <= 12) return "gk";
    if (u <= 34) return "def";
    if (u <= 66) return "mid";
    return "att";
  }

  function mirrorPos(pos) {
    return [100 - pos[0], 100 - pos[1]];
  }

  // Kuadratik veya dogrusal Bezier degerlendirme
  function evalBezier(pts, s) {
    s = clamp(s, 0, 1);
    if (pts.length === 2) {
      const u = lerp(pts[0][0], pts[1][0], s);
      const v = lerp(pts[0][1], pts[1][1], s);
      const du = pts[1][0] - pts[0][0];
      const dv = pts[1][1] - pts[0][1];
      return { u, v, du, dv };
    }
    // 3 nokta -> kuadratik Bezier; >3 nokta -> coklu parcaya indirgenmis Catmull/Bezier
    if (pts.length === 3) {
      const m = 1 - s;
      const u = m * m * pts[0][0] + 2 * m * s * pts[1][0] + s * s * pts[2][0];
      const v = m * m * pts[0][1] + 2 * m * s * pts[1][1] + s * s * pts[2][1];
      const du = 2 * m * (pts[1][0] - pts[0][0]) + 2 * s * (pts[2][0] - pts[1][0]);
      const dv = 2 * m * (pts[1][1] - pts[0][1]) + 2 * s * (pts[2][1] - pts[1][1]);
      return { u, v, du, dv };
    }
    const segs = pts.length - 1;
    const f = s * segs;
    const idx = Math.min(segs - 1, Math.floor(f));
    const lt = f - idx;
    const p0 = pts[idx], p1 = pts[idx + 1];
    return {
      u: lerp(p0[0], p1[0], lt),
      v: lerp(p0[1], p1[1], lt),
      du: p1[0] - p0[0],
      dv: p1[1] - p0[1]
    };
  }

  // Otomatik yumusak yay kontrol noktasi (2 nokta verilmisse hafif kavis ekler)
  function buildArrowControl(pts, curved) {
    if (pts.length >= 3 || !curved) return pts;
    const a = pts[0], b = pts[1];
    const du = b[0] - a[0], dv = b[1] - a[1];
    const dist = Math.hypot(du, dv) || 1;
    const bend = Math.min(10, dist * 0.18);
    // Saha merkezine dogru hafif estetik yay
    const mx = (a[0] + b[0]) / 2;
    const my = (a[1] + b[1]) / 2;
    const nx = -dv / dist;
    const ny = du / dist;
    const sign = ((my - 50) * ny < 0) ? 1 : -1;
    return [a, [mx + nx * bend * sign, my + ny * bend * sign], b];
  }

  // Poligon icinde mi (ray casting)
  function pointInPoly(u, v, poly) {
    let inside = false;
    for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
      const xi = poly[i][0], yi = poly[i][1];
      const xj = poly[j][0], yj = poly[j][1];
      const inter = ((yi > v) !== (yj > v)) && (u < (xj - xi) * (v - yi) / ((yj - yi) || 1e-6) + xi);
      if (inter) inside = !inside;
    }
    return inside;
  }

  function zoneGeometry(ev) {
    if (ev.shape === "corridor") {
      const ur = ev.u_range || [55, 85];
      const vr = ev.v_range || [64, 84];
      const poly = [[ur[0], vr[0]], [ur[1], vr[0]], [ur[1], vr[1]], [ur[0], vr[1]]];
      return {
        kind: "polygon",
        points: poly,
        center: [(ur[0] + ur[1]) / 2, (vr[0] + vr[1]) / 2],
        rx: (ur[1] - ur[0]) / 2,
        ry: (vr[1] - vr[0]) / 2
      };
    }
    if (ev.shape === "ellipse") {
      const c = ev.center || [72, 65];
      return {
        kind: "ellipse",
        center: c,
        rx: ev.rx || 11,
        ry: ev.ry || 13,
        angle: ev.angle || 0
      };
    }
    const pts = ev.points || [[65, 55], [85, 55], [85, 82], [65, 82]];
    let cu = 0, cv = 0, minU = 100, maxU = 0, minV = 100, maxV = 0;
    for (const p of pts) {
      cu += p[0]; cv += p[1];
      if (p[0] < minU) minU = p[0]; if (p[0] > maxU) maxU = p[0];
      if (p[1] < minV) minV = p[1]; if (p[1] > maxV) maxV = p[1];
    }
    return {
      kind: "polygon",
      points: pts,
      center: [cu / pts.length, cv / pts.length],
      rx: Math.max(6, (maxU - minU) / 2),
      ry: Math.max(6, (maxV - minV) / 2)
    };
  }

  function isInsideOrNearZone(u, v, zg, margin) {
    const m = margin || 0;
    if (zg.kind === "ellipse") {
      const du = (u - zg.center[0]) / (zg.rx + m);
      const dv = (v - zg.center[1]) / (zg.ry + m);
      return (du * du + dv * dv) <= 1.0;
    }
    if (pointInPoly(u, v, zg.points)) return true;
    // Kenara yakinlik kontrolu
    for (let i = 0; i < zg.points.length; i++) {
      const a = zg.points[i];
      const b = zg.points[(i + 1) % zg.points.length];
      const dx = b[0] - a[0], dy = b[1] - a[1];
      const l2 = dx * dx + dy * dy || 1;
      const proj = clamp(((u - a[0]) * dx + (v - a[1]) * dy) / l2, 0, 1);
      const px = a[0] + proj * dx, py = a[1] + proj * dy;
      if (Math.hypot(u - px, v - py) <= m) return true;
    }
    return false;
  }

  function pushOutsideZone(u, v, zg, margin, seedIdx) {
    let du = u - zg.center[0];
    let dv = v - zg.center[1];
    let dist = Math.hypot(du, dv);
    if (dist < 1.5) {
      const ang = (seedIdx * 1.618) * Math.PI * 2;
      du = Math.cos(ang);
      dv = Math.sin(ang);
      dist = 1;
    }
    const dirU = du / dist;
    const dirV = dv / dist;
    let nu = u, nv = v;
    for (let step = 0; step < 30; step++) {
      if (!isInsideOrNearZone(nu, nv, zg, margin)) break;
      nu += dirU * 2.2;
      nv += dirV * 2.2;
    }
    return [clamp(nu, 7, 93), clamp(nv, 7, 93)];
  }

  // ---- Etiket cakisma onleme (oyuncu adlari, ok ve baglanti etiketleri) ----
  // Yerlesim LABEL_BUCKET saniyelik dilimlerin basinda hesaplanir, iki dilim arasinda yumusak kayar.
  // Sonuc yalniz t'ye baglidir: kare sirasi ya da paralel render isci sayisi sonucu degistirmez.
  const LABEL_BUCKET = 0.4;

  function smoothstep(t) {
    t = clamp(t, 0, 1);
    return t * t * (3 - 2 * t);
  }

  // Forma deseni: SVG pul dolgusu ve baslikta CSS kutucugu ayni tanimdan gelir
  const KIT_PATTERNS = ["solid", "stripes", "hoops", "halves", "sash"];
  function kitOf(team) {
    const pat = team && KIT_PATTERNS.includes(team.pattern) ? team.pattern : "solid";
    return (pat === "solid" || !team.color2) ? null : { pat, c1: team.color, c2: team.color2 };
  }
  function kitCss(team) {
    const k = kitOf(team);
    if (!k) return team.color;
    if (k.pat === "stripes") return `repeating-linear-gradient(90deg, ${k.c2} 0 3px, ${k.c1} 3px 6px)`;
    if (k.pat === "hoops") return `repeating-linear-gradient(0deg, ${k.c2} 0 3px, ${k.c1} 3px 6px)`;
    if (k.pat === "halves") return `linear-gradient(90deg, ${k.c1} 50%, ${k.c2} 50%)`;
    return `linear-gradient(135deg, ${k.c1} 38%, ${k.c2} 38% 62%, ${k.c1} 62%)`;
  }

  // Veri karti sayilari: Turkce bicim (binlik nokta, ondalik virgul); ondalik hane verilen sayidan okunur
  function decimalsOf(v) {
    const s = String(v);
    const i = s.indexOf(".");
    return i < 0 ? 0 : Math.min(3, s.length - i - 1);
  }
  function formatNum(x, dec) {
    const s = Math.abs(x).toFixed(dec);
    const parts = s.split(".");
    const intPart = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ".");
    return (x < 0 ? "-" : "") + intPart + (parts[1] ? "," + parts[1] : "");
  }

  function rectAround(cx, cy, w, h) {
    return { x1: cx - w / 2, y1: cy - h / 2, x2: cx + w / 2, y2: cy + h / 2 };
  }

  function rectOverlap(a, b) {
    const w = Math.min(a.x2, b.x2) - Math.max(a.x1, b.x1);
    if (w <= 0) return 0;
    const h = Math.min(a.y2, b.y2) - Math.max(a.y1, b.y1);
    return h > 0 ? w * h : 0;
  }

  function blendLayouts(L0, L1, w) {
    const out = { players: {}, arrows: {}, links: {}, callouts: {} };
    for (const cat in out) {
      const a = L0[cat], b = L1[cat], o = out[cat];
      for (const id in a) {
        const p = a[id], q = b[id];
        if (!q) { o[id] = p; continue; }
        if (p.slot !== q.slot) {
          // Baska aday konuma gecis: kaydirmak etiketi pulun ustunden gecirir (orn. alttan uste).
          // Bunun yerine eski konumda soner, yeni konumda belirir (cizim tarafi 'from'u da cizer).
          const aP = p.a === undefined ? 1 : p.a, aQ = q.a === undefined ? 1 : q.a;
          o[id] = Object.assign({}, q, { a: aQ * w, from: Object.assign({}, p, { a: aP * (1 - w) }) });
          continue;
        }
        const r = {};
        for (const k in p) r[k] = (k in q && k !== "slot") ? lerp(p[k], q[k], w) : p[k];
        o[id] = r;
      }
      for (const id in b) if (!(id in a)) o[id] = b[id];
    }
    return out;
  }

  const CAMERA_PRESETS = {
    full:           { zoom: 1.0,  center: [50, 50] },
    attack_half:    { zoom: 1.32, center: [72, 50] },
    defense_half:   { zoom: 1.32, center: [28, 50] },
    right_corridor: { zoom: 1.50, center: [62, 74] },
    left_corridor:  { zoom: 1.50, center: [62, 26] },
    opponent_box:   { zoom: 1.75, center: [82, 50] },
    own_box:        { zoom: 1.75, center: [18, 50] },
    center:         { zoom: 1.42, center: [50, 50] }
  };

  class TacticalBoardEngine {
    constructor(rootEl, scenario, formationsData, opts) {
      this.root = rootEl;
      this.scenario = JSON.parse(JSON.stringify(scenario));
      this.formations = formationsData.formations || {};
      this.slotDefaults = formationsData.slot_defaults || {};
      this.opts = opts || {};

      const meta = this.scenario.meta || {};
      this.aspect = this.opts.aspect || meta.aspect || "16:9";
      this.isVertical = this.aspect === "9:16";
      this.width = this.isVertical ? 1080 : 1920;
      this.height = this.isVertical ? 1920 : 1080;
      this.orientation = meta.orientation || (this.isVertical ? "vertical" : "horizontal");
      this.theme = this.opts.theme || meta.theme || "dark-cockpit";
      this.chroma = (this.opts.chroma !== undefined) ? this.opts.chroma : Boolean(meta.chroma);
      this.duration = Number(meta.duration || 30);
      // Anlatilan oyuncu (ok, pas, baglanti, balon) parlar, digerleri soner; meta.auto_focus:false kapatir
      this.autoFocus = meta.auto_focus !== false;
      // Ust uste binen oyuncu pullarini otomatik ayirir; meta.prevent_overlap:false kapatir
      this.preventOverlap = meta.prevent_overlap !== false;
      // Stadyum projektör isigi ve yayin efektleri; meta.stadium_fx:false kapatir
      this.stadiumFx = meta.stadium_fx !== false;
      this._posCacheT = NaN;
      this._posCacheTheme = null;
      this._posCacheMap = null;
      this._hmCache = new Map();

      this.teams = Object.assign({
        home: { name: "EV SAHİBİ", short: "EV", color: "#D4FF2A", stroke: "#0B1114", text_color: "#0B1114" },
        away: { name: "RAKİP", short: "RKP", color: "#4DA6FF", stroke: "#0B1114", text_color: "#0B1114" }
      }, this.scenario.teams || {});

      // Saha dikdortgeni (SVG viewBox icinde)
      if (this.orientation === "horizontal") {
        this.pitch = { x: 220, y: 142, w: 1480, h: 780 };
      } else {
        this.pitch = { x: 105, y: 278, w: 870, h: 1290 };
      }

      this._precompileTimeline();
      this._buildDOM();
      this.renderAt(0);
    }

    setTheme(themeName, chromaFlag) {
      this.theme = themeName;
      if (chromaFlag !== undefined) this.chroma = chromaFlag;
      this._posCacheMap = null;
      if (this._hmCache) this._hmCache.clear();
      this._buildDOM();
      this.renderAt(this._lastT || 0);
    }

    // Kanonik [u, v, z] -> SVG ekran (x, y, depthScale)
    project(u, v, z) {
      z = z || 0;
      const p = this.pitch;
      let sx, sy;
      if (this.orientation === "horizontal") {
        sx = p.x + (u / 100) * p.w;
        sy = p.y + (v / 100) * p.h;
      } else {
        sx = p.x + (v / 100) * p.w;
        sy = p.y + ((100 - u) / 100) * p.h;
      }

      if (this.theme !== "isometric-25d") {
        return { x: sx, y: sy - z * 2.2, scale: 1.0 };
      }

      // Analitik 2.5D perspektif izdusumu (kale ve oyuncular dik kalir!)
      const cx = p.x + p.w * 0.5;
      const cy = p.y + p.h * 0.52;
      const nx = (sx - cx) / (p.w * 0.5); // -1 .. +1
      const ny = (sy - cy) / (p.h * 0.5); // -1 (uzak) .. +1 (yakin)
      const persp = this.orientation === "horizontal" ? 0.19 : 0.15;
      const tiltY = this.orientation === "horizontal" ? 0.78 : 0.84;
      const fov = 1 / (1 - ny * persp);
      const px = cx + nx * (p.w * 0.44) * fov;
      const py = cy + ny * (p.h * 0.45) * tiltY * fov - z * 3.1 * fov;
      return { x: px, y: py, scale: fov };
    }

    // Tarayici onizleyici hover koordinat okuyucu icin ters donusum
    screenToUV(svgX, svgY) {
      const p = this.pitch;
      if (this.orientation === "horizontal") {
        return [
          clamp(((svgX - p.x) / p.w) * 100, 0, 100),
          clamp(((svgY - p.y) / p.h) * 100, 0, 100)
        ];
      }
      return [
        clamp(100 - ((svgY - p.y) / p.h) * 100, 0, 100),
        clamp(((svgX - p.x) / p.w) * 100, 0, 100)
      ];
    }

    // Tum olaylari onceden deterministik parcalara derle (O(1) seek icin)
    _precompileTimeline() {
      const players = {};
      const arrows = [];
      const zones = [];
      const links = [];
      const callouts = [];
      const ghosts = [];
      const passes = [];
      const banners = [];
      const cameraKeys = [{ t: 0, zoom: 1.0, center: [50, 50], duration: 0.001 }];
      const formationBadges = [];
      const cards = [];
      const heatmaps = [];
      const bursts = [];

      const ensurePlayer = (spec, bornAt) => {
        const id = spec.id;
        if (!players[id]) {
          const team = spec.team || "home";
          const slotDef = this.slotDefaults[spec.slot] || { pos: [50, 50], tr: spec.label || id, num: 0 };
          let pos = spec.pos ? [spec.pos[0], spec.pos[1]] : [slotDef.pos[0], slotDef.pos[1]];
          if (!spec.pos && team === "away") pos = mirrorPos(pos);
          players[id] = {
            id,
            team,
            label: spec.label || slotDef.tr || id,
            // Otomatik mevki etiketi (LCB, Stoper...): cakismada once bu etiketler gizlenir
            autoLabel: spec.autoLabel !== undefined ? Boolean(spec.autoLabel) : !spec.label,
            number: spec.number !== undefined ? spec.number : slotDef.num,
            slot: spec.slot || "CM",
            bornAt: bornAt,
            popDur: spec.duration || 0.5,
            highlightOnBirth: Boolean(spec.highlight),
            segments: [{ t0: bornAt, t1: bornAt, from: pos, to: pos, kind: "hold" }]
          };
        }
        return players[id];
      };

      const posAt = (p, t) => {
        let cur = p.segments[0].to;
        for (const seg of p.segments) {
          if (t < seg.t0) break;
          if (t >= seg.t1) {
            cur = seg.to;
          } else {
            const frac = (t - seg.t0) / Math.max(0.001, seg.t1 - seg.t0);
            if (seg.kind === "bezier" && seg.ctrl) {
              const ev = evalBezier(seg.ctrl, easeInOutCubic(frac));
              return [ev.u, ev.v];
            }
            const e = easeInOutCubic(frac);
            return [lerp(seg.from[0], seg.to[0], e), lerp(seg.from[1], seg.to[1], e)];
          }
        }
        return [cur[0], cur[1]];
      };

      // Baslangic oyunculari
      for (const sp of (this.scenario.initial_players || [])) {
        ensurePlayer(sp, 0);
      }

      const events = (this.scenario.events || []).slice().sort((a, b) => (a.t || 0) - (b.t || 0));

      for (let ei = 0; ei < events.length; ei++) {
        const ev = events[ei];
        const t = Number(ev.t || 0);

        if (ev.type === "place_player") {
          const p = ensurePlayer(ev, t);
          if (ev.pos) {
            p.segments.push({ t0: t, t1: t + 0.001, from: posAt(p, t), to: ev.pos, kind: "linear" });
          }
          if (ev.label) { p.label = ev.label; p.autoLabel = false; }
          if (ev.number !== undefined) p.number = ev.number;
        }

        else if (ev.type === "place_team") {
          const team = ev.team || "home";
          const fSlots = this.formations[ev.formation] || this.formations["4-3-3"];
          const stagger = Number(ev.stagger !== undefined ? ev.stagger : 0.05);
          const depthShift = Number(ev.depth_shift || 0);
          const customBySlot = {};
          const customList = ev.players || [];
          for (const cp of customList) {
            if (cp.slot) customBySlot[cp.slot] = cp;
          }
          fSlots.forEach((fs, idx) => {
            const cp = customBySlot[fs.slot] || customList[idx] || {};
            const shifted = [clamp(fs.pos[0] + depthShift, 4, 96), fs.pos[1]];
            const basePos = team === "away" ? mirrorPos(shifted) : shifted;
            const finalPos = cp.pos ? cp.pos : basePos;
            const pid = cp.id || `${team}_${fs.slot.toLowerCase()}_${idx}`;
            const defInfo = this.slotDefaults[fs.slot] || { tr: fs.slot, num: fs.num };
            ensurePlayer({
              id: pid,
              team,
              slot: fs.slot,
              label: cp.label || (team === "away" ? `${fs.slot}` : defInfo.tr),
              autoLabel: !cp.label,
              number: cp.number !== undefined ? cp.number : fs.num,
              pos: finalPos,
              highlight: Boolean(ev.highlight),
              duration: 0.45
            }, t + idx * stagger);
          });
          if (ev.badge_text !== false) {
            const teamLabel = (this.teams[team] && this.teams[team].short) || team.toUpperCase();
            formationBadges.push({ t, text: ev.badge_text || `${teamLabel} · ${ev.formation}` });
          }
        }

        else if (ev.type === "set_formation") {
          const team = ev.team || "home";
          const fSlots = this.formations[ev.formation];
          if (!fSlots) {
            // allow_invalid_count ile bilerek verilen gecersiz dizilis (or. "4-4-3 olmaz"): yalniz rozet
            const tl = (this.teams[team] && this.teams[team].short) || team.toUpperCase();
            formationBadges.push({ t, text: ev.badge_text || `${tl} · ${ev.formation}` });
            continue;
          }
          const dur = Number(ev.duration || 1.25);
          const teamPlayers = Object.values(players).filter(p => p.team === team && p.bornAt <= t + 0.01);

          if (teamPlayers.length === 0) {
            // Takim henuz sahada degilse direkt yerlestir
            fSlots.forEach((fs, idx) => {
              const pos = team === "away" ? mirrorPos(fs.pos) : [fs.pos[0], fs.pos[1]];
              const defInfo = this.slotDefaults[fs.slot] || { tr: fs.slot, num: fs.num };
              ensurePlayer({
                id: `${team}_${fs.slot.toLowerCase()}_${idx}`,
                team, slot: fs.slot, label: defInfo.tr, autoLabel: true, number: fs.num, pos, duration: 0.45
              }, t + idx * 0.04);
            });
          } else {
            // Rol yakinligi + soldan saga mesafe eslemesi
            const targets = fSlots.map((fs, idx) => ({
              idx,
              slot: fs.slot,
              role_group: fs.role_group,
              pos: team === "away" ? mirrorPos(fs.pos) : [fs.pos[0], fs.pos[1]],
              used: false
            }));

            const overrides = ev.overrides || {};
            const assigned = new Set();

            // 1. Oncelikle ayni slot veya GK eslesmesi
            for (const p of teamPlayers) {
              const cur = posAt(p, t);
              if (overrides[p.id]) {
                p.segments.push({ t0: t, t1: t + dur, from: cur, to: overrides[p.id], kind: "linear" });
                assigned.add(p.id);
                continue;
              }
              const exact = targets.find(tg => !tg.used && tg.slot === p.slot);
              if (exact) {
                exact.used = true;
                assigned.add(p.id);
                p.segments.push({ t0: t, t1: t + dur, from: cur, to: exact.pos, kind: "linear" });
              }
            }
            // 2. Ayni role_group icinde en yakin hedef
            for (const p of teamPlayers) {
              if (assigned.has(p.id)) continue;
              const cur = posAt(p, t);
              const rg = roleGroupOf(p.slot, cur[0]);
              let best = null, bestD = 1e9;
              for (const tg of targets) {
                if (tg.used || tg.role_group !== rg) continue;
                const d = Math.hypot(tg.pos[0] - cur[0], tg.pos[1] - cur[1]);
                if (d < bestD) { bestD = d; best = tg; }
              }
              if (best) {
                best.used = true;
                assigned.add(p.id);
                p.slot = best.slot;
                p.segments.push({ t0: t, t1: t + dur, from: cur, to: best.pos, kind: "linear" });
              }
            }
            // 3. Kalan oyuncular en yakin bos slota
            for (const p of teamPlayers) {
              if (assigned.has(p.id)) continue;
              const cur = posAt(p, t);
              let best = null, bestD = 1e9;
              for (const tg of targets) {
                if (tg.used) continue;
                const d = Math.hypot(tg.pos[0] - cur[0], tg.pos[1] - cur[1]);
                if (d < bestD) { bestD = d; best = tg; }
              }
              if (best) {
                best.used = true;
                assigned.add(p.id);
                p.slot = best.slot;
                p.segments.push({ t0: t, t1: t + dur, from: cur, to: best.pos, kind: "linear" });
              }
            }
          }

          const teamLabel = (this.teams[team] && this.teams[team].short) || team.toUpperCase();
          formationBadges.push({ t, text: ev.badge_text || `${teamLabel} · ${ev.formation}` });
        }

        else if (ev.type === "run_arrow") {
          const p = ev.player ? players[ev.player] : null;
          let rawPath = (ev.path || []).slice();
          if (p) {
            const cur = posAt(p, t);
            if (rawPath.length === 0) rawPath = [cur, [clamp(cur[0] + 15, 5, 95), cur[1]]];
            else if (rawPath[0] === "auto") rawPath[0] = cur;
            else if (rawPath.length === 1) rawPath = [cur, rawPath[0]];
          }
          const isCurved = (ev.style || "curved_dashed") !== "solid";
          const ctrl = buildArrowControl(rawPath, isCurved);
          const drawSec = Number(ev.arrow_draw_sec !== undefined ? ev.arrow_draw_sec : 0.6);
          const delaySec = Number(ev.run_delay_sec !== undefined ? ev.run_delay_sec : 0.4);
          const runSec = Number(ev.run_duration_sec !== undefined ? ev.run_duration_sec : 1.5);
          const until = ev.keep_arrow_until !== undefined ? Number(ev.keep_arrow_until) : this.duration + 1;

          arrows.push({
            id: ev.id || `arr_${ei}`,
            t,
            drawSec,
            until,
            ctrl,
            style: ev.style || "curved_dashed",
            color: ev.color || (p && this.teams[p.team] ? this.teams[p.team].color : "#D4FF2A"),
            label: ev.label || "",
            playerId: p ? p.id : null,
            follow: ev.follow_arrow !== false && Boolean(p),
            runStart: t + delaySec,
            runEnd: t + delaySec + runSec
          });

          if (p && ev.follow_arrow !== false) {
            const dest = ctrl[ctrl.length - 1];
            const startPos = ctrl[0];
            // Baslangic noktasindan hayalet birak
            if (ev.leave_ghost !== false) {
              ghosts.push({
                id: `gh_arr_${ei}`,
                t: t + delaySec,
                until,
                pos: startPos,
                team: p.team,
                label: p.label,
                number: p.number
              });
            }
            p.segments.push({
              t0: t + delaySec,
              t1: t + delaySec + runSec,
              from: startPos,
              to: dest,
              ctrl,
              kind: "bezier"
            });
          }
        }

        else if (ev.type === "move_player") {
          const p = players[ev.player];
          if (!p || !ev.to) continue;
          const dur = Number(ev.duration || 1.0);
          const cur = posAt(p, t);
          if (ev.leave_ghost) {
            ghosts.push({
              id: `gh_mv_${ei}`,
              t,
              until: ev.ghost_until !== undefined ? Number(ev.ghost_until) : this.duration + 1,
              pos: cur,
              team: p.team,
              label: p.label,
              number: p.number
            });
          }
          p.segments.push({ t0: t, t1: t + dur, from: cur, to: ev.to, kind: "linear" });
        }

        else if (ev.type === "highlight_zone") {
          const zg = zoneGeometry(ev);
          const fadeIn = Number(ev.fade_in !== undefined ? ev.fade_in : 0.6);
          const until = ev.until !== undefined ? Number(ev.until) : this.duration + 1;
          zones.push({
            id: ev.id || `zone_${ei}`,
            t,
            fadeIn,
            until,
            zg,
            style: ev.style || "hatched_red",
            label: ev.label || "",
            labelPos: ev.label_pos || "bottom"
          });

          // KRITIK OZELLIK: Bosluk tarandiginda o bolgedeki rakip oyunculari disa ac!
          if (ev.clear_opponents) {
            const targetTeam = ev.clear_team || "away";
            const margin = Number(ev.clear_margin !== undefined ? ev.clear_margin : 7);
            const clearDur = Number(ev.clear_duration !== undefined ? ev.clear_duration : 0.85);
            const candidates = Object.values(players).filter(p => p.team === targetTeam && p.bornAt <= t + 0.01);
            candidates.forEach((op, idx) => {
              const cur = posAt(op, t);
              if (isInsideOrNearZone(cur[0], cur[1], zg, margin)) {
                const escaped = pushOutsideZone(cur[0], cur[1], zg, margin + 2, idx + ei);
                if (ev.leave_ghost) {
                  ghosts.push({
                    id: `gh_clr_${ei}_${idx}`,
                    t,
                    until,
                    pos: cur,
                    team: op.team,
                    label: op.label,
                    number: op.number
                  });
                }
                op.segments.push({ t0: t, t1: t + clearDur, from: cur, to: escaped, kind: "linear" });
              }
            });
          }
        }

        else if (ev.type === "pass_ball") {
          const dur = Number(ev.duration || 0.85);
          const resolvePt = (ref, atTime) => {
            if (Array.isArray(ref)) return ref;
            if (typeof ref === "string" && players[ref]) return posAt(players[ref], atTime);
            return [50, 50];
          };
          const fromPt = resolvePt(ev.from, t);
          const toPt = resolvePt(ev.to, t + dur);
          passes.push({
            id: ev.id || `pass_${ei}`,
            t,
            tEnd: t + dur,
            from: fromPt,
            to: toPt,
            fromId: typeof ev.from === "string" ? ev.from : null,
            toId: typeof ev.to === "string" ? ev.to : null,
            lofted: Boolean(ev.lofted),
            cone: Boolean(ev.cone),
            color: ev.color || null,
            isGoal: Boolean(ev.is_goal),
            impact: Boolean(ev.impact || ev.is_goal),
            showTrail: ev.show_trail !== false,
            trailUntil: ev.trail_until !== undefined ? Number(ev.trail_until) : (t + dur + 4.0)
          });
          if (ev.is_goal) {
            bursts.push({
              id: `burst_goal_${ei}`,
              t: t + dur,
              pos: toPt,
              kind: "goal",
              label: ev.goal_label !== undefined ? String(ev.goal_label) : "GOL!",
              duration: Number(ev.burst_duration || 1.65),
              shake: ev.shake !== undefined ? Number(ev.shake) : 1.0,
              flash: ev.flash !== false,
              color: ev.color || "#D4FF2A"
            });
          }
        }

        else if (ev.type === "heatmap") {
          heatmaps.push({
            id: ev.id || `hm_${ei}`,
            t,
            until: ev.until !== undefined ? Number(ev.until) : this.duration + 1,
            points: Array.isArray(ev.points) ? ev.points : [],
            label: ev.label || "",
            intensity: ev.intensity !== undefined ? Number(ev.intensity) : 0.85,
            radius: ev.radius !== undefined ? Number(ev.radius) : 8.5,
            fadeIn: ev.fade_in !== undefined ? Number(ev.fade_in) : 0.7
          });
        }

        else if (ev.type === "fx_burst") {
          const bPos = Array.isArray(ev.pos)
            ? ev.pos
            : (typeof ev.anchor === "string" && players[ev.anchor] ? posAt(players[ev.anchor], t) : [95, 50]);
          bursts.push({
            id: ev.id || `burst_${ei}`,
            t,
            pos: bPos,
            kind: ev.kind || "goal",
            label: ev.label || "",
            duration: Number(ev.duration || 1.5),
            shake: ev.shake !== undefined ? Number(ev.shake) : (ev.kind === "goal" ? 1.0 : 0.45),
            flash: ev.flash !== undefined ? Boolean(ev.flash) : (ev.kind === "goal"),
            color: ev.color || (ev.kind === "goal" ? "#D4FF2A" : "#38BDF8")
          });
        }

        else if (ev.type === "link_players") {
          links.push({
            id: ev.id || `link_${ei}`,
            t,
            until: ev.until !== undefined ? Number(ev.until) : this.duration + 1,
            players: ev.players || [],
            closed: Boolean(ev.closed),
            fillAlpha: ev.fill_alpha !== undefined ? Number(ev.fill_alpha) : 0.12,
            color: ev.color || "#D4FF2A",
            label: ev.label || ""
          });
        }

        else if (ev.type === "callout") {
          callouts.push({
            id: ev.id || `call_${ei}`,
            t,
            until: ev.until !== undefined ? Number(ev.until) : this.duration + 1,
            anchor: ev.anchor,
            offset: ev.offset || [0, -7],
            text: ev.text || "",
            variant: ev.variant || "accent"
          });
        }

        else if (ev.type === "camera_focus") {
          const preset = CAMERA_PRESETS[ev.preset] || CAMERA_PRESETS.full;
          cameraKeys.push({
            t,
            zoom: ev.zoom !== undefined ? Number(ev.zoom) : preset.zoom,
            follow: ev.follow,
            center: ev.center || preset.center,
            duration: Number(ev.duration || 1.0)
          });
        }

        else if (ev.type === "phase_banner") {
          banners.push({
            t,
            tEnd: t + Number(ev.duration || 2.4),
            eyebrow: ev.eyebrow || "",
            title: ev.title || ""
          });
        }

        else if (ev.type === "data_card") {
          // v1.2: veri karti (istatistik, buyuk sayi, kutu grafigi, sut haritasi, oyuncu karti)
          cards.push({
            id: ev.id || `card_${ei}`,
            t,
            tEnd: t + Number(ev.duration || 4.5),
            kind: ev.kind || "big_number",
            title: ev.title || "",
            eyebrow: ev.eyebrow || "",
            data: ev.data || {},
            kaynak: ev.kaynak || "",
            scrim: ev.scrim !== false
          });
        }

        else if (ev.type === "clear_overlays") {
          const keep = new Set(ev.keep || []);
          for (const a of arrows) if (!keep.has(a.id) && a.until > t) a.until = t;
          for (const z of zones) if (!keep.has(z.id) && z.until > t) z.until = t;
          for (const l of links) if (!keep.has(l.id) && l.until > t) l.until = t;
          for (const c of callouts) if (!keep.has(c.id) && c.until > t) c.until = t;
          for (const g of ghosts) if (!keep.has(g.id) && g.until > t) g.until = t;
          for (const ps of passes) if (!keep.has(ps.id) && ps.trailUntil > t) ps.trailUntil = t;
          for (const hm of heatmaps) if (!keep.has(hm.id) && hm.until > t) hm.until = t;
        }
      }

      // Otomatik odak pencereleri: o an anlatilan oyuncular (clear_overlays kisaltmalari dahil, son degerler)
      const focusWins = [];
      const addWin = (id, t0, t1) => { if (id && players[id] && t1 > t0) focusWins.push({ id, t0, t1 }); };
      for (const a of arrows) {
        if (a.playerId) addWin(a.playerId, a.t, Math.min(a.until, a.follow ? a.runEnd + 1.2 : a.t + a.drawSec + 2.5));
      }
      for (const ps of passes) {
        const e = Math.min(ps.trailUntil, ps.tEnd + 1.2);
        addWin(ps.fromId, ps.t - 0.15, e);
        addWin(ps.toId, ps.t - 0.15, e);
      }
      for (const l of links) for (const id of l.players) addWin(id, l.t, Math.min(l.until, l.t + 3.5));
      for (const c of callouts) if (typeof c.anchor === "string") addWin(c.anchor, c.t, Math.min(c.until, c.t + 3.0));

      this.compiled = {
        focusWins,
        cards,
        heatmaps,
        bursts,
        players: Object.values(players),
        playersById: players,
        arrows,
        zones,
        links,
        callouts,
        ghosts,
        passes,
        banners,
        cameraKeys,
        formationBadges,
        captions: this.scenario.captions || [],
        rawPosAt: posAt,
        posAt: (pl, t) => this._resolvedPosAt(pl, t)
      };
    }

    _buildDOM() {
      const root = this.root;
      root.innerHTML = "";
      root.style.width = this.width + "px";
      root.style.height = this.height + "px";
      root.className = `theme-${this.theme} ${this.isVertical ? "aspect-vertical" : "aspect-horizontal"} ${this.chroma ? "chroma-mode" : ""}`;

      const meta = this.scenario.meta || {};

      // Ust krom
      const header = document.createElement("div");
      header.className = "tm-header";
      header.innerHTML = `
        <div class="tm-brand-group">
          <div class="tm-brand-pill"><span class="tm-brand-dot"></span><span>${escapeHtml(meta.brand || "Taktik Masası")}</span></div>
          <div class="tm-eyebrow">${meta.eyebrow ? "— " + escapeHtml(meta.eyebrow) : ""}</div>
        </div>
        <div class="tm-right-group">
          <div class="tm-legend">
            <span class="tm-legend-item"><span class="tm-swatch" style="background:${escapeHtml(this.theme === "tactical-notebook" ? this._teamCol("home") : kitCss(this.teams.home))}"></span>${escapeHtml(this.teams.home.name)}</span>
            <span class="tm-legend-item"><span class="tm-swatch" style="background:${escapeHtml(this.theme === "tactical-notebook" ? this._teamCol("away") : kitCss(this.teams.away))}"></span>${escapeHtml(this.teams.away.name)}</span>
          </div>
          <div class="tm-formation-pill" id="tm-formation-pill"></div>
        </div>
      `;
      root.appendChild(header);

      // Dikey ilerleme cubugu
      const edgeBar = document.createElement("div");
      edgeBar.className = "tm-edge-bar";
      edgeBar.innerHTML = `<div class="tm-edge-bar-fill" id="tm-edge-fill"></div>`;
      root.appendChild(edgeBar);

      // Faz banner
      const banner = document.createElement("div");
      banner.className = "tm-phase-banner";
      banner.id = "tm-phase-banner";
      banner.innerHTML = `<div class="tm-phase-eyebrow" id="tm-pb-eye"></div><div class="tm-phase-title" id="tm-pb-title"></div><div class="tm-phase-rule" id="tm-pb-rule"></div>`;
      root.appendChild(banner);

      // Saha SVG
      const stage = document.createElement("div");
      stage.className = "tm-stage";
      const svg = svgEl("svg", {
        class: "tm-svg",
        viewBox: `0 0 ${this.width} ${this.height}`,
        width: this.width,
        height: this.height
      }, stage);
      root.appendChild(stage);

      this.svg = svg;
      this.defs = svgEl("defs", {}, svg);
      this._buildDefs();

      // Defter susleri (yalnizca tactical-notebook + chroma degilken)
      if (this.theme === "tactical-notebook" && !this.chroma) {
        this._drawNotebookProps(svg);
      }

      // Zoom yapildiginda ust header ve alt altyaziyla cakismamasi icin guvenli sahne kirpmasi
      const clipY = this.isVertical ? 225 : 108;
      const clipH = this.isVertical ? 1405 : 836;
      const clipX = this.isVertical ? 32 : 48;
      const clipW = this.width - clipX * 2;
      this._clipRect = { x: clipX, y: clipY, w: clipW, h: clipH };
      this._layoutCache = new Map();
      const cp = svgEl("clipPath", { id: "tm-stage-clip" }, this.defs);
      svgEl("rect", { x: clipX, y: clipY, width: clipW, height: clipH, rx: 18 }, cp);
      const clipWrap = svgEl("g", { "clip-path": "url(#tm-stage-clip)" }, svg);

      this.cameraG = svgEl("g", { id: "tm-camera" }, clipWrap);
      this.pitchG = svgEl("g", { id: "tm-pitch" }, this.cameraG);
      this.heatmapG = svgEl("g", { id: "tm-heatmaps", "clip-path": "url(#tm-pitch-clip)" }, this.cameraG);
      this.zonesG = svgEl("g", { id: "tm-zones" }, this.cameraG);
      this.linksG = svgEl("g", { id: "tm-links" }, this.cameraG);
      this.ghostsG = svgEl("g", { id: "tm-ghosts" }, this.cameraG);
      this.arrowsG = svgEl("g", { id: "tm-arrows" }, this.cameraG);
      this.playersG = svgEl("g", { id: "tm-players" }, this.cameraG);
      this.ballG = svgEl("g", { id: "tm-ball" }, this.cameraG);
      // Yazilar (alan, baglanti, ok ve oyuncu etiketleri) pullarin ustunde: her zaman okunur
      this.labelsG = svgEl("g", { id: "tm-labels" }, this.cameraG);
      // v1.3: gol/darbe patlamasi (fxG) oyuncu isimlerinin de ustunde (GOL! rozeti hic kapanmaz)
      this.fxG = svgEl("g", { id: "tm-fx" }, this.cameraG);
      this.calloutsG = svgEl("g", { id: "tm-callouts" }, this.cameraG);
      this.atmoG = svgEl("g", { id: "tm-atmo", "pointer-events": "none" }, clipWrap);
      this.hudG = svgEl("g", { id: "tm-hud", "pointer-events": "none" }, clipWrap);

      this._drawPitch();

      // Karaoke altyazi
      const capWrap = document.createElement("div");
      capWrap.className = "tm-caption-wrap";
      capWrap.innerHTML = `<div class="tm-caption-box" id="tm-caption-box"></div>`;
      root.appendChild(capWrap);

      // Veri kartlari (sahnenin ve kenar karartmanin ustunde, baslik ve altyazinin altinda)
      this._buildCards(root);
      if (this.scenario.broadcast) this.tv = new window.MatchBroadcast(this,root,svgEl,escapeHtml);

      this.els = {
        formationPill: root.querySelector("#tm-formation-pill"),
        edgeFill: root.querySelector("#tm-edge-fill"),
        banner: root.querySelector("#tm-phase-banner"),
        pbEye: root.querySelector("#tm-pb-eye"),
        pbTitle: root.querySelector("#tm-pb-title"),
        pbRule: root.querySelector("#tm-pb-rule"),
        captionBox: root.querySelector("#tm-caption-box")
      };
    }

    _buildDefs() {
      const isNb = this.theme === "tactical-notebook";
      const isIso = this.theme === "isometric-25d";
      // v1.2: koyu temalarda tarama cizgileri altindaki ic parlamayla birlikte daha hafif
      const hatchLineOp = isNb ? 0.72 : 0.5;
      const makeHatch = (id, stroke, bg, opacity) => {
        const pat = svgEl("pattern", {
          id, width: 16, height: 16, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)"
        }, this.defs);
        svgEl("rect", { width: 16, height: 16, fill: bg, "fill-opacity": opacity }, pat);
        svgEl("line", { x1: 0, y1: 0, x2: 0, y2: 16, stroke, "stroke-width": 4.2, "stroke-opacity": hatchLineOp }, pat);
      };

      makeHatch("hatch-red", isNb ? "#DC2626" : "#FF4D4D", isNb ? "#FCA5A5" : "#FF4D4D", isNb ? 0.16 : 0.14);
      makeHatch("hatch-lime", isNb ? "#CA8A04" : "#D4FF2A", isNb ? "#FDE047" : "#D4FF2A", isNb ? 0.22 : 0.12);
      makeHatch("hatch-blue", "#4DA6FF", "#4DA6FF", 0.14);

      // Yumusak parlama filtresi (koyu & izometrik tema)
      const flt = svgEl("filter", { id: "tm-glow", x: "-30%", y: "-30%", width: "160%", height: "160%" }, this.defs);
      svgEl("feGaussianBlur", { stdDeviation: 4, result: "b" }, flt);
      const mg = svgEl("feMerge", {}, flt);
      svgEl("feMergeNode", { in: "b" }, mg);
      svgEl("feMergeNode", { in: "SourceGraphic" }, mg);

      // Saha golgesi
      const sh = svgEl("filter", { id: "tm-shadow", x: "-10%", y: "-10%", width: "120%", height: "120%" }, this.defs);
      svgEl("feDropShadow", { dx: 0, dy: 14, stdDeviation: 18, "flood-color": "#000000", "flood-opacity": 0.48 }, sh);

      // ---- v1.2 isik ve golge: her karede ucuz olsun diye filtre degil gradyan ----
      const radial = (id, stops, attrs) => {
        const gr = svgEl("radialGradient", Object.assign({ id }, attrs || {}), this.defs);
        for (const s of stops) svgEl("stop", { offset: s[0], "stop-color": s[1], "stop-opacity": s[2] }, gr);
        return gr;
      };
      // Yumusak yer golgesi (pul ve top)
      radial("tm-soft-shadow", [[0, "#000000", 0.58], [0.55, "#000000", 0.3], [1, "#000000", 0]]);
      // Pul isigi: sol ustten parlama, alt kenarda koyulasma (her takim renginde calisir)
      radial("tm-token-shade", [[0, "#FFFFFF", 0.5], [0.3, "#FFFFFF", 0.1], [0.62, "#000000", 0], [1, "#000000", 0.32]],
        { cx: 0.38, cy: 0.32, r: 0.78, fx: 0.32, fy: 0.24 });
      // Top golgelendirmesi
      radial("tm-ball-shade", [[0, "#FFFFFF", 0], [0.6, "#000000", 0.06], [1, "#000000", 0.42]],
        { cx: 0.38, cy: 0.32, r: 0.75 });
      // Alan ic parlamasi (merkez dolu, kenara dogru soner)
      const zoneCols = { red: isNb ? "#DC2626" : "#FF4D4D", lime: isNb ? "#CA8A04" : "#D4FF2A", blue: "#4DA6FF" };
      for (const k in zoneCols) {
        radial(`tm-zone-glow-${k}`, [[0, zoneCols[k], isNb ? 0.1 : 0.3], [0.7, zoneCols[k], isNb ? 0.05 : 0.12],
          [1, zoneCols[k], isNb ? 0.03 : 0.06]]);
      }

      if (!isNb) {
        // Saha isigi: ortasi aydinlik, kenarlari koyu (izometrikte stadyum isigi gibi sicak beyaz)
        const corners = [[0, 0], [100, 0], [100, 100], [0, 100]].map(c => this.project(c[0], c[1], 0));
        const xs = corners.map(c => c.x), ys = corners.map(c => c.y);
        const bx = Math.min(...xs), by = Math.min(...ys), bw = Math.max(...xs) - bx, bh = Math.max(...ys) - by;
        const cx = bx + bw / 2, cy = by + bh / 2;
        const k = bh / bw;
        radial("tm-pitch-light", isIso
          ? [[0, "#FFFFFF", 0.12], [0.5, "#FFFFFF", 0.035], [0.82, "#000000", 0.12], [1.0, "#000000", 0.3]]
          : [[0, "#A8E6FF", 0.1], [0.55, "#A8E6FF", 0.025], [0.85, "#000000", 0.12], [1.0, "#000000", 0.32]],
          {
            gradientUnits: "userSpaceOnUse", cx: cx.toFixed(1), cy: cy.toFixed(1), r: (bw * 0.62).toFixed(1),
            gradientTransform: `translate(${cx.toFixed(1)} ${cy.toFixed(1)}) scale(1 ${k.toFixed(4)}) translate(${(-cx).toFixed(1)} ${(-cy).toFixed(1)})`
          });
        // v1.3: stadyum projektör huzmesi ve gol flasi gradyanlari (sifir SVG filtresi)
        const beamG = svgEl("linearGradient", { id: "tm-beam-grad", x1: "0%", y1: "0%", x2: "0%", y2: "100%" }, this.defs);
        svgEl("stop", { offset: "0%", "stop-color": "#FFFFFF", "stop-opacity": isIso ? 0.14 : 0.1 }, beamG);
        svgEl("stop", { offset: "65%", "stop-color": "#D4FF2A", "stop-opacity": 0.03 }, beamG);
        svgEl("stop", { offset: "100%", "stop-color": "#FFFFFF", "stop-opacity": 0 }, beamG);
        radial("tm-goal-flash", [[0, "#FEF08A", 0.55], [0.45, "#D4FF2A", 0.2], [1, "#D4FF2A", 0]]);
      }

      // v1.3: isi haritasini saha cizgilerine kirpan clipPath
      const pclip = svgEl("clipPath", { id: "tm-pitch-clip" }, this.defs);
      svgEl("path", { d: this._polyPath([[0, 0], [100, 0], [100, 100], [0, 100]], true) }, pclip);

      // Forma desenleri (teams.<taraf>.pattern + color2); pul dolgusu url(#tm-kit-<taraf>)
      this._kitIds = {};
      for (const side of ["home", "away"]) {
        const kit = kitOf(this.teams[side]);
        if (!kit) continue;
        const id = `tm-kit-${side}`;
        const pe = svgEl("pattern", {
          id, patternUnits: "objectBoundingBox", patternContentUnits: "objectBoundingBox", width: 1, height: 1
        }, this.defs);
        svgEl("rect", { x: 0, y: 0, width: 1, height: 1, fill: kit.c1 }, pe);
        const bw = 1 / 7;
        if (kit.pat === "stripes" || kit.pat === "hoops") {
          // 7 bant; ortadaki (numaranin oturdugu) ana renkte kalir
          for (const b of [0, 2, 4, 6]) {
            svgEl("rect", kit.pat === "stripes"
              ? { x: b * bw, y: 0, width: bw, height: 1, fill: kit.c2 }
              : { x: 0, y: b * bw, width: 1, height: bw, fill: kit.c2 }, pe);
          }
        } else if (kit.pat === "halves") {
          svgEl("rect", { x: 0.5, y: 0, width: 0.5, height: 1, fill: kit.c2 }, pe);
        } else if (kit.pat === "sash") {
          svgEl("polygon", { points: "0,0.1 0.1,0 1,0.9 0.9,1", fill: kit.c2 }, pe);
        }
        this._kitIds[side] = id;
      }
    }

    // Isim etiketi genisligi: yerlesim ve cizim ayni olcuyu kullanir (koyu temalarda takim rengi serit payi)
    _nameW(label, fontSize) {
      return Math.max(54, label.length * fontSize * 0.62 + 16) + (this.theme === "tactical-notebook" ? 0 : 6);
    }

    // Otomatik odak: halo = anlatilan oyuncunun parlamasi; keep/gw = sonme hesabinda kisa bosluklari kapatan uzatilmis pencere
    _focusAt(t) {
      const res = { gw: 0, halo: {}, keep: {} };
      if (!this.autoFocus) return res;
      for (const w of this.compiled.focusWins) {
        if (t < w.t0 || t > w.t1 + 1.3) continue;
        const a = smoothstep((t - w.t0) / 0.3);
        const h = a * (1 - smoothstep((t - w.t1) / 0.4));
        const b = a * (1 - smoothstep((t - w.t1 - 0.8) / 0.45));
        if (h > (res.halo[w.id] || 0)) res.halo[w.id] = h;
        if (b > (res.keep[w.id] || 0)) res.keep[w.id] = b;
        if (b > res.gw) res.gw = b;
      }
      return res;
    }

    _dimOf(focus, id) {
      return 1 - 0.42 * Math.max(0, focus.gw - (focus.keep[id] || 0));
    }

    _drawNotebookProps(svg) {
      const g = svgEl("g", { opacity: 0.92 }, svg);
      // Sag ust ahsap kalem
      const penX = this.width - 210, penY = 18;
      const pen = svgEl("g", { transform: `translate(${penX}, ${penY}) rotate(-18)` }, g);
      svgEl("rect", { x: 0, y: 0, width: 220, height: 18, rx: 3, fill: "#EAB308", stroke: "#854D0E", "stroke-width": 1.5 }, pen);
      svgEl("rect", { x: 0, y: 0, width: 24, height: 18, rx: 3, fill: "#F472B6" }, pen);
      svgEl("rect", { x: 24, y: 0, width: 10, height: 18, fill: "#CBD5E1" }, pen);
      svgEl("polygon", { points: "220,0 248,9 220,18", fill: "#FDE68A", stroke: "#854D0E", "stroke-width": 1.2 }, pen);
      svgEl("polygon", { points: "238,6 248,9 238,12", fill: "#1E293B" }, pen);

      // Sol alt sari fosforlu kalem ucu
      const mk = svgEl("g", { transform: `translate(-24, ${this.height - 86}) rotate(-22)` }, g);
      svgEl("rect", { x: 0, y: 0, width: 150, height: 32, rx: 6, fill: "#1E293B" }, mk);
      svgEl("rect", { x: 150, y: 4, width: 32, height: 24, rx: 4, fill: "#FACC15" }, mk);

      // Sag alt atac
      const clip = svgEl("g", { transform: `translate(${this.width - 115}, ${this.height - 95}) rotate(24)` }, g);
      svgEl("path", {
        d: "M 10,48 L 10,16 A 12,12 0 0 1 34,16 L 34,58 A 8,8 0 0 1 18,58 L 18,22",
        fill: "none", stroke: "#94A3B8", "stroke-width": 4.2, "stroke-linecap": "round"
      }, clip);
    }

    _polyPath(uvPts, close, sketchSeed) {
      const pts = uvPts.map(pt => this.project(pt[0], pt[1], pt[2] || 0));
      if (this.theme === "tactical-notebook" && sketchSeed) {
        const wobbled = [];
        for (let i = 0; i < pts.length - (close ? 0 : 1); i++) {
          const a = pts[i];
          const b = pts[(i + 1) % pts.length];
          const steps = Math.max(2, Math.min(12, Math.round(Math.hypot(b.x - a.x, b.y - a.y) / 45)));
          for (let k = 0; k < steps; k++) {
            const f = k / steps;
            const wob = (detHash(sketchSeed * 97 + i * 31 + k * 7) - 0.5) * 2.4;
            wobbled.push([lerp(a.x, b.x, f) + wob, lerp(a.y, b.y, f) - wob * 0.7]);
          }
        }
        if (!close) wobbled.push([pts[pts.length - 1].x, pts[pts.length - 1].y]);
        return "M " + wobbled.map(p => `${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(" L ") + (close ? " Z" : "");
      }
      return "M " + pts.map(p => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" L ") + (close ? " Z" : "");
    }

    _drawPitch() {
      let g = this.pitchG;
      g.innerHTML = "";
      const isNb = this.theme === "tactical-notebook";
      const isIso = this.theme === "isometric-25d";

      const pad = 2.6;
      const outerCorners = [[-pad, -pad], [100 + pad, -pad], [100 + pad, 100 + pad], [-pad, 100 + pad]];

      // Dis cerceve + golge
      const pitchBg = isNb ? "#FFFDF8" : (isIso ? "#145A30" : "#0E181C");
      const stripeA = isNb ? "transparent" : (isIso ? "#186B39" : "#111E23");
      const lineColor = isNb ? "#24303F" : (isIso ? "rgba(255,255,255,0.78)" : "rgba(255,255,255,0.26)");
      const subLineColor = isNb ? "rgba(36,48,63,0.16)" : (isIso ? "rgba(255,255,255,0.14)" : "rgba(255,255,255,0.08)");

      svgEl("path", {
        d: this._polyPath(outerCorners, true, 11),
        fill: pitchBg,
        stroke: isNb ? "#24303F" : (isIso ? "rgba(255,255,255,0.18)" : "rgba(255,255,255,0.14)"),
        "stroke-width": isNb ? 2.5 : 2,
        filter: isNb ? null : "url(#tm-shadow)"
      }, g);

      // Cim seritleri (10 serit, u ekseninde)
      if (!isNb) {
        for (let i = 0; i < 10; i += 2) {
          const u0 = i * 10, u1 = (i + 1) * 10;
          svgEl("path", {
            d: this._polyPath([[u0, 0], [u1, 0], [u1, 100], [u0, 100]], true),
            fill: stripeA,
            "fill-opacity": isIso ? 0.55 : 0.7
          }, g);
        }
        // v1.2: saha isigi (orta aydinlik, kenar koyu)
        svgEl("path", {
          d: this._polyPath(outerCorners, true),
          fill: "url(#tm-pitch-light)"
        }, g);
      }

      // Koridor / 1.-2.-3. Bolge ince kilavuz cizgileri
      for (const uZone of [33.3, 66.6]) {
        svgEl("path", {
          d: this._polyPath([[uZone, 0], [uZone, 100]], false),
          fill: "none", stroke: subLineColor, "stroke-width": 1.6, "stroke-dasharray": "8 8"
        }, g);
      }
      for (const vLane of [18, 36, 64, 82]) {
        svgEl("path", {
          d: this._polyPath([[0, vLane], [100, vLane]], false),
          fill: "none", stroke: subLineColor, "stroke-width": 1.4, "stroke-dasharray": "6 10"
        }, g);
      }

      // Bolge etiketleri (cok zarif)
      const zoneNames = ["1. BÖLGE", "2. BÖLGE", "3. BÖLGE"];
      const zoneU = [16.6, 50, 83.3];
      for (let i = 0; i < 3; i++) {
        const pt = this.project(zoneU[i], this.isVertical ? 11.5 : 3.6, 0);
        const lbl = svgEl("text", {
          x: pt.x, y: pt.y,
          fill: isNb ? "rgba(36,48,63,0.38)" : "rgba(255,255,255,0.24)",
          "font-family": "JetBrains Mono, Consolas, monospace",
          "font-size": this.isVertical ? 14 : 13,
          "font-weight": 800,
          "text-anchor": "middle",
          "letter-spacing": "0.1em"
        }, g);
        lbl.textContent = zoneNames[i];
      }

      // Ana saha cizgileri (v1.2: ayri grupta; koyu temalarda altina genis ve silik bir kopya = cizgi parlamasi)
      const pitchG = g;
      g = svgEl("g", {}, pitchG);
      const sw = isNb ? 2.8 : (isIso ? 2.6 : 2.2);
      const lineAttrs = { fill: "none", stroke: lineColor, "stroke-width": sw, "stroke-linejoin": "round", "stroke-linecap": "round" };

      // Dis cizgi
      svgEl("path", Object.assign({ d: this._polyPath([[0, 0], [100, 0], [100, 100], [0, 100]], true, 21) }, lineAttrs), g);
      // Orta saha cizgisi
      svgEl("path", Object.assign({ d: this._polyPath([[50, 0], [50, 100]], false, 22) }, lineAttrs), g);

      // Orta daire (32 nokta poligon -> 2.5D izometrikte de kusursuz elips olur!)
      const circlePts = [];
      for (let i = 0; i < 32; i++) {
        const a = (i / 32) * Math.PI * 2;
        circlePts.push([50 + Math.cos(a) * 9.2, 50 + Math.sin(a) * 13.5]);
      }
      svgEl("path", Object.assign({ d: this._polyPath(circlePts, true, 23) }, lineAttrs), g);

      // Orta nokta
      const midPt = this.project(50, 50, 0);
      svgEl("circle", { cx: midPt.x, cy: midPt.y, r: 4.5 * midPt.scale, fill: lineColor }, g);

      // Iki ceza sahasi + altipas + penalti noktasi + ceza yayi + kale
      const drawEnd = (isOpp, seedBase) => {
        const u0 = isOpp ? 100 : 0;
        const dir = isOpp ? -1 : 1;
        // Buyuk ceza sahasi (16.5m x 40.3m -> u: 16.5, v: 20.4..79.6)
        svgEl("path", Object.assign({
          d: this._polyPath([[u0, 20.4], [u0 + dir * 16.5, 20.4], [u0 + dir * 16.5, 79.6], [u0, 79.6]], false, seedBase + 1)
        }, lineAttrs), g);
        // Altipas (5.5m x 18.3m -> u: 5.5, v: 36.5..63.5)
        svgEl("path", Object.assign({
          d: this._polyPath([[u0, 36.5], [u0 + dir * 5.5, 36.5], [u0 + dir * 5.5, 63.5], [u0, 63.5]], false, seedBase + 2)
        }, lineAttrs), g);
        // Penalti noktasi
        const pen = this.project(u0 + dir * 11, 50, 0);
        svgEl("circle", { cx: pen.x, cy: pen.y, r: 3.8 * pen.scale, fill: lineColor }, g);
        // Ceza yayi
        const arcPts = [];
        for (let i = -8; i <= 8; i++) {
          const ang = (i / 8) * 0.92;
          const au = u0 + dir * (11 + Math.cos(ang) * 9.15);
          const av = 50 + Math.sin(ang) * 13.4;
          if ((isOpp && au <= 83.5) || (!isOpp && au >= 16.5)) arcPts.push([au, av]);
        }
        if (arcPts.length >= 2) {
          svgEl("path", Object.assign({ d: this._polyPath(arcPts, false, seedBase + 3) }, lineAttrs), g);
        }
        // Kale (2.5D temada dik 3B kale direkleri + ag!)
        const gv1 = 44.5, gv2 = 55.5;
        if (isIso) {
          const zH = 7.5;
          const b1 = this.project(u0, gv1, 0), b2 = this.project(u0, gv2, 0);
          const t1 = this.project(u0, gv1, zH), t2 = this.project(u0, gv2, zH);
          const d1 = this.project(u0 - dir * 2.2, gv1, 0), d2 = this.project(u0 - dir * 2.2, gv2, 0);
          const dt1 = this.project(u0 - dir * 2.2, gv1, zH * 0.9), dt2 = this.project(u0 - dir * 2.2, gv2, zH * 0.9);
          // Ag arka yuzey
          svgEl("polygon", {
            points: `${b1.x},${b1.y} ${b2.x},${b2.y} ${d2.x},${d2.y} ${d1.x},${d1.y}`,
            fill: "rgba(255,255,255,0.08)", stroke: "rgba(255,255,255,0.28)", "stroke-width": 1.2
          }, g);
          svgEl("polygon", {
            points: `${t1.x},${t1.y} ${t2.x},${t2.y} ${dt2.x},${dt2.y} ${dt1.x},${dt1.y}`,
            fill: "rgba(255,255,255,0.06)", stroke: "rgba(255,255,255,0.25)", "stroke-width": 1.2
          }, g);
          // On direkler + ust direk
          svgEl("polyline", {
            points: `${b1.x},${b1.y} ${t1.x},${t1.y} ${t2.x},${t2.y} ${b2.x},${b2.y}`,
            fill: "none", stroke: "#FFFFFF", "stroke-width": 3.2, "stroke-linejoin": "round"
          }, g);
        } else {
          svgEl("path", {
            d: this._polyPath([[u0, gv1], [u0 - dir * 2.2, gv1], [u0 - dir * 2.2, gv2], [u0, gv2]], false, seedBase + 4),
            fill: isNb ? "rgba(36,48,63,0.08)" : "rgba(255,255,255,0.10)",
            stroke: lineColor,
            "stroke-width": sw * 1.15
          }, g);
        }
      };

      drawEnd(false, 40);
      drawEnd(true, 60);

      if (!isNb) {
        const glow = g.cloneNode(true);
        glow.setAttribute("opacity", isIso ? "0.17" : "0.32");
        for (const el of glow.querySelectorAll("*")) {
          const tag = el.tagName.toLowerCase();
          if (tag === "circle") {
            el.setAttribute("r", (parseFloat(el.getAttribute("r")) * 2.2).toFixed(2));
            continue;
          }
          if (el.getAttribute("fill") && el.getAttribute("fill") !== "none") el.setAttribute("fill", "none");
          const sw0 = parseFloat(el.getAttribute("stroke-width") || "0");
          if (sw0 > 0) el.setAttribute("stroke-width", (sw0 * 3.4).toFixed(2));
        }
        pitchG.insertBefore(glow, g);
      }
    }

    _evalCamera(t) {
      const keys = this.compiled.cameraKeys;
      const aim = k => {
        const p = this.compiled.playersById[k.follow];
        if (p) return this.compiled.posAt(p,t);
        if (k.follow === "ball") {
          const shot=this.compiled.passes.filter(s=>s.t<=t).pop();
          if (shot) return shot.from.map((v,i)=>lerp(v,shot.to[i],easeOutCubic(clamp((t-shot.t)/(shot.tEnd-shot.t),0,1))));
        }
        return k.center;
      };
      let prev = keys[0];
      for (let i = 1; i < keys.length; i++) {
        const k = keys[i];
        if (t < k.t) break;
        if (t >= k.t + k.duration) {
          prev = k;
        } else {
          const e = easeInOutCubic((t - k.t) / Math.max(0.001, k.duration));
          return {
            zoom: lerp(prev.zoom, k.zoom, e),
            center: aim(prev).map((v,i)=>lerp(v,aim(k)[i],e))
          };
        }
      }
      return { zoom: prev.zoom, center: aim(prev) };
    }

    _zoneLabelCenter(z) {
      const zg = z.zg;
      let lu = zg.center[0], lv = zg.center[1];
      if (z.labelPos === "bottom") {
        if (this.orientation === "horizontal") lv = Math.min(97, zg.center[1] + zg.ry * 0.92);
        else lu = Math.max(3, zg.center[0] - zg.rx * 0.92);
      } else if (z.labelPos === "top") {
        if (this.orientation === "horizontal") lv = Math.max(3, zg.center[1] - zg.ry * 0.92);
        else lu = Math.min(97, zg.center[0] + zg.rx * 0.92);
      }
      return this.project(lu, lv, 0);
    }

    // "GOL!" rozetinin yeri (p: 0-1 ilerleme). Cizim ve ad yerlesimi ayni kutuyu kullanir; ad rozetin altinda kalmaz.
    _burstBadge(b, p) {
      const pt = this.project(b.pos[0], b.pos[1], this.theme === "isometric-25d" ? 3.5 : 0);
      const cr = this._clipRect, tw = Math.max(106, String(b.label).length * 18 + 38), bh = 44;
      const rawX = pt.x + (b.pos[0] > 86 && !this.isVertical ? -68 : 0);
      const rawY = pt.y - 84 * pt.scale + lerp(12, -10, easeOutCubic(p));
      return {
        tw, bh,
        x: clamp(rawX, cr.x + tw / 2 + 16, cr.x + cr.w - tw / 2 - 16),
        y: clamp(rawY, cr.y + bh / 2 + 16, cr.y + cr.h - bh / 2 - 16)
      };
    }

    // Vurgu balonu geometrisi; off verilirse (yerlesimden gelen) yazarin offset'i yerine o kullanilir
    _calloutGeom(cl, t, off) {
      const C = this.compiled;
      let baseUV = [50, 50];
      if (Array.isArray(cl.anchor)) baseUV = cl.anchor;
      else if (typeof cl.anchor === "string" && C.playersById[cl.anchor]) {
        baseUV = C.posAt(C.playersById[cl.anchor], t);
      }
      const pt = this.project(baseUV[0], baseUV[1], this.theme === "isometric-25d" ? 4 : 0);
      const ox = off ? off.ox : (cl.offset[0] || 0) * 6;
      const oy = off ? off.oy : (cl.offset[1] || -8) * 6;
      return { ax: pt.x, ay: pt.y, cx: pt.x + ox, cy: pt.y + oy, ox, oy,
               tw: Math.max(88, cl.text.length * 10.5 + 26), bh: 32 };
    }

    // Kamera uzayinda gorunen dikdortgen (klip alaninin kamera donusumunun tersi)
    _visibleRect(t) {
      const c = this._clipRect;
      const cam = this._evalCamera(t);
      if (Math.abs(cam.zoom - 1.0) <= 0.002) return { x1: c.x, y1: c.y, x2: c.x + c.w, y2: c.y + c.h };
      const tgt = this.project(cam.center[0], cam.center[1], 0);
      const tx = this.pitch.x + this.pitch.w * 0.5 - tgt.x * cam.zoom;
      const ty = this.pitch.y + this.pitch.h * 0.5 - tgt.y * cam.zoom;
      return {
        x1: (c.x - tx) / cam.zoom, y1: (c.y - ty) / cam.zoom,
        x2: (c.x + c.w - tx) / cam.zoom, y2: (c.y + c.h - ty) / cam.zoom
      };
    }

    _labelLayout(t) {
      const k = Math.floor(t / LABEL_BUCKET);
      const L0 = this._layoutAtBucket(k);
      const w = smoothstep(((t - k * LABEL_BUCKET) / LABEL_BUCKET - 0.5) / 0.5);
      return w <= 0 ? L0 : blendLayouts(L0, this._layoutAtBucket(k + 1), w);
    }

    // Oyuncu pullarinin ust uste binmesini onleyen saf, deterministik ayirici (paralel render guvenli).
    _resolvedPositions(t) {
      const C = this.compiled;
      if (!this.preventOverlap || C.players.length < 2) {
        const m = {};
        for (const pl of C.players) m[pl.id] = C.rawPosAt(pl, t);
        return m;
      }
      if (this._posCacheMap && this._posCacheT === t && this._posCacheTheme === this.theme) {
        return this._posCacheMap;
      }
      const isIso = this.theme === "isometric-25d";
      const baseR = this.isVertical ? 24 : 23;
      const nodes = [];
      const out = {};
      for (const pl of C.players) {
        const raw = C.rawPosAt(pl, t);
        const uv = [raw[0], raw[1]];
        out[pl.id] = uv;
        if (t >= pl.bornAt) {
          const w = smoothstep((t - pl.bornAt) / Math.max(0.15, pl.popDur));
          nodes.push({ pl, uv, w });
        }
      }
      nodes.sort((a, b) => {
        const ta = a.pl.team === "home" ? 0 : 1;
        const tb = b.pl.team === "home" ? 0 : 1;
        if (ta !== tb) return ta - tb;
        return a.pl.id < b.pl.id ? -1 : (a.pl.id > b.pl.id ? 1 : 0);
      });
      const zH = isIso ? 1.4 : 0;
      const isHoriz = this.orientation === "horizontal";
      const baseUpx = (isHoriz ? this.pitch.w : this.pitch.h) / 100;
      const baseVpx = (isHoriz ? this.pitch.h : this.pitch.w) / 100;
      const isoU = isIso ? (isHoriz ? 0.88 : 0.76) : 1.0;
      const isoV = isIso ? (isHoriz ? 0.70 : 0.88) : 1.0;

      for (let iter = 0; iter < 14; iter++) {
        let moved = false;
        for (let i = 0; i < nodes.length; i++) {
          const A = nodes[i];
          const ptA = this.project(A.uv[0], A.uv[1], zH);
          const rA = baseR * ptA.scale;
          for (let j = i + 1; j < nodes.length; j++) {
            const B = nodes[j];
            const ptB = this.project(B.uv[0], B.uv[1], zH);
            const rB = baseR * ptB.scale;
            const minD = (rA + rB) * 1.35;
            let dx = ptB.x - ptA.x;
            let dy = ptB.y - ptA.y;
            let d = Math.hypot(dx, dy);
            if (d >= minD) continue;
            const pairW = Math.min(A.w, B.w);
            if (pairW <= 0.001) continue;
            moved = true;
            if (d < 0.5) {
              if (A.pl.team !== B.pl.team) {
                dx = isHoriz ? 1.0 : 0.35;
                dy = isHoriz ? 0.35 : -1.0;
              } else {
                const ang = ((i * 7 + j * 13) % 12) * (Math.PI / 6);
                dx = Math.cos(ang);
                dy = Math.sin(ang);
              }
              d = Math.hypot(dx, dy) || 1;
            }
            const pushPx = (minD - d) * 0.54 * pairW;
            const sx = (dx / d) * pushPx;
            const sy = (dy / d) * pushPx;
            const avgScale = 0.5 * (ptA.scale + ptB.scale);
            const pxPerU = Math.max(2, baseUpx * isoU * avgScale);
            const pxPerV = Math.max(2, baseVpx * isoV * avgScale);
            let du, dv;
            if (isHoriz) {
              du = sx / pxPerU;
              dv = sy / pxPerV;
            } else {
              dv = sx / pxPerV;
              du = -sy / pxPerU;
            }
            A.uv[0] = clamp(A.uv[0] - du, 3.5, 96.5);
            A.uv[1] = clamp(A.uv[1] - dv, 5.0, 95.0);
            B.uv[0] = clamp(B.uv[0] + du, 3.5, 96.5);
            B.uv[1] = clamp(B.uv[1] + dv, 5.0, 95.0);
          }
        }
        if (!moved) break;
      }
      this._posCacheT = t;
      this._posCacheTheme = this.theme;
      this._posCacheMap = out;
      return out;
    }

    _resolvedPosAt(pl, t) {
      const m = this._resolvedPositions(t);
      return m[pl.id] || this.compiled.rawPosAt(pl, t);
    }

    _layoutAtBucket(k) {
      const cache = this._layoutCache;
      if (cache.has(k)) return cache.get(k);
      if (cache.size > 6000) cache.clear();
      const L = this._computeLayout(clamp(k * LABEL_BUCKET, 0, this.duration + 0.5));
      cache.set(k, L);
      return L;
    }

    // Aci-gozlu yerlesim: sabit kutular (vurgu balonu, alan etiketi, top) -> ok etiketleri -> baglanti
    // etiketleri -> oyuncu adlari (once konusulan oyuncular). Her aday kutu icin maliyet = pullarla ve
    // yerlesmis kutularla kesisim alani + gorunur alan disina tasan alan + varsayilan konumdan sapma cezasi.
    _computeLayout(tb) {
      const C = this.compiled;
      const isIso = this.theme === "isometric-25d";
      const out = { players: {}, arrows: {}, links: {}, callouts: {} };
      const view = this._visibleRect(tb);
      const baseR = this.isVertical ? 24 : 23;

      const act = [];
      for (const pl of C.players) {
        // On pay: dilim icinde dogacak oyuncu da hesaba girer; yoksa adi ilk dilimde varsayilan yerde baslar, sonra sicrar
        if (tb < pl.bornAt - LABEL_BUCKET) continue;
        const pos = C.posAt(pl, tb);
        const pt = this.project(pos[0], pos[1], isIso ? 1.4 : 0);
        const r = baseR * pt.scale;
        // disc: pulla ayni alanli kare (oyuncu adlari icin; adlar pula bitisik durur).
        // full: kontur ve 4 px pay dahil tam pul kutusu (balon, ok ve baglanti yazilari pulun kenarina bile binmesin).
        act.push({
          pl, pt, r,
          disc: rectAround(pt.x, pt.y, r * 1.77, r * 1.77),
          full: rectAround(pt.x, pt.y, 2 * r + 8, 2 * r + 8)
        });
      }

      const boxes = [];
      for (const z of C.zones) {
        if (!z.label || tb < z.t - LABEL_BUCKET || tb > z.until + 0.4) continue;
        const c = this._zoneLabelCenter(z);
        boxes.push(rectAround(c.x, c.y, Math.max(100, z.label.length * 11.2 + 28), 30));
      }
      let ball = null;
      for (const ps of C.passes) if (tb >= ps.t) ball = ps;
      if (ball) {
        const e = easeOutCubic((tb - ball.t) / Math.max(0.05, ball.tEnd - ball.t));
        const bp = this.project(lerp(ball.from[0], ball.to[0], e), lerp(ball.from[1], ball.to[1], e), 0);
        boxes.push(rectAround(bp.x, bp.y, 22 * bp.scale, 22 * bp.scale));
      }
      for (const b of C.bursts || []) {
        if (!b.label || tb < b.t - LABEL_BUCKET || tb > b.t + b.duration) continue;
        const r = this._burstBadge(b, 0.2);
        boxes.push(rectAround(r.x, r.y, r.tw + 6, r.bh + 24));
      }

      // discW: pul ortmenin agirligi. Balon ve ok/baglanti yazilari opak ve buyuk oldugu icin bir oyuncuyu
      // ortmeleri daha pahali (3 / 2); boylece kucuk bir kesisimde bile bos yana kayarlar.
      const cost = (rect, skipId, discW) => {
        const dw = discW || 1;
        let c = 0;
        for (const a of act) if (a.pl.id !== skipId) c += dw * rectOverlap(rect, dw > 1 ? a.full : a.disc);
        for (const b of boxes) c += 1.3 * rectOverlap(rect, b);
        const area = (rect.x2 - rect.x1) * (rect.y2 - rect.y1);
        return c + 1.6 * (area - rectOverlap(rect, view));
      };

      // Secilen kutu gorunur alandan tasiyorsa (sigdigi surece) iceri itilir; yazi kadraj kenarinda kesilmez
      const nudge = (rect) => {
        const pad = 3;
        let dx = 0, dy = 0;
        if (rect.x2 - rect.x1 <= view.x2 - view.x1 - 2 * pad) {
          if (rect.x1 < view.x1 + pad) dx = view.x1 + pad - rect.x1;
          else if (rect.x2 > view.x2 - pad) dx = view.x2 - pad - rect.x2;
        }
        if (rect.y2 - rect.y1 <= view.y2 - view.y1 - 2 * pad) {
          if (rect.y1 < view.y1 + pad) dy = view.y1 + pad - rect.y1;
          else if (rect.y2 > view.y2 - pad) dy = view.y2 - pad - rect.y2;
        }
        return { dx, dy, rect: { x1: rect.x1 + dx, y1: rect.y1 + dy, x2: rect.x2 + dx, y2: rect.y2 + dy } };
      };

      // Vurgu balonlari: yazarin offset'i esas; balon bir pulu (kendi oyuncusu dahil) ortuyorsa en yakin
      // ayna konumuna kayar. Sonra diger her etiket balonlardan kacar.
      for (const cl of C.callouts) {
        // Pencere: belirmeden bir dilim once, sonme (0,35 sn) bitene kadar; ara karelerde balon yazar konumuna sicramaz
        if (tb < cl.t - LABEL_BUCKET || tb > cl.until + 0.35) continue;
        const g = this._calloutGeom(cl, tb);
        const A = g.tw * g.bh;
        const up = -Math.max(Math.abs(g.oy), g.bh / 2 + 30);
        const cands = [
          [g.ox, g.oy, 0], [-g.ox, g.oy, 0.05], [g.ox, -g.oy, 0.07], [-g.ox, -g.oy, 0.09],
          [0, up, 0.08], [0, -up, 0.1], [g.tw / 2 + 34, 0, 0.11], [-(g.tw / 2 + 34), 0, 0.11]
        ];
        let best = null;
        cands.forEach((cd, slot) => {
          const rect = rectAround(g.ax + cd[0], g.ay + cd[1], g.tw, g.bh);
          const c = cost(rect, null, 3) + cd[2] * A;
          if (!best || c < best.c) best = { c, ox: cd[0], oy: cd[1], rect, slot };
        });
        const nc = nudge(best.rect);
        out.callouts[cl.id] = { ox: best.ox + nc.dx, oy: best.oy + nc.dy, slot: best.slot };
        boxes.push(nc.rect);
      }

      // Ok etiketleri: okun 5 noktasi x iki yan. Kosan oyuncu yerine okun ucundaki son konumu sayilir,
      // boylece etiket kosu sirasinda oyuncudan kacmaz.
      for (const ar of C.arrows) {
        if (!ar.label || tb < ar.t - LABEL_BUCKET || tb > ar.until + 0.4) continue;
        const tw = Math.max(82, ar.label.length * 10 + 20), bh = 26, A = tw * bh;
        const endDisc = [];
        if (ar.follow) {
          const ep = ar.ctrl[ar.ctrl.length - 1];
          const p = this.project(ep[0], ep[1], isIso ? 1.4 : 0);
          const r = baseR * p.scale;
          endDisc.push(rectAround(p.x, p.y, 2 * r + 8, 2 * r + 8));
        }
        let best = null;
        [0.55, 0.42, 0.68, 0.3, 0.8].forEach((s, si) => {
          const ev = evalBezier(ar.ctrl, s);
          const p = this.project(ev.u, ev.v, 0);
          const q = this.project(ev.u + ev.du * 0.02, ev.v + ev.dv * 0.02, 0);
          let nx = p.y - q.y, ny = q.x - p.x;
          const nl = Math.hypot(nx, ny);
          if (nl < 1e-6) { nx = 0; ny = -1; } else { nx /= nl; ny /= nl; }
          if (ny > 0 || (ny === 0 && nx > 0)) { nx = -nx; ny = -ny; }
          [1, -1].forEach((side, sdi) => {
            const d = Math.abs(nx) * tw / 2 + Math.abs(ny) * bh / 2 + 8;
            const cx = p.x + nx * side * d, cy = p.y + ny * side * d;
            const rect = rectAround(cx, cy, tw, bh);
            let c = cost(rect, ar.follow ? ar.playerId : null, 2) + (si * 0.05 + sdi * 0.04) * A;
            for (const ed of endDisc) c += 2 * rectOverlap(rect, ed);
            if (!best || c < best.c) best = { c, x: cx, y: cy, rect, slot: si * 2 + sdi };
          });
        });
        const na = nudge(best.rect);
        out.arrows[ar.id] = { x: best.x + na.dx, y: best.y + na.dy, slot: best.slot };
        boxes.push(na.rect);
      }

      // Baglanti (ucgen / hat) etiketleri: agirlik merkezi ve cevresi
      for (const lk of C.links) {
        if (!lk.label || tb < lk.t - LABEL_BUCKET || tb > lk.until + 0.4) continue;
        let cu = 0, cv = 0, n = 0;
        for (const pid of lk.players) {
          const pl = C.playersById[pid];
          if (pl && tb >= pl.bornAt) { const q = C.posAt(pl, tb); cu += q[0]; cv += q[1]; n++; }
        }
        if (n < 2) continue;
        const c0 = this.project(cu / n, cv / n, 0);
        const tw = Math.max(84, lk.label.length * 10 + 22), bh = 28, A = tw * bh;
        let best = null;
        [[0, 0], [0, -44], [0, 44], [-0.6 * tw - 10, 0], [0.6 * tw + 10, 0], [0, -88], [0, 88]].forEach((o, oi) => {
          const rect = rectAround(c0.x + o[0], c0.y + o[1], tw, bh);
          const c = cost(rect, null, 2) + oi * 0.05 * A;
          if (!best || c < best.c) best = { c, dx: o[0], dy: o[1], rect, slot: oi };
        });
        const nl = nudge(best.rect);
        out.links[lk.id] = { dx: best.dx + nl.dx, dy: best.dy + nl.dy, slot: best.slot };
        boxes.push(nl.rect);
      }

      // Oyuncu adlari. Oncelik: o an anlatilan (balon, ok, baglanti, pas) > yeni giren vurgulu >
      // ev sahibi adlari > rakip adlari > otomatik mevki etiketleri (cakisirsa gizlenir).
      const subjects = new Set();
      for (const cl of C.callouts) if (tb >= cl.t && tb <= cl.until && typeof cl.anchor === "string") subjects.add(cl.anchor);
      for (const ar of C.arrows) if (ar.playerId && tb >= ar.t && tb <= ar.until) subjects.add(ar.playerId);
      for (const lk of C.links) if (tb >= lk.t && tb <= lk.until) for (const id of lk.players) subjects.add(id);
      for (const ps of C.passes) {
        if (tb >= ps.t && tb <= ps.trailUntil) {
          if (ps.fromId) subjects.add(ps.fromId);
          if (ps.toId) subjects.add(ps.toId);
        }
      }
      const prio = (pl) => {
        if (subjects.has(pl.id)) return 0;
        if (pl.highlightOnBirth && tb - pl.bornAt < 2.5) return 1;
        if (pl.autoLabel) return 4;
        return pl.team === "home" ? 2 : 3;
      };
      const order = act.filter(a => a.pl.label).map(a => ({ a, p: prio(a.pl) }));
      order.sort((x, y) => (x.p - y.p) || (x.a.pl.id < y.a.pl.id ? -1 : (x.a.pl.id > y.a.pl.id ? 1 : 0)));

      const fs0 = this.isVertical ? 15.5 : 15;
      for (const { a, p } of order) {
        const fontSize = fs0 * a.pt.scale;
        const tw = this._nameW(a.pl.label, fontSize);
        const bh = fontSize + 9, A = tw * bh;
        const r = a.r, dg = r * 0.72;
        // 2.5D'de pulun yan yuzeyi asagi tasar (v1.2): alttaki ad onu ortmesin
        const rb = r + (isIso ? 5.5 * a.pt.scale : 0);
        // Kamera yakinken pulu kadrajin disinda kalan oyuncunun adi kenarda yalniz kalmasin
        if (a.pt.x < view.x1 || a.pt.x > view.x2 || a.pt.y < view.y1 || a.pt.y > view.y2) {
          out.players[a.pl.id] = { dx: 0, dy: rb + bh / 2 + 1, a: 0, slot: -1 };
          continue;
        }
        const cands = [
          [0, rb + bh / 2 + 1, 0],
          [0, -(r + bh / 2 + 1), 0.05],
          [r + tw / 2 + 5, 0, 0.09],
          [-(r + tw / 2 + 5), 0, 0.09],
          [dg + tw / 2, dg + bh / 2, 0.13],
          [-(dg + tw / 2), dg + bh / 2, 0.13],
          [dg + tw / 2, -(dg + bh / 2), 0.15],
          [-(dg + tw / 2), -(dg + bh / 2), 0.15]
        ];
        let best = null;
        cands.forEach((cd, slot) => {
          const rect = rectAround(a.pt.x + cd[0], a.pt.y + cd[1], tw, bh);
          const c = cost(rect, a.pl.id) + cd[2] * A;
          if (!best || c < best.c) best = { c, dx: cd[0], dy: cd[1], rect, slot };
        });
        const hide = p === 4 && best.c > 0.45 * A;
        const np = nudge(best.rect);
        out.players[a.pl.id] = { dx: best.dx + np.dx, dy: best.dy + np.dy, a: hide ? 0 : 1, slot: best.slot };
        if (!hide) boxes.push(np.rect);
      }
      return out;
    }

    renderAt(t) {
      t = clamp(Number(t || 0), 0, this.duration + 0.5);
      const screenTime = t;
      if (this.tv) t=this.tv.seek(t);
      this._lastT = screenTime;
      const C = this.compiled;
      const isNb = this.theme === "tactical-notebook";
      const isIso = this.theme === "isometric-25d";

      // 1. Dikey ilerleme cubugu
      if (this.els.edgeFill) {
        const pct = clamp((t / Math.max(0.1, this.duration)) * 100, 0, 100);
        this.els.edgeFill.style.height = pct.toFixed(1) + "%";
      }

      // 2. Dizilis rozeti
      let activeBadge = null;
      for (const b of C.formationBadges) if (t >= b.t) activeBadge = b;
      if (activeBadge) {
        const bp = easeOutCubic((t - activeBadge.t) / 0.35);
        this.els.formationPill.textContent = activeBadge.text;
        this.els.formationPill.style.opacity = bp.toFixed(3);
        this.els.formationPill.style.transform = `translateY(${lerp(-8, 0, bp).toFixed(1)}px)`;
      } else {
        this.els.formationPill.style.opacity = "0";
      }

      // 3. Faz banner
      let activeBanner = null;
      for (const bn of C.banners) if (t >= bn.t && t <= bn.tEnd) activeBanner = bn;
      if (activeBanner) {
        // v1.2: ortadan iki yana acilan silme + yazinin gecikmeli girisi + buyuyen vurgu cizgisi
        const age = t - activeBanner.t;
        const fin = easeOutCubic(age / 0.45);
        const fout = easeOutCubic((activeBanner.tEnd - t) / 0.35);
        const txtIn = easeOutCubic((age - 0.12) / 0.4);
        const ruleIn = easeInOutCubic((age - 0.2) / 0.55);
        this.els.pbEye.textContent = activeBanner.eyebrow;
        this.els.pbTitle.textContent = activeBanner.title;
        this.els.banner.style.opacity = (Math.min(1, fin * 1.6) * fout).toFixed(3);
        const side = `calc(${(50 * (1 - fin)).toFixed(2)}% - ${(48 * fin).toFixed(1)}px)`;
        this.els.banner.style.clipPath = `inset(-40px ${side} -70px ${side} round 14px)`;
        this.els.banner.style.transform =
          `translate(-50%, ${lerp(-10, 0, fin).toFixed(1)}px) scale(${lerp(0.96, 1, fin).toFixed(4)})`;
        this.els.pbTitle.style.opacity = txtIn.toFixed(3);
        this.els.pbTitle.style.transform = `translateY(${lerp(9, 0, txtIn).toFixed(1)}px)`;
        this.els.pbEye.style.opacity = txtIn.toFixed(3);
        if (this.els.pbRule) this.els.pbRule.style.width = (ruleIn * 100).toFixed(1) + "%";
      } else {
        this.els.banner.style.opacity = "0";
      }

      // 4. Kamera Zoom & Pan (+ v1.3 darbe/gol kamera titresimi)
      const cam = this._evalCamera(t);
      const shake = this._evalCameraShake(t);
      let camTx = shake.dx, camTy = shake.dy, camZoom = 1.0;
      if (Math.abs(cam.zoom - 1.0) > 0.002) {
        const tgt = this.project(cam.center[0], cam.center[1], 0);
        const midX = this.pitch.x + this.pitch.w * 0.5;
        const midY = this.pitch.y + this.pitch.h * 0.5;
        camTx = midX - tgt.x * cam.zoom + shake.dx;
        camTy = midY - tgt.y * cam.zoom + shake.dy;
        camZoom = cam.zoom;
        this.cameraG.setAttribute("transform", `translate(${camTx.toFixed(2)}, ${camTy.toFixed(2)}) scale(${camZoom.toFixed(4)})`);
      } else if (Math.abs(shake.dx) > 0.05 || Math.abs(shake.dy) > 0.05) {
        this.cameraG.setAttribute("transform", `translate(${shake.dx.toFixed(2)}, ${shake.dy.toFixed(2)})`);
      } else {
        this.cameraG.removeAttribute("transform");
      }

      // Etiket yerlesimi (cakisma onleme; bu karede kullanilan konumlar)
      const layout = this._labelLayout(t);

      // 5. Taranan Bolgeler (highlight_zone) + v1.3 Canli Isi Haritasi (heatmap)
      this.zonesG.innerHTML = "";
      this.labelsG.innerHTML = "";
      this._renderHeatmaps(t);
      for (const z of C.zones) {
        if (t < z.t || t > z.until + 0.4) continue;
        const fin = easeOutCubic((t - z.t) / Math.max(0.05, z.fadeIn));
        const fout = t > z.until ? 1 - easeOutCubic((t - z.until) / 0.4) : 1;
        const op = fin * fout;
        if (op <= 0.01) continue;

        const fillUrl = z.style === "hatched_lime" ? "url(#hatch-lime)"
          : (z.style === "hatched_blue" ? "url(#hatch-blue)" : "url(#hatch-red)");
        const strokeCol = z.style === "hatched_lime" ? (isNb ? "#B45309" : "#D4FF2A")
          : (z.style === "hatched_blue" ? "#4DA6FF" : (isNb ? "#DC2626" : "#FF4D4D"));

        const zg = z.zg;
        let pts;
        if (zg.kind === "ellipse") {
          pts = [];
          const rad = (zg.angle || 0) * Math.PI / 180;
          const ca = Math.cos(rad), sa = Math.sin(rad);
          for (let i = 0; i < 36; i++) {
            const a = (i / 36) * Math.PI * 2;
            const lu = Math.cos(a) * zg.rx * fin;
            const lv = Math.sin(a) * zg.ry * fin;
            pts.push([zg.center[0] + lu * ca - lv * sa, zg.center[1] + lu * sa + lv * ca]);
          }
        } else {
          // Merkezden yumusak genisleme efekti
          pts = zg.points.map(p => [
            lerp(zg.center[0], p[0], 0.35 + 0.65 * fin),
            lerp(zg.center[1], p[1], 0.35 + 0.65 * fin)
          ]);
        }

        const grp = svgEl("g", { opacity: op.toFixed(3) }, this.zonesG);
        const zd = this._polyPath(pts, true, isNb ? 77 : 0);
        const glowKey = z.style === "hatched_lime" ? "lime" : (z.style === "hatched_blue" ? "blue" : "red");
        const zAge = t - z.t;
        if (!isNb) {
          // v1.2: ic parlama (merkez dolu, kenara dogru soner)
          svgEl("path", { d: zd, fill: `url(#tm-zone-glow-${glowKey})` }, grp);
        }
        svgEl("path", {
          d: zd,
          fill: z.style === "soft_glow" ? strokeCol : fillUrl,
          "fill-opacity": z.style === "soft_glow" ? (isNb ? 0.22 : 0.14) : 1
        }, grp);
        if (!isNb) {
          // Nefes alan kenar parlamasi
          const breath = 0.13 + 0.06 * Math.sin(zAge * 2.4);
          svgEl("path", {
            d: zd, fill: "none", stroke: strokeCol, "stroke-width": 10, "stroke-opacity": breath.toFixed(3),
            "stroke-linejoin": "round"
          }, grp);
        }
        // Kesik kenar yavasca doner (alan canli gorunur)
        svgEl("path", {
          d: zd, fill: "none", stroke: strokeCol,
          "stroke-width": isNb ? 3.2 : 2.8,
          "stroke-dasharray": "10 6",
          "stroke-dashoffset": (-zAge * 14).toFixed(1)
        }, grp);
        // Giris taramasi: merkezden disa yayilan halka (ilk 1,1 sn)
        const ping = zAge / 1.1;
        if (!isNb && ping > 0 && ping < 1) {
          let full;
          if (zg.kind === "ellipse") {
            full = [];
            const rad = (zg.angle || 0) * Math.PI / 180;
            const ca = Math.cos(rad), sa = Math.sin(rad);
            for (let i = 0; i < 36; i++) {
              const a = (i / 36) * Math.PI * 2;
              const lu = Math.cos(a) * zg.rx, lv = Math.sin(a) * zg.ry;
              full.push([zg.center[0] + lu * ca - lv * sa, zg.center[1] + lu * sa + lv * ca]);
            }
          } else {
            full = zg.points;
          }
          const sc = 0.55 + 0.7 * easeOutCubic(ping);
          const pingPts = full.map(p => [
            zg.center[0] + (p[0] - zg.center[0]) * sc,
            zg.center[1] + (p[1] - zg.center[1]) * sc
          ]);
          svgEl("path", {
            d: this._polyPath(pingPts, true), fill: "none", stroke: strokeCol,
            "stroke-width": (4 * (1 - ping) + 0.5).toFixed(2), "stroke-opacity": ((1 - ping) * 0.75).toFixed(3),
            "stroke-linejoin": "round"
          }, this.zonesG);
        }

        if (z.label) {
          const cpt = this._zoneLabelCenter(z);
          const padX = 14, boxH = 30;
          const tw = Math.max(100, z.label.length * 11.2 + padX * 2);
          const lgz = svgEl("g", { opacity: op.toFixed(3) }, this.labelsG);
          // v1.2: etiket golgesi (defterde sert kagit golgesi)
          svgEl("rect", {
            x: cpt.x - tw / 2 + (isNb ? 3 : 0), y: cpt.y - boxH / 2 + (isNb ? 4 : 6), width: tw, height: boxH,
            rx: isNb ? 4 : 8, fill: isNb ? "rgba(26,34,44,0.18)" : "rgba(0,0,0,0.32)"
          }, lgz);
          svgEl("rect", {
            x: cpt.x - tw / 2, y: cpt.y - boxH / 2, width: tw, height: boxH, rx: isNb ? 4 : 8,
            fill: isNb ? "#FFFDF8" : "rgba(11,17,20,0.92)",
            stroke: strokeCol, "stroke-width": 2
          }, lgz);
          const txt = svgEl("text", {
            x: cpt.x, y: cpt.y + 6,
            fill: isNb ? strokeCol : "#FFFFFF",
            "font-family": "JetBrains Mono, Consolas, monospace",
            "font-size": 15, "font-weight": 900, "text-anchor": "middle", "letter-spacing": "0.06em"
          }, lgz);
          txt.textContent = z.label;
        }
      }

      // 6. Oyuncu Baglantilari / Ucgenler (link_players)
      this.linksG.innerHTML = "";
      for (const lk of C.links) {
        if (t < lk.t || t > lk.until + 0.4) continue;
        const fin = easeOutCubic((t - lk.t) / 0.45);
        const fout = t > lk.until ? 1 - easeOutCubic((t - lk.until) / 0.4) : 1;
        const op = fin * fout;
        if (op <= 0.01) continue;

        const uvPts = [];
        for (const pid of lk.players) {
          const pl = C.playersById[pid];
          if (pl && t >= pl.bornAt) uvPts.push(C.posAt(pl, t));
        }
        if (uvPts.length < 2) continue;
        const col = isNb && lk.color === "#D4FF2A" ? "#2563EB" : lk.color;
        const grp = svgEl("g", { opacity: op.toFixed(3) }, this.linksG);
        const ld = this._polyPath(uvPts, lk.closed, isNb ? 88 : 0);
        if (!isNb) {
          // v1.2: baglanti parlamasi
          svgEl("path", {
            d: ld, fill: "none", stroke: col, "stroke-width": 10, "stroke-opacity": 0.14,
            "stroke-linejoin": "round", "stroke-linecap": "round"
          }, grp);
        }
        svgEl("path", {
          d: ld,
          fill: lk.closed ? col : "none",
          "fill-opacity": lk.closed ? lk.fillAlpha : 0,
          stroke: col,
          "stroke-width": 3,
          "stroke-dasharray": "9 7",
          "stroke-dashoffset": (-(t - lk.t) * 16).toFixed(1)
        }, grp);

        if (lk.label) {
          let cu = 0, cv = 0;
          for (const p of uvPts) { cu += p[0]; cv += p[1]; }
          const c0 = this.project(cu / uvPts.length, cv / uvPts.length, 0);
          const lo = layout.links[lk.id] || { dx: 0, dy: 0 };
          const tw = Math.max(84, lk.label.length * 10 + 22);
          const drawLinkLabel = (o) => {
            const am = o.a === undefined ? 1 : o.a;
            if (op * am <= 0.01) return;
            const cpt = { x: c0.x + o.dx, y: c0.y + o.dy };
            const lgl = svgEl("g", { opacity: (op * am).toFixed(3) }, this.labelsG);
            svgEl("rect", {
              x: cpt.x - tw / 2 + (isNb ? 3 : 0), y: cpt.y - 14 + (isNb ? 4 : 5), width: tw, height: 28, rx: 8,
              fill: isNb ? "rgba(26,34,44,0.16)" : "rgba(0,0,0,0.3)"
            }, lgl);
            svgEl("rect", {
              x: cpt.x - tw / 2, y: cpt.y - 14, width: tw, height: 28, rx: 8,
              fill: isNb ? "#FFFDF8" : "rgba(11,17,20,0.88)", stroke: col, "stroke-width": 1.8
            }, lgl);
            const txt = svgEl("text", {
              x: cpt.x, y: cpt.y + 5, fill: isNb ? "#1A222C" : col,
              "font-family": "JetBrains Mono, Consolas, monospace",
              "font-size": 14, "font-weight": 800, "text-anchor": "middle"
            }, lgl);
            txt.textContent = lk.label;
          };
          if (lo.from) drawLinkLabel(lo.from);
          drawLinkLabel(lo);
        }
      }

      // 7. Hayalet Izler (terk edilen savunma/bosluk konumlari)
      this.ghostsG.innerHTML = "";
      for (const gh of C.ghosts) {
        if (t < gh.t || t > gh.until + 0.4) continue;
        const fin = easeOutCubic((t - gh.t) / 0.35);
        const fout = t > gh.until ? 1 - easeOutCubic((t - gh.until) / 0.4) : 1;
        const op = fin * fout * 0.48;
        if (op <= 0.01) continue;
        const pt = this.project(gh.pos[0], gh.pos[1], 0);
        const r = (this.isVertical ? 23 : 22) * pt.scale;
        const teamCol = (this.teams[gh.team] && this.teams[gh.team].color) || "#FFFFFF";
        svgEl("circle", {
          cx: pt.x, cy: pt.y, r,
          fill: isNb ? "none" : teamCol,
          "fill-opacity": isNb ? null : 0.1,
          stroke: isNb ? "#64748B" : teamCol,
          "stroke-width": 2.4,
          "stroke-dasharray": "6 5",
          opacity: op.toFixed(3)
        }, this.ghostsG);
      }

      // 8. Kosu / Kacis Oklari (run_arrow) + Pas izleri
      this.arrowsG.innerHTML = "";
      let gradN = 0;
      // Baslangictan uca dogru koyulasan cizgi boyasi (iz silik baslar, uc parlak); cok kisa cizgide duz renk
      const fadeStroke = (a, b, color, op0, op1) => {
        if (Math.hypot(b.x - a.x, b.y - a.y) < 4) return color;
        const id = `tm-grad-${gradN++}`;
        const lgr = svgEl("linearGradient", {
          id, gradientUnits: "userSpaceOnUse",
          x1: a.x.toFixed(1), y1: a.y.toFixed(1), x2: b.x.toFixed(1), y2: b.y.toFixed(1)
        }, this.arrowsG);
        svgEl("stop", { offset: 0, "stop-color": color, "stop-opacity": op0 }, lgr);
        svgEl("stop", { offset: 0.45, "stop-color": color, "stop-opacity": lerp(op0, op1, 0.85) }, lgr);
        svgEl("stop", { offset: 1, "stop-color": color, "stop-opacity": op1 }, lgr);
        return `url(#${id})`;
      };
      for (const ar of C.arrows) {
        if (t < ar.t || t > ar.until + 0.4) continue;
        const drawP = easeOutCubic((t - ar.t) / Math.max(0.08, ar.drawSec));
        const fout = t > ar.until ? 1 - easeOutCubic((t - ar.until) / 0.4) : 1;
        if (drawP <= 0.01 || fout <= 0.01) continue;

        const col = isNb && ar.color === "#D4FF2A" ? "#1D4ED8" : (ar.style === "press_red" ? "#FF4D4D" : ar.color);
        const samples = 36;
        const maxIdx = Math.max(1, Math.floor(samples * drawP));
        const scrPts = [];
        for (let i = 0; i <= maxIdx; i++) {
          const s = (i / samples);
          const ev = evalBezier(ar.ctrl, s);
          scrPts.push(this.project(ev.u, ev.v, 0));
        }
        // Kesin uc noktasi
        const tipEv = evalBezier(ar.ctrl, drawP);
        const tipPt = this.project(tipEv.u, tipEv.v, 0);
        scrPts.push(tipPt);

        const dStr = "M " + scrPts.map(p => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" L ");
        const grp = svgEl("g", { opacity: fout.toFixed(3) }, this.arrowsG);
        const dash = ar.style === "solid" ? null : (ar.style === "dribble_wave" ? "4 8" : "12 8");

        // v1.2: neon parlama (iki genis silik katman) + baslangici silik, ucu parlak cizgi
        const paint = isNb ? col : fadeStroke(scrPts[0], tipPt, col, 0.2, 1);
        if (!isNb) {
          svgEl("path", {
            d: dStr, fill: "none", stroke: paint, "stroke-width": 18, "stroke-opacity": 0.07,
            "stroke-linecap": "round", "stroke-linejoin": "round"
          }, grp);
          svgEl("path", {
            d: dStr, fill: "none", stroke: paint, "stroke-width": 9, "stroke-opacity": 0.2,
            "stroke-linecap": "round", "stroke-linejoin": "round"
          }, grp);
        }
        // Kesikler ok yonunde akar (yon okunur)
        svgEl("path", {
          d: dStr, fill: "none", stroke: paint, "stroke-width": isNb ? 3.8 : 4.6,
          "stroke-dasharray": dash,
          "stroke-dashoffset": dash ? (-(t - ar.t) * 26).toFixed(1) : null,
          "stroke-linecap": "round", "stroke-linejoin": "round"
        }, grp);

        // Ok ucu (tam teget yonunde!)
        const prevPt = scrPts[Math.max(0, scrPts.length - 3)];
        const ang = Math.atan2(tipPt.y - prevPt.y, tipPt.x - prevPt.x) * 180 / Math.PI;
        const headSize = 15 * tipPt.scale;
        if (!isNb) {
          svgEl("circle", { cx: tipPt.x.toFixed(1), cy: tipPt.y.toFixed(1), r: (16 * tipPt.scale).toFixed(1), fill: col, opacity: 0.16 }, grp);
        }
        svgEl("polygon", {
          points: `${headSize * 0.4},0 ${-headSize},${-headSize * 0.58} ${-headSize * 0.65},0 ${-headSize},${headSize * 0.58}`,
          fill: col,
          transform: `translate(${tipPt.x.toFixed(1)}, ${tipPt.y.toFixed(1)}) rotate(${ang.toFixed(1)})`
        }, grp);
        // Cizim surerken ucta parlak kivilcim (cizim bitince soner)
        const drawRaw = (t - ar.t) / Math.max(0.08, ar.drawSec);
        const spark = isNb ? 0 : 1 - smoothstep((drawRaw - 0.75) / 0.35);
        if (spark > 0.01) {
          svgEl("circle", { cx: tipPt.x.toFixed(1), cy: tipPt.y.toFixed(1), r: (11 * tipPt.scale).toFixed(1), fill: col, opacity: (0.35 * spark).toFixed(3) }, grp);
          svgEl("circle", { cx: tipPt.x.toFixed(1), cy: tipPt.y.toFixed(1), r: (4.2 * tipPt.scale).toFixed(1), fill: "#FFFFFF", opacity: (0.95 * spark).toFixed(3) }, grp);
        }

        // Oyuncu ok ustunde kosarken arkasinda 3 silik hiz noktasi
        if (ar.follow && t > ar.runStart && t < ar.runEnd + 0.3) {
          const rp = clamp((t - ar.runStart) / Math.max(0.05, ar.runEnd - ar.runStart), 0, 1);
          for (let k = 1; k <= 3; k++) {
            const tp = rp - k * 0.09;
            if (tp > 0) {
              const evT = evalBezier(ar.ctrl, easeInOutCubic(tp));
              const ptT = this.project(evT.u, evT.v, 0);
              svgEl("circle", {
                cx: ptT.x, cy: ptT.y, r: (9 - k * 2) * ptT.scale,
                fill: col, opacity: (0.45 - k * 0.11).toFixed(2)
              }, grp);
            }
          }
        }

        if (ar.label && drawP > 0.65) {
          let lc = layout.arrows[ar.id];
          if (!lc) {
            const midEv = evalBezier(ar.ctrl, 0.55);
            const mpt = this.project(midEv.u, midEv.v, 0);
            lc = { x: mpt.x, y: mpt.y - 21 };
          }
          const lOp = easeOutCubic((drawP - 0.65) / 0.35);
          const tw = Math.max(82, ar.label.length * 10 + 20);
          const drawArrowLabel = (o) => {
            const am = (o.a === undefined ? 1 : o.a) * fout * lOp;
            if (am <= 0.01) return;
            const lga = svgEl("g", { opacity: am.toFixed(3) }, this.labelsG);
            svgEl("rect", {
              x: o.x - tw / 2 + (isNb ? 3 : 0), y: o.y - 13 + (isNb ? 4 : 5), width: tw, height: 26, rx: 7,
              fill: isNb ? "rgba(26,34,44,0.16)" : "rgba(0,0,0,0.3)"
            }, lga);
            svgEl("rect", {
              x: o.x - tw / 2, y: o.y - 13, width: tw, height: 26, rx: 7,
              fill: isNb ? "#FFFDF8" : "rgba(11,17,20,0.90)", stroke: col, "stroke-width": 1.8
            }, lga);
            const txt = svgEl("text", {
              x: o.x, y: o.y + 5, fill: isNb ? "#1A222C" : col,
              "font-family": "JetBrains Mono, Consolas, monospace",
              "font-size": 13, "font-weight": 900, "text-anchor": "middle"
            }, lga);
            txt.textContent = ar.label;
          };
          if (lc.from) drawArrowLabel(lc.from);
          drawArrowLabel(lc);
        }
      }

      // Pas izleri (v1.2: yuksek pasta havada yay + yerde golge izi; koyu temalarda arkasi silik, topa yakini parlak)
      for (const ps of C.passes) {
        if ((!ps.showTrail && !ps.cone && !ps.impact) || t < ps.t || t > ps.trailUntil + 0.4) continue;
        const pFrac = clamp((t - ps.t) / Math.max(0.05, ps.tEnd - ps.t), 0, 1);
        const fout = t > ps.trailUntil ? 1 - easeOutCubic((t - ps.trailUntil) / 0.4) : 1;
        if (fout <= 0.01) continue;
        const e = easeOutCubic(pFrac);
        const n = ps.lofted ? 24 : 1;
        const air = [], ground = [];
        for (let i = 0; i <= n; i++) {
          const s = (i / n) * e;
          const u = lerp(ps.from[0], ps.to[0], s), v = lerp(ps.from[1], ps.to[1], s);
          // Top konumu easeOutCubic(zaman), yuksekligi sin(pi*zaman): iz ayni egriyi izlesin diye zamana geri donulur
          const z = ps.lofted ? Math.sin(Math.PI * (1 - Math.cbrt(1 - s))) * 18 : 0;
          air.push(this.project(u, v, z));
          if (ps.lofted) ground.push(this.project(u, v, 0));
        }
        const toD = (arr) => "M " + arr.map(p => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" L ");
        const pg = svgEl("g", { opacity: fout.toFixed(3) }, this.arrowsG);
        // v1.3: yayin sut/pas konisi (cone: true) + hedef etki halkasi (impact: true)
        if (ps.cone) {
          this._renderPassCone(ps, t, pFrac, fout, gradN++);
        }
        if (ps.impact && t >= ps.tEnd && t <= ps.tEnd + 0.9) {
          const impP = clamp((t - ps.tEnd) / 0.9, 0, 1);
          const impPt = this.project(ps.to[0], ps.to[1], 0);
          const impCol = ps.color || (ps.isGoal ? (isNb ? "#DC2626" : "#D4FF2A") : (isNb ? "#2563EB" : "#38BDF8"));
          const ir = (10 + easeOutCubic(impP) * 38) * impPt.scale;
          if (isIso) {
            svgEl("ellipse", {
              cx: impPt.x.toFixed(1), cy: impPt.y.toFixed(1),
              rx: ir.toFixed(1), ry: (ir * 0.62).toFixed(1),
              fill: "none", stroke: impCol,
              "stroke-width": (3.6 * (1 - impP) + 0.6).toFixed(2),
              "stroke-opacity": ((1 - impP) * 0.85).toFixed(3)
            }, pg);
          } else {
            svgEl("circle", {
              cx: impPt.x.toFixed(1), cy: impPt.y.toFixed(1), r: ir.toFixed(1),
              fill: "none", stroke: impCol,
              "stroke-width": (3.6 * (1 - impP) + 0.6).toFixed(2),
              "stroke-opacity": ((1 - impP) * 0.85).toFixed(3)
            }, pg);
          }
        }
        if (ps.showTrail) {
          if (ps.lofted) {
            svgEl("path", {
              d: toD(ground), fill: "none", stroke: isNb ? "rgba(30,41,59,0.35)" : "rgba(0,0,0,0.45)",
              "stroke-width": 2.4, "stroke-dasharray": "3 7", "stroke-linecap": "round"
            }, pg);
          }
          const trailCol = isNb ? "#1E293B" : "#FFFFFF";
          const paint = isNb ? trailCol : fadeStroke(air[0], air[air.length - 1], trailCol, 0.05, 0.9);
          const ad = toD(air);
          if (!isNb) {
            svgEl("path", {
              d: ad, fill: "none", stroke: paint, "stroke-width": 9, "stroke-opacity": 0.14,
              "stroke-linecap": "round", "stroke-linejoin": "round"
            }, pg);
          }
          svgEl("path", {
            d: ad, fill: "none", stroke: paint, "stroke-width": 3, "stroke-dasharray": "7 6",
            "stroke-linecap": "round", "stroke-linejoin": "round",
            opacity: isNb ? 0.72 : 1
          }, pg);
        }
      }

      // 9. Oyuncular (2.5D'de uzak->yakin derinlik siralamasi!)
      this.playersG.innerHTML = "";
      const activePlayers = [];
      for (const pl of C.players) {
        if (t < pl.bornAt) continue;
        const pos = C.posAt(pl, t);
        const pt = this.project(pos[0], pos[1], isIso ? 1.4 : 0);
        const groundPt = this.project(pos[0], pos[1], 0);
        if(!this.tv || !this.tv.sentOff.has(pl.id)) activePlayers.push({ pl, pos, pt, groundPt });
      }
      activePlayers.sort((a, b) => a.groundPt.y - b.groundPt.y);

      const baseR = this.isVertical ? 24 : 23;
      const focus = this._focusAt(t);
      const pulse = 0.5 + 0.5 * Math.sin(t * Math.PI * 2 * 0.9);
      for (const item of activePlayers) {
        const { pl, pt, groundPt } = item;
        const age = t - pl.bornAt;
        const pop = easeOutBack(age / Math.max(0.08, pl.popDur));
        const op = easeOutCubic(age / 0.22);
        const r = baseR * pt.scale * pop;
        const team = this.teams[pl.team] || this.teams.home;
        const fillCol = isNb
          ? (pl.team === "home" ? "#FACC15" : "#60A5FA")
          : team.color;
        const kitId = isNb ? null : this._kitIds[pl.team];
        const strokeCol = isNb ? "#1A222C" : (team.stroke || "#0B1114");
        const txtCol = isNb ? "#1A222C" : (team.text_color || "#0B1114");
        // Otomatik odak: anlatilan oyuncu tam parlak + hale, digerleri soner
        const named=this.tv?.cue.names?.includes(pl.id);
        const fw = named ? 1 : focus.halo[pl.id] || 0;
        item.dim = named ? 1 : this._dimOf(focus, pl.id);

        // Defterde sonen pul solar (kagitta kursun kalem gibi); koyu temalarda saydamlasmaz, kararir (asagida)
        const grp = svgEl("g", { opacity: (op * (isNb ? item.dim : 1)).toFixed(3) }, this.playersG);

        // Giris sonar halkasi (ilk 0.95 sn)
        if (age < 0.95 && (pl.highlightOnBirth || age < 0.65)) {
          const sp = age / 0.95;
          svgEl("circle", {
            cx: groundPt.x, cy: groundPt.y,
            r: (baseR + sp * 34) * groundPt.scale,
            fill: "none",
            stroke: isNb ? "#DC2626" : fillCol,
            "stroke-width": 3.5 * (1 - sp),
            opacity: ((1 - sp) * 0.85).toFixed(3)
          }, grp);
        }

        // Odak halesi (anlatilan oyuncu); defterde kirmizi kalem halkasi
        if (fw > 0.01) {
          const haloCol = isNb ? "#DC2626" : fillCol;
          const hr = r + (9 + 2.5 * pulse) * pt.scale;
          if (!isNb) {
            svgEl("circle", {
              cx: pt.x, cy: pt.y, r: (hr + 3).toFixed(1), fill: "none", stroke: haloCol,
              "stroke-width": 10, opacity: (0.14 * fw).toFixed(3)
            }, grp);
          }
          svgEl("circle", {
            cx: pt.x, cy: pt.y, r: hr.toFixed(1), fill: "none", stroke: haloCol,
            "stroke-width": isNb ? 3 : 2.6, opacity: ((isNb ? 0.9 : 0.85) * fw).toFixed(3)
          }, grp);
        }

        // Yer golgesi: koyu temalarda yumusak gradyan, defterde kaydirilmis sert kagit golgesi
        if (!isNb) {
          svgEl("ellipse", {
            cx: groundPt.x, cy: groundPt.y + (isIso ? 9 : 7) * groundPt.scale,
            rx: r * 1.12, ry: r * (isIso ? 0.52 : 0.44),
            fill: "url(#tm-soft-shadow)"
          }, grp);
        } else {
          svgEl("circle", { cx: pt.x + 2.5, cy: pt.y + 3.5, r: Math.max(1, r), fill: "rgba(26,34,44,0.16)" }, grp);
        }

        // 2.5D: pul kalinligi (dama tasi gibi yan yuzey + alt kenar)
        let side = null;
        if (isIso && r > 1) {
          const th = 5.5 * pt.scale * pop;
          side = `M ${(pt.x - r).toFixed(1)},${pt.y.toFixed(1)} L ${(pt.x - r).toFixed(1)},${(pt.y + th).toFixed(1)} ` +
            `A ${r.toFixed(1)},${r.toFixed(1)} 0 0 0 ${(pt.x + r).toFixed(1)},${(pt.y + th).toFixed(1)} ` +
            `L ${(pt.x + r).toFixed(1)},${pt.y.toFixed(1)} Z`;
          svgEl("path", { d: side, fill: team.color, stroke: strokeCol, "stroke-width": 2.4, "stroke-linejoin": "round" }, grp);
          svgEl("path", { d: side, fill: "#000000", "fill-opacity": 0.4 }, grp);
        }

        // Oyuncu pulu (forma deseni varsa desenli)
        svgEl("circle", {
          cx: pt.x, cy: pt.y, r: Math.max(1, r),
          fill: kitId ? `url(#${kitId})` : fillCol,
          stroke: strokeCol,
          "stroke-width": isNb ? 2.8 : 3.2
        }, grp);

        if (!isNb) {
          // Isik: sol ustten parlama, alt kenarda koyulasma
          svgEl("circle", { cx: pt.x, cy: pt.y, r: Math.max(1, r - 1.5), fill: "url(#tm-token-shade)" }, grp);
          // Takim renginde dis halka (sonen oyuncuda kaybolur)
          const ringOp = 0.6 * clamp((item.dim - 0.58) / 0.42, 0, 1);
          if (ringOp > 0.01) {
            svgEl("circle", {
              cx: pt.x, cy: pt.y, r: Math.max(1, r + 3.6 * pt.scale),
              fill: "none", stroke: team.color, "stroke-opacity": ringOp.toFixed(3), "stroke-width": 1.8
            }, grp);
          }
        }

        // Forma numarasi (desenli formada okunsun diye ana renkte kontur)
        if (pl.number !== undefined && pl.number !== null && pl.number !== "") {
          const numEl = svgEl("text", {
            x: pt.x, y: pt.y + 6 * pt.scale,
            fill: txtCol,
            stroke: kitId ? team.color : null,
            "stroke-width": kitId ? 4 : null,
            "stroke-linejoin": kitId ? "round" : null,
            "paint-order": kitId ? "stroke" : null,
            "font-family": "Inter, Segoe UI, sans-serif",
            "font-size": (17 * pt.scale).toFixed(1),
            "font-weight": 900,
            "text-anchor": "middle"
          }, grp);
          numEl.textContent = String(pl.number);
        }

        // Koyu temalarda sonme = karartma: pul opak kalir, zemin icinden gorunmez
        if (!isNb && item.dim < 0.995) {
          const dg = svgEl("g", { fill: "#000000", opacity: ((1 - item.dim) * 1.15).toFixed(3) }, grp);
          svgEl("circle", { cx: pt.x, cy: pt.y, r: Math.max(1, r + 1.6) }, dg);
          if (side) svgEl("path", { d: side }, dg);
        }
      }

      // 9b. Isim etiketleri: butun pullarin ustunde, cakismayan konumda (layout.players)
      for (const item of activePlayers) {
        const { pl, pt } = item;
        if (!pl.label || (this.tv && !this.tv.nameVisible(pl,focus))) continue;
        const fontSize = (this.isVertical ? 15.5 : 15) * pt.scale;
        const tw = this._nameW(pl.label, fontSize);
        const bh = fontSize + 9;
        const birth = easeOutCubic((t - pl.bornAt) / 0.22);
        const lay = layout.players[pl.id] || { dx: 0, dy: baseR * pt.scale + bh / 2 + 1, a: 1 };
        const teamCol = (this.teams[pl.team] || this.teams.home).color;
        // Sonen oyuncunun adi da soner, ama okunur kalir (defterde butun etiket, koyu temalarda yalniz yazi ve serit)
        const nameDim = 0.35 + 0.65 * (item.dim === undefined ? 1 : item.dim);
        const drawName = (o) => {
          const op = birth * (o.a === undefined ? 1 : o.a) * (isNb ? nameDim : 1);
          if (op <= 0.01) return;
          const lx = pt.x + o.dx, ly = pt.y + o.dy;
          const lg = svgEl("g", { opacity: op.toFixed(3) }, this.labelsG);
          svgEl("rect", {
            x: lx - tw / 2, y: ly - bh / 2, width: tw, height: bh, rx: isNb ? 4 : 7,
            fill: isNb ? "rgba(255,253,248,0.92)" : "rgba(11,17,20,0.86)",
            stroke: isNb ? "rgba(26,34,44,0.22)" : "rgba(255,255,255,0.16)",
            "stroke-width": 1.2
          }, lg);
          if (!isNb) {
            // v1.2: takim rengi serit (hangi takim oldugu adindan da okunur)
            svgEl("rect", {
              x: lx - tw / 2 + 3.5, y: ly - bh / 2 + 3.5, width: 3.5, height: Math.max(2, bh - 7), rx: 1.75,
              fill: teamCol, opacity: nameDim.toFixed(3)
            }, lg);
          }
          const lblEl = svgEl("text", {
            x: lx + (isNb ? 0 : 3), y: ly + fontSize * 0.5 - 0.5,
            fill: isNb ? "#1A222C" : "#FFFFFF",
            "fill-opacity": isNb ? null : nameDim.toFixed(3),
            "font-family": "Inter, Segoe UI, sans-serif",
            "font-size": fontSize.toFixed(1),
            "font-weight": 800,
            "text-anchor": "middle"
          }, lg);
          lblEl.textContent = pl.label;
        };
        if (lay.from) drawName(lay.from);
        drawName(lay);
      }

      // 10. Top (pass_ball)
      this.ballG.innerHTML = "";
      let activeBall = null;
      for (const ps of C.passes) {
        if (t >= ps.t) activeBall = ps;
      }
      if (activeBall) {
        const bf = clamp((t - activeBall.t) / Math.max(0.05, activeBall.tEnd - activeBall.t), 0, 1);
        const e = easeOutCubic(bf);
        const bu = lerp(activeBall.from[0], activeBall.to[0], e);
        const bv = lerp(activeBall.from[1], activeBall.to[1], e);
        const bz = activeBall.lofted ? Math.sin(Math.PI * bf) * 18 : 0;
        const gp = this.project(bu, bv, 0);
        const bp = this.project(bu, bv, bz);
        const br = (10.5 + (bz > 0 ? bz * 0.22 : 0)) * bp.scale;

        // Golge: top yukseldikce kuculur ve silinir
        const lift = clamp(bz / 18, 0, 1);
        svgEl("ellipse", {
          cx: gp.x, cy: gp.y + 4 * gp.scale,
          rx: (11 - 3 * lift) * gp.scale, ry: (5.5 - 1.5 * lift) * gp.scale,
          fill: isNb ? "rgba(26,34,44,0.25)" : "url(#tm-soft-shadow)",
          opacity: (1 - 0.45 * lift).toFixed(3)
        }, this.ballG);
        // Hareket izi (top yoldayken)
        if (bf > 0.02 && bf < 1) {
          for (let k = 3; k >= 1; k--) {
            const bf2 = Math.max(0, bf - k * 0.045);
            const e2 = easeOutCubic(bf2);
            const z2 = activeBall.lofted ? Math.sin(Math.PI * bf2) * 18 : 0;
            const q = this.project(lerp(activeBall.from[0], activeBall.to[0], e2), lerp(activeBall.from[1], activeBall.to[1], e2), z2);
            svgEl("circle", {
              cx: q.x.toFixed(1), cy: q.y.toFixed(1), r: (br * (1 - k * 0.18)).toFixed(2),
              fill: isNb ? "#1E293B" : "#FFFFFF", opacity: (0.3 - k * 0.075).toFixed(3)
            }, this.ballG);
          }
        }
        // Top: beyaz govde + orta besgen + dikisler; yuvarlandikca doner
        svgEl("circle", {
          cx: bp.x, cy: bp.y, r: br,
          fill: "#FFFFFF", stroke: "#0B1114", "stroke-width": 2.2
        }, this.ballG);
        const rot = -Math.PI / 2 + e * Math.PI * 5;
        const pent = [];
        for (let k = 0; k < 5; k++) {
          const a = rot + k * Math.PI * 2 / 5;
          pent.push([bp.x + Math.cos(a) * br * 0.42, bp.y + Math.sin(a) * br * 0.42, a]);
        }
        svgEl("polygon", { points: pent.map(p => `${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(" "), fill: "#0B1114" }, this.ballG);
        for (const p of pent) {
          svgEl("line", {
            x1: p[0].toFixed(1), y1: p[1].toFixed(1),
            x2: (bp.x + Math.cos(p[2]) * br * 0.94).toFixed(1), y2: (bp.y + Math.sin(p[2]) * br * 0.94).toFixed(1),
            stroke: "#0B1114", "stroke-width": (1.4 * bp.scale).toFixed(2), "stroke-linecap": "round"
          }, this.ballG);
        }
        if (!isNb) svgEl("circle", { cx: bp.x, cy: bp.y, r: br, fill: "url(#tm-ball-shade)" }, this.ballG);
      }

      // 11. Vurgu Balonlari (callout) + v1.3 Gol/Darbe Patlamasi (fx_burst) + Stadyum Atmosferi
      this._renderFxBursts(t);
      this._renderAtmosphere(t, camTx, camTy, camZoom);

      this.calloutsG.innerHTML = "";
      for (const cl of C.callouts) {
        if (t < cl.t || t > cl.until + 0.35) continue;
        const fin = easeOutBack((t - cl.t) / 0.35);
        const fout = t > cl.until ? 1 - easeOutCubic((t - cl.until) / 0.35) : 1;
        if (fout <= 0.01) continue;

        const colors = {
          danger:  { bg: "#FF3B3B", fg: "#FFFFFF" },
          accent:  { bg: isNb ? "#FACC15" : "#D4FF2A", fg: "#0B1114" },
          info:    { bg: "#3B82F6", fg: "#FFFFFF" },
          neutral: { bg: "#1E293B", fg: "#FFFFFF" }
        }[cl.variant || "accent"] || { bg: "#1E293B", fg: "#FFFFFF" };

        const drawCallout = (off) => {
          const am = fout * (off && off.a !== undefined ? off.a : 1);
          if (am <= 0.01) return;
          const { cx, cy, ox, oy, tw, bh } = this._calloutGeom(cl, t, off);
          const grp = svgEl("g", {
            opacity: am.toFixed(3),
            transform: `translate(${cx.toFixed(1)}, ${cy.toFixed(1)}) scale(${fin.toFixed(3)})`
          }, this.calloutsG);
          svgEl("line", {
            x1: 0, y1: bh / 2, x2: -ox * 0.65, y2: -oy * 0.65,
            stroke: colors.bg, "stroke-width": 2.4, "stroke-dasharray": "4 4"
          }, grp);
          // v1.2: balon golgesi (defterde sert kagit golgesi)
          svgEl("rect", {
            x: -tw / 2 + (isNb ? 3 : 0), y: -bh / 2 + (isNb ? 4 : 7), width: tw, height: bh, rx: 9,
            fill: isNb ? "rgba(26,34,44,0.2)" : "rgba(0,0,0,0.34)"
          }, grp);
          svgEl("rect", {
            x: -tw / 2, y: -bh / 2, width: tw, height: bh, rx: 9,
            fill: colors.bg, stroke: isNb ? "#1A222C" : "rgba(0,0,0,0.35)", "stroke-width": 1.6
          }, grp);
          const txt = svgEl("text", {
            x: 0, y: 6, fill: colors.fg,
            "font-family": "JetBrains Mono, Consolas, monospace",
            "font-size": 15, "font-weight": 900, "text-anchor": "middle", "letter-spacing": "0.04em"
          }, grp);
          txt.textContent = cl.text;
        };
        const lc = layout.callouts[cl.id];
        if (lc && lc.from) drawCallout(lc.from);
        drawCallout(lc);
      }

      // 12. Karaoke Altyazi
      this._renderCaption(screenTime);

      // 13. Veri kartlari
      this._renderCards(screenTime);
      if(this.tv) this.tv.draw(screenTime,t);
    }

    // ---- v1.3 Yayin / Broadcast Efekt Paketi (100% deterministik, sifir SVG filtresi) ----
    _evalCameraShake(t) {
      let dx = 0, dy = 0;
      const bursts = this.compiled.bursts || [];
      for (const b of bursts) {
        if (!b.shake || b.shake <= 0) continue;
        const age = t - b.t;
        if (age < 0 || age > 0.58) continue;
        const decay = Math.exp(-age * 7.4);
        const amp = 9.5 * clamp(b.shake, 0, 2) * decay;
        dx += Math.sin(age * 68 + 0.4) * amp;
        dy += Math.cos(age * 54 + 1.1) * amp * 0.72;
      }
      return { dx, dy };
    }

    _heatmapImage(hm) {
      const key = `${hm.id}|${this.theme}|${this.orientation}|${hm.radius}`;
      if (this._hmCache.has(key)) return this._hmCache.get(key);

      const isIso = this.theme === "isometric-25d";
      const isNb = this.theme === "tactical-notebook";
      const corners = [[0, 0], [100, 0], [100, 100], [0, 100]].map(c => this.project(c[0], c[1], 0));
      const xs = corners.map(c => c.x), ys = corners.map(c => c.y);
      const bx = Math.min(...xs), by = Math.min(...ys);
      const bw = Math.max(1, Math.max(...xs) - bx), bh = Math.max(1, Math.max(...ys) - by);

      const cw = this.isVertical ? 220 : 300;
      const ch = Math.max(140, Math.round(cw * (bh / bw)));
      const grid = new Float32Array(cw * ch);

      const baseR = (clamp(hm.radius || 8.5, 3, 24) / 100) * (this.isVertical ? ch : cw);
      const sySquash = isIso ? 0.74 : 1.0;

      let maxVal = 0;
      for (const raw of hm.points) {
        if (!Array.isArray(raw) || raw.length < 2) continue;
        const u = clamp(Number(raw[0]) || 0, 0, 100);
        const v = clamp(Number(raw[1]) || 0, 0, 100);
        const w = raw.length >= 3 ? clamp(Number(raw[2]) || 1, 0.1, 5) : 1.0;
        const pt = this.project(u, v, 0);
        const cx = ((pt.x - bx) / bw) * cw;
        const cy = ((pt.y - by) / bh) * ch;
        const rx = Math.max(4, baseR * pt.scale);
        const ry = Math.max(3, rx * sySquash);
        const radX = Math.ceil(rx * 1.45);
        const radY = Math.ceil(ry * 1.45);
        const x0 = Math.max(0, Math.floor(cx - radX));
        const x1 = Math.min(cw - 1, Math.ceil(cx + radX));
        const y0 = Math.max(0, Math.floor(cy - radY));
        const y1 = Math.min(ch - 1, Math.ceil(cy + radY));
        const invRx2 = 1 / (rx * rx);
        const invRy2 = 1 / (ry * ry);

        for (let y = y0; y <= y1; y++) {
          const dy = y - cy;
          const dy2 = dy * dy * invRy2;
          const rowOff = y * cw;
          for (let x = x0; x <= x1; x++) {
            const dx = x - cx;
            const d2 = dx * dx * invRx2 + dy2;
            if (d2 >= 2.15) continue;
            const gVal = w * Math.exp(-d2 * 2.25);
            const nv = grid[rowOff + x] + gVal;
            grid[rowOff + x] = nv;
            if (nv > maxVal) maxVal = nv;
          }
        }
      }

      const canvas = document.createElement("canvas");
      canvas.width = cw;
      canvas.height = ch;
      const ctx = canvas.getContext("2d");
      const img = ctx.createImageData(cw, ch);
      const data = img.data;
      const normDenom = Math.max(maxVal * 0.92, 1.35);
      const maxAlpha = isNb ? 0.64 : 0.84;

      // 5 durakli termal renk haritasi: zumrut -> limon-sari -> turuncu -> kirmizi -> kor cekirdek
      const stops = [
        [0.00, 16, 185, 129],
        [0.24, 163, 230, 53],
        [0.48, 250, 204, 21],
        [0.72, 249, 115, 22],
        [0.90, 239, 68, 68],
        [1.00, 255, 237, 213]
      ];
      for (let i = 0; i < grid.length; i++) {
        const raw = grid[i];
        if (raw <= 0.04) continue;
        const val = clamp(raw / normDenom, 0, 1);
        const alpha = smoothstep((val - 0.05) / 0.22) * (0.24 + (maxAlpha - 0.24) * Math.pow(val, 0.72));
        if (alpha <= 0.01) continue;

        let s0 = stops[0], s1 = stops[stops.length - 1];
        for (let k = 0; k < stops.length - 1; k++) {
          if (val >= stops[k][0] && val <= stops[k + 1][0]) {
            s0 = stops[k]; s1 = stops[k + 1]; break;
          }
        }
        const f = s1[0] > s0[0] ? (val - s0[0]) / (s1[0] - s0[0]) : 0;
        const off = i * 4;
        data[off]     = Math.round(lerp(s0[1], s1[1], f));
        data[off + 1] = Math.round(lerp(s0[2], s1[2], f));
        data[off + 2] = Math.round(lerp(s0[3], s1[3], f));
        data[off + 3] = Math.round(clamp(alpha, 0, 1) * 255);
      }
      ctx.putImageData(img, 0, 0);
      const res = { url: canvas.toDataURL("image/png"), x: bx, y: by, w: bw, h: bh };
      this._hmCache.set(key, res);
      return res;
    }

    _renderHeatmaps(t) {
      if (!this.heatmapG) return;
      this.heatmapG.innerHTML = "";
      if (this.hudG) this.hudG.innerHTML = "";
      const heatmaps = this.compiled.heatmaps || [];
      if (!heatmaps.length) return;
      const isNb = this.theme === "tactical-notebook";
      let hudRow = 0;

      for (const hm of heatmaps) {
        if (t < hm.t || t > hm.until + 0.45 || !hm.points || !hm.points.length) continue;
        const fin = easeOutCubic((t - hm.t) / Math.max(0.1, hm.fadeIn));
        const fout = t > hm.until ? 1 - easeOutCubic((t - hm.until) / 0.45) : 1;
        const op = fin * fout * clamp(hm.intensity, 0.1, 1.0);
        if (op <= 0.01) continue;

        const img = this._heatmapImage(hm);
        svgEl("image", {
          href: img.url,
          x: img.x.toFixed(1),
          y: img.y.toFixed(1),
          width: img.w.toFixed(1),
          height: img.h.toFixed(1),
          preserveAspectRatio: "none",
          opacity: op.toFixed(3)
        }, this.heatmapG);

        if (hm.label && this.hudG) {
          // Saha ust kenar boslugunda (oyuncularla asla cakismayan) kompakt termal HUD etiketi
          const cr = this._clipRect;
          const lbl = String(hm.label);
          const barW = 54;
          const tw = Math.max(170, lbl.length * 9.2 + barW + 38);
          const bh = 28;
          const hx = cr.x + 16;
          const hy = cr.y + 4 + hudRow * (bh + 6);
          hudRow++;
          const lg = svgEl("g", { opacity: (fin * fout).toFixed(3) }, this.hudG);
          svgEl("rect", {
            x: hx.toFixed(1), y: hy.toFixed(1),
            width: tw.toFixed(1), height: bh, rx: isNb ? 5 : 8,
            fill: isNb ? "rgba(255,253,248,0.95)" : "rgba(11,17,20,0.92)",
            stroke: isNb ? "#1A222C" : "rgba(250,204,21,0.55)", "stroke-width": 1.6
          }, lg);
          const gradId = `tm-hm-leg-${hm.id}`;
          const lgr = svgEl("linearGradient", { id: gradId, x1: "0%", y1: "0%", x2: "100%", y2: "0%" }, lg);
          svgEl("stop", { offset: "0%", "stop-color": "#10B981" }, lgr);
          svgEl("stop", { offset: "48%", "stop-color": "#FACC15" }, lgr);
          svgEl("stop", { offset: "100%", "stop-color": "#EF4444" }, lgr);
          svgEl("rect", {
            x: (hx + 11).toFixed(1), y: (hy + bh / 2 - 4.5).toFixed(1),
            width: barW, height: 9, rx: 4.5, fill: `url(#${gradId})`
          }, lg);
          const txt = svgEl("text", {
            x: (hx + 11 + barW + 10).toFixed(1), y: (hy + bh / 2 + 4.5).toFixed(1),
            fill: isNb ? "#1A222C" : "#FFFFFF",
            "font-family": "JetBrains Mono, Consolas, monospace",
            "font-size": 13, "font-weight": 800, "text-anchor": "start", "letter-spacing": "0.04em"
          }, lg);
          txt.textContent = lbl;
        }
      }
    }

    _renderPassCone(ps, t, pFrac, fout, idx) {
      const isNb = this.theme === "tactical-notebook";
      const e = easeOutCubic(pFrac);
      const fromPt = this.project(ps.from[0], ps.from[1], 0);
      const tipU = lerp(ps.from[0], ps.to[0], e);
      const tipV = lerp(ps.from[1], ps.to[1], e);
      const tipPt = this.project(tipU, tipV, 0);
      const dx = tipPt.x - fromPt.x, dy = tipPt.y - fromPt.y;
      const dist = Math.hypot(dx, dy);
      if (dist < 8) return;

      const nx = -dy / dist, ny = dx / dist;
      const w0 = 5.5 * fromPt.scale;
      const w1 = (ps.isGoal ? 26 : 19) * tipPt.scale * (0.45 + 0.55 * e);
      const col = ps.color || (ps.isGoal ? (isNb ? "#DC2626" : "#D4FF2A") : (isNb ? "#2563EB" : "#38BDF8"));

      const id = `tm-cone-${idx}`;
      const cg = svgEl("g", { opacity: fout.toFixed(3) }, this.arrowsG);
      const lgr = svgEl("linearGradient", {
        id, gradientUnits: "userSpaceOnUse",
        x1: fromPt.x.toFixed(1), y1: fromPt.y.toFixed(1),
        x2: tipPt.x.toFixed(1), y2: tipPt.y.toFixed(1)
      }, cg);
      svgEl("stop", { offset: 0, "stop-color": col, "stop-opacity": isNb ? 0.04 : 0.05 }, lgr);
      svgEl("stop", { offset: 0.55, "stop-color": col, "stop-opacity": isNb ? 0.14 : 0.22 }, lgr);
      svgEl("stop", { offset: 1, "stop-color": col, "stop-opacity": isNb ? 0.26 : 0.44 }, lgr);

      const p1 = `${(fromPt.x + nx * w0).toFixed(1)},${(fromPt.y + ny * w0).toFixed(1)}`;
      const p2 = `${(tipPt.x + nx * w1).toFixed(1)},${(tipPt.y + ny * w1).toFixed(1)}`;
      const p3 = `${(tipPt.x - nx * w1).toFixed(1)},${(tipPt.y - ny * w1).toFixed(1)}`;
      const p4 = `${(fromPt.x - nx * w0).toFixed(1)},${(fromPt.y - ny * w0).toFixed(1)}`;

      svgEl("polygon", { points: `${p1} ${p2} ${p3} ${p4}`, fill: `url(#${id})` }, cg);
      svgEl("line", {
        x1: (fromPt.x + nx * w0).toFixed(1), y1: (fromPt.y + ny * w0).toFixed(1),
        x2: (tipPt.x + nx * w1).toFixed(1), y2: (tipPt.y + ny * w1).toFixed(1),
        stroke: col, "stroke-width": 1.6, "stroke-opacity": isNb ? 0.38 : 0.48
      }, cg);
      svgEl("line", {
        x1: (fromPt.x - nx * w0).toFixed(1), y1: (fromPt.y - ny * w0).toFixed(1),
        x2: (tipPt.x - nx * w1).toFixed(1), y2: (tipPt.y - ny * w1).toFixed(1),
        stroke: col, "stroke-width": 1.6, "stroke-opacity": isNb ? 0.38 : 0.48
      }, cg);
      // Parlak cekirdek izi
      svgEl("line", {
        x1: fromPt.x.toFixed(1), y1: fromPt.y.toFixed(1),
        x2: tipPt.x.toFixed(1), y2: tipPt.y.toFixed(1),
        stroke: isNb ? col : "#FFFFFF", "stroke-width": ps.isGoal ? 3.2 : 2.2,
        "stroke-opacity": isNb ? 0.5 : 0.72, "stroke-linecap": "round"
      }, cg);
    }

    _renderFxBursts(t) {
      if (!this.fxG) return;
      this.fxG.innerHTML = "";
      const bursts = this.compiled.bursts || [];
      if (!bursts.length) return;
      const isNb = this.theme === "tactical-notebook";
      const isIso = this.theme === "isometric-25d";

      for (const b of bursts) {
        const age = t - b.t;
        if (age < 0 || age > b.duration) continue;
        const p = clamp(age / b.duration, 0, 1);
        const pt = this.project(b.pos[0], b.pos[1], isIso ? 3.5 : 0);
        const col = isNb
          ? (b.kind === "goal" ? "#DC2626" : "#1D4ED8")
          : (b.color || (b.kind === "goal" ? "#D4FF2A" : "#38BDF8"));

        // 1. Uclu sok dalgasi halkalari
        for (let k = 0; k < 3; k++) {
          const rp = clamp((age - k * 0.11) / 0.78, 0, 1);
          if (rp <= 0 || rp >= 1) continue;
          const er = easeOutCubic(rp);
          const rad = (14 + er * (114 - k * 18)) * pt.scale;
          const sw = (6.4 - k * 1.3) * (1 - rp) + 0.8;
          const op = (1 - rp) * (0.92 - k * 0.16);
          if (isIso && k > 0) {
            svgEl("ellipse", {
              cx: pt.x.toFixed(1), cy: pt.y.toFixed(1),
              rx: rad.toFixed(1), ry: (rad * 0.62).toFixed(1),
              fill: "none", stroke: k === 1 ? "#FFFFFF" : col,
              "stroke-width": sw.toFixed(2), "stroke-opacity": op.toFixed(3)
            }, this.fxG);
          } else {
            svgEl("circle", {
              cx: pt.x.toFixed(1), cy: pt.y.toFixed(1), r: rad.toFixed(1),
              fill: "none", stroke: k === 1 && !isNb ? "#FFFFFF" : col,
              "stroke-width": sw.toFixed(2), "stroke-opacity": op.toFixed(3)
            }, this.fxG);
          }
        }

        // 2. 18 adet deterministik (tohumlu) kivilcim cizgisi
        const sp = clamp(age / 0.74, 0, 1);
        if (sp < 1) {
          const er = easeOutCubic(sp);
          const spCount = 18;
          for (let i = 0; i < spCount; i++) {
            const ang = (i / spCount) * Math.PI * 2 + (detHash(i * 19 + 7) - 0.5) * 0.24;
            const speed = (64 + detHash(i * 31 + 3) * 86) * pt.scale;
            const r1 = 10 * pt.scale + er * speed;
            const tail = (18 + detHash(i * 13 + 11) * 20) * (1 - sp * 0.72) * pt.scale;
            const r0 = Math.max(4, r1 - tail);
            const sx0 = pt.x + Math.cos(ang) * r0;
            const sy0 = pt.y + Math.sin(ang) * r0;
            const sx1 = pt.x + Math.cos(ang) * r1;
            const sy1 = pt.y + Math.sin(ang) * r1;
            const sc = (i % 3 === 0) ? (isNb ? "#F59E0B" : "#FFFFFF") : col;
            svgEl("line", {
              x1: sx0.toFixed(1), y1: sy0.toFixed(1),
              x2: sx1.toFixed(1), y2: sy1.toFixed(1),
              stroke: sc,
              "stroke-width": ((3.6 - (i % 2) * 1.1) * (1 - sp * 0.45)).toFixed(2),
              "stroke-opacity": ((1 - sp) * (0.95 - (i % 3) * 0.12)).toFixed(3),
              "stroke-linecap": "round"
            }, this.fxG);
          }
        }

        // 3. Cekirdek darbe parlamasi (ilk 0,38 sn)
        const fp = clamp(age / 0.38, 0, 1);
        if (fp < 1) {
          const fade = 1 - easeOutCubic(fp);
          svgEl("circle", {
            cx: pt.x.toFixed(1), cy: pt.y.toFixed(1),
            r: (32 * pt.scale * (0.45 + 0.55 * fp)).toFixed(1),
            fill: col, opacity: (0.42 * fade).toFixed(3)
          }, this.fxG);
          svgEl("circle", {
            cx: pt.x.toFixed(1), cy: pt.y.toFixed(1),
            r: (14 * pt.scale * fade).toFixed(1),
            fill: "#FFFFFF", opacity: (0.95 * fade).toFixed(3)
          }, this.fxG);
        }

        // 4. Kinetik "GOL!" (veya ozel etiket) yayin rozeti
        if (b.label) {
          const fin = easeOutBack(age / 0.28);
          const fout = easeOutCubic((b.duration - age) / 0.34);
          const op = Math.min(1, age / 0.12) * fout;
          if (op > 0.01) {
            const lbl = String(b.label);
            const { x: bx, y: by, tw, bh } = this._burstBadge(b, p);
            const bg = svgEl("g", {
              opacity: op.toFixed(3),
              transform: `translate(${bx.toFixed(1)}, ${by.toFixed(1)}) scale(${fin.toFixed(3)})`
            }, this.fxG);
            svgEl("rect", {
              x: (-tw / 2 + (isNb ? 3 : 0)).toFixed(1), y: (-bh / 2 + (isNb ? 4 : 7)).toFixed(1),
              width: tw.toFixed(1), height: bh, rx: 11,
              fill: isNb ? "rgba(26,34,44,0.22)" : "rgba(0,0,0,0.45)"
            }, bg);
            svgEl("rect", {
              x: (-tw / 2).toFixed(1), y: (-bh / 2).toFixed(1),
              width: tw.toFixed(1), height: bh, rx: 11,
              fill: isNb ? "#DC2626" : "#0B1114",
              stroke: isNb ? "#1A222C" : col, "stroke-width": 2.8
            }, bg);
            const txt = svgEl("text", {
              x: 0, y: 9, fill: isNb ? "#FFFFFF" : col,
              "font-family": "JetBrains Mono, Consolas, monospace",
              "font-size": 25, "font-weight": 900, "text-anchor": "middle", "letter-spacing": "0.08em"
            }, bg);
            txt.textContent = lbl;
          }
        }
      }
    }

    _renderAtmosphere(t, camTx, camTy, camZoom) {
      if (!this.atmoG) return;
      this.atmoG.innerHTML = "";
      if (this.chroma || this.theme === "tactical-notebook") return;
      const isIso = this.theme === "isometric-25d";
      const cr = this._clipRect;

      // 1. Stadyum projektor isik huzmeleri (deterministik yavas salinim)
      if (this.stadiumFx) {
        const baseOp = isIso ? 0.42 : 0.28;
        const leftShift = Math.sin(t * 0.42) * cr.w * 0.06;
        const rightShift = Math.cos(t * 0.36 + 0.8) * cr.w * 0.06;
        const topY = cr.y - 24;
        const botY = cr.y + cr.h * 0.88;

        const lx0 = cr.x + cr.w * 0.07;
        svgEl("polygon", {
          points: `${(lx0 - 26).toFixed(1)},${topY} ${(lx0 + 26).toFixed(1)},${topY} ${(lx0 + cr.w * 0.36 + leftShift).toFixed(1)},${botY.toFixed(1)} ${(lx0 + cr.w * 0.06 + leftShift).toFixed(1)},${botY.toFixed(1)}`,
          fill: "url(#tm-beam-grad)",
          opacity: (baseOp * (0.88 + 0.12 * Math.sin(t * 0.7))).toFixed(3)
        }, this.atmoG);

        const rx0 = cr.x + cr.w * 0.93;
        svgEl("polygon", {
          points: `${(rx0 - 26).toFixed(1)},${topY} ${(rx0 + 26).toFixed(1)},${topY} ${(rx0 - cr.w * 0.06 + rightShift).toFixed(1)},${botY.toFixed(1)} ${(rx0 - cr.w * 0.36 + rightShift).toFixed(1)},${botY.toFixed(1)}`,
          fill: "url(#tm-beam-grad)",
          opacity: (baseOp * (0.88 + 0.12 * Math.cos(t * 0.65))).toFixed(3)
        }, this.atmoG);
      }

      // 2. Gol aninda yumusak radyal stadyum flasi
      const bursts = this.compiled.bursts || [];
      for (const b of bursts) {
        if (!b.flash) continue;
        const age = t - b.t;
        if (age < 0 || age > 0.56) continue;
        const fp = age / 0.56;
        const env = Math.min(1, age / 0.05) * Math.exp(-fp * 4.2);
        const op = env * 0.55;
        if (op <= 0.01) continue;
        const pt = this.project(b.pos[0], b.pos[1], 0);
        const fx = pt.x * camZoom + camTx;
        const fy = pt.y * camZoom + camTy;
        const r = Math.max(this.width, this.height) * 0.52;
        svgEl("circle", {
          cx: fx.toFixed(1), cy: fy.toFixed(1), r: r.toFixed(1),
          fill: "url(#tm-goal-flash)", opacity: op.toFixed(3)
        }, this.atmoG);
      }
    }

    // ---- v1.2 veri kartlari: DOM bir kez kurulur, her karede yalniz gorunurluk, sayac, cubuk ve nokta guncellenir ----
    _teamCol(side) {
      if (this.theme === "tactical-notebook") return side === "away" ? "#60A5FA" : "#FACC15";
      return (this.teams[side] || this.teams.home).color;
    }

    _buildCards(root) {
      const cards = this.compiled.cards;
      this._cardScrim = null;
      if (!cards.length) return;
      const layer = document.createElement("div");
      layer.className = "tm-card-layer";
      const scrim = document.createElement("div");
      scrim.className = "tm-card-scrim";
      layer.appendChild(scrim);
      root.appendChild(layer);
      this._cardScrim = scrim;
      for (const c of cards) {
        const el = document.createElement("div");
        el.className = `tm-card tm-card--${c.kind}`;
        el.innerHTML = this._cardHtml(c) + `<div class="tm-card-sheen"></div>`;
        el.style.display = "none";
        layer.appendChild(el);
        c._el = el;
        c._sheen = el.querySelector(".tm-card-sheen");
        c._nums = Array.from(el.querySelectorAll("[data-num]")).map(ne => {
          ne._v = Number(ne.getAttribute("data-num")) || 0;
          ne._dec = Number(ne.getAttribute("data-dec")) || 0;
          ne._row = Number(ne.getAttribute("data-row")) || 0;
          return ne;
        });
        c._bars = Array.from(el.querySelectorAll("[data-bar]")).map(b => {
          b._share = Number(b.getAttribute("data-bar")) || 0;
          b._row = Number(b.getAttribute("data-row")) || 0;
          return b;
        });
        const cells = el.querySelectorAll("[data-cell]");
        if (cells.length) {
          c._cells = Array.from(cells);
          // Alttan uste, soldan saga dolar (bardak dolar gibi)
          c._rank = c._cells.map((_, i) => (9 - Math.floor(i / 10)) * 10 + (i % 10));
          c._wfN = Math.round(clamp(Number((c.data || {}).value) || 0, 0, 100));
          c._wfShown = -1;
        }
        const shots = el.querySelectorAll("[data-shot]");
        if (shots.length) {
          c._shots = Array.from(shots).map(s => { s._r = Number(s.getAttribute("data-r")) || 6; return s; });
        }
        const rings = el.querySelectorAll("[data-shot-ring]");
        if (rings.length) {
          c._shotRings = Array.from(rings).map(sr => {
            sr._r = Number(sr.getAttribute("data-r")) || 10;
            sr._idx = Number(sr.getAttribute("data-shot-ring")) || 0;
            return sr;
          });
        }
      }
    }

    _cardHtml(c) {
      const E = escapeHtml;
      const d = c.data || {};
      const isNb = this.theme === "tactical-notebook";
      const home = this.teams.home, away = this.teams.away;
      const kitBg = (side) => isNb ? this._teamCol(side) : kitCss(this.teams[side] || home);
      const pre = (o) => (o && o.prefix) ? `<span class="tm-affix">${E(o.prefix)}</span>` : "";
      const suf = (o) => (o && o.suffix) ? `<span class="tm-affix">${E(o.suffix)}</span>` : "";
      const num = (v, o, row) => {
        const n = Number(v) || 0;
        const dec = (o && o.decimals !== undefined) ? Number(o.decimals) : decimalsOf(v);
        return `<span class="tm-num" data-num="${n}" data-dec="${dec}" data-row="${row || 0}">${formatNum(0, dec)}</span>`;
      };
      const head = (c.eyebrow || c.title)
        ? `<div class="tm-card-head">${c.eyebrow ? `<div class="tm-card-eyebrow">${E(c.eyebrow)}</div>` : ""}` +
          `${c.title ? `<div class="tm-card-title">${E(c.title)}</div>` : ""}</div>`
        : "";
      const src = c.kaynak ? `<div class="tm-card-src">Kaynak: ${E(c.kaynak)}</div>` : "";
      let body = "";

      if (c.kind === "stat_compare") {
        const rows = Array.isArray(d.rows) ? d.rows : [];
        body = `<div class="tm-sc-teams"><span class="tm-sc-team"><i style="background:${E(kitBg("home"))}"></i>${E(home.name)}</span>` +
          `<span class="tm-sc-team">${E(away.name)}<i style="background:${E(kitBg("away"))}"></i></span></div>` +
          rows.map((r, i) => {
            const h = Math.max(0, Number(r.home) || 0), a = Math.max(0, Number(r.away) || 0);
            const s = (h + a) || 1;
            return `<div class="tm-sc-row">` +
              `<div class="tm-sc-val${h > a ? " is-lead" : ""}">${pre(r)}${num(r.home, r, i)}${suf(r)}</div>` +
              `<div class="tm-sc-mid"><div class="tm-sc-label">${E(r.label || "")}</div><div class="tm-sc-bars">` +
              `<div class="tm-sc-half tm-sc-half--home"><b data-bar="${(h / s).toFixed(4)}" data-row="${i}" style="background:${E(this._teamCol("home"))}"></b></div>` +
              `<div class="tm-sc-half"><b data-bar="${(a / s).toFixed(4)}" data-row="${i}" style="background:${E(this._teamCol("away"))}"></b></div>` +
              `</div></div>` +
              `<div class="tm-sc-val tm-sc-val--away${a > h ? " is-lead" : ""}">${pre(r)}${num(r.away, r, i)}${suf(r)}</div>` +
              `</div>`;
          }).join("");
      }

      else if (c.kind === "big_number") {
        const col = d.team ? this._teamCol(d.team) : null;
        body = `<div class="tm-bn"><div class="tm-bn-value"${col && !isNb ? ` style="color:${E(col)}"` : ""}>` +
          `${pre(d)}${num(d.value, d, 0)}${suf(d)}</div>` +
          `${d.label ? `<div class="tm-bn-label">${E(d.label)}</div>` : ""}` +
          `${d.sub ? `<div class="tm-bn-sub">${E(d.sub)}</div>` : ""}</div>`;
      }

      else if (c.kind === "waffle") {
        const col = this._teamCol(d.team || "home");
        let cells = "";
        for (let i = 0; i < 100; i++) cells += `<i data-cell="${i}"></i>`;
        body = `<div class="tm-wf" style="--wf-col:${E(col)}"><div class="tm-wf-grid">${cells}</div>` +
          `<div class="tm-wf-side"><div class="tm-wf-value">${pre(d)}${num(d.value, d, 0)}${suf(d)}</div>` +
          `${d.label ? `<div class="tm-wf-label">${E(d.label)}</div>` : ""}</div></div>`;
      }

      else if (c.kind === "shot_map") {
        // Dikey yari saha, kale ustte: x = v, y = u (50..100). Iki eksende de ~7,65 px/m: cizgiler gercek olcude
        const W = 520, H = 402;
        const X = (v) => (clamp(v, 0, 100) / 100) * W;
        const Y = (u) => ((100 - clamp(u, 50, 100)) / 50) * H;
        const pxm = W / 68;
        const ln = isNb ? "#24303F" : "rgba(255,255,255,0.55)";
        const col = this._teamCol(d.team || "home");
        let svg = `<svg class="tm-sm-svg" width="${W + 20}" height="${H + 28}" viewBox="-10 -18 ${W + 20} ${H + 28}">`;
        svg += `<rect x="0" y="0" width="${W}" height="${H}" rx="6" fill="${isNb ? "rgba(36,48,63,0.04)" : "rgba(255,255,255,0.03)"}" stroke="${ln}" stroke-width="2.4"/>`;
        svg += `<rect x="${X(20.4)}" y="0" width="${X(79.6) - X(20.4)}" height="${Y(83.5)}" fill="none" stroke="${ln}" stroke-width="2.2"/>`;
        svg += `<rect x="${X(36.5)}" y="0" width="${X(63.5) - X(36.5)}" height="${Y(94.5)}" fill="none" stroke="${ln}" stroke-width="2.2"/>`;
        svg += `<rect x="${X(44.5)}" y="-12" width="${X(55.5) - X(44.5)}" height="12" fill="none" stroke="${ln}" stroke-width="2.6"/>`;
        svg += `<circle cx="${X(50)}" cy="${Y(89.5)}" r="3.2" fill="${ln}"/>`;
        // Ceza yayi: penalti noktasi merkezli 9,15 m, yalniz ceza sahasi disinda kalan parca
        const pr = 9.15 * pxm, py = Y(89.5), by = Y(83.5);
        const dy = by - py, dx = Math.sqrt(Math.max(0, pr * pr - dy * dy));
        svg += `<path d="M ${(X(50) - dx).toFixed(1)},${by.toFixed(1)} A ${pr.toFixed(1)},${pr.toFixed(1)} 0 0 0 ${(X(50) + dx).toFixed(1)},${by.toFixed(1)}" fill="none" stroke="${ln}" stroke-width="2.2"/>`;
        // Orta yuvarlak (yari saha cizgisinde yarim)
        svg += `<path d="M ${(X(50) - pr).toFixed(1)},${H} A ${pr.toFixed(1)},${pr.toFixed(1)} 0 0 1 ${(X(50) + pr).toFixed(1)},${H}" fill="none" stroke="${ln}" stroke-width="2.2"/>`;
        const shots = Array.isArray(d.shots) ? d.shots : [];
        shots.forEach((s, i) => {
          const pos = Array.isArray(s.pos) ? s.pos : [88, 50];
          const xg = Math.max(0, Number(s.xg) || 0);
          const r = s.xg == null ? 10 : 6 + Math.sqrt(xg) * 24;
          const res = s.result || "off";
          const scol = s.team ? this._teamCol(s.team) : col;
          // Defterde kontur murekkep renginde (krem kagitta sari kontur okunmaz)
          const ink = isNb ? "#1A222C" : scol;
          const attrs = res === "goal"
            ? `fill="${scol}" stroke="${isNb ? "#1A222C" : "#FFFFFF"}" stroke-width="2.6"`
            : (res === "saved"
              ? `fill="${scol}" fill-opacity="${isNb ? 0.4 : 0.22}" stroke="${ink}" stroke-width="${isNb ? 2.4 : 3}"`
              : `fill="${scol}" fill-opacity="${isNb ? 0.18 : 0.1}" stroke="${ink}" stroke-width="2" stroke-dasharray="3 3" stroke-opacity="${isNb ? 0.7 : 0.8}"`);
          if (s.xg == null || res==="unknown") {
            svg += `<rect x="${X(pos[1])-9}" y="${Y(pos[0])-9}" width="18" height="18" fill="${res==="goal"?scol:"none"}" stroke="${ink}" stroke-width="3"/>`;
            return;
          }
          if (res === "goal") {
            svg += `<circle data-shot-ring="${i}" data-r="${r.toFixed(2)}" cx="${X(pos[1]).toFixed(1)}" cy="${Y(pos[0]).toFixed(1)}" r="0" fill="none" stroke="${isNb ? "#DC2626" : "#FFFFFF"}" stroke-width="2.4" opacity="0"/>`;
          }
          svg += `<circle data-shot="${i}" data-r="${r.toFixed(2)}" cx="${X(pos[1]).toFixed(1)}" cy="${Y(pos[0]).toFixed(1)}" r="0" ${attrs}/>`;
        });
        svg += `</svg>`;
        const legend = `<div class="tm-sm-legend">` +
          `${d.summary ? `<div class="tm-sm-summary">${E(d.summary)}</div>` : ""}` +
          `<div class="tm-sm-key"><span class="tm-sm-dot is-goal" style="background:${E(col)}"></span>Gol</div>` +
          `<div class="tm-sm-key"><span class="tm-sm-dot is-saved" style="border-color:${E(isNb ? "#1A222C" : col)}${isNb ? `;background:${E(col)}66` : ""}"></span>İsabetli</div>` +
          `<div class="tm-sm-key"><span class="tm-sm-dot is-off" style="border-color:${E(isNb ? "#1A222C" : col)}"></span>İsabetsiz / blok</div>` +
          `<div class="tm-sm-note">Daire büyüklüğü = xG${shots.some(s=>s.xg==null||s.result==="unknown")?" · Kare = eksik veri":""}</div></div>`;
        body = `<div class="tm-sm">${svg}${legend}</div>`;
      }

      else if (c.kind === "player_card") {
        const side = d.team === "away" ? "away" : "home";
        const tm = this.teams[side] || home;
        const stats = Array.isArray(d.stats) ? d.stats : [];
        body = `<div class="tm-pc"><div class="tm-pc-disc" style="background:${E(kitBg(side))};border-color:${E(isNb ? "#1A222C" : (tm.stroke || "#0B1114"))}">` +
          `<span style="background:${E(this._teamCol(side))};color:${E(isNb ? "#1A222C" : (tm.text_color || "#0B1114"))}">${E(d.number !== undefined ? d.number : "")}</span></div>` +
          `<div class="tm-pc-info">${d.position ? `<div class="tm-pc-pos">${E(d.position)}</div>` : ""}` +
          `<div class="tm-pc-name">${E(d.name || "")}</div><div class="tm-pc-team">${E(tm.name)}</div></div></div>` +
          `<div class="tm-pc-stats">` + stats.map((s, i) =>
            `<div class="tm-pc-stat"><div class="tm-pc-stat-val">${pre(s)}${num(s.value, s, i)}${suf(s)}</div>` +
            `<div class="tm-pc-stat-label">${E(s.label || "")}</div></div>`).join("") + `</div>`;
      }

      return head + body + src;
    }

    _renderCards(t) {
      const cards = this.compiled.cards;
      if (!cards.length || !this._cardScrim) return;
      let scrim = 0;
      for (const c of cards) {
        const el = c._el;
        if (!el) continue;
        if (t < c.t || t > c.tEnd) {
          if (el.style.display !== "none") el.style.display = "none";
          continue;
        }
        const age = t - c.t;
        const fin = easeOutCubic(age / 0.45);
        const fout = easeOutCubic((c.tEnd - t) / 0.35);
        const vis = Math.min(fin, fout);
        el.style.display = "";
        el.style.opacity = vis.toFixed(3);
        const dy = (1 - fin) * 28 + (1 - fout) * 12;
        el.style.transform = `translate(-50%, -50%) translateY(${dy.toFixed(1)}px) scale(${(0.965 + 0.035 * fin).toFixed(4)})`;
        if (c.scrim) scrim = Math.max(scrim, vis);

        const k0 = 0.3;
        for (const ne of c._nums) {
          const k = easeOutCubic((age - k0 - ne._row * 0.08) / 0.8);
          const txt = formatNum(ne._v * k, ne._dec);
          if (ne._last !== txt) { ne.textContent = txt; ne._last = txt; }
        }
        for (const b of c._bars) {
          const k = easeOutCubic((age - k0 - b._row * 0.08) / 0.7);
          b.style.width = (b._share * 100 * k).toFixed(2) + "%";
        }
        if (c._cells) {
          const n = Math.round(c._wfN * easeInOutCubic((age - k0) / 1.0));
          if (n !== c._wfShown) {
            c._cells.forEach((cell, i) => cell.classList.toggle("on", c._rank[i] < n));
            c._wfShown = n;
          }
        }
        if (c._shots) {
          c._shots.forEach((s, i) => {
            const k = easeOutBack((age - k0 - i * 0.07) / 0.4);
            s.setAttribute("r", Math.max(0, s._r * k).toFixed(2));
          });
        }
        if (c._shotRings) {
          for (const sr of c._shotRings) {
            const start = k0 + sr._idx * 0.07 + 0.25;
            if (age > start) {
              const ph = ((age - start) % 1.35) / 1.35;
              sr.setAttribute("r", (sr._r + easeOutCubic(ph) * 22).toFixed(2));
              sr.setAttribute("opacity", ((1 - ph) * 0.82).toFixed(3));
            } else {
              sr.setAttribute("opacity", "0");
            }
          }
        }
        if (c._sheen && this.theme !== "tactical-notebook") {
          const sp = clamp((age - 0.22) / 0.92, 0, 1);
          if (sp > 0 && sp < 1) {
            const sx = lerp(-120, 260, easeInOutCubic(sp));
            c._sheen.style.opacity = (Math.sin(Math.PI * sp) * 0.85).toFixed(3);
            c._sheen.style.transform = `translateX(${sx.toFixed(1)}%) skewX(-22deg)`;
          } else {
            c._sheen.style.opacity = "0";
          }
        }
      }
      this._cardScrim.style.opacity = scrim.toFixed(3);
    }

    _renderCaption(t) {
      const box = this.els.captionBox;
      const caps = this.compiled.captions;
      let active = null;
      for (const c of caps) {
        if (t >= c.start && t <= c.end) { active = c; break; }
      }
      if (!active) {
        box.style.opacity = "0";
        return;
      }

      const fin = easeOutCubic((t - active.start) / 0.16);
      const fout = easeOutCubic((active.end - t) / 0.16);
      box.style.opacity = Math.min(fin, fout).toFixed(3);

      // Kelime bazli karaoke varsa aktif kelimeyi vurgula; yoksa highlights listesini vurgula
      if (active.words && active.words.length > 0) {
        const html = active.words.map(w => {
          const isNow = t >= w.s && t <= w.e + 0.08;
          const isForced = active.highlights && active.highlights.some(h => w.w.toLowerCase().includes(h.toLowerCase()));
          const cls = (isNow || (isForced && t >= w.s)) ? "tm-word is-hl" : "tm-word";
          return `<span class="${cls}">${escapeHtml(w.w)}</span>`;
        }).join("");
        if (box._lastHtml !== html) { box.innerHTML = html; box._lastHtml = html; }
      } else {
        const words = (active.text || "").split(/\s+/).filter(Boolean);
        const hlSet = (active.highlights || []).map(x => x.toLowerCase());
        const frac = clamp((t - active.start) / Math.max(0.1, active.end - active.start), 0, 0.999);
        const activeIdx = Math.floor(frac * words.length);
        const html = words.map((w, idx) => {
          const low = w.toLowerCase();
          const isHl = hlSet.length > 0
            ? (hlSet.some(h => low.includes(h)) && idx <= activeIdx + 1)
            : (idx === activeIdx);
          return `<span class="tm-word ${isHl ? "is-hl" : ""}">${escapeHtml(w)}</span>`;
        }).join("");
        if (box._lastHtml !== html) { box.innerHTML = html; box._lastHtml = html; }
      }
    }
  }

  function escapeHtml(s) {
    return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }

  global.TacticalBoardEngine = TacticalBoardEngine;
})(window);
