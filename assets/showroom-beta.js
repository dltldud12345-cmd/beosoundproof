/* =========================================================================
   BEO STUDIO WORLD — 3D 쇼룸 (비공개 베타)
   -------------------------------------------------------------------------
   showroom-beta.html 전용 스크립트. 다른 페이지(configurator*.js 등)와
   코드·상태를 공유하지 않는 독립 파일입니다.

   구성
   [0] 설정 · 부스 데이터
   [1] 텍스처 · 재질 헬퍼
   [2] 스튜디오 월드(바닥·벽·천장·조명·소품)
   [3] 부스(외벽·문·내부 세팅·악기·캐릭터·명판)
   [4] 카메라 · 상태 전환(전체 보기 ↔ 부스 워크인)
   [5] UI 바인딩
   [6] 렌더 루프 — 화면이 변할 때만 그리는 demand 렌더
   ========================================================================= */

import * as THREE from './three.module.min.js';

/* ============================ [0] 설정 ================================== */

const DOOR_W = 0.86;
const DOOR_OPEN = 1.95;        // 문이 바깥으로 열리는 각도(rad ≈ 112°)
const H_OUT = 2.10;            // 부스 외부 전체 높이(m)
const H_IN = 1.98;             // 내부 천장 높이(m)
const WALL_T = 0.11;           // 외벽 두께(m)
const OPEN_H = 1.92;           // 문 개구부 높이
const GAP = 0.62;              // 부스 사이 간격(m)

const PAL = {
  wine:'#641C26', wineDk:'#4A1219', ivory:'#F4F0E7', cream:'#EAE2D4',
  ink:'#2B2A28', ink2:'#3A3D42', skin:'#E7C0A0', hair:'#241F1C',
  brass:'#C9A45A', teal:'#5FD0B8'
};

/* 부스 4종 — 규격은 외경(mm). 링크는 3D 시뮬레이터 등급으로 이어집니다. */
const BOOTHS = [
  {
    key:'ss', idx:'01', en:'Super Single', name:'슈퍼싱글',
    w:1.50, d:1.80, art:'#4A4F55', slat:'#C9B393', floor:'#C6A47E',
    temp:3000, hinge:1, setup:'vocal', doorX:0.10,
    size:'1,500 × 1,800',
    tags:['1인 방송','보컬','어쿠스틱'],
    desc:'한 사람이 온전히 몰입하는 가장 작은 스튜디오입니다. 마이크 하나와 악보대, 그 앞에 선 사람 하나면 충분한 넓이. 처음 부스를 들이는 분들이 가장 많이 고르는 구성입니다.',
    note:'부스 안을 드래그하면 시점을 조금씩 돌려 볼 수 있습니다.',
    link:'configurator-beta.html?model=ss&w=1500&d=1800'
  },
  {
    key:'ssp', idx:'02', en:'Super Single Plus', name:'슈퍼싱글 플러스',
    w:2.00, d:2.00, art:'#DCC9A9', slat:'#A08063', floor:'#C6A47E',
    temp:3200, hinge:-1, setup:'piano', doorX:0,
    size:'2,000 × 2,000',
    tags:['업라이트 피아노','보컬','연주'],
    desc:'피아노가 들어오는 넓이입니다. 정면을 한 번 더 받쳐 세운 구성으로, 연주와 노래를 한 공간에 함께 담습니다.',
    note:'부스 안을 드래그하면 시점을 조금씩 돌려 볼 수 있습니다.',
    link:'configurator-beta.html?model=ssp&w=2000&d=2000'
  },
  {
    key:'db', idx:'03', en:'Double', name:'더블',
    w:2.20, d:2.40, art:'#26292C', slat:'#A08063', floor:'#C6A47E',
    temp:3500, hinge:1, setup:'midi', doorX:-0.20,
    size:'2,200 × 2,400',
    tags:['미디 작업','그랜드피아노','심야 연주'],
    desc:'네 면을 모두 2중으로 세운 가장 깊은 부스입니다. 모니터와 건반을 올린 작업 책상, 늦은 밤의 연주까지 감당하는 구성입니다.',
    note:'부스 안을 드래그하면 시점을 조금씩 돌려 볼 수 있습니다.',
    link:'configurator-beta.html?model=db&w=2200&d=2400'
  },
  {
    key:'custom', idx:'04', en:'Custom', name:'나만의 커스텀 부스',
    w:2.20, d:2.20, art:'#F2EEE5', slat:'#E0CBA6', floor:'#E4DDD0',
    temp:3000, hinge:-1, setup:'custom', hero:true, doorX:0.18,
    size:'내 공간에 맞춰',
    tags:['규격 선택','아트보드 5색','조명 · 마감'],
    desc:'정해진 답 대신 직접 고릅니다. 다섯 가지 아트보드와 조명, 마감을 여기서 시작해 3D에서 완성하세요. 방 치수만 알려 주시면 맞춤으로 안내합니다.',
    note:'3D 시뮬레이터에서 규격과 마감을 직접 바꿔 볼 수 있습니다.',
    link:'configurator-beta.html?model=custom&w=1800&d=2000'
  }
];
const ARTBOARD = ['#DCC9A9','#F2EEE5','#C2C1BE','#4A4F55','#26292C'];

/* ============================ [1] 헬퍼 ================================== */

const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const lerp = (a, b, t) => a + (b - a) * t;
const smooth = (a, b, t) => { const x = clamp((t - a) / (b - a), 0, 1); return x * x * (3 - 2 * x); };
const easeIO = t => t * t * (3 - 2 * t);

function cv2d(w, h){
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  return c;
}
let maxAniso = 4;
function tex(canvas, { rep = [1, 1], srgb = true, wrap = true } = {}){
  const t = new THREE.CanvasTexture(canvas);
  if (srgb) t.colorSpace = THREE.SRGBColorSpace;
  if (wrap){ t.wrapS = t.wrapT = THREE.RepeatWrapping; }
  t.repeat.set(rep[0], rep[1]);
  t.anisotropy = maxAniso;
  return t;
}

/* --- 펠트(아트보드) — 은은한 섬유 결 --- */
const feltCache = new Map();
function feltTex(hex){
  if (feltCache.has(hex)) return feltCache.get(hex);
  const S = 256, c = cv2d(S, S), g = c.getContext('2d');
  g.fillStyle = hex; g.fillRect(0, 0, S, S);
  const img = g.getImageData(0, 0, S, S), d = img.data;
  for (let i = 0; i < d.length; i += 4){
    const n = (Math.random() * 2 - 1) * 9;
    d[i] = clamp(d[i] + n, 0, 255);
    d[i + 1] = clamp(d[i + 1] + n, 0, 255);
    d[i + 2] = clamp(d[i + 2] + n, 0, 255);
  }
  g.putImageData(img, 0, 0);
  g.globalAlpha = 0.045; g.strokeStyle = '#000'; g.lineWidth = 1;
  for (let y = 0; y < S; y += 3){ g.beginPath(); g.moveTo(0, y); g.lineTo(S, y); g.stroke(); }
  g.globalAlpha = 0.03; g.strokeStyle = '#fff';
  for (let x = 0; x < S; x += 3){ g.beginPath(); g.moveTo(x, 0); g.lineTo(x, S); g.stroke(); }
  g.globalAlpha = 1;
  const t = tex(c, { rep: [2, 2] });
  feltCache.set(hex, t);
  return t;
}

/* --- 콘크리트 바닥 --- */
function concreteTex(){
  const S = 512, c = cv2d(S, S), g = c.getContext('2d');
  g.fillStyle = '#8B9096'; g.fillRect(0, 0, S, S);
  for (let i = 0; i < 90; i++){
    const x = Math.random() * S, y = Math.random() * S, r = 18 + Math.random() * 96;
    const gr = g.createRadialGradient(x, y, 0, x, y, r);
    const dark = Math.random() > 0.45;
    gr.addColorStop(0, dark ? 'rgba(96,101,108,.30)' : 'rgba(158,163,169,.22)');
    gr.addColorStop(1, 'rgba(0,0,0,0)');
    g.fillStyle = gr; g.beginPath(); g.arc(x, y, r, 0, Math.PI * 2); g.fill();
  }
  const img = g.getImageData(0, 0, S, S), d = img.data;
  for (let i = 0; i < d.length; i += 4){
    const n = (Math.random() * 2 - 1) * 7;
    d[i] += n; d[i + 1] += n; d[i + 2] += n;
  }
  g.putImageData(img, 0, 0);
  g.strokeStyle = 'rgba(60,64,70,.55)'; g.lineWidth = 2;
  g.beginPath(); g.moveTo(0, S * 0.5); g.lineTo(S, S * 0.5); g.stroke();
  g.beginPath(); g.moveTo(S * 0.5, 0); g.lineTo(S * 0.5, S); g.stroke();
  return tex(c, { rep: [7, 7] });
}

/* --- 나무(마루 · 라인타공) --- */
function woodTex(base, grain, planks = 6, vertical = false){
  const W = 512, H = 256, c = cv2d(W, H), g = c.getContext('2d');
  g.fillStyle = base; g.fillRect(0, 0, W, H);
  const step = H / planks;
  for (let p = 0; p < planks; p++){
    const y0 = p * step;
    const tone = 0.94 + Math.random() * 0.12;
    g.fillStyle = shade(base, tone);
    g.fillRect(0, y0, W, step - 1);
    g.globalAlpha = 0.5;
    for (let i = 0; i < 26; i++){
      const yy = y0 + Math.random() * step;
      g.strokeStyle = Math.random() > 0.55 ? grain : shade(base, 1.06);
      g.lineWidth = Math.random() * 0.9 + 0.3;
      g.beginPath();
      g.moveTo(0, yy);
      g.bezierCurveTo(W * 0.3, yy + (Math.random() * 4 - 2), W * 0.7, yy + (Math.random() * 4 - 2), W, yy + (Math.random() * 3 - 1.5));
      g.stroke();
    }
    g.globalAlpha = 1;
    g.strokeStyle = 'rgba(40,30,20,.35)'; g.lineWidth = 1;
    g.beginPath(); g.moveTo(0, y0 + step - 0.5); g.lineTo(W, y0 + step - 0.5); g.stroke();
  }
  const t = tex(c, { rep: vertical ? [1.2, 1.6] : [2.2, 1.6] });
  if (vertical) t.rotation = Math.PI / 2;
  return t;
}

/* --- 벽면 리브(어두운 콘크리트 홈) --- */
function ribTex(){
  const W = 512, H = 512, c = cv2d(W, H), g = c.getContext('2d');
  g.fillStyle = '#7C828A'; g.fillRect(0, 0, W, H);
  const step = 64;
  for (let x = 0; x < W; x += step){
    const gr = g.createLinearGradient(x, 0, x + step, 0);
    gr.addColorStop(0, 'rgba(30,34,39,.55)');
    gr.addColorStop(0.18, 'rgba(150,156,163,.16)');
    gr.addColorStop(0.6, 'rgba(0,0,0,0)');
    gr.addColorStop(1, 'rgba(30,34,39,.42)');
    g.fillStyle = gr; g.fillRect(x, 0, step, H);
  }
  const img = g.getImageData(0, 0, W, H), d = img.data;
  for (let i = 0; i < d.length; i += 4){
    const n = (Math.random() * 2 - 1) * 6;
    d[i] += n; d[i + 1] += n; d[i + 2] += n;
  }
  g.putImageData(img, 0, 0);
  return tex(c, { rep: [6, 1] });
}

function hexToRgb(hex){
  const h = hex.replace('#', '');
  return { r: parseInt(h.slice(0, 2), 16), g: parseInt(h.slice(2, 4), 16), b: parseInt(h.slice(4, 6), 16) };
}
function shade(hex, k){
  const { r, g, b } = hexToRgb(hex);
  const f = v => clamp(Math.round(v * k), 0, 255);
  return `rgb(${f(r)},${f(g)},${f(b)})`;
}

/* --- 발광 텍스처 · 소품 --- */
function glowTex(inner = 'rgba(255,228,188,.95)', outer = 'rgba(255,190,130,0)'){
  const S = 128, c = cv2d(S, S), g = c.getContext('2d');
  const gr = g.createRadialGradient(S / 2, S / 2, 0, S / 2, S / 2, S / 2);
  gr.addColorStop(0, inner);
  gr.addColorStop(0.42, 'rgba(255,214,168,.34)');
  gr.addColorStop(1, outer);
  g.fillStyle = gr; g.fillRect(0, 0, S, S);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}
let GLOW = null;

/* --- 환경 반사(스튜디오 톤) --- */
function envEquirect(){
  const W = 1024, H = 512, c = cv2d(W, H), g = c.getContext('2d');
  const gr = g.createLinearGradient(0, 0, 0, H);
  gr.addColorStop(0, '#05070A');
  gr.addColorStop(0.40, '#0C0E10');
  gr.addColorStop(0.50, '#3A352D');
  gr.addColorStop(0.53, '#1A1917');
  gr.addColorStop(1, '#060607');
  g.fillStyle = gr; g.fillRect(0, 0, W, H);
  // 광원 몇 줄 — 따뜻한 스튜디오 조명
  for (const y of [0.30, 0.36, 0.43]){
    g.fillStyle = 'rgba(255,225,185,.5)';
    g.fillRect(W * 0.22, H * y, W * 0.56, 2);
  }
  g.fillStyle = 'rgba(255,228,190,.18)';
  g.fillRect(W * 0.05, H * 0.505, W * 0.9, 2);
  const t = new THREE.CanvasTexture(c);
  t.mapping = THREE.EquirectangularReflectionMapping;
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

/* --- 명판 텍스처 --- */
function plaqueTex(idx, name, sub){
  const W = 640, H = 200, c = cv2d(W, H), g = c.getContext('2d');
  g.clearRect(0, 0, W, H);
  g.fillStyle = 'rgba(6,9,11,.82)';
  g.fillRect(0, 0, W, H);
  g.fillStyle = 'rgba(95,208,184,.9)';
  g.fillRect(0, 0, 6, H);
  g.font = '800 38px Pretendard, "Apple SD Gothic Neo", system-ui, sans-serif';
  g.fillStyle = 'rgba(95,208,184,.95)';
  g.textBaseline = 'middle';
  g.fillText(idx, 34, 62);
  g.fillStyle = '#F4F0E7';
  g.font = '800 60px Pretendard, "Apple SD Gothic Neo", system-ui, sans-serif';
  g.fillText(name, 34, 118);
  g.fillStyle = 'rgba(244,240,231,.55)';
  g.font = '600 28px Pretendard, system-ui, sans-serif';
  g.fillText(sub, 34, 168);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = maxAniso;
  return t;
}

/* --- 뒤벽 로고 --- */
function backWallTex(){
  const W = 2048, H = 700, c = cv2d(W, H), g = c.getContext('2d');
  g.clearRect(0, 0, W, H);
  g.textAlign = 'center'; g.textBaseline = 'middle';
  g.fillStyle = 'rgba(244,240,231,.085)';
  g.font = '800 150px Pretendard, system-ui, sans-serif';
  g.save();
  g.translate(W / 2, H * 0.42);
  g.scale(1.02, 1);
  g.fillText('BEO SOUNDPROOF', 0, 0);
  g.restore();
  g.fillStyle = 'rgba(95,208,184,.42)';
  g.font = '700 40px Pretendard, system-ui, sans-serif';
  g.fillText('S T U D I O   W O R L D', W / 2, H * 0.63);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = maxAniso;
  return t;
}

/* --- 재질 --- */
function std(opts){ return new THREE.MeshStandardMaterial(Object.assign({ roughness: 0.9, metalness: 0 }, opts)); }
function feltMat(hex){
  return std({ color: 0xffffff, map: feltTex(hex), roughness: 0.97, metalness: 0 });
}
function metalMat(dark = false){
  return dark
    ? new THREE.MeshStandardMaterial({ color: 0x2A2E33, metalness: 0.72, roughness: 0.42, envMapIntensity: 0.9 })
    : new THREE.MeshStandardMaterial({ color: 0xB9BFC4, metalness: 0.95, roughness: 0.24, envMapIntensity: 1.1 });
}
function whiteMat(){ return new THREE.MeshStandardMaterial({ color: 0xEFE9DD, roughness: 0.52, metalness: 0.02, envMapIntensity: 0.55 }); }
function glassMat(){
  return new THREE.MeshStandardMaterial({
    color: 0xAFC3C6, roughness: 0.08, metalness: 0.1,
    transparent: true, opacity: 0.24, envMapIntensity: 1.5,
    side: THREE.DoubleSide, depthWrite: false
  });
}

/* --- 도형 캐시 --- */
const geoCache = new Map();
function boxGeo(w, h, d){
  const k = `${w.toFixed(3)}|${h.toFixed(3)}|${d.toFixed(3)}`;
  if (!geoCache.has(k)) geoCache.set(k, new THREE.BoxGeometry(w, h, d));
  return geoCache.get(k);
}
function box(parent, w, h, d, mat, x = 0, y = 0, z = 0, cast = true, receive = true){
  const m = new THREE.Mesh(boxGeo(w, h, d), mat);
  m.position.set(x, y, z);
  m.castShadow = cast; m.receiveShadow = receive;
  parent.add(m);
  return m;
}
function cyl(parent, r1, r2, h, mat, x, y, z, seg = 20){
  const m = new THREE.Mesh(new THREE.CylinderGeometry(r1, r2, h, seg), mat);
  m.position.set(x, y, z);
  m.castShadow = true; m.receiveShadow = true;
  parent.add(m);
  return m;
}
function blob(parent, r, mat, x, y, z, sx = 1, sy = 1, sz = 1, seg = 24){
  const m = new THREE.Mesh(new THREE.SphereGeometry(r, seg, Math.max(12, Math.round(seg * 0.66))), mat);
  m.position.set(x, y, z); m.scale.set(sx, sy, sz);
  m.castShadow = true; m.receiveShadow = true;
  parent.add(m);
  return m;
}
function mesh(parent, geo, mat, x = 0, y = 0, z = 0){
  const m = new THREE.Mesh(geo, mat);
  m.position.set(x, y, z);
  m.castShadow = true; m.receiveShadow = true;
  parent.add(m);
  return m;
}
function lathe(parent, pts, mat, seg = 40){
  const v = pts.map(([r, y]) => new THREE.Vector2(Math.max(0.0008, r), y));
  const m = new THREE.Mesh(new THREE.LatheGeometry(v, seg), mat);
  m.castShadow = true; m.receiveShadow = true;
  parent.add(m);
  return m;
}
function shell(parent, r, mat, o = {}){
  const geo = new THREE.SphereGeometry(
    r, o.seg || 40, o.rows || 22,
    o.ps == null ? 0 : o.ps, o.pl == null ? Math.PI * 2 : o.pl,
    o.ts == null ? 0 : o.ts, o.tl == null ? Math.PI * 0.5 : o.tl
  );
  const m = new THREE.Mesh(geo, mat);
  if (o.pos) m.position.set(o.pos[0], o.pos[1], o.pos[2]);
  if (o.scale) m.scale.set(o.scale[0], o.scale[1], o.scale[2]);
  m.castShadow = true; m.receiveShadow = true;
  parent.add(m);
  return m;
}

/* --- 건반 · 모니터 텍스처 --- */
let KEYS_TEX = null, SCREEN_TEX = null, LOGO_TEX = null;
function keysTex(){
  if (KEYS_TEX) return KEYS_TEX;
  const c = cv2d(1024, 128), g = c.getContext('2d');
  g.fillStyle = '#FBF8F1'; g.fillRect(0, 0, 1024, 128);
  const n = 36, kw = 1024 / n;
  g.strokeStyle = '#C9C2B2'; g.lineWidth = 2;
  for (let i = 1; i < n; i++){ g.beginPath(); g.moveTo(i * kw, 0); g.lineTo(i * kw, 128); g.stroke(); }
  const pat = [1, 1, 0, 1, 1, 1, 0];
  g.fillStyle = '#1E1F1D';
  for (let i = 0; i < n - 1; i++){
    if (pat[i % 7]) g.fillRect(i * kw + kw * 0.60, 0, kw * 0.50, 80);
  }
  KEYS_TEX = tex(c, { wrap: false });
  return KEYS_TEX;
}
function screenTex(){
  if (SCREEN_TEX) return SCREEN_TEX;
  const c = cv2d(512, 320), g = c.getContext('2d');
  const grad = g.createLinearGradient(0, 0, 512, 320);
  grad.addColorStop(0, '#1B1D1F'); grad.addColorStop(1, '#0F1113');
  g.fillStyle = grad; g.fillRect(0, 0, 512, 320);
  g.strokeStyle = 'rgba(244,240,231,.10)'; g.lineWidth = 1;
  for (let i = 1; i < 8; i++){ g.beginPath(); g.moveTo(0, i * 40); g.lineTo(512, i * 40); g.stroke(); }
  g.fillStyle = '#8B2C36';
  for (let i = 0; i < 46; i++){
    const h = 12 + Math.abs(Math.sin(i * 0.7) * 90) * (0.5 + Math.random() * 0.5);
    g.fillRect(20 + i * 10.4, 250 - h, 6, h);
  }
  g.fillStyle = 'rgba(244,240,231,.82)';
  g.font = '600 22px Pretendard, system-ui, sans-serif';
  g.fillText('BEO STUDIO', 24, 46);
  g.fillStyle = 'rgba(139,44,54,.9)';
  g.fillRect(24, 62, 120, 4);
  SCREEN_TEX = tex(c, { wrap: false });
  return SCREEN_TEX;
}
function logoTex(){
  if (LOGO_TEX) return LOGO_TEX;
  const c = cv2d(256, 112), g = c.getContext('2d');
  g.clearRect(0, 0, 256, 112);
  g.fillStyle = '#F4F0E7';
  g.font = '800 62px Pretendard, system-ui, sans-serif';
  g.textAlign = 'center'; g.textBaseline = 'middle';
  g.fillText('BEO', 128, 60);
  LOGO_TEX = tex(c, { wrap: false });
  return LOGO_TEX;
}

/* ============================ [2] 스튜디오 월드 ========================== */

let renderer, scene, camera, canvas;
let keyLight, rimLight;
const world = {};

function makeRenderer(){
  canvas = document.getElementById('stage');
  renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 0.95;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.shadowMap.autoUpdate = false;
  maxAniso = Math.min(8, renderer.capabilities.getMaxAnisotropy());
}

function makeScene(){
  scene = new THREE.Scene();
  scene.background = new THREE.Color(0x07090B);
  scene.fog = new THREE.FogExp2(0x07090B, 0.018);
  scene.environment = envEquirect();

  camera = new THREE.PerspectiveCamera(36, 1, 0.05, 90);
  camera.position.set(0, 2.9, 10.2);
  camera.lookAt(0, 1.0, 0);

  GLOW = glowTex();
}

function buildWorld(){
  const root = new THREE.Group();
  root.name = 'studio';
  scene.add(root);
  world.root = root;

  /* ---------- 바닥 ---------- */
  const floorMat = new THREE.MeshStandardMaterial({
    map: concreteTex(), color: 0x8C8C89, roughness: 0.55, metalness: 0.05, envMapIntensity: 0.22
  });
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(46, 46), floorMat);
  floor.rotation.x = -Math.PI / 2;
  floor.receiveShadow = true;
  root.add(floor);

  /* 바닥 안내 라인 — 부스 앞을 지나는 얇은 라인 */
  const lineMat = new THREE.MeshBasicMaterial({ color: 0x5FD0B8, transparent: true, opacity: 0.34 });
  const guide = new THREE.Mesh(new THREE.PlaneGeometry(13.2, 0.012), lineMat);
  guide.rotation.x = -Math.PI / 2;
  guide.position.set(0, 0.004, 1.62);
  root.add(guide);

  /* ---------- 뒤벽 ---------- */
  const wallMat = new THREE.MeshStandardMaterial({
    map: ribTex(), color: 0x3A4047, roughness: 0.9, metalness: 0.06, envMapIntensity: 0.15
  });
  const back = new THREE.Mesh(new THREE.PlaneGeometry(26, 4.2), wallMat);
  back.position.set(0, 2.1, -3.35);
  back.receiveShadow = true;
  root.add(back);

  /* 뒤벽 로고 */
  const logo = new THREE.Mesh(
    new THREE.PlaneGeometry(9.6, 3.28),
    new THREE.MeshBasicMaterial({ map: backWallTex(), transparent: true, depthWrite: false, opacity: 0.9 })
  );
  logo.position.set(0, 2.0, -3.30);
  root.add(logo);

  /* 뒤벽 상단 간접 라인 */
  const coveMat = new THREE.MeshBasicMaterial({ color: 0xFFD9A8, transparent: true, opacity: 0.62 });
  const cove = new THREE.Mesh(new THREE.PlaneGeometry(26, 0.02), coveMat);
  cove.position.set(0, 3.52, -3.30);
  root.add(cove);
  const coveGlow = new THREE.Mesh(new THREE.PlaneGeometry(26, 0.7), new THREE.MeshBasicMaterial({
    map: GLOW, color: 0xFFC98F, transparent: true, opacity: 0.34, blending: THREE.AdditiveBlending, depthWrite: false
  }));
  coveGlow.position.set(0, 3.36, -3.28);
  root.add(coveGlow);

  /* 뒤벽 좌우 수직 LED */
  [-7.4, 7.4].forEach(x => {
    const bar = new THREE.Mesh(new THREE.PlaneGeometry(0.035, 2.5), new THREE.MeshBasicMaterial({ color: 0xBFE9DE, transparent: true, opacity: 0.7 }));
    bar.position.set(x, 1.9, -3.29);
    root.add(bar);
    const halo = new THREE.Mesh(new THREE.PlaneGeometry(0.7, 3.4), new THREE.MeshBasicMaterial({
      map: GLOW, color: 0x8FE3D2, transparent: true, opacity: 0.24, blending: THREE.AdditiveBlending, depthWrite: false
    }));
    halo.position.set(x, 1.9, -3.28);
    root.add(halo);
  });

  /* ---------- 천장 슬랫 ---------- */
  const slatMat = new THREE.MeshStandardMaterial({ color: 0x2B251F, roughness: 0.86, metalness: 0.1, envMapIntensity: 0.2 });
  const ceil = new THREE.Group();
  root.add(ceil);
  const CZ0 = -3.3, CZ1 = 7.2;
  const cz = (CZ1 - CZ0) / 2;
  for (let i = 0; i < 30; i++){
    const x = -14 + i * 0.96;
    box(ceil, 0.26, 0.08, CZ1 - CZ0, slatMat, x, 4.62, CZ0 + cz, false, false);
  }
  /* 천장 패널(슬랫 뒤) */
  const cp = new THREE.Mesh(new THREE.PlaneGeometry(30, 12), new THREE.MeshStandardMaterial({ color: 0x0B0E11, roughness: 1 }));
  cp.rotation.x = Math.PI / 2;
  cp.position.set(0, 4.74, 1.5);
  root.add(cp);

  /* 천장 라인 조명 3줄 */
  const tubeMat = new THREE.MeshBasicMaterial({ color: 0xFFE6C4 });
  [-4.5, 0.4, 5.0].forEach(z => {
    const tube = new THREE.Mesh(new THREE.PlaneGeometry(26, 0.05), tubeMat);
    tube.rotation.x = Math.PI / 2;
    tube.position.set(0, 4.56, z);
    root.add(tube);
    const halo = new THREE.Mesh(new THREE.PlaneGeometry(26, 1.8), new THREE.MeshBasicMaterial({
      map: GLOW, color: 0xFFC893, transparent: true, opacity: 0.2, blending: THREE.AdditiveBlending, depthWrite: false
    }));
    halo.rotation.x = Math.PI / 2;
    halo.position.set(0, 4.53, z);
    root.add(halo);
  });

  /* ---------- 조명 ---------- */
  const hemi = new THREE.HemisphereLight(0xBFD0DA, 0x1A1712, 0.85);
  scene.add(hemi);

  keyLight = new THREE.DirectionalLight(0xFFDCAC, 6.6);
  keyLight.position.set(-4.6, 5.6, 10.4);
  keyLight.target.position.set(0, 0.6, 0);
  keyLight.castShadow = true;
  keyLight.shadow.mapSize.set(2048, 2048);
  const sc = keyLight.shadow.camera;
  sc.left = -8.6; sc.right = 8.6; sc.top = 6.4; sc.bottom = -4.4; sc.near = 1; sc.far = 30;
  keyLight.shadow.bias = -0.0006;
  keyLight.shadow.normalBias = 0.022;
  scene.add(keyLight);
  scene.add(keyLight.target);

  /* 앞쪽 채움 — 어두운 스튜디오에서 펠트 결이 죽지 않게 */
  const fill = new THREE.DirectionalLight(0xA8C0D8, 1.6);
  fill.position.set(-4.0, 3.2, 9.0);
  scene.add(fill);

  rimLight = new THREE.DirectionalLight(0xCFE6DE, 0.7);
  rimLight.position.set(-3.5, 3.0, -5.2);
  scene.add(rimLight);

  /* 바닥 스테이지 광 — 부스 앞을 은은하게 데웁니다 */
  const stage = new THREE.Mesh(new THREE.PlaneGeometry(18, 10), new THREE.MeshBasicMaterial({
    map: GLOW, color: 0xFFC794, transparent: true, opacity: 0.16, blending: THREE.AdditiveBlending, depthWrite: false
  }));
  stage.rotation.x = -Math.PI / 2;
  stage.position.set(0, 0.004, 2.4);
  root.add(stage);

  /* ---------- 바닥 연출 ---------- */
  const aoTex = new THREE.CanvasTexture((() => {
    const S = 256, c = cv2d(S, S), g = c.getContext('2d');
    const gr = g.createRadialGradient(S / 2, S / 2, S * 0.1, S / 2, S / 2, S / 2);
    gr.addColorStop(0, 'rgba(0,0,0,.55)');
    gr.addColorStop(0.7, 'rgba(0,0,0,.22)');
    gr.addColorStop(1, 'rgba(0,0,0,0)');
    g.fillStyle = gr; g.fillRect(0, 0, S, S);
    return c;
  })());
  world.aoTex = aoTex;

  /* ---------- 스튜디오 소품 ---------- */
  const caseMat = std({ color: 0x1C1F23, roughness: 0.72, metalness: 0.22 });
  const caseEdge = metalMat(true);
  [[-5.5, 1.7, 0.62], [-5.5, 2.36, 0.5]].forEach(([x, z, w]) => {
    const h = w * 0.85;
    box(root, w, h, w * 0.62, caseMat, x, h / 2, z, true, true);
    box(root, w + 0.01, 0.03, w * 0.63, caseEdge, x, h - 0.042, z, false, false);
    box(root, w + 0.01, 0.03, w * 0.63, caseEdge, x, 0.042, z, false, false);
  });
  /* 스탠드 조명 하나 — 오른쪽 끝 */
  const lampG = new THREE.Group();
  lampG.position.set(6.9, 0, 1.4);
  root.add(lampG);
  cyl(lampG, 0.16, 0.18, 0.03, metalMat(true), 0, 0.015, 0, 20);
  cyl(lampG, 0.014, 0.014, 1.55, metalMat(true), 0, 0.79, 0, 12);
  const shade = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.20, 0.20, 24, 1, true), std({ color: 0x2A2D31, roughness: 0.7, side: THREE.DoubleSide }));
  shade.position.set(0, 1.60, 0);
  lampG.add(shade);
  const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.055, 12, 10), new THREE.MeshBasicMaterial({ color: 0xFFE0B4 }));
  bulb.position.set(0, 1.56, 0);
  lampG.add(bulb);
  const lampLight = new THREE.PointLight(0xFFD0A0, 22, 4.5, 1.8);
  lampLight.position.set(0, 1.5, 0);
  lampG.add(lampLight);

  /* ---------- 매달린 리니어 펜던트 — 어두운 천장을 채우는 조명 ---------- */
  const pendantXs = [-3.1, 0.8, 4.5];
  pendantXs.forEach((px, i) => {
    const len = i === 1 ? 3.0 : 2.4;
    const y = 3.05;
    const bar = new THREE.Mesh(new THREE.BoxGeometry(len, 0.055, 0.075), new THREE.MeshStandardMaterial({
      color: 0x1C1F23, roughness: 0.45, metalness: 0.6, envMapIntensity: 0.6
    }));
    bar.position.set(px, y, 0.55);
    root.add(bar);
    const tube = new THREE.Mesh(new THREE.PlaneGeometry(len - 0.08, 0.03), new THREE.MeshBasicMaterial({ color: 0xFFEBCF }));
    tube.rotation.x = Math.PI / 2;
    tube.position.set(px, y - 0.032, 0.55);
    root.add(tube);
    const glow = new THREE.Mesh(new THREE.PlaneGeometry(len + 0.7, 1.5), new THREE.MeshBasicMaterial({
      map: GLOW, color: 0xFFCE96, transparent: true, opacity: 0.28, blending: THREE.AdditiveBlending, depthWrite: false
    }));
    glow.rotation.x = Math.PI / 2;
    glow.position.set(px, y - 0.05, 0.55);
    root.add(glow);
    [-1, 1].forEach(s => {
      box(root, 0.008, 4.7 - y, 0.008, metalMat(true), px + s * (len / 2 - 0.09), y + (4.7 - y) / 2, 0.55, false, false);
    });
  });

  world.tweens = [];
}

/* ============================ [3] 부스 ================================== */

const Y = new THREE.Vector3(0, 1, 0);

/* ---- 문 (원점 = 외벽 바깥면, z는 실내 쪽이 +) ---- */
function buildDoor(parent, w, hinge){
  const jamb = 0.045;
  const white = whiteMat();
  const gasket = std({ color: 0x141618, roughness: 0.92 });
  const met = metalMat();
  const zMid = -WALL_T / 2;
  /* 문 하나(문틀 + 문짝)를 담는 유닛 — 부스별로 x 위치만 옮기면 됩니다 */
  const unit = new THREE.Group();
  parent.add(unit);

  /* 문틀 */
  box(unit, jamb, OPEN_H, WALL_T, white, -(w / 2 + jamb / 2), OPEN_H / 2, zMid);
  box(unit, jamb, OPEN_H, WALL_T, white, (w / 2 + jamb / 2), OPEN_H / 2, zMid);
  box(unit, w + jamb * 2, jamb, WALL_T, white, 0, OPEN_H - jamb / 2, zMid);

  /* 바깥 아키트레이브 — 흰 문선이 펠트벽 위로 5mm 올라옵니다 */
  const arch = 0.042;
  box(unit, arch, OPEN_H + arch, 0.012, white, -(w / 2 + arch / 2), (OPEN_H + arch) / 2, 0.005, true, false);
  box(unit, arch, OPEN_H + arch, 0.012, white, (w / 2 + arch / 2), (OPEN_H + arch) / 2, 0.005, true, false);
  box(unit, w + arch * 2, arch, 0.012, white, 0, OPEN_H + arch / 2, 0.005, true, false);

  /* 상부 트랜섬 */
  const transH = 0.15;
  const transY = OPEN_H - jamb - transH / 2;
  box(unit, w - 0.005, transH, 0.055, white, 0, transY, zMid + 0.022);
  box(unit, w - 0.004, 0.012, 0.04, gasket, 0, transY - transH / 2 - 0.006, zMid + 0.022, false, false);

  /* 문짝 */
  const leafW = w - 0.028;
  const leafH = OPEN_H - jamb - transH - 0.006;
  const pivot = new THREE.Group();
  pivot.position.set(hinge * (w / 2 - 0.016), 0.014, zMid);
  unit.add(pivot);

  const x0 = hinge > 0 ? -leafW : 0;                 // 경첩 쪽에서 반대쪽으로 뻗는 판
  const glassW = 0.30, glassH = 1.18;
  const glassCx = x0 + leafW / 2 - hinge * 0.02;
  const glassCy = 0.36 + glassH / 2;

  const shape = new THREE.Shape();
  shape.moveTo(x0, 0); shape.lineTo(x0 + leafW, 0);
  shape.lineTo(x0 + leafW, leafH); shape.lineTo(x0, leafH); shape.closePath();
  const hole = new THREE.Path();
  hole.moveTo(glassCx - glassW / 2, glassCy - glassH / 2);
  hole.lineTo(glassCx + glassW / 2, glassCy - glassH / 2);
  hole.lineTo(glassCx + glassW / 2, glassCy + glassH / 2);
  hole.lineTo(glassCx - glassW / 2, glassCy + glassH / 2);
  hole.closePath();
  shape.holes.push(hole);

  const leafGeo = new THREE.ExtrudeGeometry(shape, { depth: 0.044, bevelEnabled: true, bevelSize: 0.0018, bevelThickness: 0.0018, bevelSegments: 1 });
  leafGeo.translate(0, 0, -0.022);
  const leafMat = white.clone();
  leafMat.transparent = true;
  const leaf = new THREE.Mesh(leafGeo, leafMat);
  leaf.receiveShadow = true;
  pivot.add(leaf);

  /* 유리 */
  const glass = new THREE.Mesh(new THREE.PlaneGeometry(glassW, glassH), glassMat());
  glass.position.set(glassCx, glassCy, 0.023);
  glass.renderOrder = 3;
  pivot.add(glass);
  const glass2 = glass.clone();
  glass2.rotation.y = Math.PI;
  glass2.position.z = -0.023;
  pivot.add(glass2);

  /* 창틀 */
  const fr = std({ color: 0x191C1F, roughness: 0.7, metalness: 0.2 });
  box(pivot, glassW + 0.026, 0.012, 0.052, fr, glassCx, glassCy + glassH / 2 + 0.006, 0, false, false);
  box(pivot, glassW + 0.026, 0.012, 0.052, fr, glassCx, glassCy - glassH / 2 - 0.006, 0, false, false);
  box(pivot, 0.012, glassH + 0.026, 0.052, fr, glassCx - glassW / 2 - 0.006, glassCy, 0, false, false);
  box(pivot, 0.012, glassH + 0.026, 0.052, fr, glassCx + glassW / 2 + 0.006, glassCy, 0, false, false);

  /* 손잡이 — 경첩 반대쪽 */
  const hx = hinge > 0 ? x0 + 0.085 : x0 + leafW - 0.085;
  box(pivot, 0.030, 0.20, 0.008, met, hx, 1.00, 0.030, false, false);
  box(pivot, 0.11, 0.017, 0.020, met, hx + hinge * -0.04, 1.03, 0.044, false, false);

  /* 경첩 */
  [0.34, 1.0, 1.60].forEach(y => box(pivot, 0.018, 0.10, 0.022, met, hinge * 0.002, y, -0.026, false, false));

  /* 닫힌 상태에서 유리로 새어 나오는 온기 */
  const spill = new THREE.Mesh(new THREE.PlaneGeometry(glassW - 0.02, glassH - 0.02), new THREE.MeshBasicMaterial({
    color: 0xFFCF9A, transparent: true, opacity: 0.5, blending: THREE.AdditiveBlending, depthWrite: false
  }));
  spill.position.set(glassCx, glassCy, -0.01);
  pivot.add(spill);

  /* 문틀 · 문선도 워크인 때 함께 걷힐 수 있게 재질을 모아 둡니다 */
  const frameMats = [white, gasket, fr, met];
  frameMats.forEach(m => { m.transparent = true; m.opacity = 1; });
  unit.userData.frameMats = frameMats;
  unit.userData.spill = spill;
  unit.userData.leafMat = leafMat;
  unit.userData.pivot = pivot;
  return unit;
}

/* ---- 악기 · 소품 ---- */
function micStand(parent, x, z, mouthY, aimY){
  const M = { metal: metalMat(true), dark: std({ color: 0x26292C, roughness: 0.6 }) };
  const grp = new THREE.Group();
  grp.position.set(x, 0, z);
  grp.rotation.y = aimY || 0;
  parent.add(grp);
  for (let i = 0; i < 3; i++){
    const leg = box(grp, 0.026, 0.018, 0.34, M.metal, 0, 0.02, 0);
    leg.rotation.y = (i / 3) * Math.PI * 2;
    leg.rotation.x = 0.30;
    leg.position.set(Math.sin((i / 3) * Math.PI * 2) * 0.14, 0.05, Math.cos((i / 3) * Math.PI * 2) * 0.14);
  }
  cyl(grp, 0.042, 0.052, 0.05, M.metal, 0, 0.065, 0);
  const poleH = Math.max(0.8, mouthY - 0.18);
  cyl(grp, 0.012, 0.012, poleH, M.metal, 0, 0.09 + poleH / 2, 0);
  const boom = new THREE.Group();
  boom.position.set(0, 0.09 + poleH, 0);
  grp.add(boom);
  const arm = cyl(boom, 0.008, 0.008, 0.32, M.metal, 0, 0.02, -0.16);
  arm.rotation.x = Math.PI / 2;
  const mic = mesh(boom, new THREE.CapsuleGeometry(0.018, 0.07, 6, 14), M.dark, 0, 0.02, -0.33);
  mic.rotation.x = Math.PI / 2;
  mesh(boom, new THREE.SphereGeometry(0.022, 14, 12), metalMat(), 0, 0.02, -0.368);
  const ring = mesh(boom, new THREE.TorusGeometry(0.058, 0.005, 8, 24), M.dark, 0, 0.02, -0.43);
  const pf = new THREE.Mesh(new THREE.CircleGeometry(0.056, 24), new THREE.MeshStandardMaterial({
    color: 0x20232A, roughness: 0.9, transparent: true, opacity: 0.55, side: THREE.DoubleSide
  }));
  pf.position.set(0, 0.02, -0.438);
  boom.add(pf);
  return grp;
}

function musicStand(parent, x, z, h){
  const M = { metal: metalMat(true), paper: std({ color: 0xF4F0E7, roughness: 0.92 }), sheet: std({ color: 0x3B3B38, roughness: 0.86 }) };
  const grp = new THREE.Group();
  grp.position.set(x, 0, z);
  grp.rotation.y = 0.24;
  parent.add(grp);
  for (let i = 0; i < 3; i++){
    const a = (i / 3) * Math.PI * 2;
    const leg = box(grp, 0.02, 0.016, 0.24, M.metal, Math.sin(a) * 0.10, 0.03, Math.cos(a) * 0.10);
    leg.rotation.y = a; leg.rotation.x = 0.34;
  }
  cyl(grp, 0.010, 0.010, h, M.metal, 0, h / 2 + 0.03, 0);
  const desk = new THREE.Group();
  desk.position.set(0, h + 0.04, 0);
  desk.rotation.x = -0.32;
  grp.add(desk);
  box(desk, 0.36, 0.25, 0.010, M.sheet, 0, 0.0, 0);
  box(desk, 0.29, 0.19, 0.004, M.paper, 0, 0.008, 0.008);
  box(desk, 0.36, 0.010, 0.024, M.metal, 0, -0.09, 0.010);
  return grp;
}

function uprightPiano(parent, backZ, W){
  const M = {
    body: std({ color: 0x241F1B, roughness: 0.33, metalness: 0.08 }),
    lid: std({ color: 0x2E2823, roughness: 0.3 }),
    trim: std({ color: PAL.ivory, roughness: 0.65 }),
    brass: new THREE.MeshStandardMaterial({ color: new THREE.Color(PAL.brass), roughness: 0.3, metalness: 0.95 }),
    cushion: std({ color: PAL.wine, roughness: 0.88 }),
    wood: std({ color: 0x3A342E, roughness: 0.5 })
  };
  const grp = new THREE.Group();
  parent.add(grp);
  const cz = 0.31, fz = 0.72;
  box(grp, 1.50, 1.19, 0.62, M.body, 0, 0.605, backZ + cz);
  box(grp, 1.53, 0.035, 0.645, M.lid, 0, 1.21, backZ + cz - 0.004);
  box(grp, 1.505, 0.02, 0.625, M.trim, 0, 1.155, backZ + cz);
  box(grp, 1.44, 0.085, 0.205, M.body, 0, 0.700, backZ + fz);
  const keys = new THREE.Mesh(new THREE.PlaneGeometry(1.34, 0.17), new THREE.MeshStandardMaterial({ map: keysTex(), roughness: 0.6 }));
  keys.rotation.x = -Math.PI / 2;
  keys.position.set(0, 0.7445, backZ + fz + 0.025);
  grp.add(keys);
  box(grp, 1.44, 0.15, 0.045, M.lid, 0, 0.815, backZ + fz - 0.085);
  const sheet = box(grp, 0.92, 0.022, 0.30, M.wood, 0, 1.0, backZ + fz - 0.085);
  sheet.rotation.x = -0.2;
  [-1, 1].forEach(s => box(grp, 0.062, 0.34, 0.062, M.body, s * 0.67, 0.17, backZ + fz - 0.12));
  box(grp, 1.40, 0.06, 0.07, M.body, 0, 0.075, backZ + fz - 0.12);
  [-0.10, 0, 0.10].forEach(dx => box(grp, 0.035, 0.012, 0.16, M.brass, dx, 0.145, backZ + fz - 0.06));
  /* 의자 */
  const bz = backZ + 0.62 + 0.50;
  box(grp, 0.44, 0.075, 0.33, M.cushion, 0, 0.425, bz);
  box(grp, 0.40, 0.035, 0.30, M.wood, 0, 0.385, bz);
  [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(([sx, sZ]) => box(grp, 0.032, 0.375, 0.032, M.wood, sx * 0.17, 0.19, bz + sZ * 0.125));
  return { bench: { x: 0, z: bz } };
}

function midiDesk(parent, backZ){
  const M = {
    top: std({ color: 0xC9B393, roughness: 0.62 }),
    leg: std({ color: 0x2E3134, roughness: 0.62, metalness: 0.1 }),
    gear: std({ color: 0x2B2E32, roughness: 0.52, metalness: 0.15 }),
    cone: std({ color: 0xD8D2C4, roughness: 0.8 }),
    chair: std({ color: PAL.ink, roughness: 0.9 }),
    seat: std({ color: PAL.wine, roughness: 0.86 }),
    metal: metalMat(true)
  };
  const grp = new THREE.Group();
  parent.add(grp);
  const dz = 0.35;
  box(grp, 1.40, 0.04, 0.70, M.top, 0, 0.75, backZ + dz);
  [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(([sx, sZ]) => box(grp, 0.05, 0.73, 0.05, M.leg, sx * 0.65, 0.365, backZ + dz + sZ * 0.30));
  [-1, 1].forEach(s => {
    box(grp, 0.17, 0.25, 0.19, M.gear, s * 0.54, 0.895, backZ + dz - 0.14);
    const c = cyl(grp, 0.045, 0.045, 0.012, M.cone, s * 0.54, 0.845, backZ + dz - 0.045);
    c.rotation.x = Math.PI / 2;
    const tw = cyl(grp, 0.018, 0.018, 0.012, M.cone, s * 0.54, 0.955, backZ + dz - 0.045);
    tw.rotation.x = Math.PI / 2;
  });
  const screen = box(grp, 0.56, 0.34, 0.028, M.gear, 0, 1.16, backZ + dz - 0.20);
  screen.rotation.x = -0.10;
  const face = new THREE.Mesh(new THREE.PlaneGeometry(0.525, 0.305), new THREE.MeshStandardMaterial({
    map: screenTex(), roughness: 0.4, emissive: new THREE.Color('#2A2E33'), emissiveIntensity: 0.9, emissiveMap: screenTex()
  }));
  face.position.set(0, 1.16, backZ + dz - 0.184);
  face.rotation.x = -0.10;
  grp.add(face);
  box(grp, 0.06, 0.30, 0.045, M.gear, 0, 0.92, backZ + dz - 0.24);
  box(grp, 0.46, 0.035, 0.17, M.gear, -0.30, 0.787, backZ + dz + 0.20);
  const mk = new THREE.Mesh(new THREE.PlaneGeometry(0.43, 0.135), new THREE.MeshStandardMaterial({ map: keysTex(), roughness: 0.6 }));
  mk.rotation.x = -Math.PI / 2;
  mk.position.set(-0.30, 0.806, backZ + dz + 0.20);
  grp.add(mk);
  box(grp, 0.10, 0.02, 0.14, M.gear, 0.28, 0.78, backZ + dz + 0.20);
  /* 의자 */
  const cz = backZ + 0.70 + 0.36;
  box(grp, 0.46, 0.06, 0.44, M.seat, 0, 0.45, cz);
  const back = box(grp, 0.42, 0.32, 0.06, M.chair, 0, 0.63, cz + 0.20);
  back.rotation.x = 0.10;
  cyl(grp, 0.032, 0.032, 0.42, M.metal, 0, 0.23, cz);
  box(grp, 0.42, 0.03, 0.06, M.metal, 0, 0.03, cz);
  return { seat: { x: 0, z: cz } };
}

function stool(parent, x, z){
  const g = new THREE.Group();
  g.position.set(x, 0, z);
  parent.add(g);
  cyl(g, 0.185, 0.185, 0.06, std({ color: PAL.wine, roughness: 0.88 }), 0, 0.64, 0);
  cyl(g, 0.19, 0.19, 0.02, std({ color: PAL.ink, roughness: 0.9 }), 0, 0.605, 0);
  cyl(g, 0.026, 0.026, 0.62, metalMat(true), 0, 0.32, 0);
  for (let i = 0; i < 3; i++){
    const a = (i / 3) * Math.PI * 2;
    const leg = box(g, 0.02, 0.016, 0.26, metalMat(true), Math.sin(a) * 0.10, 0.03, Math.cos(a) * 0.10);
    leg.rotation.y = a; leg.rotation.x = 0.26;
  }
  return g;
}

/* ---- BEO 캐릭터 (둥근 비율 · 스튜디오 헤드폰 · 버건디 스웨트셔츠) ---- */
function buildCharacter(){
  const M = {
    skin:  std({ color: '#F0C9A8', roughness: 0.74 }),
    skinDk: std({ color: '#E3AE8C', roughness: 0.6 }),
    blush: std({ color: '#E79C93', roughness: 0.85 }),
    top:   std({ color: PAL.wine, roughness: 0.94 }),
    topDk: std({ color: PAL.wineDk, roughness: 0.94 }),
    pants: std({ color: '#3C3F45', roughness: 0.94 }),
    shoe:  std({ color: PAL.ivory, roughness: 0.6 }),
    sole:  std({ color: '#D9D2C3', roughness: 0.8 }),
    hair:  std({ color: '#2A221D', roughness: 0.8, side: THREE.DoubleSide }),
    cup:   std({ color: '#26292D', roughness: 0.42, metalness: 0.18 }),
    pad:   std({ color: PAL.wine, roughness: 0.8 }),
    band:  std({ color: PAL.ivory, roughness: 0.5 }),
    eye:   std({ color: '#17130F', roughness: 0.22 }),
    mouth: std({ color: '#A65B52', roughness: 0.5 })
  };
  const eyeHi = new THREE.MeshBasicMaterial({ color: 0xFFFFFF });

  const root = new THREE.Group();
  root.name = 'beo-character';
  const body = new THREE.Group();
  body.position.y = 0.95;
  root.add(body);

  blob(body, 0.118, M.pants, 0, -0.018, 0, 1.06, 0.74, 0.86, 26);

  const torso = lathe(body, [
    [0.018, 0.004], [0.104, 0.008], [0.126, 0.030], [0.130, 0.062],
    [0.129, 0.100], [0.127, 0.140], [0.127, 0.180], [0.130, 0.220],
    [0.135, 0.258], [0.140, 0.294], [0.142, 0.326], [0.138, 0.356],
    [0.128, 0.384], [0.110, 0.406], [0.082, 0.424], [0.046, 0.436], [0.018, 0.442]
  ], M.top, 40);
  torso.scale.set(1.18, 1, 0.82);

  const collar = new THREE.Mesh(new THREE.TorusGeometry(0.046, 0.012, 10, 28), M.topDk);
  collar.rotation.x = Math.PI / 2;
  collar.position.set(0, 0.436, 0);
  collar.castShadow = true;
  body.add(collar);

  /* 가슴 BEO 로고 — 원거리에서 글자가 겹쳐 보여 생략하고, 톤만 살짝 나눔 */
  const chest = new THREE.Group();
  chest.scale.set(1.18, 1, 0.82);
  body.add(chest);

  cyl(body, 0.042, 0.048, 0.086, M.skin, 0, 0.474, 0.004, 20);

  const head = new THREE.Group();
  head.position.set(0, 0.482, 0);
  head.scale.setScalar(1.09);
  body.add(head);
  blob(head, 0.134, M.skin, 0, 0.146, 0, 0.94, 1.04, 0.96, 36);
  blob(head, 0.098, M.skin, 0, 0.080, 0.028, 1.04, 0.86, 0.96, 26);
  [-1, 1].forEach(s => {
    const ear = blob(head, 0.022, M.skin, s * 0.125, 0.146, -0.004, 0.46, 1.0, 0.92, 18);
    ear.rotation.z = -s * 0.10;
  });
  [-1, 1].forEach(s => {
    blob(head, 0.0175, M.eye, s * 0.043, 0.146, 0.1255, 1.0, 1.2, 0.66, 20);
    const hi = blob(head, 0.0052, eyeHi, s * 0.0475, 0.1535, 0.1365, 1, 1, 1, 12);
    hi.castShadow = false;
    const bl = blob(head, 0.019, M.blush, s * 0.074, 0.098, 0.1205, 1.10, 0.62, 0.24, 18);
    bl.material = bl.material.clone();
    bl.material.color = new THREE.Color('#E27C6E');
    bl.material.transparent = true; bl.material.opacity = 0.38;
    bl.castShadow = false;
  });
  blob(head, 0.0118, M.skinDk, 0, 0.112, 0.1345, 1.0, 0.82, 0.80, 18);
  const smile = mesh(head, new THREE.TorusGeometry(0.0185, 0.0038, 8, 20, Math.PI * 0.80), M.mouth, 0, 0.082, 0.1255);
  smile.rotation.z = Math.PI + (Math.PI - Math.PI * 0.80) / 2;

  /* 헤어 */
  const FR = Math.PI * 0.5;
  shell(head, 0.136, M.hair, { ts: 0, tl: Math.PI * 0.28, pos: [0, 0.146, -0.004], scale: [0.96, 1.05, 0.98] });
  shell(head, 0.136, M.hair, { ps: Math.PI, pl: Math.PI, ts: Math.PI * 0.14, tl: Math.PI * 0.72, pos: [0, 0.146, -0.010], scale: [0.98, 1.04, 1.01] });
  const fringe = shell(head, 0.137, M.hair, {
    ps: FR - Math.PI * 0.80, pl: Math.PI * 1.60, ts: Math.PI * 0.255, tl: Math.PI * 0.20,
    pos: [0, 0.146, -0.004], scale: [0.97, 1.05, 0.98]
  });
  fringe.rotation.z = 0.07; fringe.rotation.x = -0.03;
  [-1, 1].forEach(s => shell(head, 0.137, M.hair, {
    ps: s < 0 ? Math.PI * 0.86 : Math.PI * 1.10, pl: Math.PI * 0.20,
    ts: Math.PI * 0.16, tl: Math.PI * 0.40,
    pos: [0, 0.144, -0.004], scale: [0.97, 1.04, 0.98]
  }));

  /* 헤드폰 */
  const band = new THREE.Mesh(new THREE.TorusGeometry(0.152, 0.0145, 12, 36, Math.PI), M.band);
  band.position.set(0, 0.146, -0.004);
  band.scale.set(1, 1, 1.20);
  band.castShadow = true;
  head.add(band);
  [-1, 1].forEach(s => {
    box(head, 0.016, 0.046, 0.018, M.band, s * 0.143, 0.130, -0.004);
    const cup = cyl(head, 0.054, 0.054, 0.034, M.cup, s * 0.136, 0.146, -0.004, 26);
    cup.rotation.z = Math.PI / 2;
    const pad = cyl(head, 0.047, 0.047, 0.022, M.pad, s * 0.118, 0.146, -0.004, 26);
    pad.rotation.z = Math.PI / 2;
    const dot = cyl(head, 0.013, 0.013, 0.005, std({ color: PAL.ivory, roughness: 0.45 }), s * 0.155, 0.146, -0.004, 16);
    dot.rotation.z = Math.PI / 2;
  });

  /* 팔 */
  const arms = {};
  [-1, 1].forEach(s => {
    const side = s < 0 ? 'L' : 'R';
    const sh = new THREE.Group();
    sh.position.set(s * 0.156, 0.352, 0);
    body.add(sh);
    blob(sh, 0.058, M.top, 0, 0.004, 0);
    mesh(sh, new THREE.CapsuleGeometry(0.054, 0.180, 6, 20), M.top, 0, -0.148, 0);
    const el = new THREE.Group();
    el.position.set(0, -0.288, 0);
    sh.add(el);
    blob(el, 0.053, M.top, 0, 0, 0);
    mesh(el, new THREE.CapsuleGeometry(0.047, 0.166, 6, 20), M.top, 0, -0.126, 0);
    cyl(el, 0.050, 0.047, 0.028, M.topDk, 0, -0.232, 0, 18);
    blob(el, 0.046, M.skin, 0, -0.272, 0.008, 0.94, 1.02, 0.84, 20);
    blob(el, 0.015, M.skin, -s * 0.026, -0.264, 0.020, 1.0, 0.92, 0.92, 12);
    arms[side] = { sh, el };
  });

  /* 다리 */
  const legs = {};
  [-1, 1].forEach(s => {
    const side = s < 0 ? 'L' : 'R';
    const hip = new THREE.Group();
    hip.position.set(s * 0.078, -0.006, 0);
    body.add(hip);
    blob(hip, 0.074, M.pants, 0, -0.006, 0);
    mesh(hip, new THREE.CapsuleGeometry(0.070, 0.306, 6, 20), M.pants, 0, -0.230, 0);
    const kn = new THREE.Group();
    kn.position.set(0, -0.46, 0);
    hip.add(kn);
    blob(kn, 0.068, M.pants, 0, 0, 0);
    mesh(kn, new THREE.CapsuleGeometry(0.060, 0.310, 6, 20), M.pants, 0, -0.222, 0);
    cyl(kn, 0.058, 0.055, 0.036, M.pants, 0, -0.416, 0, 18);
    const shoe = new THREE.Group();
    kn.add(shoe);
    blob(shoe, 0.062, M.shoe, 0, -0.402, 0.012, 0.88, 0.62, 1.04, 18);
    blob(shoe, 0.062, M.shoe, 0, -0.428, 0.042, 0.82, 0.60, 1.48, 20);
    blob(shoe, 0.050, M.shoe, 0, -0.430, 0.112, 0.88, 0.50, 0.64, 18);
    blob(shoe, 0.062, M.sole, 0, -0.458, 0.048, 0.86, 0.30, 1.80, 22);
    legs[side] = { hip, kn };
  });

  root.userData.j = {
    root, body, head,
    shL: arms.L.sh, elL: arms.L.el, shR: arms.R.sh, elR: arms.R.el,
    hipL: legs.L.hip, knL: legs.L.kn, hipR: legs.R.hip, knR: legs.R.kn
  };
  root.traverse(o => { if (o.isMesh && o.material !== eyeHi){ o.castShadow = true; o.receiveShadow = true; } });
  return root;
}

/* 포즈 — 서서 노래 / 피아노 옆에 서기 / 의자에 앉기 / 손 흔들기 */
function poseCharacter(ch, pose){
  const j = ch.userData.j;
  if (!j) return;
  const set = (o, x = 0, y = 0, z = 0) => { if (o) o.rotation.set(x, y, z); };
  switch (pose){
    case 'sing':
      set(j.head, -0.10, 0.16, 0.05);
      set(j.shL, -0.34, 0, 0.12);
      set(j.elL, -0.62, 0, 0);
      set(j.shR, -1.02, 0, -0.22);
      set(j.elR, -1.62, 0, 0);
      j.body.rotation.y = 0.06;
      break;
    case 'pianoSide':
      set(j.head, -0.02, -0.34, 0.03);
      set(j.shR, -0.55, 0, -0.28);
      set(j.elR, -0.62, 0, 0);
      set(j.shL, -0.10, 0, 0.08);
      set(j.elL, -0.28, 0, 0);
      break;
    case 'seated':
      j.body.position.y = 0.60;
      set(j.hipL, -1.46, 0, 0.04);
      set(j.hipR, -1.46, 0, -0.04);
      set(j.knL, 1.40, 0, 0);
      set(j.knR, 1.40, 0, 0);
      set(j.shL, -0.92, 0, 0.10);
      set(j.elL, -0.52, 0, 0);
      set(j.shR, -0.92, 0, -0.10);
      set(j.elR, -0.52, 0, 0);
      set(j.head, -0.04, 0, 0);
      break;
    case 'wave':
      set(j.shR, -0.18, 0, 2.28);
      set(j.elR, 0, 0, 0.42);
      set(j.shL, -0.22, 0, -0.16);
      set(j.elL, -0.50, 0, 0);
      set(j.head, -0.04, 0.06, -0.06);
      break;
  }
}

/* ---- 명판 ---- */
function makePlaque(parent, b, x, z){
  const t = plaqueTex(b.idx, b.name, b.size);
  const mat = new THREE.MeshBasicMaterial({ map: t, transparent: true, depthWrite: false });
  const matSide = new THREE.MeshBasicMaterial({ map: t, transparent: true, depthWrite: false, opacity: 0.35 });
  const plate = new THREE.Mesh(new THREE.PlaneGeometry(0.52, 0.163), mat);
  plate.position.set(x, 0.86, z);
  plate.rotation.y = -0.14;
  parent.add(plate);
  const stand = std({ color: 0x1B1E22, roughness: 0.6, metalness: 0.4 });
  box(parent, 0.012, 0.86, 0.012, stand, x - 0.20, 0.43, z - 0.01, true, false);
  box(parent, 0.22, 0.012, 0.14, stand, x - 0.20, 0.006, z - 0.01, false, true);
  return { plate, mat, matSide };
}

/* ---- 부스 한 채 ---- */
function buildBooth(b, x){
  const g = new THREE.Group();
  g.position.set(x, 0, 0);
  g.name = 'booth-' + b.key;
  scene.add(g);

  const W = b.w, D = b.d;
  const Wi = W - WALL_T * 2, Di = D - WALL_T * 2;
  const frontZ = D / 2 - WALL_T / 2;
  const backZ = -D / 2 + WALL_T / 2;

  /* ---- 단(플린스) ---- */
  const plinthMat = std({ color: b.hero ? 0x23282D : 0x1A1D21, roughness: 0.72, metalness: 0.18 });
  box(g, W + 0.18, 0.12, D + 0.18, plinthMat, 0, -0.06, 0, false, true);
  /* 단 앞모서리 라인 조명 */
  const edgeLight = new THREE.Mesh(new THREE.PlaneGeometry(W + 0.16, 0.012), new THREE.MeshBasicMaterial({
    color: 0xFFD8A6, transparent: true, opacity: 0.55, blending: THREE.AdditiveBlending, depthWrite: false
  }));
  edgeLight.rotation.x = -Math.PI / 2;
  edgeLight.position.set(0, 0.0015, (D + 0.18) / 2 - 0.02);
  g.add(edgeLight);

  /* ---- 갤러리 스포트라이트 — 부스를 어둠에서 떼어 놓습니다 ---- */
  const topLight = new THREE.SpotLight(0xFFE2BC, 70, 11, 0.60, 1.0, 1.15);
  topLight.position.set(0, 3.6, 1.5);
  topLight.target.position.set(0, 0, 0.1);
  g.add(topLight); g.add(topLight.target);

  /* ---- 외벽 ---- */
  const artMat = feltMat(b.art);
  const ext = new THREE.Group();
  g.add(ext);

  /* 좌·우 벽 */
  box(ext, WALL_T, H_OUT, D - WALL_T * 2, artMat, -(W / 2 - WALL_T / 2), H_OUT / 2, 0);
  box(ext, WALL_T, H_OUT, D - WALL_T * 2, artMat, (W / 2 - WALL_T / 2), H_OUT / 2, 0);
  /* 뒷벽 */
  box(ext, W, H_OUT, WALL_T, artMat, 0, H_OUT / 2, backZ);

  /* 앞벽(문 개구부) — 워크인 때 흐려지는 판. 문은 부스마다 좌·중·우로 조금씩 다릅니다. */
  const front = new THREE.Group();
  g.add(front);
  const dx = clamp(b.doorX || 0, -(W / 2 - DOOR_W / 2 - 0.18), (W / 2 - DOOR_W / 2 - 0.18));
  const xL = -W / 2, xR = W / 2;
  const pierL = (dx - DOOR_W / 2) - xL;
  const pierR = xR - (dx + DOOR_W / 2);
  const frontMat = feltMat(b.art);
  const fL = box(front, pierL, OPEN_H, WALL_T, frontMat, xL + pierL / 2, OPEN_H / 2, frontZ);
  const fR = box(front, pierR, OPEN_H, WALL_T, frontMat, dx + DOOR_W / 2 + pierR / 2, OPEN_H / 2, frontZ);
  const fT = box(front, W, H_OUT - OPEN_H, WALL_T, frontMat, 0, OPEN_H + (H_OUT - OPEN_H) / 2, frontZ);
  const frontParts = [fL, fR, fT];
  frontParts.forEach(m => { m.material = m.material.clone(); m.material.transparent = true; m.material.opacity = 1; });

  /* 모서리 · 상단 캡 */
  const trimMat = metalMat(true);
  [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(([sx, sz]) => {
    box(ext, 0.026, H_OUT, 0.026, trimMat, sx * (W / 2 - 0.012), H_OUT / 2, sz * (D / 2 - 0.012), true, false);
  });
  box(ext, W + 0.012, 0.035, D + 0.012, trimMat, 0, H_OUT - 0.017, 0, true, false);
  /* 걸레받이 */
  box(ext, W + 0.01, 0.05, D + 0.01, trimMat, 0, 0.025, 0, true, false);

  /* 패널 이음선 */
  const seamMat = std({ color: 0x0D0F11, roughness: 0.95 });
  [-1, 1].forEach(s => {
    for (let i = 1; i <= 2; i++){
      const z = -D / 2 + (D / 3) * i;
      box(ext, 0.008, H_OUT - 0.1, 0.008, seamMat, s * (W / 2 + 0.001), H_OUT / 2, z, false, false);
    }
  });
  for (let i = 1; i <= 3; i++){
    const xx = -W / 2 + (W / 4) * i;
    box(ext, 0.008, H_OUT - 0.1, 0.008, seamMat, xx, H_OUT / 2, -D / 2 - 0.001, false, false);
  }

  /* 앞면 세로 리브 — 펠트 앞면이 밋밋한 판으로 보이지 않게 */
  const grooveMat = std({ color: 0x101215, roughness: 0.95 });
  const addGrooves = (xStart, width) => {
    const n = Math.max(1, Math.round(width / 0.30));
    for (let i = 1; i < n; i++){
      box(front, 0.007, OPEN_H - 0.06, 0.006, grooveMat, xStart + (width / n) * i, (OPEN_H - 0.06) / 2, D / 2 + 0.001, false, false);
    }
  };
  addGrooves(xL, pierL);
  addGrooves(dx + DOOR_W / 2, pierR);

  /* 도어 번호판 — 문 옆 작은 메탈 명판 */
  const numTex = (() => {
    const c = cv2d(256, 96), gg = c.getContext('2d');
    gg.fillStyle = '#C9A45A'; gg.fillRect(0, 0, 256, 96);
    gg.fillStyle = '#2A2320';
    gg.font = '800 54px Pretendard, system-ui, sans-serif';
    gg.textAlign = 'center'; gg.textBaseline = 'middle';
    gg.fillText(b.idx, 128, 52);
    const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = maxAniso;
    return t;
  })();
  const numPlate = new THREE.Mesh(new THREE.PlaneGeometry(0.075, 0.028), new THREE.MeshStandardMaterial({
    map: numTex, roughness: 0.35, metalness: 0.6
  }));
  const numSide = pierR > 0.13 ? 1 : -1;
  numPlate.position.set(dx + numSide * (DOOR_W / 2 + 0.085), 1.52, D / 2 + 0.004);
  front.add(numPlate);

  /* BEO 배지 — 앞벽과 함께 사라지도록 앞벽 그룹에 */
  const badge = new THREE.Mesh(new THREE.PlaneGeometry(0.20, 0.087), new THREE.MeshBasicMaterial({
    map: logoTex(), transparent: true, color: 0xE9E3D6, opacity: 0.75, depthWrite: false
  }));
  badge.position.set(dx + DOOR_W / 2 + Math.max(0.12, pierR * 0.5), 1.44, D / 2 + 0.004);
  front.add(badge);

  /* ---- 문 ---- */
  const door = buildDoor(g, DOOR_W, b.hinge);
  door.position.set(dx, 0, D / 2);

  /* ---- 닫힌 문 너머의 온기 — 안이 보이지 않는 전체 보기에서도 불이 켜진 느낌 ---- */
  const doorGlow = new THREE.Mesh(new THREE.PlaneGeometry(DOOR_W - 0.04, OPEN_H - 0.12), new THREE.MeshBasicMaterial({
    map: GLOW, color: 0xFFC98C, transparent: true, opacity: 0.5, blending: THREE.AdditiveBlending, depthWrite: false
  }));
  doorGlow.position.set(dx, OPEN_H / 2, D / 2 - WALL_T - 0.02);
  g.add(doorGlow);

  /* ---- 안쪽 ---- */
  const inner = new THREE.Group();
  g.add(inner);
  inner.visible = false;

  const floorT = woodTex(b.floor, '#8E7048', 5);
  const fl = new THREE.Mesh(new THREE.PlaneGeometry(Wi, Di), new THREE.MeshStandardMaterial({
    map: floorT, roughness: 0.72, metalness: 0.02, envMapIntensity: 0.12
  }));
  fl.rotation.x = -Math.PI / 2;
  fl.position.y = 0.012;
  fl.receiveShadow = true;
  inner.add(fl);

  /* 천장 */
  const ceilMat = std({ color: 0xF0ECE2, roughness: 0.9 });
  box(inner, Wi, 0.05, Di, ceilMat, 0, H_IN, 0, false, false);

  /* 천장 매립등 */
  const warm = new THREE.MeshBasicMaterial({ color: 0xFFF0D4 });
  const lamp = new THREE.Mesh(new THREE.CircleGeometry(0.085, 24), warm);
  lamp.rotation.x = Math.PI / 2;
  lamp.position.set(0, H_IN - 0.03, 0.05);
  inner.add(lamp);
  const lampRing = new THREE.Mesh(new THREE.TorusGeometry(0.10, 0.008, 8, 26), std({ color: 0xE6E1D5, roughness: 0.5 }));
  lampRing.rotation.x = Math.PI / 2;
  lampRing.position.copy(lamp.position);
  inner.add(lampRing);

  /* 뒷벽 라인타공 — 커스텀 부스는 색상 벽을 따로 세우므로 생략 */
  if (b.setup !== 'custom'){
    const slatBase = std({ color: 0x2A2621, roughness: 0.9 });
    box(inner, Wi - 0.02, H_IN - 0.06, 0.03, slatBase, 0, (H_IN - 0.06) / 2 + 0.02, -Di / 2 + 0.015, false, false);
    const ribMat = std({ color: 0xffffff, map: woodTex(b.slat, '#6B4B2E', 3, true), roughness: 0.66, metalness: 0.05 });
    const ribs = Math.max(9, Math.round((Wi - 0.06) / 0.076));
    const ribW = (Wi - 0.06) / ribs * 0.68;
    for (let i = 0; i < ribs; i++){
      const rx = -(Wi - 0.06) / 2 + (i + 0.5) * ((Wi - 0.06) / ribs);
      box(inner, ribW, H_IN - 0.12, 0.024, ribMat, rx, (H_IN - 0.12) / 2 + 0.03, -Di / 2 + 0.052, false, false);
    }
  }

  /* 옆벽 · 앞벽 안쪽 마감(펠트) */
  const inMat = feltMat(b.art);
  box(inner, 0.02, H_IN - 0.04, Di, inMat, -(Wi / 2 - 0.01), (H_IN - 0.04) / 2, 0, false, false);
  box(inner, 0.02, H_IN - 0.04, Di, inMat, (Wi / 2 - 0.01), (H_IN - 0.04) / 2, 0, false, false);

  /* 벽 글로우(간접 조명) */
  const glowPlane = new THREE.Mesh(new THREE.PlaneGeometry(Wi * 0.92, 0.55), new THREE.MeshBasicMaterial({
    map: GLOW, color: 0xFFD9A8, transparent: true, opacity: 0.26, blending: THREE.AdditiveBlending, depthWrite: false
  }));
  glowPlane.position.set(0, H_IN - 0.34, -Di / 2 + 0.075);
  inner.add(glowPlane);

  /* 내부 조명 */
  const spot = new THREE.SpotLight(0xFFD9AE, 0, 5.0, 1.05, 0.95, 1.15);
  spot.position.set(0, H_IN - 0.06, 0.1);
  spot.target.position.set(0, 0, -0.12);
  inner.add(spot); inner.add(spot.target);
  const fill = new THREE.PointLight(0xFFD2A4, 0, 3.0, 1.5);
  fill.position.set(0, 1.42, 0.25);
  inner.add(fill);
  const bounce = new THREE.PointLight(0xFFB87E, 0, 2.4, 1.8);
  bounce.position.set(0, 0.35, -0.3);
  inner.add(bounce);

  /* 세팅별 악기 · 캐릭터 */
  const rig = { spot, fill, bounce, glowPlane, char: null, own: [] };
  const char = buildCharacter();
  char.scale.setScalar(b.key === 'custom' ? 0.94 : 0.92);
  inner.add(char);
  rig.char = char;

  if (b.setup === 'vocal'){
    char.position.set(-0.10, 0, 0.12);
    char.rotation.y = -0.30;
    poseCharacter(char, 'sing');
    micStand(inner, 0.30, 0.32, 1.34, 0.34);
    musicStand(inner, -0.44, 0.18, 0.96);
  } else if (b.setup === 'piano'){
    uprightPiano(inner, -Di / 2 + 0.03, Wi);
    char.position.set(0.56, 0, 0.14);
    char.rotation.y = -0.28;
    poseCharacter(char, 'pianoSide');
    micStand(inner, -0.52, 0.28, 1.30, 0.22);
  } else if (b.setup === 'midi'){
    midiDesk(inner, -Di / 2 + 0.03);
    char.position.set(0.52, 0, 0.26);
    char.rotation.y = -0.34;
    poseCharacter(char, 'pianoSide');
    /* 스탠드 마이크 하나 — 보컬 트랙용 */
    micStand(inner, -0.58, 0.30, 1.34, 0.30);
  } else {
    /* 커스텀 — 다섯 색 아트보드 벽과 떠 있는 윤곽선 */
    char.position.set(0, 0, 0.46);
    poseCharacter(char, 'wave');
    const swW = (Wi - 0.10) / ARTBOARD.length;
    const swH = 1.30, swY = 1.02;
    const wallG = new THREE.Group();
    inner.add(wallG);
    ARTBOARD.forEach((hex, i) => {
      const px = -(Wi - 0.10) / 2 + swW * (i + 0.5);
      box(wallG, swW - 0.002, swH, 0.03, feltMat(hex), px, swY, -Di / 2 + 0.045, false, false);
    });
    const frameM = metalMat(true);
    box(wallG, Wi - 0.08, 0.018, 0.06, frameM, 0, swY + swH / 2 + 0.012, -Di / 2 + 0.045, false, false);
    box(wallG, Wi - 0.08, 0.018, 0.06, frameM, 0, swY - swH / 2 - 0.012, -Di / 2 + 0.045, false, false);
    for (let i = 1; i < ARTBOARD.length; i++){
      box(wallG, 0.004, swH, 0.045, frameM, -(Wi - 0.10) / 2 + swW * i, swY, -Di / 2 + 0.045, false, false);
    }
    /* 벽을 비추는 라인 */
    const wash = new THREE.Mesh(new THREE.PlaneGeometry(Wi - 0.12, 0.32), new THREE.MeshBasicMaterial({
      map: GLOW, color: 0xFFD3A0, transparent: true, opacity: 0.5, blending: THREE.AdditiveBlending, depthWrite: false
    }));
    wash.position.set(0, swY + swH / 2 + 0.22, -Di / 2 + 0.10);
    wash.material.opacity = 0.30;
    inner.add(wash);
    /* 바닥 링 */
    const ring = new THREE.Mesh(new THREE.RingGeometry(0.40, 0.425, 64), new THREE.MeshBasicMaterial({
      color: 0x5FD0B8, transparent: true, opacity: 0.6, side: THREE.DoubleSide
    }));
    ring.rotation.x = -Math.PI / 2;
    ring.position.set(0, 0.022, 0.46);
    inner.add(ring);
    rig.ring = ring;
    /* 떠 있는 윤곽 큐브 — 아직 완성되지 않은 내 부스 */
    const wire = new THREE.LineSegments(
      new THREE.EdgesGeometry(new THREE.BoxGeometry(0.40, 0.40, 0.40)),
      new THREE.LineBasicMaterial({ color: 0x5FD0B8, transparent: true, opacity: 0.75 })
    );
    wire.position.set(0.02, 1.90, 0.46);
    wire.rotation.set(0.42, 0.62, 0.15);
    inner.add(wire);
    rig.wire = wire;
  }

  /* ---- 바닥 라이트 풀(문 밖) ---- */
  const pool = new THREE.Mesh(new THREE.PlaneGeometry(1.9, 1.5), new THREE.MeshBasicMaterial({
    map: GLOW, color: 0xFFC98F, transparent: true, opacity: 0.22, blending: THREE.AdditiveBlending, depthWrite: false
  }));
  pool.rotation.x = -Math.PI / 2;
  pool.position.set(dx, 0.008, D / 2 + 0.52);
  g.add(pool);
  rig.pool = pool;

  /* ---- 바닥에 번지는 불빛(긴 반사) ---- */
  const streakTex = (() => {
    const c = cv2d(64, 256), gg = c.getContext('2d');
    const gd = gg.createLinearGradient(0, 0, 0, 256);
    gd.addColorStop(0, 'rgba(255,205,150,.55)');
    gd.addColorStop(0.35, 'rgba(255,190,130,.18)');
    gd.addColorStop(1, 'rgba(255,180,120,0)');
    gg.fillStyle = gd; gg.fillRect(0, 0, 64, 256);
    const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace;
    return t;
  })();
  const streak = new THREE.Mesh(new THREE.PlaneGeometry(DOOR_W + 0.5, 4.2), new THREE.MeshBasicMaterial({
    map: streakTex, color: 0xFFC894, transparent: true, opacity: 0.5, blending: THREE.AdditiveBlending, depthWrite: false
  }));
  streak.rotation.x = -Math.PI / 2;
  streak.position.set(dx, 0.006, D / 2 + 2.1);
  g.add(streak);
  rig.streak = streak;

  /* ---- 접지 그림자 ---- */
  const ao = new THREE.Mesh(new THREE.PlaneGeometry(W + 0.9, D + 0.9), new THREE.MeshBasicMaterial({
    map: world.aoTex, transparent: true, opacity: 0.75, depthWrite: false
  }));
  ao.rotation.x = -Math.PI / 2;
  ao.position.set(0, 0.002, 0);
  g.add(ao);

  /* ---- 히트박스(클릭) ---- */
  const hit = new THREE.Mesh(new THREE.BoxGeometry(W + 0.34, H_OUT + 0.2, D + 0.9), new THREE.MeshBasicMaterial({ visible: false }));
  hit.position.set(0, (H_OUT + 0.2) / 2, 0.18);
  hit.userData.booth = b;
  g.add(hit);

  /* ---- 명판 ---- */
  const plaque = makePlaque(g, b, W / 2 + 0.30, D / 2 + 0.12);
  /* ---- 히어로(커스텀) 표식 ---- */
  if (b.hero){
    const halo = new THREE.Mesh(new THREE.RingGeometry(0.62, 0.66, 72), new THREE.MeshBasicMaterial({
      color: 0x5FD0B8, transparent: true, opacity: 0.45, side: THREE.DoubleSide
    }));
    halo.rotation.x = -Math.PI / 2;
    halo.position.set(0, 0.006, D / 2 + 1.55);
    g.add(halo);
  }

  return {
    data: b, group: g, front, frontParts, door, doorGlow, inner, rig, hit, plaque,
    W, D, Wi, Di, x, floorMat: frontMat
  };
}

/* ============================ [4] 카메라 · 상태 ========================== */

const view = {
  mode: 'overview',      // overview | booth
  idx: -1,
  p: 0, pTarget: 0,      // 부스 모드 진행도
  orbitAz: 0, orbitEl: 0, orbitAzT: 0, orbitElT: 0,
  hover: -1,
  parallax: { x: 0, y: 0, tx: 0, ty: 0 },
  active: true
};

let booths = [];
const camPos = new THREE.Vector3();
const camTgt = new THREE.Vector3();
const tmpV = new THREE.Vector3();

function layoutBooths(){
  const total = BOOTHS.reduce((a, b) => a + b.w, 0) + GAP * (BOOTHS.length - 1);
  let x = -total / 2;
  booths = BOOTHS.map(b => {
    const bx = x + b.w / 2;
    x += b.w + GAP;
    return buildBooth(b, bx);
  });
  world.totalW = total;
}

function overviewSetup(){
  const a = window.innerWidth / Math.max(1, window.innerHeight);
  if (a < 0.95){
    /* 세로 화면 — 부스 줄이 깊이로 이어지도록 비스듬히 */
    return { pos: new THREE.Vector3(9.2, 2.60, 5.6), tgt: new THREE.Vector3(-2.3, 1.10, -0.5), fov: 58 };
  }
  if (a < 1.25){
    return { pos: new THREE.Vector3(2.2, 1.70, 9.8), tgt: new THREE.Vector3(-0.2, 1.26, -0.3), fov: 44 };
  }
  return { pos: new THREE.Vector3(2.5, 1.72, 8.6), tgt: new THREE.Vector3(0.15, 1.12, -0.2), fov: 50 };
}

function boothSetup(i){
  const bt = booths[i];
  if (!bt) return overviewSetup();
  const a = window.innerWidth / Math.max(1, window.innerHeight);
  const portrait = a < 0.95;
  const rad = portrait ? 5.0 : 4.1;
  const baseX = -0.28 * (bt.data.hinge > 0 ? 1 : -1);
  const tgt = new THREE.Vector3(bt.x + (bt.data.doorX || 0) * 0.5, portrait ? 0.98 : 1.18, -0.08);
  const az = view.orbitAz;
  const el = 0.14 + view.orbitEl;
  const px = tgt.x + Math.sin(az + baseX) * Math.cos(el) * rad;
  const pz = tgt.z + Math.cos(az + baseX) * Math.cos(el) * rad;
  const py = tgt.y + Math.sin(el) * rad;
  return { pos: new THREE.Vector3(px, py, pz), tgt, fov: portrait ? 58 : 44 };
}

function applyCamera(dt){
  const ov = overviewSetup();
  const p = view.p;
  const bset = view.idx >= 0 ? boothSetup(view.idx) : ov;

  /* 전체 ↔ 부스 카메라 블렌드 */
  const e = easeIO(p);
  tmpV.copy(ov.pos).lerp(bset.pos, e);
  tmpV.y += Math.sin(Math.PI * p) * 0.34;
  tmpV.z += Math.sin(Math.PI * p) * 0.42;

  /* 전체 보기 패럴랙스 */
  tmpV.x += view.parallax.x * (1 - p);
  tmpV.y += view.parallax.y * (1 - p);

  camPos.lerp(tmpV, 1 - Math.exp(-dt * 9));
  camTgt.lerp(ov.tgt.clone().lerp(bset.tgt, e), 1 - Math.exp(-dt * 9));

  const fov = lerp(ov.fov, bset.fov, e);
  if (Math.abs(camera.fov - fov) > 0.01){ camera.fov = fov; camera.updateProjectionMatrix(); }

  camera.position.copy(camPos);
  camera.lookAt(camTgt);
}

function updateBoothVisuals(dt){
  const p = view.p;
  booths.forEach((bt, i) => {
    const active = view.idx === i;
    const t = active ? p : 0;

    /* 앞벽 · 문틀 페이드 — 워크인하면 걷혀서 안이 그대로 열립니다 */
    const fade = smooth(0.46, 0.90, t);
    bt.front.visible = fade < 0.99;
    bt.frontParts.forEach(m => {
      m.material.opacity = 1 - fade;
      m.material.depthWrite = fade < 0.35;
      m.castShadow = fade < 0.5;
    });
    (bt.door.userData.frameMats || []).forEach(m => {
      m.opacity = 1 - fade;
      m.depthWrite = fade < 0.5;
    });
    bt.door.visible = fade < 0.99;
    if (bt.doorGlow) bt.doorGlow.material.opacity = 0.5 * (1 - smooth(0.05, 0.4, t));

    /* 문 */
    const open = smooth(0.14, 0.72, t);
    const pv = bt.door.userData.pivot;
    if (pv) pv.rotation.y = bt.data.hinge * DOOR_OPEN * open;
    if (bt.door.userData.spill) bt.door.userData.spill.material.opacity = 0.5 * (1 - open * 0.9);

    /* 내부 */
    const showInner = t > 0.02;
    bt.inner.visible = showInner;
    if (showInner){
      const lit = smooth(0.18, 0.9, t);
      bt.rig.spot.intensity = 30 * lit;
      bt.rig.fill.intensity = 5.5 * lit;
      bt.rig.bounce.intensity = 2.6 * lit;
      if (bt.rig.glowPlane) bt.rig.glowPlane.material.opacity = 0.34 * lit;
      if (bt.rig.ring) bt.rig.ring.material.opacity = 0.55 * lit;
      if (bt.rig.wire) bt.rig.wire.material.opacity = 0.7 * lit;
    }

    /* 바닥 빛 웅덩이 */
    bt.rig.pool.material.opacity = active ? 0.22 + 0.5 * smooth(0.2, 0.9, t) : 0.22;

    /* 명판 */
    const hot = view.hover === i || active;
    bt.plaque.mat.opacity = 1;
    bt.plaque.plate.scale.setScalar(hot ? 1.035 : 1);
  });
}

function setBooth(i){
  if (i < 0 || i >= booths.length) return;
  view.idx = i;
  view.mode = 'booth';
  view.pTarget = 1;
  view.orbitAzT = 0; view.orbitElT = 0;
  view.active = true;
  syncUI();
  const key = BOOTHS[i].key;
  try { history.replaceState(null, '', '#' + key); } catch (e){}
  invalidate(4);
}

function setOverview(){
  view.mode = 'overview';
  view.pTarget = 0;
  view.orbitAzT = 0; view.orbitElT = 0;
  view.active = true;
  syncUI();
  try { history.replaceState(null, '', location.pathname + location.search); } catch (e){}
  invalidate(4);
}

/* ============================ [5] UI ==================================== */

const el = {};
function cacheEls(){
  el.intro = document.getElementById('intro');
  el.card = document.getElementById('card');
  el.cardK = document.getElementById('cardK');
  el.cardTag = document.getElementById('cardTag');
  el.cardName = document.getElementById('cardName');
  el.cardSize = document.getElementById('cardSize');
  el.cardDesc = document.getElementById('cardDesc');
  el.cardTags = document.getElementById('cardTags');
  el.cardCta = document.getElementById('cardCta');
  el.cardNote = document.getElementById('cardNote');
  el.cardBack = document.getElementById('cardBack');
  el.chips = [...document.querySelectorAll('.chip')];
  el.allBtn = document.getElementById('allBtn');
  el.hint = document.getElementById('hint');
  el.hintTx = document.getElementById('hintTx');
  el.boot = document.getElementById('boot');
  el.bootBar = document.getElementById('bootBar');
  el.bootTx = document.getElementById('bootTx');
}

function syncUI(){
  const on = view.mode === 'booth' && view.idx >= 0;
  document.body.classList.toggle('booth-open', on);
  el.chips.forEach((c, i) => c.setAttribute('aria-pressed', String(on && view.idx === i)));
  el.allBtn.disabled = !on;
  el.intro.classList.toggle('is-out', on);
  el.hint.classList.toggle('is-out', on);
  if (on){
    const b = BOOTHS[view.idx];
    el.card.hidden = false;
    el.cardK.textContent = `${b.idx} / ${b.en}`;
    el.cardTag.textContent = b.hero ? '커스텀' : b.key === 'db' ? '4면 2중' : b.key === 'ssp' ? '정면 2중' : '스튜디오';
    el.cardName.textContent = b.name;
    el.cardSize.textContent = b.size;
    el.cardDesc.textContent = b.desc;
    el.cardTags.innerHTML = b.tags.map(t => `<li>${t}</li>`).join('');
    el.cardCta.href = b.link;
    el.cardNote.textContent = b.note;
    el.hintTx.textContent = '화면을 드래그해 안을 둘러보세요';
    requestAnimationFrame(() => el.card.classList.add('is-in'));
  } else {
    el.card.classList.remove('is-in');
    el.card.hidden = true;
    el.hintTx.textContent = '부스를 눌러 들어가 보세요';
  }
}

function bindUI(){
  el.chips.forEach(c => {
    c.addEventListener('click', () => {
      const i = +c.dataset.i;
      if (view.idx === i && view.mode === 'booth') setOverview();
      else setBooth(i);
    });
  });
  el.allBtn.addEventListener('click', setOverview);
  el.cardBack.addEventListener('click', setOverview);
  window.addEventListener('keydown', e => {
    if (e.key === 'Escape' && view.mode === 'booth'){ setOverview(); return; }
    if (e.key === 'ArrowRight' || e.key === 'ArrowLeft'){
      const dir = e.key === 'ArrowRight' ? 1 : -1;
      if (view.mode !== 'booth'){ setBooth(dir > 0 ? 0 : booths.length - 1); return; }
      setBooth((view.idx + dir + booths.length) % booths.length);
    }
  });
}

/* ============================ [6] 입력 · 렌더 ============================ */

const ray = new THREE.Raycaster();
const pointer = new THREE.Vector2(-10, -10);
let dragging = false, dragMoved = 0, lastX = 0, lastY = 0;

function pickBooth(){
  if (!booths.length) return -1;
  ray.setFromCamera(pointer, camera);
  const hits = ray.intersectObjects(booths.map(b => b.hit), false);
  if (!hits.length) return -1;
  return booths.findIndex(b => b.hit === hits[0].object);
}

function bindPointer(){
  const c = canvas;
  const rect = () => c.getBoundingClientRect();

  function setPointerFromEvent(e){
    const r = rect();
    pointer.x = ((e.clientX - r.left) / r.width) * 2 - 1;
    pointer.y = -((e.clientY - r.top) / r.height) * 2 + 1;
  }

  c.addEventListener('pointermove', e => {
    setPointerFromEvent(e);

    if (dragging && view.mode === 'booth'){
      const dx = e.clientX - lastX, dy = e.clientY - lastY;
      dragMoved += Math.abs(dx) + Math.abs(dy);
      lastX = e.clientX; lastY = e.clientY;
      view.orbitAzT = clamp(view.orbitAzT - dx * 0.0035, -0.42, 0.42);
      view.orbitElT = clamp(view.orbitElT + dy * 0.0022, -0.10, 0.26);
      view.active = true;
      invalidate(3);
      return;
    }

    /* 전체 보기 — 시선을 따라오는 아주 얕은 패럴랙스 */
    if (view.mode === 'overview'){
      view.parallax.tx = (e.clientX / window.innerWidth - 0.5) * 0.5;
      view.parallax.ty = -(e.clientY / window.innerHeight - 0.5) * 0.16;
      view.active = true;
      invalidate(2);
    }

    const h = view.mode === 'overview' ? pickBooth() : -1;
    if (h !== view.hover){
      view.hover = h;
      c.classList.toggle('is-hot', h >= 0);
      invalidate(2);
    }
  }, { passive: true });

  c.addEventListener('pointerdown', e => {
    dragging = true; dragMoved = 0;
    lastX = e.clientX; lastY = e.clientY;
    c.classList.add('is-grabbing');
    c.setPointerCapture(e.pointerId);
  });

  c.addEventListener('pointerup', e => {
    if (!dragging) return;
    dragging = false;
    c.classList.remove('is-grabbing');
    try { c.releasePointerCapture(e.pointerId); } catch (err){}
    if (dragMoved > 6) return;
    setPointerFromEvent(e);
    const h = pickBooth();
    if (h >= 0 && view.mode === 'overview') setBooth(h);
  });

  c.addEventListener('pointerleave', () => {
    view.hover = -1;
    c.classList.remove('is-hot');
    view.parallax.tx = 0; view.parallax.ty = 0;
    view.active = true;
    invalidate(2);
  });

  window.addEventListener('resize', () => {
    resize();
    invalidate(2);
  });
  window.addEventListener('orientationchange', () => setTimeout(() => { resize(); invalidate(2); }, 260));
}

let lastT = 0;
function loop(t){
  requestAnimationFrame(loop);
  const now = t || performance.now();
  const dt = Math.min(0.05, (now - (lastT || now)) / 1000);
  lastT = now;
  if (!view.active) return;

  /* 진행도 · 궤도 · 패럴랙스 이징 */
  view.p += (view.pTarget - view.p) * (1 - Math.exp(-dt * 5.2));
  if (Math.abs(view.pTarget - view.p) < 0.0012) view.p = view.pTarget;
  view.orbitAz += (view.orbitAzT - view.orbitAz) * (1 - Math.exp(-dt * 8));
  view.orbitEl += (view.orbitElT - view.orbitEl) * (1 - Math.exp(-dt * 8));
  view.parallax.x += (view.parallax.tx - view.parallax.x) * (1 - Math.exp(-dt * 4));
  view.parallax.y += (view.parallax.ty - view.parallax.y) * (1 - Math.exp(-dt * 4));

  applyCamera(dt);
  updateBoothVisuals(dt);

  renderer.shadowMap.needsUpdate = true;
  renderer.render(scene, camera);

  const settled =
    view.p === view.pTarget &&
    Math.abs(view.orbitAzT - view.orbitAz) < 0.0008 &&
    Math.abs(view.orbitElT - view.orbitEl) < 0.0008 &&
    Math.abs(view.parallax.tx - view.parallax.x) < 0.001 &&
    Math.abs(view.parallax.ty - view.parallax.y) < 0.001;
  if (settled){
    view.active = false;
    renderer.shadowMap.needsUpdate = true;
    renderer.render(scene, camera);
  }
}

function invalidate(n = 1){
  if (!view.active){
    view.active = true;
    lastT = 0;
  }
}

function resize(){
  const w = window.innerWidth, h = window.innerHeight;
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, w < 700 ? 2 : 1.85));
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
  camPos.copy(camera.position);
  camTgt.copy(overviewSetup().tgt);
  applyCamera(0.016);
}

/* ============================ [7] 시작 ================================== */

function boot(){
  cacheEls();
  makeRenderer();
  makeScene();
  resize();
  buildWorld();
  layoutBooths();

  /* 카메라 초기 위치 */
  const ov = overviewSetup();
  camPos.copy(ov.pos);
  camTgt.copy(ov.tgt);
  camera.position.copy(camPos);
  camera.lookAt(camTgt);

  el.bootBar.style.transform = 'scaleX(.62)';
  el.bootTx.innerHTML = '부스 세팅 중 <b>02</b>';

  bindUI();
  bindPointer();

  /* 해시로 특정 부스 바로 열기 (#ss #ssp #db #custom) */
  const key = (location.hash || '').replace('#', '');
  const idx = BOOTHS.findIndex(b => b.key === key);
  view.idx = idx;
  if (idx >= 0){
    view.mode = 'booth';
    view.pTarget = 1;
    view.p = 1;
    view.orbitAz = 0; view.orbitEl = 0;
  } else {
    view.p = 0;
  }
  updateBoothVisuals(0.016);
  applyCamera(0.016);
  syncUI();
  el.card.classList.toggle('is-in', idx >= 0);
  renderer.shadowMap.needsUpdate = true;
  renderer.render(scene, camera);

  el.bootBar.style.transform = 'scaleX(1)';
  setTimeout(() => {
    el.boot.classList.add('is-done');
    view.active = true;
    invalidate(3);
  }, 380);

  requestAnimationFrame(loop);

  /* 디버그 · 캡처용 */
  window.__showroom = {
    scene, camera, renderer, view, booths, BOOTHS,
    go: i => setBooth(i), all: setOverview,
    /* 캡처·점검용 — 전환 애니메이션 없이 바로 그 상태로 */
    snap(i){
      if (i == null || i < 0){ view.mode = 'overview'; view.idx = -1; view.p = 0; view.pTarget = 0; }
      else { view.mode = 'booth'; view.idx = i; view.p = 1; view.pTarget = 1; }
      view.orbitAz = view.orbitAzT = 0; view.orbitEl = view.orbitElT = 0;
      applyCamera(0.4); applyCamera(0.4);
      updateBoothVisuals(0.4);
      syncUI(); el.card.classList.toggle('is-in', i != null && i >= 0);
      renderer.shadowMap.needsUpdate = true;
      renderer.render(scene, camera);
    },
    fpsProbe(ms = 1200){
      let n = 0;
      const t0 = performance.now();
      return new Promise(res => {
        const tick = () => {
          n++;
          renderer.shadowMap.needsUpdate = true;
          renderer.render(scene, camera);
          if (performance.now() - t0 < ms) requestAnimationFrame(tick);
          else res(Math.round(n / ((performance.now() - t0) / 1000)));
        };
        requestAnimationFrame(tick);
      });
    },
    info(){ return { calls: renderer.info.render.calls, tris: renderer.info.render.triangles }; },
    pick(px, py){
      const r = canvas.getBoundingClientRect();
      const v = new THREE.Vector2(((px - r.left) / r.width) * 2 - 1, -((py - r.top) / r.height) * 2 + 1);
      const rc = new THREE.Raycaster(); rc.setFromCamera(v, camera);
      const hits = rc.intersectObjects(scene.children, true).filter(h => h.object.visible && h.object.material && h.object.material.visible !== false);
      return hits.slice(0, 3).map(h => {
        const m = h.object.material;
        return {
          d: +h.distance.toFixed(2),
          mat: m.type,
          color: m.color ? '#' + m.color.getHexString() : null,
          opacity: m.opacity,
          hasMap: !!m.map,
          parent: (h.object.parent && h.object.parent.name) || '',
          pos: h.object.getWorldPosition(new THREE.Vector3()).toArray().map(n => +n.toFixed(2))
        };
      });
    }
  };
}

try {
  boot();
} catch (err){
  console.error('[showroom] 시작 실패', err);
  const tx = document.querySelector('.boot-tx');
  if (tx) tx.textContent = '불러오지 못했습니다. 새로고침해 주세요.';
}
