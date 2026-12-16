/* ============================================================================
   BEO SOUNDPROOF — 3D 스튜디오 PBR 시안 (베타 전용 · 2026-12-17 레이첼)
   ----------------------------------------------------------------------------
   configurator-beta.html 의 3D 부스를 '대기업 쇼룸 사진'에 가깝게 끌어올리는
   3종 세트를 이 모듈 하나에 모았습니다. 원본 assets/configurator-beta.js 는
   호출 지점 몇 줄만 건드립니다(충돌 최소화).

   [1] 절차적 Studio HDRI (HDR float equirect) + PMREM
       · 외부 CDN·HDR 파일 없이 코드로 만드는 중립 주광(5500~6000K) 스튜디오
       · 유리·메탈에 부드러운 소프트박스 하이라이트, 화이트 패널에 맑은 그라데이션
   [2] 고해상도 절차적 PBR 텍스처 (라인타공 512×2048 · 외부 알판 오렌지필)
       · map + normalMap + roughnessMap 을 한 세트로. 최초 1회만 만들고 캐시합니다.
   [3] 접촉 그림자 (부스 발자국 + 악기 아래)
       · '둥둥 떠 보이는' 회색 얼룩 대신 발자국에 붙은 진한 접지 그늘
       · 텍스처는 1장, 메시도 1개 — 규격이 바뀌면 위치·크기만 갱신합니다.

   성능 원칙 (2026-12-17 대표 지시 "렉이랑 딜레이 그건 현재 속도 유지"):
   · 텍스처·환경맵은 캐시에서만 꺼내 씁니다. 규격 드래그(sizeLive) 중에도
     다시 그리지 않고, 접촉 그림자는 scale/position 만 바꿉니다.
   · 톤 조절은 조명 개수를 늘리지 않습니다(재컴파일 0회).
   · ?pbr=0 으로 끄면 원래 화면 그대로 — 전후 비교·롤백용 스위치입니다.
   ========================================================================= */

const PBR_ON = (() => {
  try { return new URLSearchParams(location.search).get('pbr') !== '0'; }
  catch (_) { return true; }
})();

/* ---- 캐시 (모든 절차적 생성물은 여기 한 번만) ---- */
const TEX = new Map();
const MESH = { contact: null, prop: null, env: null };
/* 생성 비용 기록 — 첫 로드에 1회만 드는 값(성능 보고서용) */
const TIMING = { hdri: 0, slat: 0, skin: 0, env: 0 };
const nowMs = () => (typeof performance !== 'undefined' ? performance.now() : Date.now());

function cv2d(w, h) {
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  return c;
}
function rng(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6D2B79F5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
function hexRgb(hex) {
  const h = String(hex).replace('#', '');
  return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16)];
}
function shade(hex, amt) {
  const [r, g, b] = hexRgb(hex);
  const f = v => Math.max(0, Math.min(255, Math.round(amt >= 0 ? v + (255 - v) * amt : v * (1 + amt))));
  return `rgb(${f(r)},${f(g)},${f(b)})`;
}
/* 높이 캔버스 → 노멀맵 (타일 경계 연속). 크기는 입력 그대로. */
function normalFromHeight(THREE, cv, strength, maxAniso) {
  const S = cv.width, S2 = cv.height;
  const src = cv.getContext('2d', { willReadFrequently: true }).getImageData(0, 0, S, S2).data;
  const L = new Float32Array(S * S2);
  for (let i = 0, p = 0; i < L.length; i++, p += 4) {
    L[i] = (src[p] * 0.299 + src[p + 1] * 0.587 + src[p + 2] * 0.114) / 255;
  }
  const out = cv2d(S, S2);
  const octx = out.getContext('2d');
  const img = octx.createImageData(S, S2);
  const d = img.data;
  for (let y = 0; y < S2; y++) {
    const y0 = y * S;
    const yU = (y === S2 - 1 ? 0 : y + 1) * S;
    const yD = (y === 0 ? S2 - 1 : y - 1) * S;
    for (let x = 0; x < S; x++) {
      const xR = x === S - 1 ? 0 : x + 1;
      const xL = x === 0 ? S - 1 : x - 1;
      let nx = -(L[y0 + xR] - L[y0 + xL]) * strength;
      let ny = -(L[yU + x] - L[yD + x]) * strength;
      const nz = 1;
      const l = Math.sqrt(nx * nx + ny * ny + nz * nz) || 1;
      nx /= l; ny /= l;
      const i = (y0 + x) * 4;
      d[i] = (nx * 0.5 + 0.5) * 255;
      d[i + 1] = (ny * 0.5 + 0.5) * 255;
      d[i + 2] = (nz / l * 0.5 + 0.5) * 255;
      d[i + 3] = 255;
    }
  }
  octx.putImageData(img, 0, 0);
  return out;
}
/* 높이 캔버스를 다른 해상도로 다시 그립니다 (노멀 연산량 조절용) */
function halfRes(cv, w, h) {
  const c = cv2d(w, h);
  const g = c.getContext('2d', { willReadFrequently: true });
  g.imageSmoothingQuality = 'high';
  g.drawImage(cv, 0, 0, w, h);
  return c;
}
function texFrom(THREE, cv, { srgb = false, repeat = [1, 1], aniso = 0 } = {}) {
  const t = new THREE.CanvasTexture(cv);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.repeat.set(repeat[0], repeat[1]);
  if (aniso) t.anisotropy = aniso;
  t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
  t.needsUpdate = true;
  return t;
}

/* ============================================================================
   [1] 절차적 Studio HDRI — 중립 주광(5600K) 소프트박스 5장
   float equirect(1024×512)를 코드로 칠해 PMREM 으로 굽습니다.
   캔버스(LDR)가 아니라 HDR 이라 유리·메탈의 하이라이트가 실제 사진처럼 살아납니다.
   ========================================================================= */
const HDRI_PANELS = [
  /* 오버헤드 대형 소프트박스 — 천장 전체를 덮는 균질한 주광 */
  { az: 0, el: 90, er: 0.78, eu: 0.78, i: 3.9, c: [1.000, 1.000, 1.000], feather: 0.30 },
  /* 좌측 대형 스트립 (약간 차가운 키) */
  { az: -54, el: 14, er: 0.13, eu: 0.52, i: 3.4, c: [0.955, 0.980, 1.000], feather: 0.22 },
  /* 우측 스트립 (중립 필) */
  { az: 52, el: 10, er: 0.12, eu: 0.48, i: 2.5, c: [1.000, 1.000, 0.995], feather: 0.22 },
  /* 뒤쪽 림 패널 — 유리 뒤쪽 가장자리에 얇은 하이라이트 */
  { az: 176, el: 34, er: 0.40, eu: 0.20, i: 1.7, c: [0.950, 0.978, 1.000], feather: 0.35 },
  /* 정면 낮은 창 — 시창 유리에 길게 비치는 가로 하이라이트 */
  { az: 0, el: 3, er: 0.62, eu: 0.055, i: 2.1, c: [1.000, 1.000, 1.000], feather: 0.45 }
];

function buildHDRI(THREE) {
  if (TEX.has('hdri')) return TEX.get('hdri');
  const t0 = nowMs();
  const W = 768, H = 384;
  const data = new Float32Array(W * H * 4);
  const panels = HDRI_PANELS.map(p => {
    const az = (p.az * Math.PI) / 180, el = (p.el * Math.PI) / 180;
    const n = [Math.sin(az) * Math.cos(el), Math.sin(el), Math.cos(az) * Math.cos(el)];
    /* 탄젠트 기저 — 패널의 오른쪽/위 */
    let r = [-n[2], 0, n[0]];
    const rl = Math.hypot(r[0], r[2]) || 1;
    r = [r[0] / rl, 0, r[2] / rl];
    const up = [r[1] * n[2] - r[2] * n[1], r[2] * n[0] - r[0] * n[2], r[0] * n[1] - r[1] * n[0]];
    return { n, r, up: [-up[0], -up[1], -up[2]], er: p.er, eu: p.eu, i: p.i, c: p.c, f: p.feather };
  });
  const soft = (v, e, f) => {
    const a = Math.abs(v);
    if (a <= e) return 1;
    if (a >= e + f) return 0;
    const t = 1 - (a - e) / f;
    return t * t * (3 - 2 * t);
  };
  for (let y = 0; y < H; y++) {
    const v = (y + 0.5) / H;
    const lat = (0.5 - v) * Math.PI;
    const sy = Math.sin(lat), cy = Math.cos(lat);
    for (let x = 0; x < W; x++) {
      const u = (x + 0.5) / W;
      const lon = (u - 0.5) * Math.PI * 2;
      const dx = cy * Math.sin(lon), dy = sy, dz = cy * Math.cos(lon);
      /* 기본 하늘 — 머리 위로 갈수록 조금 차가운 화이트, 바닥은 중립 그레이.
         값이 낮을수록 키 라이트의 방향감이 살아나 '평평한 흰 상자'가 아니라
         면마다 밝기가 갈리는 실물 사진이 됩니다(2026-12-17 대표 피드백). */
      let r, g, b;
      if (dy >= 0) {
        const t = Math.pow(dy, 0.62);
        r = 0.10 + 0.34 * t;
        g = 0.105 + 0.35 * t;
        b = 0.115 + 0.345 * t;
      } else {
        const t = Math.pow(-dy, 0.55);
        r = 0.075 - 0.050 * t;
        g = 0.078 - 0.051 * t;
        b = 0.082 - 0.053 * t;
      }
      /* 지평선 띠 — 벽과 바닥이 만나는 자리의 은은한 띠 (밴딩 방지에도 도움) */
      const hb = Math.exp(-Math.pow(dy / 0.085, 2));
      r += hb * 0.10; g += hb * 0.102; b += hb * 0.108;
      /* 소프트박스 */
      for (let k = 0; k < panels.length; k++) {
        const p = panels[k];
        const ca = dx * p.n[0] + dy * p.n[1] + dz * p.n[2];
        if (ca <= 0.08) continue;
        const tx = (dx * p.r[0] + dy * p.r[1] + dz * p.r[2]) / ca;
        const ty = (dx * p.up[0] + dy * p.up[1] + dz * p.up[2]) / ca;
        const w = soft(tx, p.er, p.f) * soft(ty, p.eu, p.f);
        if (w <= 0) continue;
        const g2 = w * p.i * Math.pow(ca, 1.25);
        r += g2 * p.c[0]; g += g2 * p.c[1]; b += g2 * p.c[2];
      }
      const i = (y * W + x) * 4;
      data[i] = r; data[i + 1] = g; data[i + 2] = b; data[i + 3] = 1;
    }
  }
  const tex = new THREE.DataTexture(data, W, H, THREE.RGBAFormat, THREE.FloatType);
  tex.mapping = THREE.EquirectangularReflectionMapping;
  tex.colorSpace = THREE.LinearSRGBColorSpace;
  tex.minFilter = THREE.LinearFilter;
  tex.magFilter = THREE.LinearFilter;
  tex.generateMipmaps = false;
  tex.needsUpdate = true;
  TEX.set('hdri', tex);
  TIMING.hdri = Math.round(nowMs() - t0);
  return tex;
}

/* ============================================================================
   [2] 텍스처 — 라인타공(512×2048) · 외부 알판 오렌지필(512²)
   기존 woodSet/fabricSet 은 이미 1024 PBR(노멀·러프니스)이라 그대로 씁니다.
   ========================================================================= */
function slatSet(THREE, base, grain, maxAniso) {
  const key = `slat:${base}:${grain}`;
  if (TEX.has(key)) return TEX.get(key);
  const t0 = nowMs();
  const W = 512, H = 2048;
  const cA = cv2d(W, H), a = cA.getContext('2d');
  const cB = cv2d(W, H), b = cB.getContext('2d');
  const cR = cv2d(W, H), ro = cR.getContext('2d');
  const rand = rng(7);
  const [gr, gg, gb] = hexRgb(grain);
  a.fillStyle = base; a.fillRect(0, 0, W, H);
  b.fillStyle = '#808080'; b.fillRect(0, 0, W, H);
  ro.fillStyle = '#8a8a8a'; ro.fillRect(0, 0, W, H);

  /* 세로 결 — 라인타공 한 가닥의 실제 목리는 길게 흐릅니다 */
  for (let i = 0; i < 640; i++) {
    const x = rand() * W;
    const al = 0.018 + rand() * 0.10;
    const wide = 0.5 + rand() * 2.2;
    a.strokeStyle = `rgba(${gr},${gg},${gb},${al.toFixed(3)})`;
    a.lineWidth = wide;
    b.strokeStyle = `rgba(30,30,30,${(al * 1.9).toFixed(3)})`;
    b.lineWidth = wide;
    let y = -30, xx = x;
    a.beginPath(); b.beginPath();
    a.moveTo(xx, y); b.moveTo(xx, y);
    while (y < H + 30) {
      y += 60 + rand() * 150;
      xx = x + Math.sin(y * 0.004 + i * 1.7) * (0.8 + rand() * 2.0) + (rand() - 0.5) * 1.4;
      a.lineTo(xx, y); b.lineTo(xx, y);
    }
    a.stroke(); b.stroke();
  }
  /* 기공 — 세로로 아주 짧은 점. 매끈한 플라스틱처럼 보이지 않게 */
  for (let i = 0; i < 4200; i++) {
    const x = rand() * W, y = rand() * H;
    const ln = 0.9 + rand() * 4.0;
    a.fillStyle = `rgba(${gr},${gg},${gb},${(0.05 + rand() * 0.15).toFixed(3)})`;
    a.fillRect(x, y, 0.7 + rand() * 1.1, ln);
    b.fillStyle = `rgba(24,24,24,${(0.10 + rand() * 0.24).toFixed(3)})`;
    b.fillRect(x, y, 1.1, ln);
  }
  /* 반투명 우레탄 마감의 광택 띠 — 결을 따라 흐르는 얇은 하이라이트 */
  for (let i = 0; i < 40; i++) {
    const x = rand() * W, wdt = 3 + rand() * 12;
    const g2 = a.createLinearGradient(x - wdt, 0, x + wdt, 0);
    g2.addColorStop(0, 'rgba(255,253,246,0)');
    g2.addColorStop(0.5, `rgba(255,253,246,${(0.026 + rand() * 0.05).toFixed(3)})`);
    g2.addColorStop(1, 'rgba(255,253,246,0)');
    a.fillStyle = g2;
    a.fillRect(x - wdt, 0, wdt * 2, H);
    /* 같은 자리의 러프니스는 낮춥니다(닦인 면이 더 반짝) */
    const gr2 = ro.createLinearGradient(x - wdt, 0, x + wdt, 0);
    gr2.addColorStop(0, 'rgba(160,160,160,0)');
    gr2.addColorStop(0.5, `rgba(96,96,96,${(0.25 + rand() * 0.35).toFixed(3)})`);
    gr2.addColorStop(1, 'rgba(160,160,160,0)');
    ro.fillStyle = gr2;
    ro.fillRect(x - wdt, 0, wdt * 2, H);
  }
  const set = {
    map: texFrom(THREE, cA, { srgb: true, aniso: maxAniso }),
    bump: texFrom(THREE, cB, { aniso: 0 }),
    /* 노멀은 절반 해상도(256×1024)로 — 1,024px 세로 결의 방향 정보는 그대로 살고
       첫 로드 연산은 1/4 로 줄어듭니다(2026-12-17 속도 조건). */
    nrm: texFrom(THREE, normalFromHeight(THREE, halfRes(cB, 192, 768), 2.4), { aniso: maxAniso }),
    rough: texFrom(THREE, cR, { aniso: 0 })
  };
  TEX.set(key, set);
  TIMING.slat = Math.round(nowMs() - t0);
  return set;
}

/* 외부 백색 알판 — 무광 오렌지필. 노멀 + 러프니스로 '도장면'의 미세한 요철을 */
function skinSet(THREE, maxAniso) {
  const key = 'skin:pbr';
  if (TEX.has(key)) return TEX.get(key);
  const t0 = nowMs();
  const S = 512;
  const cA = cv2d(S, S), a = cA.getContext('2d');
  const cB = cv2d(S, S), b = cB.getContext('2d');
  const cR = cv2d(S, S), ro = cR.getContext('2d');
  const rand = rng(11);
  a.fillStyle = '#ffffff'; a.fillRect(0, 0, S, S);
  b.fillStyle = '#808080'; b.fillRect(0, 0, S, S);
  ro.fillStyle = '#9c9c9c'; ro.fillRect(0, 0, S, S);
  /* 오렌지필 — 아주 작은 물방울 모양 요철 */
  for (let i = 0; i < 5200; i++) {
    const x = rand() * S, y = rand() * S, rr = 0.8 + rand() * 2.4;
    a.fillStyle = `rgba(0,0,0,${(rand() * 0.016).toFixed(3)})`;
    a.beginPath(); a.arc(x, y, rr, 0, Math.PI * 2); a.fill();
    const lift = rand() < 0.5 ? 50 : 210;
    b.fillStyle = `rgba(${lift},${lift},${lift},0.06)`;
    b.beginPath(); b.arc(x, y, rr, 0, Math.PI * 2); b.fill();
    ro.fillStyle = `rgba(${rand() < 0.5 ? 120 : 190},${rand() < 0.5 ? 120 : 190},${rand() < 0.5 ? 120 : 190},0.05)`;
    ro.beginPath(); ro.arc(x, y, rr * 1.4, 0, Math.PI * 2); ro.fill();
  }
  const set = {
    map: texFrom(THREE, cA, { srgb: true, aniso: maxAniso }),
    bump: texFrom(THREE, cB, { aniso: 0 }),
    nrm: texFrom(THREE, normalFromHeight(THREE, halfRes(cB, 384, 384), 1.5), { aniso: maxAniso }),
    rough: texFrom(THREE, cR, { aniso: 0 })
  };
  TEX.set(key, set);
  TIMING.skin = Math.round(nowMs() - t0);
  return set;
}
function contactSet(THREE) {
  /* 접촉 그림자 — 발자국에 붙는 박스 섀도 (테두리에서 바깥으로 부드럽게 사라짐) */
  const key = 'contact:pbr';
  if (TEX.has(key)) return TEX.get(key);
  const S = 256;
  const c = cv2d(S, S), g = c.getContext('2d');
  g.clearRect(0, 0, S, S);
  const INSET = 0.095 * S;      // 사방 여백 — 발자국 바로 바깥에서 부드럽게 사라집니다
  const N = 56;
  const rr = (ctx, x, y, w, h, r) => {
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
    ctx.fill();
  };
  /* 바깥 → 안쪽으로 겹쳐 그려 밀도를 쌓습니다 (부드러운 박스 섀도) */
  for (let i = 0; i < N; i++) {
    const t = i / (N - 1);
    const inset = INSET * (1 - t);
    const k = 0.055 * (0.35 + 0.65 * t);
    g.fillStyle = `rgba(8,10,11,${k.toFixed(4)})`;
    rr(g, inset, inset, S - inset * 2, S - inset * 2, 14 + inset * 0.5);
  }
  /* 발자국 안쪽 — 가장 진한 접지 */
  g.fillStyle = 'rgba(8,10,11,0.52)';
  rr(g, INSET, INSET, S - INSET * 2, S - INSET * 2, 18);
  const t = texFrom(THREE, c);
  t.wrapS = t.wrapT = THREE.ClampToEdgeWrapping;
  TEX.set(key, t);
  return t;
}

/* ============================================================================
   [3] 조명·톤 — 중립 주광. 조명 개수는 늘리지 않습니다(재컴파일 0회).
   ========================================================================= */
const NEUTRAL = {
  showroom: {
    exposure: 0.96,
    hemi: 0.16, sky: 0xEEF4FF, ground: 0xB7B6B2,
    key: 2.75, keyCol: 0xFFFFFF,
    front: 0.22, frontCol: 0xFFFFFF,
    soft: 15, softCol: 0xFFFDFB,
    wash: 0.26, washCol: 0xF6FAFF,
    shadow: 0.13,
    envScale: 1.0
  },
  studio: {
    exposure: 1.0,
    hemi: 0.30, sky: 0xE8F0FA, ground: 0x9E9C98,
    key: 2.55, keyCol: 0xFFFDFA,
    front: 0.46, frontCol: 0xFCFDFF,
    soft: 24, softCol: 0xFFFCF6,
    wash: 0.28, washCol: 0xF4F8FF,
    shadow: 0.13,
    envScale: 1.0
  },
  room: null   /* 내 방은 원래의 따뜻한 톤을 그대로 — 실내 사진의 온기 */
};

/* 쇼룸 배경 팔레트 — 웜 브라운 대판 → 중립 쿨그레이 스톤 */
const SHOW_NEUTRAL = {
  floor: '#5E6367',
  pool: '#8E9599',
  coveC: '#D8DDDF',
  wall: '#DDE2E4',
  wallTop: '#9FA7AC',
  glow: '#F2F8FF',
  joint: '#4E5356'
};

function installEnv({ THREE, renderer, pmrem, scene, oldRT }) {
  if (!PBR_ON || !pmrem) return null;
  try {
    const hdri = buildHDRI(THREE);
    const rt = pmrem.fromEquirectangular(hdri);
    scene.environment = rt.texture;
    MESH.env = rt;
    if (oldRT && oldRT !== rt) { try { oldRT.dispose(); } catch (_) {} }
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = NEUTRAL.showroom.exposure;
    return rt;
  } catch (err) {
    console.warn('[PBR] 환경맵 생성 실패 — 기존 환경 유지:', err && (err.message || err));
    return null;
  }
}

function tuneLights({ renderer, parts, kind }) {
  if (!PBR_ON) return;
  const L = NEUTRAL[kind] || NEUTRAL.showroom;
  if (!L) return;                     /* 내 방 — 원래 톤 유지 */
  if (renderer) renderer.toneMappingExposure = L.exposure;
  if (parts.hemi) {
    parts.hemi.intensity = L.hemi;
    parts.hemi.color.setHex(L.sky);
    parts.hemi.groundColor.setHex(L.ground);
  }
  if (parts.keyLight) { parts.keyLight.intensity = L.key; parts.keyLight.color.setHex(L.keyCol); }
  if (parts.frontDir) { parts.frontDir.intensity = L.front; parts.frontDir.color.setHex(L.frontCol); }
  if (parts.softLight) { parts.softLight.intensity = L.soft; parts.softLight.color.setHex(L.softCol); }
  if (parts.ceilWash) {
    parts.ceilWash.intensity = L.wash;
    if (L.washCol) parts.ceilWash.color.setHex(L.washCol);
  }
  if (parts.shadowCatcher) parts.shadowCatcher.material.opacity = L.shadow;
  /* 바닥 반사광(스튜디오 전용)은 조금 낮춰 — 회색 안개처럼 뜨는 것을 막습니다 */
  if (parts.groundBounce) parts.groundBounce.material.opacity = 0.34;
}

/* 배경 셰이더 유니폼 색 교체 — 메시를 다시 만들지 않습니다 */
function tintBackground(group, kind) {
  if (!PBR_ON || !group || kind !== 'showroom') return;
  const cyc = group.userData && group.userData.cyc;
  const u = cyc && cyc.material && cyc.material.uniforms;
  if (!u) return;
  const set = (k, v) => { if (u[k]) u[k].value.set(v); };
  set('uFloor', SHOW_NEUTRAL.floor);
  set('uPool', SHOW_NEUTRAL.pool);
  set('uCoveCol', SHOW_NEUTRAL.coveC);
  set('uWall', SHOW_NEUTRAL.wall);
  set('uTop', SHOW_NEUTRAL.wallTop);
  set('uGlow', SHOW_NEUTRAL.glow);
  set('uJoint', SHOW_NEUTRAL.joint);
}

/* ============================================================================
   접촉 그림자 배치 — 메시 1개 + 텍스처 1장. 규격이 바뀌면 크기만 갱신.
   ========================================================================= */
function placeShadows({ THREE, parts, fp, lab, live }) {
  if (!PBR_ON || !parts || !fp) return;
  const scene = parts.ground && parts.ground.parent;
  if (!scene) return;
  const tex = contactSet(THREE);
  if (!MESH.contact) {
    const m = new THREE.Mesh(
      new THREE.PlaneGeometry(1, 1),
      new THREE.MeshBasicMaterial({ map: tex, transparent: true, depthWrite: false, opacity: 0.26 })
    );
    m.rotation.x = -Math.PI / 2;
    m.renderOrder = 3;
    m.name = 'pbrContact';
    scene.add(m);
    MESH.contact = m;
  }
  /* 텍스처에서 발자국이 차지하는 비율(1 - 2*INSET) */
  const FOOT = 1 - 0.19;
  /* 평면은 발자국보다 12%만 큼 — 진한 중심부는 부스 밑에 가리고,
     밖으로 보이는 것은 10㎝ 남짓의 접지 띠뿐입니다(검은 매트처럼 보이지 않게) */
  const PAD = 1.12;
  const w = Math.max(1.2, (fp.w * PAD) / FOOT);
  const d = Math.max(1.2, (fp.d * PAD) / FOOT);
  MESH.contact.scale.set(w, d, 1);
  MESH.contact.position.set(fp.cx, -0.1268, fp.cz);
  MESH.contact.visible = true;

  /* 기존 원형 블롭은 끕니다 — 박스 섀도와 겹치면 회색 안개가 됩니다 */
  if (parts.groundContact) parts.groundContact.visible = false;

  /* 악기·책상 아래 접지 — 리그 바운딩박스를 바닥에 눌러 놓은 타원 */
  const rig = lab && lab.group;
  if (!rig || !rig.visible) { if (MESH.prop) MESH.prop.visible = false; return; }
  if (live) { if (MESH.prop) MESH.prop.visible = false; return; }
  try {
    const bb = new THREE.Box3().setFromObject(rig);
    if (!isFinite(bb.min.x) || bb.max.x - bb.min.x <= 0.01) { if (MESH.prop) MESH.prop.visible = false; return; }
    if (!MESH.prop) {
      const m = new THREE.Mesh(
        new THREE.PlaneGeometry(1, 1),
        new THREE.MeshBasicMaterial({ map: tex, transparent: true, depthWrite: false, opacity: 0.55 })
      );
      m.rotation.x = -Math.PI / 2;
      m.renderOrder = 3;
      m.name = 'pbrPropContact';
      scene.add(m);
      MESH.prop = m;
    }
    const cx = (bb.min.x + bb.max.x) / 2, cz = (bb.min.z + bb.max.z) / 2;
    const w2 = Math.max(0.5, (bb.max.x - bb.min.x) * 1.75);
    const d2 = Math.max(0.5, (bb.max.z - bb.min.z) * 1.75);
    MESH.prop.scale.set(w2, d2, 1);
    MESH.prop.position.set(cx, -0.1266, cz);
    MESH.prop.visible = true;
  } catch (_) { if (MESH.prop) MESH.prop.visible = false; }
}

/* ============================================================================
   공개 API — configurator-beta.js 는 이 다섯 개만 부릅니다.
   ========================================================================= */
export const BEO_PBR = {
  enabled: PBR_ON,
  get envMap() { return MESH.env; },
  get timings() { return Object.assign({}, TIMING); },
  /* 텍스처 위임 — 지원하지 않는 종류는 null 을 돌려 원래 구현이 그대로 돕니다 */
  tex(kind, opts, THREE, maxAniso) {
    if (!PBR_ON) return null;
    if (kind === 'slat') return slatSet(THREE, opts.base, opts.grain, maxAniso);
    if (kind === 'skin') return skinSet(THREE, maxAniso);
    return null;
  },
  installEnv,
  tuneLights,
  tintBackground,
  placeShadows
};

try { window.BEO_PBR = BEO_PBR; } catch (_) {}
