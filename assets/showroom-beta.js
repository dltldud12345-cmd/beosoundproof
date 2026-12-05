/* =========================================================================
   BEO STUDIO WORLD — 3D 쇼룸 (비공개 베타)  ·  v2 «스튜디오 파크»
   -------------------------------------------------------------------------
   showroom-beta.html 전용 스크립트. 다른 페이지(configurator*.js 등)와
   코드·상태를 공유하지 않는 독립 파일입니다.

   v2 (2026-12-05 대표님 실기기 검수)
   · 밝고 생기 있는 스튜디오 월드 — 하늘·언덕·구름·잔디·계단식 테라스
   · 4개 부스를 정중앙에 균형 있게 — 화면 비율에 맞춰 카메라 자동 산출
   · 등급별 정보는 고급스러운 플로팅 팻말(딥네이비·브론즈·화이트골드)

   구성
   [0] 설정 · 부스 데이터 · 배치
   [1] 텍스처 · 재질 헬퍼
   [2] 스튜디오 파크(하늘·바닥·테라스·계단·가로수·조명·소품)
   [3] 부스(외벽·문·내부 세팅·악기·캐릭터)
   [4] 팻말(등급 안내) — 3D 앵커 + HTML 라벨
   [5] 카메라 · 상태 전환(전체 보기 ↔ 부스 워크인)
   [6] UI 바인딩
   [7] 렌더 루프 — 화면이 변할 때만 그리는 demand 렌더
   ========================================================================= */

import * as THREE from './three.module.min.js';

/* ============================ [0] 설정 ================================== */

const DOOR_W = 0.86;
const DOOR_OPEN = 1.95;        // 문이 바깥으로 열리는 각도(rad ≈ 112°)
const H_OUT = 2.10;            // 부스 외부 전체 높이(m)
const H_IN = 1.98;             // 내부 천장 높이(m)
const WALL_T = 0.11;           // 외벽 두께(m)
const OPEN_H = 1.92;           // 문 개구부 높이
const DECK_Y = 1.15;           // 뒤쪽 테라스 높이(m)

const PAL = {
  wine:'#641C26', wineDk:'#4A1219', ivory:'#F4F0E7', cream:'#EAE2D4',
  ink:'#2B2A28', ink2:'#3A3D42', skin:'#E7C0A0', hair:'#241F1C',
  brass:'#C9A45A', brassDk:'#8A6B33', teal:'#5FD0B8',
  navy:'#101A2A', navyDk:'#0A121D'
};

/* 부스 4종 — 규격은 외경(mm). feature/use 는 팻말에 그대로 올라갑니다. */
const BOOTHS = [
  {
    key:'ss', idx:'01', en:'SUPER SINGLE', name:'슈퍼싱글',
    feature:'외벽 1중 · 보컬·개인 작업실',
    w:1.50, d:1.80, art:'#4A4F55', slat:'#C9B393', floor:'#C6A47E',
    temp:3000, hinge:1, setup:'vocal', doorX:0.10,
    size:'1,500 × 1,800',
    tags:['1인 방송','보컬','어쿠스틱'],
    desc:'한 사람이 온전히 몰입하는 가장 작은 스튜디오입니다. 마이크 하나와 악보대, 그 앞에 선 사람 하나면 충분한 넓이. 처음 부스를 들이는 분들이 가장 많이 고르는 구성입니다.',
    note:'부스 안을 드래그하면 시점을 조금씩 돌려 볼 수 있습니다.',
    link:'configurator-beta.html?model=ss&w=1500&d=1800',
    x:-2.45, z:4.20, yaw:0.16, base:0, zone:'#4FA391'
  },
  {
    key:'ssp', idx:'02', en:'SUPER SINGLE PLUS', name:'슈퍼싱글 플러스',
    feature:'정면 2중·도어 2짝 · 피아노·미디',
    w:2.00, d:2.00, art:'#DCC9A9', slat:'#A08063', floor:'#C6A47E',
    temp:3200, hinge:-1, setup:'piano', doorX:0,
    size:'2,000 × 2,000',
    tags:['업라이트 피아노','보컬','연주'],
    desc:'피아노가 들어오는 넓이입니다. 정면을 한 번 더 받쳐 세운 구성으로, 연주와 노래를 한 공간에 함께 담습니다.',
    note:'부스 안을 드래그하면 시점을 조금씩 돌려 볼 수 있습니다.',
    link:'configurator-beta.html?model=ssp&w=2000&d=2000',
    x:2.55, z:4.05, yaw:-0.16, base:0, zone:'#C29B54'
  },
  {
    key:'db', idx:'03', en:'DOUBLE', name:'더블',
    feature:'4면 2중 벽체 · 합주·고차음',
    w:2.20, d:2.40, art:'#26292C', slat:'#A08063', floor:'#C6A47E',
    temp:3500, hinge:1, setup:'midi', doorX:0.34,
    size:'2,200 × 2,400',
    tags:['미디 작업','그랜드피아노','심야 연주'],
    desc:'네 면을 모두 2중으로 세운 가장 깊은 부스입니다. 모니터와 건반을 올린 작업 책상, 늦은 밤의 연주까지 감당하는 구성입니다.',
    note:'부스 안을 드래그하면 시점을 조금씩 돌려 볼 수 있습니다.',
    link:'configurator-beta.html?model=db&w=2200&d=2400',
    x:-1.25, z:-2.15, yaw:0.07, base:DECK_Y, zone:'#8E3B47'
  },
  {
    key:'custom', idx:'04', en:'CUSTOM', name:'나만의 커스텀',
    feature:'규격·옵션 자유 설계 · 아트보드 5색',
    w:2.20, d:2.20, art:'#F2EEE5', slat:'#E0CBA6', floor:'#E4DDD0',
    temp:3000, hinge:-1, setup:'custom', hero:true, doorX:-0.30,
    size:'내 공간에 맞춰',
    tags:['규격 선택','아트보드 5색','조명 · 마감'],
    desc:'정해진 답 대신 직접 고릅니다. 다섯 가지 아트보드와 조명, 마감을 여기서 시작해 3D에서 완성하세요. 방 치수만 알려 주시면 맞춤으로 안내합니다.',
    note:'3D 시뮬레이터에서 규격과 마감을 직접 바꿔 볼 수 있습니다.',
    link:'configurator-beta.html?model=custom&w=1800&d=2000',
    x:1.40, z:-2.05, yaw:-0.07, base:DECK_Y, zone:'#3B4E76'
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

function hexToRgb(hex){
  const h = hex.replace('#', '');
  return { r: parseInt(h.slice(0, 2), 16), g: parseInt(h.slice(2, 4), 16), b: parseInt(h.slice(4, 6), 16) };
}
function shade(hex, k){
  const { r, g, b } = hexToRgb(hex);
  const f = v => clamp(Math.round(v * k), 0, 255);
  return `rgb(${f(r)},${f(g)},${f(b)})`;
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

/* --- 발광 텍스처(빛 번짐) --- */
function glowTex(inner = 'rgba(255,232,196,.95)', outer = 'rgba(255,196,140,0)'){
  const S = 128, c = cv2d(S, S), g = c.getContext('2d');
  const gr = g.createRadialGradient(S / 2, S / 2, 0, S / 2, S / 2, S / 2);
  gr.addColorStop(0, inner);
  gr.addColorStop(0.42, 'rgba(255,218,172,.32)');
  gr.addColorStop(1, outer);
  g.fillStyle = gr; g.fillRect(0, 0, S, S);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}
let GLOW = null;

/* --- 바닥 돌(광장) --- */
function plazaTex(){
  const S = 512, c = cv2d(S, S), g = c.getContext('2d');
  g.fillStyle = '#E2D0B4'; g.fillRect(0, 0, S, S);
  const n = 4, step = S / n;                     // 2m 격자
  for (let i = 0; i < n; i++){
    for (let j = 0; j < n; j++){
      const k = 0.955 + Math.random() * 0.075;
      g.fillStyle = shade('#E2D0B4', k);
      g.fillRect(i * step + 1.5, j * step + 1.5, step - 3, step - 3);
    }
  }
  g.strokeStyle = 'rgba(150,128,98,.6)'; g.lineWidth = 2.4;
  for (let i = 0; i <= n; i++){
    g.beginPath(); g.moveTo(i * step, 0); g.lineTo(i * step, S); g.stroke();
    g.beginPath(); g.moveTo(0, i * step); g.lineTo(S, i * step); g.stroke();
  }
  const img = g.getImageData(0, 0, S, S), d = img.data;
  for (let i = 0; i < d.length; i += 4){
    const nn = (Math.random() * 2 - 1) * 5;
    d[i] += nn; d[i + 1] += nn; d[i + 2] += nn;
  }
  g.putImageData(img, 0, 0);
  return tex(c, { rep: [10, 10] });
}

/* --- 잔디 --- */
function grassTex(){
  const S = 256, c = cv2d(S, S), g = c.getContext('2d');
  g.fillStyle = '#95BE74'; g.fillRect(0, 0, S, S);
  /* 잔디깎은 줄무늬 */
  for (let i = 0; i < 4; i++){
    g.fillStyle = i % 2 ? 'rgba(255,255,255,.055)' : 'rgba(60,90,40,.05)';
    g.fillRect(0, (S / 4) * i, S, S / 4);
  }
  for (let i = 0; i < 900; i++){
    const x = Math.random() * S, y = Math.random() * S, h = 2 + Math.random() * 5;
    g.strokeStyle = Math.random() > 0.5 ? 'rgba(118,152,94,.6)' : 'rgba(214,232,186,.55)';
    g.lineWidth = 1;
    g.beginPath(); g.moveTo(x, y); g.lineTo(x + (Math.random() * 2 - 1), y - h); g.stroke();
  }
  return tex(c, { rep: [4, 4] });
}

/* --- 돌바닥(테라스 · 디딤돌) --- */
function stoneTex(){
  const S = 256, c = cv2d(S, S), g = c.getContext('2d');
  g.fillStyle = '#E3D4BA'; g.fillRect(0, 0, S, S);
  for (let i = 0; i < 260; i++){
    const x = Math.random() * S, y = Math.random() * S, r = 2 + Math.random() * 10;
    const gr = g.createRadialGradient(x, y, 0, x, y, r);
    gr.addColorStop(0, Math.random() > 0.5 ? 'rgba(255,250,238,.4)' : 'rgba(168,148,116,.28)');
    gr.addColorStop(1, 'rgba(0,0,0,0)');
    g.fillStyle = gr; g.beginPath(); g.arc(x, y, r, 0, Math.PI * 2); g.fill();
  }
  return tex(c, { rep: [1, 1] });
}

/* --- 하늘(돔) --- */
function skyTex(){
  const W = 1024, H = 512, c = cv2d(W, H), g = c.getContext('2d');
  const gr = g.createLinearGradient(0, 0, 0, H);
  gr.addColorStop(0.00, '#4B8EC8');
  gr.addColorStop(0.20, '#6CADD9');
  gr.addColorStop(0.36, '#8DC3E3');
  gr.addColorStop(0.455, '#B2D7EB');
  gr.addColorStop(0.492, '#D3E6F1');
  gr.addColorStop(0.500, '#E6F1F7');
  gr.addColorStop(0.520, '#CFE5F2');
  gr.addColorStop(0.62, '#BFDAEE');
  gr.addColorStop(0.78, '#B0CFE8');
  gr.addColorStop(1.00, '#A6C8E3');
  g.fillStyle = gr; g.fillRect(0, 0, W, H);

  /* 해 — 왼쪽 위에서 부드럽게 번지는 빛 */
  const sx = W * 0.19, sy = H * 0.30;
  const sg = g.createRadialGradient(sx, sy, 0, sx, sy, H * 0.26);
  sg.addColorStop(0, 'rgba(255,252,240,.95)');
  sg.addColorStop(0.09, 'rgba(255,246,218,.5)');
  sg.addColorStop(0.34, 'rgba(255,240,208,.12)');
  sg.addColorStop(1, 'rgba(255,244,220,0)');
  g.fillStyle = sg; g.fillRect(0, 0, W, H);

  /* 옅은 구름 띠 — 3D 구름 뒤로 깔리는 결 */
  for (let i = 0; i < 22; i++){
    const y = H * (0.30 + Math.random() * 0.16);
    const x = Math.random() * W;
    const rx = 40 + Math.random() * 150, ry = 5 + Math.random() * 12;
    const cg = g.createRadialGradient(x, y, 0, x, y, rx);
    cg.addColorStop(0, `rgba(255,255,252,${0.16 + Math.random() * 0.12})`);
    cg.addColorStop(1, 'rgba(255,255,252,0)');
    g.save(); g.translate(x, y); g.scale(1, ry / rx); g.translate(-x, -y);
    g.fillStyle = cg; g.beginPath(); g.arc(x, y, rx, 0, Math.PI * 2); g.fill();
    g.restore();
  }
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

/* --- 환경 반사(밝은 스튜디오 톤) --- */
function envEquirect(){
  const W = 512, H = 256, c = cv2d(W, H), g = c.getContext('2d');
  const gr = g.createLinearGradient(0, 0, 0, H);
  gr.addColorStop(0, '#BFD9EA');
  gr.addColorStop(0.44, '#E9EEEA');
  gr.addColorStop(0.52, '#F7EFDF');
  gr.addColorStop(1, '#D9CBB2');
  g.fillStyle = gr; g.fillRect(0, 0, W, H);
  g.fillStyle = 'rgba(255,250,238,.9)';
  g.fillRect(W * 0.16, H * 0.24, W * 0.16, H * 0.05);
  const t = new THREE.CanvasTexture(c);
  t.mapping = THREE.EquirectangularReflectionMapping;
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

/* --- 번호 인레이(문 앞 놋쇠 판) --- */
function numTex(idx){
  const W = 256, H = 148, c = cv2d(W, H), g = c.getContext('2d');
  g.fillStyle = '#C9A45A'; g.fillRect(0, 0, W, H);
  const gr = g.createLinearGradient(0, 0, 0, H);
  gr.addColorStop(0, 'rgba(255,244,214,.5)');
  gr.addColorStop(0.5, 'rgba(201,164,90,0)');
  gr.addColorStop(1, 'rgba(90,66,30,.28)');
  g.fillStyle = gr; g.fillRect(0, 0, W, H);
  g.strokeStyle = 'rgba(64,46,22,.55)'; g.lineWidth = 3;
  g.strokeRect(1.5, 1.5, W - 3, H - 3);
  g.fillStyle = '#241C12';
  g.font = '800 76px Pretendard, "Apple SD Gothic Neo", system-ui, sans-serif';
  g.textAlign = 'center'; g.textBaseline = 'middle';
  g.fillText(idx, W / 2, H / 2 + 4);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = maxAniso;
  return t;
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

/* --- 음표(스프라이트) --- */
function noteTex(){
  const S = 128, c = cv2d(S, S), g = c.getContext('2d');
  g.clearRect(0, 0, S, S);
  g.fillStyle = '#1D2A3C';
  g.save(); g.translate(64, 64); g.rotate(-0.12);
  g.beginPath(); g.ellipse(-16, 26, 17, 12, -0.32, 0, Math.PI * 2); g.fill();
  g.fillRect(0, -34, 7, 60);
  g.beginPath();
  g.moveTo(7, -34); g.quadraticCurveTo(34, -26, 30, -2);
  g.lineTo(30, -12); g.quadraticCurveTo(24, -24, 7, -22);
  g.closePath(); g.fill();
  g.restore();
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

/* --- 재질 --- */
function std(opts){ return new THREE.MeshStandardMaterial(Object.assign({ roughness: 0.9, metalness: 0, envMapIntensity: 0.3 }, opts)); }
function feltMat(hex){
  return std({ color: 0xffffff, map: feltTex(hex), roughness: 0.97, metalness: 0, envMapIntensity: 0.22 });
}
function metalMat(dark = false){
  return dark
    ? new THREE.MeshStandardMaterial({ color: 0x2A2E33, metalness: 0.72, roughness: 0.42, envMapIntensity: 0.9 })
    : new THREE.MeshStandardMaterial({ color: 0xB9BFC4, metalness: 0.95, roughness: 0.24, envMapIntensity: 1.1 });
}
function brassMat(){
  return new THREE.MeshStandardMaterial({ color: 0xC9A45A, metalness: 0.9, roughness: 0.32, envMapIntensity: 1.0 });
}
function whiteMat(){ return new THREE.MeshStandardMaterial({ color: 0xEFE9DD, roughness: 0.52, metalness: 0.02, envMapIntensity: 0.35 }); }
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
  const k = `b${w.toFixed(3)}|${h.toFixed(3)}|${d.toFixed(3)}`;
  if (!geoCache.has(k)) geoCache.set(k, new THREE.BoxGeometry(w, h, d));
  return geoCache.get(k);
}
function cylGeo(r1, r2, h, seg = 20){
  const k = `c${r1.toFixed(3)}|${r2.toFixed(3)}|${h.toFixed(3)}|${seg}`;
  if (!geoCache.has(k)) geoCache.set(k, new THREE.CylinderGeometry(r1, r2, h, seg));
  return geoCache.get(k);
}
function sphGeo(r, seg = 20, rows = 14){
  const k = `s${r.toFixed(3)}|${seg}|${rows}`;
  if (!geoCache.has(k)) geoCache.set(k, new THREE.SphereGeometry(r, seg, rows));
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
  const m = new THREE.Mesh(cylGeo(r1, r2, h, seg), mat);
  m.position.set(x, y, z);
  m.castShadow = true; m.receiveShadow = true;
  parent.add(m);
  return m;
}
function blob(parent, r, mat, x, y, z, sx = 1, sy = 1, sz = 1, seg = 24){
  const m = new THREE.Mesh(sphGeo(r, seg, Math.max(12, Math.round(seg * 0.66))), mat);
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

/* ============================ [2] 스튜디오 파크 ========================== */

let renderer, scene, camera, canvas;
let keyLight;
const world = {};

function makeRenderer(){
  canvas = document.getElementById('stage');
  renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 0.92;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.shadowMap.autoUpdate = false;
  maxAniso = Math.min(8, renderer.capabilities.getMaxAnisotropy());
}

function makeScene(){
  scene = new THREE.Scene();
  scene.environment = envEquirect();
  scene.fog = new THREE.Fog(0xDFEDF5, 30, 95);

  camera = new THREE.PerspectiveCamera(40, 1, 0.1, 240);
  camera.position.set(0, 5, 10);
  camera.lookAt(0, 1.2, 0);

  GLOW = glowTex();
}

/* ---------- 하늘 돔 ---------- */
function buildSky(root){
  const sky = new THREE.Mesh(
    new THREE.SphereGeometry(140, 40, 24),
    new THREE.MeshBasicMaterial({ map: skyTex(), side: THREE.BackSide, fog: false, depthWrite: false })
  );
  sky.position.y = -6;
  root.add(sky);
  world.sky = sky;

  /* 먼 산 — 안개에 잠기는 낮은 능선 */
  const hillMat = (hex) => std({ color: hex, roughness: 1, metalness: 0, fog: true });
  const hills = [
    [-34, -78, 26, 7.0, '#9FBC96'],
    [6, -88, 38, 9.0, '#AAC4A0'],
    [40, -82, 24, 6.0, '#B4CCAA'],
    [-70, -86, 26, 7.5, '#ABC5A2'],
    [72, -90, 28, 8.0, '#AEC7A4']
  ];
  hills.forEach(([x, z, rx, ry, col]) => {
    const m = new THREE.Mesh(sphGeo(1, 26, 14), hillMat(col));
    m.position.set(x, -2.6, z);
    m.scale.set(rx, ry, rx * 0.55);
    m.castShadow = false; m.receiveShadow = false;
    root.add(m);
  });

  /* 구름 — 낮게 깔린 폭신한 덩어리 */
  const puffGeo = sphGeo(1, 18, 12);
  const cloudMat = new THREE.MeshStandardMaterial({
    color: 0xFFFDF6, roughness: 1, metalness: 0, emissive: new THREE.Color(0xFFF6E4), emissiveIntensity: 0.28, fog: true
  });
  const puffs = [];
  const spots = [
    [-13, 4.2, -30, 1.05], [-9.5, 3.1, -29, 0.72], [-16, 3.0, -28, 0.78],
    [15, 5.0, -34, 1.15], [19, 3.6, -33, 0.8], [11.5, 3.2, -32, 0.7],
    [-30, 6.0, -46, 1.3], [-26, 4.4, -45, 0.9],
    [32, 6.6, -48, 1.25], [36, 5.0, -46, 0.82],
    [2, 7.4, -52, 1.5], [-2.5, 5.6, -51, 1.05],
    [22, 2.6, -24, 0.55], [-22, 2.4, -22, 0.5]
  ];
  spots.forEach(([x, y, z, s]) => puffs.push([x, y, z, s]));
  const cloud = new THREE.InstancedMesh(puffGeo, cloudMat, puffs.length);
  const mtx = new THREE.Matrix4(), q = new THREE.Quaternion(), v = new THREE.Vector3(), sc = new THREE.Vector3();
  puffs.forEach(([x, y, z, s], i) => {
    v.set(x, y, z);
    sc.set(s * 3.4, s * 1.5, s * 2.4);
    mtx.compose(v, q, sc);
    cloud.setMatrixAt(i, mtx);
  });
  cloud.instanceMatrix.needsUpdate = true;
  cloud.computeBoundingSphere();
  cloud.castShadow = false; cloud.receiveShadow = false;
  root.add(cloud);
  world.cloud = cloud;
}

/* ---------- 바닥 · 광장 ---------- */
function buildGround(root){
  /* 광장은 «하늘에 떠 있는 스튜디오 섬» — 끝이 보여야 위로 하늘이 열린다 */
  const R = 24;
  /* 섬 전체는 잔디 — 포장은 부스 앞 마당과 길에만 */
  const lawnT = grassTex();
  lawnT.repeat.set(16, 16);
  const ground = new THREE.Mesh(
    new THREE.CircleGeometry(R, 80),
    new THREE.MeshStandardMaterial({ map: lawnT, color: 0xFFFFFF, roughness: 0.95, metalness: 0, envMapIntensity: 0.15 })
  );
  ground.rotation.x = -Math.PI / 2;
  ground.receiveShadow = true;
  root.add(ground);
  world.ground = ground;

  /* 가운데 포장 마당 — 계단 앞 광장 */
  const plaza = new THREE.Mesh(
    new THREE.CircleGeometry(4.4, 64),
    new THREE.MeshStandardMaterial({ map: plazaTex(), color: 0xFFFFFF, roughness: 0.86, metalness: 0.02, envMapIntensity: 0.2 })
  );
  plaza.rotation.x = -Math.PI / 2;
  plaza.position.set(0.05, 0.014, 2.75);
  plaza.scale.set(1, 0.82, 1);
  plaza.receiveShadow = true;
  root.add(plaza);

  const soil = new THREE.Mesh(
    new THREE.CylinderGeometry(R, R - 0.7, 1.5, 80, 1, true),
    std({ color: 0xB79B72, roughness: 1, metalness: 0, envMapIntensity: 0.1, side: THREE.DoubleSide })
  );
  soil.position.y = -0.76;
  soil.receiveShadow = true;
  root.add(soil);

  const lip = new THREE.Mesh(new THREE.RingGeometry(R - 0.06, R + 0.02, 80), std({ color: 0x8FA971, roughness: 1 }));
  lip.rotation.x = -Math.PI / 2;
  lip.position.y = 0.021;
  root.add(lip);

  /* 잔디 화단 — 광장 가장자리 */
  const gTex = grassTex();
  const grassMat = new THREE.MeshStandardMaterial({ map: gTex, color: 0xFFFFFF, roughness: 1, metalness: 0 });
  const beds = [[-5.1, 2.4, 3.1], [5.3, 1.6, 2.9], [-4.9, -1.4, 2.2], [5.1, -1.8, 2.2], [-6.4, -5.6, 3.4], [6.6, -6.0, 3.2]];
  beds.forEach(([x, z, r]) => {
    const m = new THREE.Mesh(new THREE.CircleGeometry(r, 30), grassMat);
    m.rotation.x = -Math.PI / 2;
    m.position.set(x, 0.012, z);
    m.receiveShadow = true;
    root.add(m);
  });

  /* 디딤돌 — 광장에서 계단으로 이어지는 길 */
  const stoneGeo = cylGeo(0.42, 0.46, 0.06, 22);
  const stoneMat = new THREE.MeshStandardMaterial({ color: 0xD9C4A1, roughness: 0.92, metalness: 0.02, envMapIntensity: 0.15 });
  const path = [
    [0.75, 9.0, 1.0], [-0.15, 8.25, 0.92], [0.55, 7.5, 0.9], [-0.2, 6.75, 0.96],
    [0.45, 6.0, 0.9], [-0.15, 5.25, 0.94], [0.25, 4.5, 0.9], [0.0, 3.8, 0.86], [0.1, 3.1, 0.8]
  ];
  const step = new THREE.InstancedMesh(stoneGeo, stoneMat, path.length);
  const m4 = new THREE.Matrix4(), qq = new THREE.Quaternion(), vv = new THREE.Vector3(), ss = new THREE.Vector3();
  path.forEach(([x, z, s], i) => {
    vv.set(x, 0.045, z);
    ss.set(s, 1, s * 0.92);
    qq.setFromAxisAngle(new THREE.Vector3(0, 1, 0), Math.random() * 0.9);
    m4.compose(vv, qq, ss);
    step.setMatrixAt(i, m4);
  });
  step.instanceMatrix.needsUpdate = true;
  step.computeBoundingSphere();
  step.castShadow = true; step.receiveShadow = true;
  root.add(step);

  /* 광장 가장자리 놋쇠 인레이 — 계단 앞 */
  const inlay = new THREE.Mesh(new THREE.RingGeometry(1.55, 1.60, 72), brassMat());
  inlay.rotation.x = -Math.PI / 2;
  inlay.position.set(0.05, 0.016, 2.0);
  inlay.receiveShadow = true;
  root.add(inlay);
}

/* ---------- 테라스 · 계단 ---------- */
function buildTerrace(root){
  const W = 6.6, D = 3.0, y0 = 0, top = DECK_Y;
  const slab = new THREE.Mesh(boxGeo(W, top, D), std({ color: 0xE2D3B7, roughness: 0.9, metalness: 0.02 }));
  slab.position.set(0, top / 2, -2.25);
  slab.castShadow = true; slab.receiveShadow = true;
  root.add(slab);

  /* 테라스 상판 — 돌 타일 */
  const deck = new THREE.Mesh(
    new THREE.PlaneGeometry(W - 0.04, D - 0.04),
    new THREE.MeshStandardMaterial({ map: (() => { const t = stoneTex(); t.repeat.set(5, 2.4); return t; })(), color: 0xFFFFFF, roughness: 0.85, metalness: 0.03 })
  );
  deck.rotation.x = -Math.PI / 2;
  deck.position.set(0, top + 0.002, -2.25);
  deck.receiveShadow = true;
  root.add(deck);

  /* 앞면 — 놋쇠 홈 + 하단 몰딩 */
  const brass = brassMat();
  const line = new THREE.Mesh(boxGeo(W - 0.08, 0.035, 0.03), brass);
  line.position.set(0, top - 0.05, -0.735);
  root.add(line);
  const base = new THREE.Mesh(boxGeo(W, 0.09, 0.05), std({ color: 0xC9B898, roughness: 0.85 }));
  base.position.set(0, 0.045, -0.725);
  base.castShadow = true; base.receiveShadow = true;
  root.add(base);

  /* 계단 6단 */
  const steps = 6;
  const stepMat = std({ color: 0xE6D8BE, roughness: 0.88, metalness: 0.02 });
  const noseMat = brassMat();
  for (let i = 0; i < steps; i++){
    const h = top * (i + 1) / steps;
    const depth = 0.24;
    const z = -0.73 + depth * (steps - i) - depth / 2;
    const s = new THREE.Mesh(boxGeo(2.42, h, depth), stepMat);
    s.position.set(0, h / 2, z);
    s.castShadow = true; s.receiveShadow = true;
    root.add(s);
    const n = new THREE.Mesh(boxGeo(2.4, 0.02, 0.03), noseMat);
    n.position.set(0, h - 0.012, z + depth / 2 - 0.02);
    root.add(n);
  }

  /* 앞면 마감 패널 — 테라스가 한 겹 더 읽히도록 */
  const frontPanel = new THREE.Mesh(boxGeo(W - 0.06, top - 0.14, 0.035), std({ color: 0xDECEB0, roughness: 0.92 }));
  frontPanel.position.set(0, (top - 0.14) / 2 + 0.05, -0.755);
  frontPanel.receiveShadow = true;
  frontPanel.castShadow = true;
  root.add(frontPanel);

  /* 계단 옆 낮은 벽 */
  [-1, 1].forEach(s => {
    const w = new THREE.Mesh(boxGeo(0.22, 0.42, 1.55), std({ color: 0xE3D8C4, roughness: 0.9 }));
    w.position.set(s * 1.33, 0.21, 0.02);
    w.castShadow = true; w.receiveShadow = true;
    root.add(w);
  });
}

/* ---------- 가로수 · 화분 · 화단 ---------- */
function buildGreenery(root){
  const trunkMat = std({ color: 0x7A5C3C, roughness: 0.95 });
  const leafA = std({ color: 0x6E9C55, roughness: 1, envMapIntensity: 0.15 });
  const leafB = std({ color: 0x5A8946, roughness: 1, envMapIntensity: 0.15 });
  const leafC = std({ color: 0x86B268, roughness: 1, envMapIntensity: 0.15 });

  function tree(x, z, s, seed){
    const g = new THREE.Group();
    g.position.set(x, 0, z);
    g.scale.setScalar(s);
    root.add(g);
    cyl(g, 0.10, 0.15, 1.05, trunkMat, 0, 0.52, 0, 10);
    blob(g, 0.92, leafA, 0, 1.62, 0, 1, 0.94, 1, 18);
    blob(g, 0.66, leafB, -0.52, 1.32, 0.22, 1, 0.9, 1, 16);
    blob(g, 0.56, leafC, 0.44, 1.2, -0.2, 1, 0.86, 1, 16);
    blob(g, 0.5, leafB, 0.12, 2.16, 0.1, 1, 0.9, 1, 16);
    return g;
  }
  tree(-8.8, 2.2, 1.08);
  tree(9.0, 1.8, 1.02);
  tree(-9.2, -3.6, 1.14);
  tree(9.4, -4.0, 1.04);
  tree(-5.8, -8.6, 1.0);
  tree(6.1, -9.0, 1.05);

  /* 관목 — 낮은 덤불 */
  const bushMat = std({ color: 0x6A9A55, roughness: 1, envMapIntensity: 0.15 });
  [[-4.9, 3.5, 0.7], [5.1, 3.2, 0.66], [-4.8, -0.4, 0.56], [5.0, -0.7, 0.58], [-3.4, 6.0, 0.62], [3.6, 5.8, 0.58]].forEach(([x, z, s]) => {
    blob(root, 0.62 * s * 1.6, bushMat, x, 0.42 * s, z, 1.3, 0.86, 1.2, 16);
  });

  /* 화분 — 놋쇠 테두리 화기 */
  const potMat = std({ color: 0xEFE6D6, roughness: 0.7, metalness: 0.03 });
  const soilMat = std({ color: 0x8A7458, roughness: 1 });
  function pot(x, y, z, s = 1){
    const g = new THREE.Group();
    g.position.set(x, y, z);
    root.add(g);
    const body = cyl(g, 0.26 * s, 0.20 * s, 0.42 * s, potMat, 0, 0.21 * s, 0, 18);
    cyl(g, 0.275 * s, 0.275 * s, 0.035 * s, brassMat(), 0, 0.40 * s, 0, 18);
    cyl(g, 0.235 * s, 0.235 * s, 0.02 * s, soilMat, 0, 0.41 * s, 0, 18);
    blob(g, 0.30 * s, leafA, 0, 0.66 * s, 0, 1.15, 0.9, 1.1, 16);
    blob(g, 0.22 * s, leafB, 0.16 * s, 0.82 * s, 0.06, 1, 0.9, 1, 14);
    blob(g, 0.19 * s, leafC, -0.15 * s, 0.76 * s, -0.05, 1, 0.9, 1, 14);
    return g;
  }
  pot(-3.36, 0, 2.9, 1.05);
  pot(3.9, 0, 2.55, 1.0);
  pot(-2.98, DECK_Y, -1.02, 1.0);
  pot(2.98, DECK_Y, -1.02, 1.0);
  pot(-3.9, 0, -0.6, 0.95);
  pot(4.2, 0, -0.9, 0.9);

  /* 꽃 — 잔디 화단에 점점이 (인스턴스 1 draw) */
  const flowerGeo = sphGeo(0.055, 8, 6);
  const flowerMat = new THREE.MeshStandardMaterial({ roughness: 0.9, metalness: 0 });
  const spots = [];
  const beds = [[-5.1, 2.4, 2.7], [5.3, 1.6, 2.4], [-4.9, -1.4, 1.8], [5.1, -1.8, 1.8], [-6.4, -5.6, 2.8], [6.6, -6.0, 2.6]];
  beds.forEach(([bx, bz, br], bi) => {
    for (let i = 0; i < 22; i++){
      const a = Math.random() * Math.PI * 2, r = Math.sqrt(Math.random()) * br * 0.86;
      spots.push([bx + Math.cos(a) * r, bz + Math.sin(a) * r, 0.055 + Math.random() * 0.02, bi]);
    }
  });
  const flowers = new THREE.InstancedMesh(flowerGeo, flowerMat, spots.length);
  const fm = new THREE.Matrix4(), fq = new THREE.Quaternion(), fv = new THREE.Vector3(), fs = new THREE.Vector3();
  const palette = [new THREE.Color(0xFFFFFF), new THREE.Color(0xF7E6BE), new THREE.Color(0xF3C9C1), new THREE.Color(0xDCEBC8)];
  spots.forEach(([x, z, s, bi], i) => {
    fv.set(x, 0.05, z); fs.set(s / 0.055, s / 0.055, s / 0.055);
    fm.compose(fv, fq, fs);
    flowers.setMatrixAt(i, fm);
    flowers.setColorAt(i, palette[(i + bi) % palette.length]);
  });
  flowers.instanceMatrix.needsUpdate = true;
  if (flowers.instanceColor) flowers.instanceColor.needsUpdate = true;
  flowers.computeBoundingSphere();
  flowers.castShadow = false; flowers.receiveShadow = false;
  root.add(flowers);
}

/* ---------- 조명 기구 · 가랜드 · 장식 ---------- */
function buildDecor(root){
  const brass = brassMat();
  const dark = std({ color: 0x1F2937, roughness: 0.5, metalness: 0.4 });

  /* 스탠드 조명 2기 */
  function lamp(x, z){
    const g = new THREE.Group();
    g.position.set(x, 0, z);
    root.add(g);
    cyl(g, 0.16, 0.2, 0.06, dark, 0, 0.03, 0, 18);
    cyl(g, 0.035, 0.045, 2.5, brass, 0, 1.28, 0, 12);
    const shade = new THREE.Mesh(new THREE.CylinderGeometry(0.2, 0.3, 0.26, 20, 1, true), std({ color: 0x22303F, roughness: 0.55, metalness: 0.35, side: THREE.DoubleSide }));
    shade.position.set(0, 2.6, 0);
    shade.castShadow = true;
    g.add(shade);
    const bulb = new THREE.Mesh(sphGeo(0.085, 12, 10), new THREE.MeshBasicMaterial({ color: 0xFFF3D6 }));
    bulb.position.set(0, 2.5, 0);
    g.add(bulb);
    const halo = new THREE.Mesh(new THREE.PlaneGeometry(1.5, 1.5), new THREE.MeshBasicMaterial({
      map: GLOW, color: 0xFFE3BC, transparent: true, opacity: 0.5, blending: THREE.AdditiveBlending, depthWrite: false
    }));
    halo.position.set(0, 2.5, 0.02);
    g.add(halo);
    g.userData.halo = halo;
    return g;
  }
  world.lamps = [lamp(-4.05, 2.55), lamp(4.15, 2.3)];

  /* 가랜드(깃발 줄) — 테라스 뒤 상공 */
  const flagGeo = new THREE.BufferGeometry();
  flagGeo.setAttribute('position', new THREE.Float32BufferAttribute([
    -0.16, 0, 0, 0.16, 0, 0, 0, -0.36, 0
  ], 3));
  flagGeo.computeVertexNormals();
  const flagMat = new THREE.MeshStandardMaterial({ roughness: 0.92, metalness: 0, side: THREE.DoubleSide });
  const rows = [];
  const garlands = [
    { a: [-5.0, 3.55, -4.9], b: [5.0, 3.55, -4.9], sag: 0.55, n: 17 },
    { a: [-5.6, 2.95, 1.2], b: [-3.6, 3.45, -3.4], sag: 0.3, n: 8 },
    { a: [5.9, 2.9, 1.0], b: [3.9, 3.45, -3.4], sag: 0.3, n: 8 }
  ];
  const cols = [new THREE.Color(0xF4F0E7), new THREE.Color(0x6E2530), new THREE.Color(0xC9A45A), new THREE.Color(0x3E8F80)];
  let total = 0;
  garlands.forEach(g => total += g.n);
  const flags = new THREE.InstancedMesh(flagGeo, flagMat, total);
  let fi = 0;
  const fm = new THREE.Matrix4(), fq = new THREE.Quaternion(), fv = new THREE.Vector3(), fs = new THREE.Vector3(1, 1, 1);
  garlands.forEach((g, gi) => {
    const A = new THREE.Vector3(...g.a), B = new THREE.Vector3(...g.b);
    for (let i = 0; i < g.n; i++){
      const t = (i + 0.5) / g.n;
      const p = A.clone().lerp(B, t);
      p.y -= Math.sin(Math.PI * t) * g.sag;
      fv.copy(p);
      fq.setFromAxisAngle(new THREE.Vector3(0, 0, 1), Math.sin(gi + t) * 0.12);
      fm.compose(fv, fq, fs);
      flags.setMatrixAt(fi, fm);
      flags.setColorAt(fi, cols[fi % cols.length]);
      fi++;
    }
  });
  flags.instanceMatrix.needsUpdate = true;
  if (flags.instanceColor) flags.instanceColor.needsUpdate = true;
  flags.computeBoundingSphere();
  flags.castShadow = false; flags.receiveShadow = false;
  root.add(flags);

  /* 줄 — 깃발이 허공에 뜬 것처럼 보이지 않게 */
  const lineMat = new THREE.LineBasicMaterial({ color: 0x7A6748, transparent: true, opacity: 0.5 });
  garlands.forEach(g => {
    const A = new THREE.Vector3(...g.a), B = new THREE.Vector3(...g.b);
    const pts = [];
    for (let i = 0; i <= 26; i++){
      const t = i / 26;
      const p = A.clone().lerp(B, t);
      p.y -= Math.sin(Math.PI * t) * g.sag;
      pts.push(p);
    }
    root.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), lineMat));
  });

  /* 풍선 — 커스텀 부스 옆 */
  const bal = new THREE.Group();
  bal.position.set(2.62, DECK_Y, -1.05);
  root.add(bal);
  const bcols = [0xF4F0E7, 0x8E3B47, 0xC9A45A, 0x4FA091, 0xE8D9BE];
  bcols.forEach((c, i) => {
    const a = (i / bcols.length) * Math.PI * 2;
    const x = Math.cos(a) * 0.24 * (0.5 + Math.random() * 0.6);
    const z = Math.sin(a) * 0.18 * (0.5 + Math.random() * 0.6);
    const h = 1.55 + (i % 3) * 0.22 + Math.random() * 0.1;
    const b = new THREE.Mesh(sphGeo(0.15, 16, 12), std({ color: c, roughness: 0.32, metalness: 0.02 }));
    b.position.set(x, h, z);
    b.scale.set(1, 1.14, 1);
    b.castShadow = true;
    bal.add(b);
    const line = cyl(bal, 0.004, 0.004, h - 0.15, std({ color: 0xD8CDB8, roughness: 0.9 }), x, (h - 0.15) / 2, z, 5);
    line.castShadow = false;
  });

  /* 음표 — 노래 부스 위로 살짝 떠 있는 장식 */
  const nTex = noteTex();
  world.notes = [];
  [[-3.05, 2.62, 3.0, 0.42], [-2.15, 2.9, 2.6, 0.32], [-3.35, 2.95, 2.2, 0.28]].forEach(([x, y, z, s], i) => {
    const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: nTex, transparent: true, opacity: 0.5, depthWrite: false }));
    sp.position.set(x, y, z);
    sp.scale.set(s, s, s);
    root.add(sp);
    world.notes.push(sp);
  });
}

/* ---------- 미니 마스코트 ---------- */
function buildMascot(scale = 1, pose = 'wave'){
  const M = {
    top: std({ color: PAL.wine, roughness: 0.92 }),
    topDk: std({ color: PAL.wineDk, roughness: 0.92 }),
    skin: std({ color: '#F3CFAE', roughness: 0.78 }),
    hair: std({ color: '#2A221D', roughness: 0.85 }),
    pants: std({ color: '#3C3F45', roughness: 0.94 }),
    shoe: std({ color: PAL.ivory, roughness: 0.7 }),
    cup: std({ color: '#26292D', roughness: 0.45, metalness: 0.15 }),
    band: std({ color: PAL.ivory, roughness: 0.5 }),
    eye: std({ color: '#17130F', roughness: 0.25 })
  };
  const root = new THREE.Group();
  root.scale.setScalar(scale);
  const body = new THREE.Group();
  root.add(body);

  blob(body, 0.14, M.pants, 0, 0.15, 0, 1.05, 0.72, 0.9, 18);
  const torso = lathe(body, [[0.02, 0], [0.13, 0.02], [0.15, 0.12], [0.152, 0.3], [0.14, 0.44], [0.10, 0.5], [0.04, 0.52]], M.top, 24);
  torso.scale.set(1.2, 1, 0.86);
  cyl(body, 0.05, 0.055, 0.06, M.skin, 0, 0.55, 0, 14);
  const head = new THREE.Group();
  head.position.set(0, 0.66, 0);
  body.add(head);
  blob(head, 0.19, M.skin, 0, 0, 0, 1, 1.02, 0.96, 22);
  shell(head, 0.195, M.hair, { ts: 0, tl: Math.PI * 0.34, pos: [0, 0, -0.006], scale: [1, 1.02, 1] });
  shell(head, 0.195, M.hair, { ps: Math.PI, pl: Math.PI, ts: Math.PI * 0.16, tl: Math.PI * 0.7, pos: [0, 0, -0.012], scale: [1, 1.02, 1] });
  [-1, 1].forEach(s => {
    blob(head, 0.023, M.eye, s * 0.066, 0.012, 0.172, 1, 1.15, 0.6, 12);
    const hi = blob(head, 0.007, new THREE.MeshBasicMaterial({ color: 0xFFFFFF }), s * 0.073, 0.026, 0.188, 1, 1, 1, 8);
    hi.castShadow = false;
  });
  const smile = mesh(head, new THREE.TorusGeometry(0.026, 0.005, 6, 16, Math.PI * 0.8), std({ color: '#A65B52', roughness: 0.6 }), 0, -0.045, 0.176);
  smile.rotation.z = Math.PI + (Math.PI - Math.PI * 0.8) / 2;
  /* 헤드폰 */
  const band = new THREE.Mesh(new THREE.TorusGeometry(0.205, 0.02, 8, 26, Math.PI), M.band);
  band.position.set(0, 0.01, 0);
  band.scale.set(1, 1, 1.12);
  head.add(band);
  [-1, 1].forEach(s => {
    const cup = cyl(head, 0.075, 0.075, 0.05, M.cup, s * 0.19, 0, 0, 18);
    cup.rotation.z = Math.PI / 2;
    cyl(head, 0.055, 0.055, 0.02, M.topDk, s * 0.163, 0, 0, 18).rotation.z = Math.PI / 2;
  });
  /* 팔 */
  const arms = {};
  [-1, 1].forEach(s => {
    const sh = new THREE.Group();
    sh.position.set(s * 0.17, 0.44, 0);
    body.add(sh);
    mesh(sh, new THREE.CapsuleGeometry(0.055, 0.16, 4, 12), M.top, 0, -0.1, 0);
    blob(sh, 0.06, M.skin, 0, -0.21, 0, 0.95, 1, 0.9, 12);
    arms[s < 0 ? 'L' : 'R'] = sh;
  });
  /* 다리 */
  [-1, 1].forEach(s => {
    const hip = new THREE.Group();
    hip.position.set(s * 0.075, 0.14, 0);
    body.add(hip);
    mesh(hip, new THREE.CapsuleGeometry(0.06, 0.2, 4, 10), M.pants, 0, -0.1, 0);
    blob(hip, 0.075, M.shoe, 0, -0.235, 0.03, 1, 0.62, 1.3, 12);
  });

  if (pose === 'wave'){
    arms.R.rotation.z = -2.2;
    arms.R.rotation.x = -0.25;
    arms.L.rotation.z = 0.22;
    head.rotation.y = 0.12;
  } else if (pose === 'point'){
    arms.R.rotation.x = -1.0;
    arms.R.rotation.z = -0.35;
    arms.L.rotation.z = 0.3;
    head.rotation.y = -0.18;
  } else {
    arms.L.rotation.z = 0.28;
    arms.R.rotation.z = -0.28;
  }
  return root;
}

function buildMascots(root){
  const a = buildMascot(1.16, 'wave');
  a.position.set(1.62, 0, 1.15);
  a.rotation.y = 0.35;
  root.add(a);
  world.mascotA = a;

  const b = buildMascot(1.08, 'point');
  b.position.set(-1.52, 0, 0.95);
  b.rotation.y = 0.55;
  root.add(b);
  world.mascotB = b;
}

/* ---------- 벤치 · 화단 · 이젤 ---------- */
function buildProps(root){
  const woodMat = std({ color: 0xB08A5E, roughness: 0.82, metalness: 0.02 });
  const woodDk = std({ color: 0x8E6C46, roughness: 0.86 });
  const stoneMat = std({ color: 0xE1D3B8, roughness: 0.9, metalness: 0.02 });
  const leafMat = std({ color: 0x6E9C55, roughness: 1, envMapIntensity: 0.15 });

  /* 벤치 */
  function bench(x, z, rotY){
    const g = new THREE.Group();
    g.position.set(x, 0, z);
    g.rotation.y = rotY;
    root.add(g);
    [-0.62, 0.62].forEach(px => {
      box(g, 0.07, 0.42, 0.42, woodDk, px, 0.21, 0);
      box(g, 0.07, 0.42, 0.06, woodDk, px, 0.62, -0.18);
    });
    [-0.1, 0.04].forEach((pz, i) => box(g, 1.42, 0.055, 0.16, woodMat, 0, 0.44, pz, true, true));
    [-0.09, 0.05, 0.19].forEach((py, i) => box(g, 1.42, 0.10, 0.05, woodMat, 0, 0.62 + i * 0.13, -0.18, true, true));
    return g;
  }
  bench(-4.35, 5.35, 0.5);
  bench(4.55, 5.0, -0.5);

  /* 낮은 돌 화단 + 꽃 */
  function bed(x, z, w, d, rotY){
    const g = new THREE.Group();
    g.position.set(x, 0, z);
    g.rotation.y = rotY;
    root.add(g);
    box(g, w, 0.30, d, stoneMat, 0, 0.15, 0, true, true);
    box(g, w - 0.14, 0.05, d - 0.14, std({ color: 0x7C6A4E, roughness: 1 }), 0, 0.30, 0, false, true);
    const n = Math.round(w * 5);
    for (let i = 0; i < n; i++){
      const px = -w / 2 + 0.18 + (w - 0.36) * (i / Math.max(1, n - 1));
      const pz = (Math.random() - 0.5) * (d - 0.3);
      const h = 0.10 + Math.random() * 0.10;
      cyl(g, 0.012, 0.012, h, std({ color: 0x5E8A45, roughness: 1 }), px, 0.30 + h / 2, pz, 6);
      blob(g, 0.055 + Math.random() * 0.02, i % 3 === 0 ? std({ color: 0xF6E7C2, roughness: 0.9 }) : i % 3 === 1 ? std({ color: 0xEFC6BE, roughness: 0.9 }) : std({ color: 0xFAFAF2, roughness: 0.9 }),
        px, 0.30 + h + 0.03, pz, 1, 0.8, 1, 10);
    }
    blob(g, w * 0.36, leafMat, 0, 0.34, 0, 1, 0.35, 0.7, 14);
  }
  bed(-3.05, 6.75, 1.7, 0.62, 0.34);
  bed(3.25, 6.45, 1.7, 0.62, -0.34);
  bed(-4.75, 3.35, 0.62, 1.7, 0.06);
  bed(4.85, 3.05, 0.62, 1.7, -0.06);

  /* 계단 앞 작은 표지 — 스튜디오 월드 */
  const bollard = new THREE.Group();
  bollard.position.set(-2.45, 0, 1.5);
  root.add(bollard);
  cyl(bollard, 0.07, 0.09, 0.72, brassMat(), 0, 0.36, 0, 12);
  const cap = new THREE.Mesh(sphGeo(0.085, 14, 10), new THREE.MeshBasicMaterial({ color: 0xFFF3D6 }));
  cap.position.set(0, 0.78, 0);
  bollard.add(cap);
  const halo = new THREE.Mesh(new THREE.PlaneGeometry(0.7, 0.7), new THREE.MeshBasicMaterial({
    map: GLOW, color: 0xFFE3BC, transparent: true, opacity: 0.45, blending: THREE.AdditiveBlending, depthWrite: false
  }));
  halo.position.set(0, 0.78, 0.01);
  bollard.add(halo);
}

/* ---------- 조명 ---------- */
function buildLights(){
  const hemi = new THREE.HemisphereLight(0xE3EFF8, 0xA89B80, 0.5);
  scene.add(hemi);

  keyLight = new THREE.DirectionalLight(0xFFF3DC, 2.2);
  keyLight.position.set(-8.5, 12.5, 9.5);
  keyLight.target.position.set(0, 0.7, -0.4);
  keyLight.castShadow = true;
  const small = window.innerWidth < 700;
  keyLight.shadow.mapSize.set(small ? 1024 : 2048, small ? 1024 : 2048);
  const sc = keyLight.shadow.camera;
  sc.left = -8.5; sc.right = 8.5; sc.top = 8.5; sc.bottom = -8.5; sc.near = 1; sc.far = 42;
  keyLight.shadow.bias = -0.0006;
  keyLight.shadow.normalBias = 0.03;
  scene.add(keyLight);
  scene.add(keyLight.target);

  const fill = new THREE.DirectionalLight(0xC8DDF2, 0.28);
  fill.position.set(8, 5.5, 6.5);
  scene.add(fill);

  const rim = new THREE.DirectionalLight(0xFFF6E8, 0.22);
  rim.position.set(0, 6.5, -10);
  scene.add(rim);

  /* 바닥 앞쪽을 살짝 데우는 낮은 반사광 — 광장이 허옇게 죽지 않게 */
  const warm = new THREE.DirectionalLight(0xFFE2B8, 0.12);
  warm.position.set(0, 1.6, 12);
  scene.add(warm);
}

function buildWorld(){
  const root = new THREE.Group();
  root.name = 'park';
  scene.add(root);
  world.root = root;

  /* 접지 그림자 텍스처 — 부스 아래 부드러운 타원 */
  const aoTex = new THREE.CanvasTexture((() => {
    const S = 256, c = cv2d(S, S), g = c.getContext('2d');
    const gr = g.createRadialGradient(S / 2, S / 2, S * 0.1, S / 2, S / 2, S / 2);
    gr.addColorStop(0, 'rgba(0,0,0,.5)');
    gr.addColorStop(0.68, 'rgba(0,0,0,.18)');
    gr.addColorStop(1, 'rgba(0,0,0,0)');
    g.fillStyle = gr; g.fillRect(0, 0, S, S);
    return c;
  })());
  world.aoTex = aoTex;

  buildSky(root);
  buildGround(root);
  buildTerrace(root);
  buildGreenery(root);
  buildDecor(root);
  buildProps(root);
  buildMascots(root);
  buildLights();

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
  const unit = new THREE.Group();
  parent.add(unit);

  box(unit, jamb, OPEN_H, WALL_T, white, -(w / 2 + jamb / 2), OPEN_H / 2, zMid);
  box(unit, jamb, OPEN_H, WALL_T, white, (w / 2 + jamb / 2), OPEN_H / 2, zMid);
  box(unit, w + jamb * 2, jamb, WALL_T, white, 0, OPEN_H - jamb / 2, zMid);

  const arch = 0.042;
  box(unit, arch, OPEN_H + arch, 0.012, white, -(w / 2 + arch / 2), (OPEN_H + arch) / 2, 0.005, true, false);
  box(unit, arch, OPEN_H + arch, 0.012, white, (w / 2 + arch / 2), (OPEN_H + arch) / 2, 0.005, true, false);
  box(unit, w + arch * 2, arch, 0.012, white, 0, OPEN_H + arch / 2, 0.005, true, false);

  const transH = 0.15;
  const transY = OPEN_H - jamb - transH / 2;
  box(unit, w - 0.005, transH, 0.055, white, 0, transY, zMid + 0.022);
  box(unit, w - 0.004, 0.012, 0.04, gasket, 0, transY - transH / 2 - 0.006, zMid + 0.022, false, false);

  const leafW = w - 0.028;
  const leafH = OPEN_H - jamb - transH - 0.006;
  const pivot = new THREE.Group();
  pivot.position.set(hinge * (w / 2 - 0.016), 0.014, zMid);
  unit.add(pivot);

  const x0 = hinge > 0 ? -leafW : 0;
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

  const glass = new THREE.Mesh(new THREE.PlaneGeometry(glassW, glassH), glassMat());
  glass.position.set(glassCx, glassCy, 0.023);
  glass.renderOrder = 3;
  pivot.add(glass);
  const glass2 = glass.clone();
  glass2.rotation.y = Math.PI;
  glass2.position.z = -0.023;
  pivot.add(glass2);

  const fr = std({ color: 0x191C1F, roughness: 0.7, metalness: 0.2 });
  box(pivot, glassW + 0.026, 0.012, 0.052, fr, glassCx, glassCy + glassH / 2 + 0.006, 0, false, false);
  box(pivot, glassW + 0.026, 0.012, 0.052, fr, glassCx, glassCy - glassH / 2 - 0.006, 0, false, false);
  box(pivot, 0.012, glassH + 0.026, 0.052, fr, glassCx - glassW / 2 - 0.006, glassCy, 0, false, false);
  box(pivot, 0.012, glassH + 0.026, 0.052, fr, glassCx + glassW / 2 + 0.006, glassCy, 0, false, false);

  const hx = hinge > 0 ? x0 + 0.085 : x0 + leafW - 0.085;
  box(pivot, 0.030, 0.20, 0.008, met, hx, 1.00, 0.030, false, false);
  box(pivot, 0.11, 0.017, 0.020, met, hx + hinge * -0.04, 1.03, 0.044, false, false);

  [0.34, 1.0, 1.60].forEach(y => box(pivot, 0.018, 0.10, 0.022, met, hinge * 0.002, y, -0.026, false, false));

  const spill = new THREE.Mesh(new THREE.PlaneGeometry(glassW - 0.02, glassH - 0.02), new THREE.MeshBasicMaterial({
    color: 0xFFCF9A, transparent: true, opacity: 0.25, blending: THREE.AdditiveBlending, depthWrite: false
  }));
  spill.position.set(glassCx, glassCy, -0.01);
  pivot.add(spill);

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
  mesh(boom, new THREE.TorusGeometry(0.058, 0.005, 8, 24), M.dark, 0, 0.02, -0.43);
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

/* ---- 부스 한 채 ---- */
function buildBooth(b){
  const g = new THREE.Group();
  g.position.set(b.x, b.base, b.z);
  g.rotation.y = b.yaw;
  g.name = 'booth-' + b.key;
  scene.add(g);

  const W = b.w, D = b.d;
  const Wi = W - WALL_T * 2, Di = D - WALL_T * 2;
  const frontZ = D / 2 - WALL_T / 2;
  const backZ = -D / 2 + WALL_T / 2;

  /* ---- 단(스테이지 매트) ---- */
  const plinthMat = std({ color: b.hero ? 0xEEDFC4 : 0xE7DBBF, roughness: 0.8, metalness: 0.03 });
  box(g, W + 0.16, 0.07, D + 0.16, plinthMat, 0, -0.035, 0, false, true);
  const rim = new THREE.Mesh(boxGeo(W + 0.18, 0.012, D + 0.18), brassMat());
  rim.position.set(0, -0.068, 0);
  rim.castShadow = false; rim.receiveShadow = false;
  g.add(rim);

  /* ---- 외벽 ---- */
  const artMat = feltMat(b.art);
  const ext = new THREE.Group();
  g.add(ext);

  box(ext, WALL_T, H_OUT, D - WALL_T * 2, artMat, -(W / 2 - WALL_T / 2), H_OUT / 2, 0);
  box(ext, WALL_T, H_OUT, D - WALL_T * 2, artMat, (W / 2 - WALL_T / 2), H_OUT / 2, 0);
  box(ext, W, H_OUT, WALL_T, artMat, 0, H_OUT / 2, backZ);

  /* 앞벽(문 개구부) — 워크인 때 흐려지는 판 */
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

  /* 앞면 세로 리브 */
  const grooveMat = std({ color: 0x101215, roughness: 0.95 });
  const addGrooves = (xStart, width) => {
    const n = Math.max(1, Math.round(width / 0.30));
    for (let i = 1; i < n; i++){
      box(front, 0.007, OPEN_H - 0.06, 0.006, grooveMat, xStart + (width / n) * i, (OPEN_H - 0.06) / 2, D / 2 + 0.001, false, false);
    }
  };
  addGrooves(xL, pierL);
  addGrooves(dx + DOOR_W / 2, pierR);

  /* 앞면 BEO 놋쇠 배지 — 문 옆 작은 브랜드 판 */
  const badge = new THREE.Mesh(new THREE.PlaneGeometry(0.30, 0.13), new THREE.MeshStandardMaterial({
    color: 0xC9A45A, roughness: 0.34, metalness: 0.75, envMapIntensity: 0.8
  }));
  const badgeSide = pierR > 0.30 ? 1 : -1;
  badge.position.set(dx + badgeSide * (DOOR_W / 2 + 0.20), 1.55, D / 2 + 0.004);
  front.add(badge);
  const badgeBevel = new THREE.Mesh(new THREE.PlaneGeometry(0.26, 0.095), new THREE.MeshBasicMaterial({
    map: logoTex(), transparent: true, opacity: 0.55, depthWrite: false, color: 0x2A2118
  }));
  badgeBevel.position.set(dx + badgeSide * (DOOR_W / 2 + 0.20), 1.55, D / 2 + 0.0055);
  front.add(badgeBevel);

  /* 문 앞 놋쇠 번호 인레이 */
  const inlay = new THREE.Mesh(new THREE.PlaneGeometry(0.42, 0.24), new THREE.MeshStandardMaterial({
    map: numTex(b.idx), roughness: 0.36, metalness: 0.55
  }));
  inlay.rotation.x = -Math.PI / 2;
  inlay.position.set(dx, 0.004, D / 2 + 0.19);
  inlay.receiveShadow = true;
  g.add(inlay);

  /* ---- 문 ---- */
  const door = buildDoor(g, DOOR_W, b.hinge);
  door.position.set(dx, 0, D / 2);

  /* ---- 닫힌 문 너머의 온기 ---- */
  const doorGlow = new THREE.Mesh(new THREE.PlaneGeometry(DOOR_W - 0.04, OPEN_H - 0.12), new THREE.MeshBasicMaterial({
    map: GLOW, color: 0xFFC98C, transparent: true, opacity: 0.28, blending: THREE.AdditiveBlending, depthWrite: false
  }));
  doorGlow.position.set(dx, OPEN_H / 2, D / 2 - WALL_T - 0.02);
  g.add(doorGlow);

  /* ---- 안쪽 ---- */
  const inner = new THREE.Group();
  g.add(inner);
  inner.visible = false;

  const floorT = woodTex(b.floor, '#8E7048', 5);
  const fl = new THREE.Mesh(new THREE.PlaneGeometry(Wi, Di), new THREE.MeshStandardMaterial({
    map: floorT, roughness: 0.7, metalness: 0.02, envMapIntensity: 0.12, color: 0xFFF6E8
  }));
  fl.rotation.x = -Math.PI / 2;
  fl.position.y = 0.012;
  fl.receiveShadow = true;
  inner.add(fl);

  const ceilMat = std({ color: 0xF0ECE2, roughness: 0.9 });
  box(inner, Wi, 0.05, Di, ceilMat, 0, H_IN, 0, false, false);

  const warm = new THREE.MeshBasicMaterial({ color: 0xFFF0D4 });
  const lamp = new THREE.Mesh(new THREE.CircleGeometry(0.085, 24), warm);
  lamp.rotation.x = Math.PI / 2;
  lamp.position.set(0, H_IN - 0.03, 0.05);
  inner.add(lamp);
  const lampRing = new THREE.Mesh(new THREE.TorusGeometry(0.10, 0.008, 8, 26), std({ color: 0xE6E1D5, roughness: 0.5 }));
  lampRing.rotation.x = Math.PI / 2;
  lampRing.position.copy(lamp.position);
  inner.add(lampRing);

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

  const inMat = feltMat(b.art);
  box(inner, 0.02, H_IN - 0.04, Di, inMat, -(Wi / 2 - 0.01), (H_IN - 0.04) / 2, 0, false, false);
  box(inner, 0.02, H_IN - 0.04, Di, inMat, (Wi / 2 - 0.01), (H_IN - 0.04) / 2, 0, false, false);

  const glowPlane = new THREE.Mesh(new THREE.PlaneGeometry(Wi * 0.92, 0.55), new THREE.MeshBasicMaterial({
    map: GLOW, color: 0xFFD9A8, transparent: true, opacity: 0.26, blending: THREE.AdditiveBlending, depthWrite: false
  }));
  glowPlane.position.set(0, H_IN - 0.34, -Di / 2 + 0.075);
  inner.add(glowPlane);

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
    micStand(inner, -0.58, 0.30, 1.34, 0.30);
  } else {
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
    const wash = new THREE.Mesh(new THREE.PlaneGeometry(Wi - 0.12, 0.32), new THREE.MeshBasicMaterial({
      map: GLOW, color: 0xFFD3A0, transparent: true, opacity: 0.3, blending: THREE.AdditiveBlending, depthWrite: false
    }));
    wash.position.set(0, swY + swH / 2 + 0.22, -Di / 2 + 0.10);
    inner.add(wash);
    const ring = new THREE.Mesh(new THREE.RingGeometry(0.40, 0.425, 64), new THREE.MeshBasicMaterial({
      color: 0x5FD0B8, transparent: true, opacity: 0.6, side: THREE.DoubleSide
    }));
    ring.rotation.x = -Math.PI / 2;
    ring.position.set(0, 0.022, 0.46);
    inner.add(ring);
    rig.ring = ring;
    const wire = new THREE.LineSegments(
      new THREE.EdgesGeometry(new THREE.BoxGeometry(0.40, 0.40, 0.40)),
      new THREE.LineBasicMaterial({ color: 0x5FD0B8, transparent: true, opacity: 0.75 })
    );
    wire.position.set(0.02, 1.90, 0.46);
    wire.rotation.set(0.42, 0.62, 0.15);
    inner.add(wire);
    rig.wire = wire;
  }

  /* ---- 문 앞 돌 마당 ---- */
  const apron = new THREE.Mesh(new THREE.CircleGeometry(1.08, 32), new THREE.MeshStandardMaterial({
    map: stoneTex(), color: 0xFFFFFF, roughness: 0.88, metalness: 0.02, envMapIntensity: 0.18
  }));
  apron.rotation.x = -Math.PI / 2;
  apron.position.set(dx, 0.008, D / 2 + 0.62);
  apron.receiveShadow = true;
  g.add(apron);

  /* 구역 링 — 등급별 포인트 색(스테이지 선택 느낌) */
  const zoneRing = new THREE.Mesh(new THREE.RingGeometry(1.03, 1.12, 48), new THREE.MeshBasicMaterial({
    color: new THREE.Color(b.zone || '#4FA391'), transparent: true, opacity: 0.55, side: THREE.DoubleSide, depthWrite: false
  }));
  zoneRing.rotation.x = -Math.PI / 2;
  zoneRing.position.set(dx, 0.012, D / 2 + 0.62);
  g.add(zoneRing);

  /* ---- 접지 그림자(부드러운 타원) ---- */
  const ao = new THREE.Mesh(new THREE.PlaneGeometry(W + 1.2, D + 1.2), new THREE.MeshBasicMaterial({
    map: world.aoTex, transparent: true, opacity: 0.42, depthWrite: false, color: 0x6E6252
  }));
  ao.rotation.x = -Math.PI / 2;
  ao.position.set(0, 0.006, 0.02);
  g.add(ao);

  /* ---- 히트박스(클릭) ---- */
  const hit = new THREE.Mesh(new THREE.BoxGeometry(W + 0.34, H_OUT + 0.2, D + 0.9), new THREE.MeshBasicMaterial({ visible: false }));
  hit.position.set(0, (H_OUT + 0.2) / 2, 0.18);
  hit.userData.booth = b;
  g.add(hit);

  /* 문 위치(월드) — 부스 워크인 카메라 계산용 */
  const c = Math.cos(b.yaw), s = Math.sin(b.yaw);
  const doorWorld = new THREE.Vector3(
    b.x + dx * c + (D / 2) * s,
    b.base,
    b.z - dx * s + (D / 2) * c
  );

  return {
    data: b, group: g, front, frontParts, door, doorGlow, inner, rig, hit,
    W, D, Wi, Di,
    x: b.x, z: b.z, yaw: b.yaw, base: b.base,
    center: new THREE.Vector3(b.x, b.base, b.z),
    doorWorld,
    normal: new THREE.Vector3(Math.sin(b.yaw), 0, Math.cos(b.yaw))
  };
}

/* ============================ [4] 카메라 · 상태 ========================== */

const view = {
  mode: 'overview',
  idx: -1,
  p: 0, pTarget: 0,
  orbitAz: 0, orbitEl: 0, orbitAzT: 0, orbitElT: 0,
  hover: -1,
  parallax: { x: 0, y: 0, tx: 0, ty: 0 },
  active: true
};

let booths = [];
const camPos = new THREE.Vector3();
const camTgt = new THREE.Vector3();
const tmpV = new THREE.Vector3();
const tmpV2 = new THREE.Vector3();

function layoutBooths(){
  booths = BOOTHS.map(b => buildBooth(b));
  /* 배치 전체 경계 — 카메라 중심 계산용 */
  const box3 = new THREE.Box3();
  booths.forEach(bt => {
    const hw = bt.W / 2 + 0.1, hd = bt.D / 2 + 0.1;
    for (const sx of [-1, 1]){
      for (const sz of [-1, 1]){
        const c = Math.cos(bt.yaw), s = Math.sin(bt.yaw);
        const lx = sx * hw, lz = sz * hd;
        box3.expandByPoint(new THREE.Vector3(
          bt.x + lx * c + lz * s, bt.base, bt.z - lx * s + lz * c
        ));
      }
    }
    box3.expandByPoint(new THREE.Vector3(bt.x, bt.base + H_OUT, bt.z));
  });
  world.bounds = box3;
}

/* 화면 비율에 맞춰 «4개 부스가 정중앙에 균형 있게» 들어오는 카메라를 계산한다.
   - 카메라 방향은 정면 고정(좌우 대칭)
   - 상·하단 UI(인트로·독)를 피해 안전 영역 안에 배치
   - 거리(d)를 반복 보정해 경계가 안전 영역에 꼭 맞게 들어오도록 */
function frameSamples(){
  const pts = [];
  booths.forEach(bt => {
    const hw = bt.W / 2 + 0.06, hd = bt.D / 2 + 0.06;
    const c = Math.cos(bt.yaw), s = Math.sin(bt.yaw);
    for (const sx of [-1, 1]){
      for (const sz of [-1, 1]){
        const lx = sx * hw, lz = sz * hd;
        for (const y of [bt.base + 0.05, bt.base + H_OUT + 0.06]){
          pts.push(new THREE.Vector3(bt.x + lx * c + lz * s, y, bt.z - lx * s + lz * c));
        }
      }
    }
  });
  /* 계단 아래 광장 바닥도 살짝 포함 — 앞쪽 여백이 너무 좁아지지 않게 */
  pts.push(new THREE.Vector3(-1.2, 0.05, 3.6));
  pts.push(new THREE.Vector3(1.2, 0.05, 3.6));
  return pts;
}

let ovCache = { key: '', val: null };
let ovLog = null;

/* 화면 비율에 맞춰 «4개 부스가 정중앙에 균형 있게» 들어오는 카메라를 계산한다.
   · 방향은 정면 고정(좌우 대칭), 거리만 조정 → 치우침 없음
   · 상·하단 UI(인트로·독)를 피한 안전 영역 안에 꼭 맞춤
   · 세로 위치는 타깃을 한 번에 옮겨 잡고(진동 없음) 거리를 다시 맞춘다 */
function overviewSetup(){
  const W = window.innerWidth, H = window.innerHeight;
  const key = W + 'x' + H;
  if (ovCache.key === key && ovCache.val) return ovCache.val;

  const aspect = W / Math.max(1, H);
  const portrait = aspect < 0.95;
  const fov = portrait ? 44 : 40;
  const elev = portrait ? 0.37 : 0.335;
  const tgtX = 0.16, tgtY = 1.5, tgtZ = -0.1;

  const padX = portrait ? 0.055 : 0.055;
  const topPad = portrait ? 0.215 : 0.13;
  const botPad = portrait ? 0.245 : 0.19;
  const halfX = 1 - padX * 2;
  const halfY = 1 - topPad - botPad;
  const cyNdc = (topPad - botPad) - (portrait ? 0.06 : 0.0);

  const dir = new THREE.Vector3(0, Math.sin(elev), Math.cos(elev)).normalize();
  const samples = frameSamples();
  const cam = new THREE.PerspectiveCamera(fov, aspect, 0.1, 260);

  function measure(t, d0){
    let d = d0, needX = 1, needY = 1, minY = 1, maxY = -1;
    const v = new THREE.Vector3();
    for (let i = 0; i < 12; i++){
      cam.position.copy(t).addScaledVector(dir, d);
      cam.lookAt(t);
      cam.updateMatrixWorld(true);
      cam.updateProjectionMatrix();
      needX = 0; minY = 1; maxY = -1;
      for (const p of samples){
        v.copy(p).project(cam);
        needX = Math.max(needX, Math.abs(v.x));
        minY = Math.min(minY, v.y);
        maxY = Math.max(maxY, v.y);
      }
      needY = ((maxY - minY) / 2) / halfY;
      const need = Math.max(needX / halfX, needY);
      if (ovLog) ovLog.push({ i, d: +d.toFixed(2), needX: +(needX / halfX).toFixed(2), needY: +needY.toFixed(2), minY: +minY.toFixed(2), maxY: +maxY.toFixed(2) });
      if (Math.abs(need - 1) < 0.004) break;
      d *= need;
    }
    return { d, cy: (minY + maxY) / 2 };
  }

  const tgt = new THREE.Vector3(tgtX, tgtY, tgtZ);
  const halfH = () => Math.tan(fov * Math.PI / 360);

  let r = measure(tgt, portrait ? 18 : 12);
  /* 콘텐츠 세로 중심을 안전 영역 중심(cyNdc)으로 — 타깃을 한 번에 이동 */
  tgt.y += (r.cy - cyNdc) * halfH() * r.d;
  r = measure(tgt, r.d);
  tgt.y += (r.cy - cyNdc) * halfH() * r.d;
  r = measure(tgt, r.d);

  const pos = tgt.clone().addScaledVector(dir, r.d);
  const out = { pos, tgt, fov };
  ovCache = { key, val: out };
  return out;
}

function boothHop(i){
  const bt = booths[i];
  return bt && bt.base > 0 ? 2.1 : 0.55;
}

function boothSetup(i){
  const bt = booths[i];
  if (!bt) return overviewSetup();
  const portrait = window.innerWidth / Math.max(1, window.innerHeight) < 0.95;
  const rad = portrait ? 4.2 : 5.0;
  const n = bt.normal;
  const az = view.orbitAz;
  const dir = n.clone().applyAxisAngle(Y, az);
  const eyeY = bt.base + (portrait ? 1.55 : 1.45) + view.orbitEl * 1.1;
  const tgt = new THREE.Vector3(bt.x, bt.base + (portrait ? 0.5 : 0.95), bt.z);
  const pos = new THREE.Vector3(bt.doorWorld.x, eyeY, bt.doorWorld.z).addScaledVector(dir, rad);
  return { pos, tgt, fov: portrait ? 60 : 46 };
}

function applyCamera(dt){
  const ov = overviewSetup();
  const p = view.p;
  const bset = view.idx >= 0 ? boothSetup(view.idx) : ov;

  const e = easeIO(p);
  tmpV.copy(ov.pos).lerp(bset.pos, e);
  /* 전환 중 앞쪽 부스를 넘어가도록 한 번 띄운다 */
  if (view.idx >= 0) tmpV.y += Math.sin(Math.PI * p) * boothHop(view.idx);
  else tmpV.y += Math.sin(Math.PI * p) * 0.3;

  tmpV.x += view.parallax.x * (1 - p);
  tmpV.y += view.parallax.y * (1 - p);

  camPos.lerp(tmpV, 1 - Math.exp(-dt * 7.5));
  tmpV2.copy(ov.tgt).lerp(bset.tgt, e);
  camTgt.lerp(tmpV2, 1 - Math.exp(-dt * 7.5));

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

    const fade = smooth(0.46, 0.90, t);
    bt.front.visible = fade < 0.99;
    bt.frontParts.forEach(m => {
      m.material.opacity = 1 - fade;
      m.material.depthWrite = fade < 0.35;
      m.material.castShadow = fade < 0.5;
    });
    (bt.door.userData.frameMats || []).forEach(m => {
      m.opacity = 1 - fade;
      m.depthWrite = fade < 0.5;
    });
    bt.door.visible = fade < 0.99;
    if (bt.doorGlow) bt.doorGlow.material.opacity = 0.28 * (1 - smooth(0.05, 0.4, t));

    const open = smooth(0.14, 0.72, t);
    const pv = bt.door.userData.pivot;
    if (pv) pv.rotation.y = bt.data.hinge * DOOR_OPEN * open;
    if (bt.door.userData.spill) bt.door.userData.spill.material.opacity = 0.25 * (1 - open * 0.9);

    const showInner = t > 0.02;
    bt.inner.visible = showInner;
    if (showInner){
      const lit = smooth(0.18, 0.9, t);
      bt.rig.spot.intensity = 36 * lit;
      bt.rig.fill.intensity = 7.5 * lit;
      bt.rig.bounce.intensity = 3.6 * lit;
      if (bt.rig.glowPlane) bt.rig.glowPlane.material.opacity = 0.34 * lit;
      if (bt.rig.ring) bt.rig.ring.material.opacity = 0.55 * lit;
      if (bt.rig.wire) bt.rig.wire.material.opacity = 0.7 * lit;
    }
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

/* ============================ [5] 팻말(등급 안내) ======================== */

const plates = {};   // { el, anchor }

function buildPlates(){
  const wrap = document.getElementById('plates');
  if (!wrap) return;
  wrap.innerHTML = '';
  BOOTHS.forEach((b, i) => {
    const el = document.createElement('button');
    el.type = 'button';
    el.className = 'plate';
    el.dataset.i = String(i);
    el.innerHTML = `<span class="plate-head"><b>${b.idx}</b><span class="plate-name">${b.name}</span></span><span class="plate-f">${b.feature}</span>`;
    el.addEventListener('click', () => setBooth(i));
    wrap.appendChild(el);
    const mobile = window.innerWidth < 900;
    const below = mobile && !b.base;
    if (below) el.classList.add('is-below');
    const c = Math.cos(b.yaw), sn = Math.sin(b.yaw);
    const anchor = below
      ? new THREE.Vector3(b.x + 0.15 * sn, 0.02, b.z + 0.15 * c + (b.d / 2) + 0.95)
      : new THREE.Vector3(b.x, b.base + H_OUT + 0.26, b.z);
    /* 데스크톱은 앞줄 팻말을 바깥으로 밀어 테라스 부스를 가리지 않게 */
    const dx = mobile ? 0 : (b.key === 'ss' ? -86 : b.key === 'ssp' ? 86 : 0);
    plates[b.key] = { el, anchor, below, dx };
  });
  world.plateEls = BOOTHS.map(b => plates[b.key].el);
}

function updatePlates(){
  const wrap = document.getElementById('plates');
  if (!wrap) return;
  const W = window.innerWidth, H = window.innerHeight;
  const dockTop = el.dock ? el.dock.getBoundingClientRect().top : H;
  const limitY = Math.min(H - 8, dockTop - 6);
  const show = view.mode === 'overview' && view.p < 0.35;
  wrap.classList.toggle('is-hidden', !show);
  if (!show) return;

  const v = new THREE.Vector3();
  const items = [];
  BOOTHS.forEach((b, i) => {
    const pl = plates[b.key];
    if (!pl) return;
    v.copy(pl.anchor).project(camera);
    const rect = pl.el.getBoundingClientRect();
    const w = rect.width || 150, h = rect.height || 44;
    let x = (v.x * 0.5 + 0.5) * W + (pl.dx || 0);
    let y = (-v.y * 0.5 + 0.5) * H;
    x = clamp(x, w / 2 + 8, W - w / 2 - 8);
    y = pl.below ? clamp(y, 10, H - h - 10) : clamp(y, h + 12, H - 10);
    items.push({ el: pl.el, x, y, w, h, i, below: pl.below });
  });

  /* 라벨끼리 겹치면 살짝 위로 밀어 준다(모바일 390px 안전) */
  items.sort((a, b) => a.y - b.y);
  for (let k = 0; k < items.length; k++){
    for (let j = 0; j < k; j++){
      const A = items[j], B = items[k];
      const ax0 = A.x - A.w / 2, ax1 = A.x + A.w / 2;
      const bx0 = B.x - B.w / 2, bx1 = B.x + B.w / 2;
      const ay0 = A.below ? A.y : A.y - A.h, ay1 = A.below ? A.y + A.h : A.y;
      const by0 = B.below ? B.y : B.y - B.h, by1 = B.below ? B.y + B.h : B.y;
      const ox = Math.min(ax1, bx1) - Math.max(ax0, bx0);
      const oy = Math.min(ay1, by1) - Math.max(ay0, by0);
      if (ox > 4 && oy > 4) B.y = A.below ? A.y + A.h + 6 : A.y - A.h - 6;
    }
    const it = items[k];
    it.y = it.below
      ? clamp(it.y, 10, Math.min(limitY - it.h, H - it.h - 10))
      : clamp(it.y, it.h + 12, limitY);
  }

  items.forEach(it => {
    const tr = it.below ? 'translate(-50%, 0)' : 'translate(-50%, -100%)';
    it.el.style.transform = `${tr} translate(${it.x.toFixed(1)}px, ${it.y.toFixed(1)}px)`;
    it.el.style.left = '0px';
    it.el.style.top = '0px';
  });
}

/* ============================ [6] UI ==================================== */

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
  el.dock = document.querySelector('.dock');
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

/* ============================ [7] 입력 · 렌더 ============================ */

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
      const lim = 0.4;
      view.orbitAzT = clamp(view.orbitAzT - dx * 0.0035, -lim, lim);
      view.orbitElT = clamp(view.orbitElT + dy * 0.0022, -0.10, 0.24);
      view.active = true;
      invalidate(3);
      return;
    }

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
let clockT = 0;
function loop(t){
  requestAnimationFrame(loop);
  const now = t || performance.now();
  const dt = Math.min(0.05, (now - (lastT || now)) / 1000);
  lastT = now;
  if (!view.active) return;
  clockT += dt;

  view.p += (view.pTarget - view.p) * (1 - Math.exp(-dt * 5.2));
  if (Math.abs(view.pTarget - view.p) < 0.0012) view.p = view.pTarget;
  view.orbitAz += (view.orbitAzT - view.orbitAz) * (1 - Math.exp(-dt * 8));
  view.orbitEl += (view.orbitElT - view.orbitEl) * (1 - Math.exp(-dt * 8));
  view.parallax.x += (view.parallax.tx - view.parallax.x) * (1 - Math.exp(-dt * 4));
  view.parallax.y += (view.parallax.ty - view.parallax.y) * (1 - Math.exp(-dt * 4));

  applyCamera(dt);
  updateBoothVisuals(dt);
  updatePlates();

  /* 음표 · 풍선 살짝 떠 있는 느낌(정지 상태에서도 아주 느린 상승) */
  if (world.notes){
    world.notes.forEach((n, i) => {
      n.position.y += Math.sin(clockT * 1.1 + i) * 0.0006;
    });
  }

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
  const ov = overviewSetup();
  camPos.copy(ov.pos);
  camTgt.copy(ov.tgt);
  camera.position.copy(camPos);
  camera.lookAt(camTgt);
  applyCamera(0.016);
}

/* ============================ [8] 시작 ================================== */

function boot(){
  cacheEls();
  makeRenderer();
  makeScene();
  buildWorld();
  layoutBooths();
  buildPlates();
  resize();
  bindUI();
  bindPointer();

  const ov = overviewSetup();
  camPos.copy(ov.pos);
  camTgt.copy(ov.tgt);
  camera.position.copy(camPos);
  camera.lookAt(camTgt);
  camera.fov = ov.fov;
  camera.updateProjectionMatrix();

  el.bootBar.style.transform = 'scaleX(.62)';
  el.bootTx.innerHTML = '스튜디오 준비 중 <b>02</b>';

  const key = (location.hash || '').replace('#', '');
  const idx = BOOTHS.findIndex(b => b.key === key);
  view.idx = idx;
  if (idx >= 0){
    view.mode = 'booth';
    view.pTarget = 1;
    view.p = 1;
  } else {
    view.p = 0;
  }
  updateBoothVisuals(0.016);
  applyCamera(0.016);
  updatePlates();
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
    scene, camera, renderer, view, booths, BOOTHS, world,
    go: i => setBooth(i), all: setOverview,
    labels: world.plateEls || [],
    snap(i){
      if (i == null || i < 0){ view.mode = 'overview'; view.idx = -1; view.p = 0; view.pTarget = 0; }
      else { view.mode = 'booth'; view.idx = i; view.p = 1; view.pTarget = 1; }
      view.orbitAz = view.orbitAzT = 0; view.orbitEl = view.orbitElT = 0;
      view.parallax.x = view.parallax.y = view.parallax.tx = view.parallax.ty = 0;
      applyCamera(0.5); applyCamera(0.5);
      updateBoothVisuals(0.5);
      updatePlates();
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
    info(){ return { calls: renderer.info.render.calls, tris: renderer.info.render.triangles, textures: renderer.info.memory.textures, geometries: renderer.info.memory.geometries }; },
    fitDebug(){
      ovLog = []; ovCache = { key: '', val: null };
      const out = overviewSetup();
      const log = ovLog; ovLog = null;
      return { log, out: { pos: out.pos.toArray().map(n => +n.toFixed(2)), tgt: out.tgt.toArray().map(n => +n.toFixed(2)), fov: out.fov } };
    },
    /* 4개 부스가 화면에서 차지하는 영역(NDC·px) — 중앙 균형 검증용 */
    frame(){
      const W = window.innerWidth, H = window.innerHeight;
      const v = new THREE.Vector3();
      let x0 = 1, x1 = -1, y0 = 1, y1 = -1;
      const boxes = [];
      booths.forEach(bt => {
        let a0 = 1, a1 = -1, b0 = 1, b1 = -1;
        const c = Math.cos(bt.yaw), s = Math.sin(bt.yaw);
        for (const sx of [-1, 1]) for (const sz of [-1, 1]) for (const y of [bt.base, bt.base + H_OUT]){
          const lx = sx * bt.W / 2, lz = sz * bt.D / 2;
          v.set(bt.x + lx * c + lz * s, y, bt.z - lx * s + lz * c).project(camera);
          a0 = Math.min(a0, v.x); a1 = Math.max(a1, v.x);
          b0 = Math.min(b0, v.y); b1 = Math.max(b1, v.y);
        }
        boxes.push([a0, b0, a1, b1].map(n => +n.toFixed(3)));
        x0 = Math.min(x0, a0); x1 = Math.max(x1, a1);
        y0 = Math.min(y0, b0); y1 = Math.max(y1, b1);
      });
      const px = n => [Math.round((n[0] * 0.5 + 0.5) * W), Math.round((-n[3] * 0.5 + 0.5) * H), Math.round((n[2] * 0.5 + 0.5) * W), Math.round((-n[1] * 0.5 + 0.5) * H)];
      const plateRects = (world.plateEls || []).map(el => { const r = el.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.top), Math.round(r.right), Math.round(r.bottom)]; });
      return {
        bbox: px([x0, y0, x1, y1]),
        centerPx: [Math.round((((x0 + x1) / 2) * 0.5 + 0.5) * W), Math.round(((-(y0 + y1) / 2) * 0.5 + 0.5) * H)],
        screen: [W, H],
        booths: boxes.map(px),
        plates: plateRects,
        cam: { pos: camera.position.toArray().map(n => +n.toFixed(2)), tgt: camTgt.toArray().map(n => +n.toFixed(2)), fov: +camera.fov.toFixed(1) }
      };
    },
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
