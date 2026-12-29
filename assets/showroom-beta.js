/* =========================================================================
   BEO STUDIO SHOWROOM — 3D 쇼룸 (비공개 베타)  ·  v3 «하이엔드 뮤직 스튜디오»
   -------------------------------------------------------------------------
   showroom-beta.html 전용 스크립트. 다른 페이지(configurator*.js 등)와
   코드·상태를 공유하지 않는 독립 파일입니다.

   v4 (2026-12-07 대표님 "쇼룸 아직까지 그래 버퍼링")
   · 실시간 조명 19기 → 4기, 매트 재질 Lambert 화, 터치 MSAA·PCFSoft 제거, 그림자맵 정지
     → 아이패드 GPU 병목 해소. 밝기·영롱함은 전후 평균 차이 0.5% 이내로 유지(발광 플레인·emissive 보정)

   v3 (2026-12-05 대표님 지시 #10557 · #10988)
   · 동물의 숲 스타일 «스튜디오 파크» 폐기 → 어두운 우드·콘크리트·웜 간접조명의
     하이엔드 뮤직 스튜디오 쇼룸
   · 주변 소품: 듀얼 모니터 스피커(스탠드), 프로듀서 믹싱 콘솔, 아웃보드 랙·신디,
     벽면 우드 라인타공·어쿠스틱 디퓨저, 은은한 스튜디오 플로어 조명
   · 3개 부스(슈퍼싱글 · 슈퍼싱글 플러스 · 더블) 중 하나를 누르면
     앞면이 열린 정면 오픈형으로 바뀌며 카메라가 부스 앞으로 시네마틱하게 진입
     (2026-12-06 대표님 지시 #19202 — 열린 문짝이 정면 시야를 가리지 않게 제거)

   구성
   [0] 설정 · 부스 데이터
   [1] 텍스처 · 재질 헬퍼
   [2] 스튜디오 쇼룸(룸·무대·벽·천장·소품·조명)
   [3] 부스(외벽·문·내부 세팅·악기·캐릭터)
   [4] 카메라 · 상태 전환(쇼룸 전체 ↔ 부스 진입)
   [5] 팻말(등급 안내) — 3D 앵커 + HTML 라벨
   [6] UI 바인딩
   [7] 입력 · 렌더 루프 — 화면이 변할 때만 그리는 demand 렌더
   ========================================================================= */

import * as THREE from './three.module.min.js';

/* ============================ [0] 설정 ================================== */

const DOOR_W = 0.86;
const DOOR_SWING = 0.96;       // 문짝이 바깥으로 짧게 열리는 각도(rad ≈ 55°) — 오픈형으로 넘어가며 흐려진다
const H_OUT = 2.10;            // 부스 외부 전체 높이(m)
const H_IN = 1.98;             // 내부 천장 높이(m)
const WALL_T = 0.11;           // 외벽 두께(m)
const OPEN_H = 1.92;           // 문 개구부 높이

/* 쇼룸 룸 치수 — 바닥은 살짝 내려 앉히고 부스는 무대(y=0) 위에 */
const ROOM = {
  hw: 8.4,          // 좌우 벽 x = ±8.4
  zBack: -6.6,      // 뒤벽
  zFront: 15.6,      // 앞(카메라 뒤) — 좌우 스와이프·4기 프레이밍용 여유
  floorY: -0.14,    // 콘크리트 바닥
  ceilY: 4.62,
  platW: 9.0,       // 부스 무대
  platD: 4.90
};

const PAL = {
  wine:'#641C26', wineDk:'#4A1219', ivory:'#F4F0E7', cream:'#EAE2D4',
  ink:'#2B2A28', skin:'#E7C0A0', hair:'#241F1C',
  brass:'#C9A45A', brassHi:'#E2C68E', brassDk:'#8A6B33', teal:'#5FD0B8',
  navy:'#101A2A', navyDk:'#0A121D',
  wall:'#191613', wall2:'#221D19', oak:'#6B4B32', oakDk:'#4A3423',
  floor:'#26231F', graphite:'#17171A', fabric:'#1E1A17', led:'#FFC98E'
};

/* 부스 3종 — 규격은 외경(mm).
   실제 전시장처럼 «앞 왼쪽 → 뒤 오른쪽» 사선으로 깊이를 주고, 각 부스를
   관람객 쪽으로 비스듬히 돌려 세운다(정면 일렬 배치 금지). */
const BOOTHS = [
  {
    key:'ss', idx:'01', en:'SUPER SINGLE', name:'슈퍼싱글',
    feature:'외벽 1중 · 도어 1짝 · 통화·방송·보컬',
    w:1.50, d:1.80, art:'#41464C', slat:'#C9B393', floor:'#C6A47E',
    temp:3000, hinge:1, setup:'vocal', doorX:0.06, doors:'single',
    size:'1,500 × 1,800',
    tags:['통화·1인 방송','더빙·보컬','청력검사'],
    desc:'한 사람이 온전히 몰입하는 가장 작은 부스입니다. 문은 한 짝. 통화와 1인 방송, 더빙, 보컬·성악, 기타 작업, 청력검사실까지 한 사람이 쓰는 용도에 맞춘 구성입니다.',
    note:'부스 안을 드래그하면 시점을 조금씩 돌려 볼 수 있습니다.',
    link:'configurator-beta.html?model=ss&w=1500&d=1800',
    x:-3.02, z:1.24, yaw:-0.20, base:0, zone:'#4FA391', camX:0.20, lookX:-0.12, viewAz:-0.34
  },
  {
    key:'ssp', idx:'02', en:'SUPER SINGLE PLUS', name:'슈퍼싱글 플러스',
    feature:'정면 2중 · 도어 2짝 · 피아노·목관',
    w:2.00, d:2.00, art:'#D6C2A2', slat:'#A08063', floor:'#C6A47E',
    temp:3200, hinge:-1, setup:'piano', doorX:0, doors:'double',
    size:'2,000 × 2,000',
    tags:['색소폰 등 목관','현악·피아노','일반 시간대 관악','미디'],
    desc:'피아노가 들어오는 넓이에 정면을 한 번 더 받쳐 세운 구성입니다. 문은 두 짝. 색소폰 같은 목관악기와 현악, 피아노, 미디 작업, 낮 시간대의 관악 연주까지 한 공간에 담습니다.',
    note:'부스 안을 드래그하면 시점을 조금씩 돌려 볼 수 있습니다.',
    link:'configurator-beta.html?model=ssp&w=2000&d=2000',
    x:-0.34, z:0.02, yaw:-0.32, base:0, zone:'#C29B54', camX:-0.22, lookX:0.16, viewAz:-0.44
  },
  {
    key:'db', idx:'03', en:'DOUBLE', name:'더블',
    feature:'4면 2중 · 도어 2짝 · 그랜드피아노·심야',
    w:2.20, d:2.40, art:'#2A2B2E', slat:'#A08063', floor:'#C6A47E',
    temp:3500, hinge:1, setup:'drum', doorX:0.32, doors:'double',
    size:'2,200 × 2,400',
    tags:['그랜드피아노','큰 금관악기','심야 연주까지 고려','미디'],
    desc:'네 면을 모두 2중으로 세우고 문도 두 짝인 가장 깊은 부스입니다. 그랜드피아노와 큰 금관악기, 미디 작업, 전문 스튜디오, 심야 연주까지 고려한 구성입니다. 드럼은 음량이 커서 별도 상담으로 확인합니다.',
    note:'부스 안을 드래그하면 시점을 조금씩 돌려 볼 수 있습니다.',
    link:'configurator-beta.html?model=db&w=2200&d=2400',
    x:2.78, z:-0.98, yaw:-0.42, base:0, zone:'#8E3B47', camX:0.22, lookX:-0.04, viewAz:-0.54
  },
  {
    key:'custom', idx:'04', en:'BESPOKE', name:'나만의 커스텀',
    feature:'규격·구성 맞춤 설계 · 상담 후 제작',
    w:2.00, d:2.20, art:'#3A2E22', slat:'#C9A45A', floor:'#C6A47E',
    temp:3400, hinge:1, setup:'custom', doorX:0,
    size:'내 공간에 맞춰',
    tags:['규격 맞춤','문·시창 위치','1:1 설계 상담'],
    desc:'정해진 규격 대신 내 방의 폭과 높이에 맞춰 세우는 부스입니다. 벽체 구성과 문·시창 위치를 설계 상담으로 정하고, 3D 시뮬레이터에서 먼저 확인한 뒤 제작합니다.',
    note:'부스 안을 드래그하면 시점을 조금씩 돌려 볼 수 있습니다.',
    link:'configurator-beta.html?model=custom',
    cta:'나만의 부스 커스텀 시작하기',
    tag:'맞춤 설계',
    x:5.95, z:-1.90, yaw:-0.55, base:0, zone:'#C9A45A', camX:0.20, lookX:0.0, viewAz:-0.70
  }
];

/* ============================ [1] 헬퍼 ================================== */

const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const lerp = (a, b, t) => a + (b - a) * t;
const smooth = (a, b, t) => { const x = clamp((t - a) / (b - a), 0, 1); return x * x * (3 - 2 * x); };
const easeIO = t => t * t * (3 - 2 * t);

/* 터치 기기 판정 — 아이폰·아이패드·터치 노트북은 화면 픽셀을 그대로 그리면
   프레임 비용이 커진다. 픽셀비·이방성 상한을 한 단계 낮추고, 마우스 데스크톱은
   기존 화질(1.85 · 8x)을 그대로 둔다. 2026-12-07 대표님 "아이패드가 아이폰보다 느리다" */
function isTouchDevice(){
  return (navigator.maxTouchPoints || 0) > 0
    || (window.matchMedia && matchMedia('(pointer: coarse)').matches)
    || window.innerWidth < 1100;
}
function pixelRatioCap(){ return isTouchDevice() ? 2.0 : 1.85; }
/* 화면 전체 캔버스 픽셀 예산 — 정식 3D 와 같은 기준(터치 3.0M · PC 5.6M).
   아이패드 세로(820×1180)에서 상한 2.0 을 그대로 쓰면 3.9M 픽셀로 예산을 넘어
   그림자·환경반사가 겹칠 때 프레임이 떨어졌습니다. (2026-12-19) */
function pixelRatioFor(w, h){
  const dpr = Math.min(window.devicePixelRatio || 1, pixelRatioCap());
  const cap = isTouchDevice() ? 3.0e6 : 5.6e6;
  return Math.max(0.75, Math.min(dpr, Math.sqrt(cap / Math.max(1, w * h))));
}
/* MSAA·그림자 필터처럼 «보이는 품질»을 낮추는 판단은 진짜 터치 기기에서만 한다
   (좁은 데스크톱 창까지 끄면 계단이 보인다) */
function isCoarsePointer(){
  return (navigator.maxTouchPoints || 0) > 0
    || !!(window.matchMedia && matchMedia('(pointer: coarse)').matches);
}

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
    const n = (Math.random() * 2 - 1) * 13;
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

/* Lambert 로 바꿔 잃은 룸 앰비언트를 메우는 emissive 세기(기본색 대비) */
const LAMBERT_AMB = 0.035;
/* --- 재질 --- */
/* 매트한 면(펠트·우드·천장·벽·플린스)은 Lambert 로 만든다.
   Standard 의 픽셀당 GGX 스페큘러·환경맵 샘플이 사라져 아이패드에서 가장 큰 비용인
   «픽셀 세이더»가 가벼워진다. 거칠기 0.9 짜리 면은 반사가 거의 없어 눈에 보이는 차이가
   없고, 금속(brass·steel)·유리·광택 바닥처럼 반사가 보이는 면만 Standard 로 남긴다. */
function std(opts){
  const o = Object.assign({ roughness: 0.9, metalness: 0, envMapIntensity: 0.3 }, opts);
  if ((o.metalness || 0) <= 0.2 && (o.roughness == null ? 0.9 : o.roughness) >= 0.55){
    /* Standard 에서 환경맵이 항상 더해 주던 «룸 앰비언트»를 emissive 로 옮겨 받는다 —
       세기만큼 픽셀당 비용이 늘지 않는 유일한 «빛»이다(조명 루프에 안 들어간다). */
    const em = o.emissive != null ? o.emissive : new THREE.Color(o.color == null ? 0xffffff : o.color).multiplyScalar(LAMBERT_AMB);
    return new THREE.MeshLambertMaterial({
      color: o.color, map: o.map || null, emissive: em,
      transparent: !!o.transparent, opacity: o.opacity == null ? 1 : o.opacity,
      side: o.side || THREE.FrontSide, depthWrite: o.depthWrite !== false,
      alphaTest: o.alphaTest || 0
    });
  }
  return new THREE.MeshStandardMaterial(o);
}
function feltMat(hex){
  return std({ color: 0xffffff, map: feltTex(hex), roughness: 0.97, metalness: 0, envMapIntensity: 0.22 });
}
function metalMat(dark = false){
  return dark
    ? new THREE.MeshStandardMaterial({ color: 0x2A2E33, metalness: 0.78, roughness: 0.36, envMapIntensity: 1.1 })
    : new THREE.MeshStandardMaterial({ color: 0xBFC5CA, metalness: 0.95, roughness: 0.16, envMapIntensity: 1.5 });
}
function brassMat(){
  return new THREE.MeshStandardMaterial({ color: 0xCBAA64, metalness: 0.92, roughness: 0.26, envMapIntensity: 1.35 });
}
function whiteMat(){ return new THREE.MeshStandardMaterial({ color: 0xEFE9DD, roughness: 0.52, metalness: 0.02, envMapIntensity: 0.35 }); }
function glassMat(){
  return new THREE.MeshStandardMaterial({
    color: 0xB8CBCE, roughness: 0.05, metalness: 0.18,
    transparent: true, opacity: 0.17, envMapIntensity: 2.1,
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

/* ============================ [2] 스튜디오 쇼룸 =========================== */

let renderer, scene, camera, canvas;
let keyLight;
const world = {};

/* --- 콘크리트(마이크로시멘트) 바닥 --- */
function concreteTex(){
  const S = 512, c = cv2d(S, S), g = c.getContext('2d');
  g.fillStyle = '#26231F'; g.fillRect(0, 0, S, S);
  for (let i = 0; i < 90; i++){
    const x = Math.random() * S, y = Math.random() * S, r = 12 + Math.random() * 70;
    const gr = g.createRadialGradient(x, y, 0, x, y, r);
    const light = Math.random() > 0.5;
    gr.addColorStop(0, light ? 'rgba(88,80,70,.10)' : 'rgba(8,7,6,.14)');
    gr.addColorStop(1, 'rgba(0,0,0,0)');
    g.fillStyle = gr; g.beginPath(); g.arc(x, y, r, 0, Math.PI * 2); g.fill();
  }
  const img = g.getImageData(0, 0, S, S), d = img.data;
  for (let i = 0; i < d.length; i += 4){
    const n = (Math.random() * 2 - 1) * 9;
    d[i] += n; d[i + 1] += n; d[i + 2] += n;
  }
  g.putImageData(img, 0, 0);
  g.strokeStyle = 'rgba(6,5,4,.55)'; g.lineWidth = 3;
  g.strokeRect(0.5, 0.5, S - 1, S - 1);
  return tex(c, { rep: [5, 4.6] });
}

/* --- 우드 패널(세로 결) --- */
function oakTex(base = '#5A3E29', grain = '#2B1A0F'){
  return woodTex(base, grain, 4, true);
}

/* --- 발광 띠 + 번짐 --- */
function ledStrip(parent, w, h, d, x, y, z, color = 0xFFC98E, glowSize = null, glowOp = 0.5, rotY = 0){
  const m = new THREE.Mesh(boxGeo(w, h, d), new THREE.MeshBasicMaterial({ color }));
  m.position.set(x, y, z);
  parent.add(m);
  if (glowSize){
    const g = new THREE.Mesh(new THREE.PlaneGeometry(glowSize[0], glowSize[1]), new THREE.MeshBasicMaterial({
      map: GLOW, color, transparent: true, opacity: glowOp, blending: THREE.AdditiveBlending, depthWrite: false
    }));
    g.position.set(x, y + (glowSize[2] || 0), z + (glowSize[3] || 0));
    g.rotation.y = rotY;
    parent.add(g);
    return g;
  }
  return m;
}

function makeRenderer(){
  canvas = document.getElementById('stage');
  /* 터치 기기(아이패드·아이폰)는 MSAA 를 끈다 — 화면 전체 픽셀에 곱해지는 비용이
     크고, 픽셀비 1.5 로 이미 충분히 매끄럽다. 데스크톱은 그대로 켠다. */
  const touch = isCoarsePointer();
  /* 주석대로 터치 기기는 MSAA 를 끕니다 — 예전 코드는 antialias:true 가 고정이라
     아이패드·아이폰에서 화면 전체 픽셀에 MSAA 비용을 그대로 냈습니다 (2026-12-19). */
  renderer = new THREE.WebGLRenderer({ canvas, antialias: !touch, powerPreference: 'high-performance' });
  renderer.setPixelRatio(pixelRatioFor(window.innerWidth, window.innerHeight));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.06;
  renderer.shadowMap.enabled = true;
  /* PCFSoft 는 그림자 한 점당 탭이 더 많다 — 터치는 PCF 로 낮추고 해상도도 줄인다 */
  renderer.shadowMap.type = touch ? THREE.PCFShadowMap : THREE.PCFSoftShadowMap;
  renderer.shadowMap.autoUpdate = false;
  maxAniso = Math.min(isTouchDevice() ? 4 : 8, renderer.capabilities.getMaxAnisotropy());
}

function makeScene(){
  scene = new THREE.Scene();
  scene.environment = envEquirect();
  scene.fog = new THREE.Fog(0x0B0A09, 15, 38);

  camera = new THREE.PerspectiveCamera(38, 1, 0.06, 90);
  camera.position.set(0, 5.4, 12);
  camera.lookAt(0, 1.3, 0);

  GLOW = glowTex();
}

/* --- 환경 반사(어두운 룸 + 웜 하이라이트) --- */
function envEquirect(){
  const W = 512, H = 256, c = cv2d(W, H), g = c.getContext('2d');
  const gr = g.createLinearGradient(0, 0, 0, H);
  gr.addColorStop(0, '#15120F');
  gr.addColorStop(0.46, '#2A2320');
  gr.addColorStop(0.56, '#3A2C22');
  gr.addColorStop(1, '#0C0A09');
  g.fillStyle = gr; g.fillRect(0, 0, W, H);
  /* 천장 스트립 · 뒤벽 코브 */
  g.fillStyle = 'rgba(255,196,132,.75)';
  g.fillRect(W * 0.06, H * 0.30, W * 0.22, H * 0.022);
  g.fillRect(W * 0.44, H * 0.30, W * 0.20, H * 0.022);
  g.fillStyle = 'rgba(255,178,110,.45)';
  g.fillRect(W * 0.02, H * 0.555, W * 0.34, H * 0.02);
  g.fillStyle = 'rgba(150,190,220,.18)';
  g.fillRect(W * 0.62, H * 0.34, W * 0.16, H * 0.03);
  const t = new THREE.CanvasTexture(c);
  t.mapping = THREE.EquirectangularReflectionMapping;
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

/* ---------- 룸 — 바닥 · 천장 · 뒤벽 · 옆벽 ---------- */
function buildRoom(root){
  const floorMat = new THREE.MeshStandardMaterial({
    map: concreteTex(), color: 0xFFFFFF, roughness: 0.46, metalness: 0.06, envMapIntensity: 1.25
  });
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(ROOM.hw * 2, ROOM.zFront - ROOM.zBack), floorMat);
  floor.rotation.x = -Math.PI / 2;
  floor.position.set(0, ROOM.floorY, (ROOM.zFront + ROOM.zBack) / 2);
  floor.receiveShadow = true;
  root.add(floor);
  world.floor = floor;

  /* 천장 */
  const ceil = new THREE.Mesh(new THREE.PlaneGeometry(ROOM.hw * 2, ROOM.zFront - ROOM.zBack), std({ color: 0x121110, roughness: 0.95, envMapIntensity: 0.1 }));
  ceil.rotation.x = Math.PI / 2;
  ceil.position.set(0, ROOM.ceilY, (ROOM.zFront + ROOM.zBack) / 2);
  root.add(ceil);

  /* 천장 선형 조명 3기 */
  const steel = metalMat(true);
  [-4.1, 0, 4.1].forEach((x) => {
    box(root, 4.00, 0.07, 0.14, steel, x, ROOM.ceilY - 0.10, 1.35, false, false);
    const face = new THREE.Mesh(new THREE.PlaneGeometry(3.88, 0.11), new THREE.MeshBasicMaterial({ color: 0xFFE0B4 }));
    face.rotation.x = Math.PI / 2;
    face.position.set(x, ROOM.ceilY - 0.141, 1.35);
    root.add(face);
    const halo = new THREE.Mesh(new THREE.PlaneGeometry(4.8, 0.9), new THREE.MeshBasicMaterial({
      map: GLOW, color: 0xFFC98E, transparent: true, opacity: 0.34, blending: THREE.AdditiveBlending, depthWrite: false
    }));
    halo.rotation.x = Math.PI / 2;
    halo.position.set(x, ROOM.ceilY - 0.15, 1.35);
    root.add(halo);
  });

  /* 천장 트랙 + 스포트 하우징(장식) */
  box(root, 12.6, 0.05, 0.07, steel, 0, ROOM.ceilY - 0.05, -2.55, false, false);
  [-4.6, -2.3, 0, 2.3, 4.6].forEach(x => {
    const g = new THREE.Group();
    g.position.set(x, ROOM.ceilY - 0.12, -2.55);
    root.add(g);
    cyl(g, 0.055, 0.07, 0.16, steel, 0, 0, 0, 16);
    const lens = new THREE.Mesh(new THREE.CircleGeometry(0.045, 16), new THREE.MeshBasicMaterial({ color: 0xFFD9A6 }));
    lens.rotation.x = Math.PI / 2;
    lens.position.y = -0.085;
    g.add(lens);
  });
}

function buildBackWall(root){
  const z = ROOM.zBack;
  /* 벽체 */
  box(root, ROOM.hw * 2, 5.0, 0.26, std({ color: 0x161310, roughness: 0.96 }), 0, 2.36, z - 0.14, false, true);

  /* 우드 라인타공 필 — 수직 핀. 뒤벽 워시 스포트를 지웠으므로 핀에 약한 자기발광을 준다
     (조명 루프를 돌지 않는 «번진 빛» — 실제 워시와 같은 따뜻한 톤만으로 밝기를 유지) */
  const finTex = oakTex('#5A3E29', '#2A190E');
  const finMat = new THREE.MeshStandardMaterial({
    map: finTex, color: 0xFFFFFF, roughness: 0.55, metalness: 0.04, envMapIntensity: 0.5,
    emissive: 0xFFFFFF, emissiveMap: finTex, emissiveIntensity: 0.34
  });
  const backPanel = box(root, 11.4, 3.46, 0.05, std({ color: 0x0C0A08, roughness: 1 }), 0, 1.73, z + 0.06, false, true);
  backPanel.receiveShadow = true;
  const fins = 56, span = 11.0;
  for (let i = 0; i < fins; i++){
    const x = -span / 2 + (i + 0.5) * (span / fins);
    box(root, 0.048, 3.42, 0.11, finMat, x, 1.73, z + 0.16, false, false);
  }
  /* 핀 사이 어두운 홈 */
  box(root, span, 0.06, 0.06, std({ color: 0x080706, roughness: 1 }), 0, 0.03, z + 0.19, false, false);

  /* 코브 — 하단·상단 웜 LED */
  ledStrip(root, span + 0.4, 0.03, 0.03, 0, 0.10, z + 0.245, 0xFFC07A);
  const wash = new THREE.Mesh(new THREE.PlaneGeometry(span + 0.9, 3.30), new THREE.MeshBasicMaterial({
    map: GLOW, color: 0xFFB877, transparent: true, opacity: 0.32, blending: THREE.AdditiveBlending, depthWrite: false
  }));
  wash.position.set(0, 1.55, z + 0.30);
  root.add(wash);
  ledStrip(root, span + 0.4, 0.02, 0.03, 0, 3.50, z + 0.245, 0xFFC98E);
  const wash2 = new THREE.Mesh(new THREE.PlaneGeometry(span + 0.4, 1.05), new THREE.MeshBasicMaterial({
    map: GLOW, color: 0xFFC98E, transparent: true, opacity: 0.18, blending: THREE.AdditiveBlending, depthWrite: false
  }));
  wash2.position.set(0, 3.14, z + 0.30);
  wash2.scale.y = -0.75;
  root.add(wash2);

  /* 상단 브랜드 — 놋쇠 워드마크 */
  const mark = new THREE.Mesh(new THREE.PlaneGeometry(2.1, 0.92), new THREE.MeshBasicMaterial({
    map: logoTex(), color: 0xD8B476, transparent: true, opacity: 0.82, depthWrite: false
  }));
  mark.position.set(1.35, 4.06, z + 0.06);
  root.add(mark);
  const sub = new THREE.Mesh(new THREE.PlaneGeometry(3.1, 0.12), new THREE.MeshBasicMaterial({ color: 0x8A6B33 }));
  sub.position.set(1.35, 3.80, z + 0.06);
  root.add(sub);

  /* 스카이라인 디퓨저 2판 — 양 끝 */
  [-7.0, 7.0].forEach((cx) => {
    const g = new THREE.Group();
    g.position.set(cx, 0, z + 0.30);
    root.add(g);
    const cols = 11, rows = 9, cw = 0.165, ch = 0.26;
    const geo = new THREE.BoxGeometry(1, 1, 1);
    [-1, 1].forEach((tone) => {
      const mat = std({ color: tone > 0 ? 0x4A3524 : 0x5E4530, roughness: 0.66, metalness: 0.04, envMapIntensity: 0.28 });
      const n = Math.ceil(cols * rows / 2);
      const inst = new THREE.InstancedMesh(geo, mat, n);
      const m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), v = new THREE.Vector3(), s = new THREE.Vector3();
      let k = 0;
      for (let i = 0; i < cols; i++){
        for (let j = 0; j < rows; j++){
          if (((i + j) % 2 ? 1 : -1) !== tone) continue;
          const depth = 0.05 + ((i * 7 + j * 13) % 6) * 0.032;
          v.set((i - (cols - 1) / 2) * cw, 0.95 + j * ch, depth / 2);
          s.set(cw - 0.018, ch - 0.018, depth);
          m4.compose(v, q, s);
          inst.setMatrixAt(k++, m4);
        }
      }
      inst.count = k;
      inst.instanceMatrix.needsUpdate = true;
      inst.computeBoundingSphere();
      inst.castShadow = true; inst.receiveShadow = true;
      g.add(inst);
    });
    box(g, cols * cw + 0.10, rows * ch + 0.10, 0.03, std({ color: 0x0C0A08, roughness: 1 }), 0, 0.95 + (rows * ch) / 2 - 0.05, -0.01, false, true);
    /* 디퓨저 위 아래 웜 워시 */
    ledStrip(g, cols * cw, 0.02, 0.02, 0, 0.86, 0.06, 0xFFC98E);
  });
}

function buildSideWalls(root){
  const fabric = feltMat('#221D19');
  const frame = new THREE.MeshStandardMaterial({ color: 0x4A3423, roughness: 0.6, metalness: 0.04, envMapIntensity: 0.35 });
  [-1, 1].forEach((side) => {
    const x = side * ROOM.hw;
    box(root, 0.26, 5.0, ROOM.zFront - ROOM.zBack, std({ color: 0x17130F, roughness: 0.96 }), x + side * 0.13, 2.36, (ROOM.zFront + ROOM.zBack) / 2, false, true);
    /* 어쿠스틱 패널 5판 */
    for (let i = 0; i < 5; i++){
      const z = -4.55 + i * 2.32;
      const p = new THREE.Group();
      p.position.set(x - side * 0.01, 0, z);
      root.add(p);
      box(p, 0.06, 2.86, 2.10, fabric, 0, 1.62, 0, false, true);
      box(p, 0.05, 0.05, 2.16, frame, -side * 0.012, 3.07, 0, false, false);
      box(p, 0.05, 0.05, 2.16, frame, -side * 0.012, 0.17, 0, false, false);
      box(p, 0.05, 2.86, 0.05, frame, -side * 0.012, 1.62, 1.06, false, false);
      box(p, 0.05, 2.86, 0.05, frame, -side * 0.012, 1.62, -1.06, false, false);
      /* 패널 상단 코브 */
      box(p, 0.03, 0.02, 1.98, new THREE.MeshBasicMaterial({ color: 0xFFC07A }), -side * 0.02, 3.02, 0, false, false);
    }
    /* 바닥 걸레받이 */
    box(root, 0.05, 0.12, ROOM.zFront - ROOM.zBack, std({ color: 0x0B0908, roughness: 0.9 }), x - side * 0.02, 0.06, (ROOM.zFront + ROOM.zBack) / 2, false, false);
  });
}

/* ---------- 무대 — 부스가 놓이는 낮은 우드 데크 ---------- */
function buildStage(root){
  const deck = new THREE.MeshStandardMaterial({
    map: oakTex('#3B2A1D', '#1E130B'), color: 0xB9A68E, roughness: 0.36, metalness: 0.07, envMapIntensity: 0.8
  });
  const plat = box(root, ROOM.platW, 0.14, ROOM.platD, deck, 0, -0.07, 0, false, true);
  plat.receiveShadow = true;
  /* 놋쇠 앞 테두리 */
  box(root, ROOM.platW, 0.022, 0.022, brassMat(), 0, -0.005, ROOM.platD / 2, false, false);
  /* 앞면 LED + 바닥 번짐 */
  ledStrip(root, ROOM.platW - 0.6, 0.010, 0.010, 0, -0.098, ROOM.platD / 2 + 0.010, 0xE8A868);
  const glow = new THREE.Mesh(new THREE.PlaneGeometry(ROOM.platW - 0.6, 0.8), new THREE.MeshBasicMaterial({
    map: GLOW, color: 0xFFB877, transparent: true, opacity: 0.09, blending: THREE.AdditiveBlending, depthWrite: false
  }));
  glow.position.set(0, ROOM.floorY + 0.012, ROOM.platD / 2 + 0.34);
  glow.rotation.x = -Math.PI / 2;
  root.add(glow);
  /* 무대 위 부스 사이 놋쇠 인레이 */
  [-1.76, 1.76].forEach(z => box(root, ROOM.platW - 0.4, 0.004, 0.012, brassMat(), 0, 0.002, z, false, false));
}

/* ---------- 아웃보드 랙 · 신디사이저 ---------- */


/* ---------- 모니터 스피커 (스탠드 포함) ---------- */
function studioMonitor(parent, x, z, rotY = 0, s = 1){
  const g = new THREE.Group();
  g.position.set(x, ROOM.floorY, z);
  g.rotation.y = rotY;
  g.scale.setScalar(s);
  parent.add(g);
  const steel = metalMat(true);
  const cab = new THREE.MeshStandardMaterial({ color: 0x141416, roughness: 0.42, metalness: 0.12, envMapIntensity: 0.7 });
  const coneMat = new THREE.MeshStandardMaterial({ color: 0x0B0B0C, roughness: 0.7, metalness: 0.05 });
  const coneRim = new THREE.MeshStandardMaterial({ color: 0x9EA2A6, metalness: 0.85, roughness: 0.35, envMapIntensity: 1.0 });
  /* 스탠드 */
  cyl(g, 0.19, 0.22, 0.035, steel, 0, 0.018, 0, 20);
  cyl(g, 0.032, 0.032, 1.02, steel, 0, 0.53, 0, 14);
  box(g, 0.20, 0.035, 0.18, steel, 0, 1.06, 0, true, false);
  /* 캐비닛 */
  const cabH = 0.42;
  box(g, 0.28, cabH, 0.32, cab, 0, 1.06 + 0.03 + cabH / 2, 0);
  /* 우퍼 + 트위터 */
  const wf = cyl(g, 0.088, 0.088, 0.028, coneMat, 0, 1.23, 0.163, 28);
  wf.rotation.x = Math.PI / 2;
  const wr = new THREE.Mesh(new THREE.TorusGeometry(0.091, 0.007, 8, 32), coneRim);
  wr.position.set(0, 1.23, 0.172);
  g.add(wr);
  const cap = cyl(g, 0.030, 0.030, 0.016, coneRim, 0, 1.23, 0.176, 20);
  cap.rotation.x = Math.PI / 2;
  const tw = cyl(g, 0.040, 0.040, 0.022, coneMat, 0, 1.455, 0.163, 24);
  tw.rotation.x = Math.PI / 2;
  const tr = new THREE.Mesh(new THREE.TorusGeometry(0.043, 0.005, 8, 26), coneRim);
  tr.position.set(0, 1.455, 0.170);
  g.add(tr);
  box(g, 0.006, 0.006, 0.004, new THREE.MeshBasicMaterial({ color: 0x6FE3C8 }), 0.105, 1.50, 0.163, false, false);
  box(g, 0.10, 0.018, 0.004, new THREE.MeshBasicMaterial({ color: 0x9EA2A6 }), 0, 1.10, 0.163, false, false);
  return g;
}

/* ---------- 프로듀서 믹싱 데스크 · 콘솔 ---------- */
function buildConsole(root){
  const g = new THREE.Group();
  g.position.set(2.05, ROOM.floorY, 3.25);
  g.rotation.y = -0.12;
  g.scale.setScalar(0.9);
  root.add(g);
  world.console = g;

  const wood = new THREE.MeshStandardMaterial({ map: oakTex('#4A3423', '#22150C'), color: 0xFFFFFF, roughness: 0.5, metalness: 0.04, envMapIntensity: 0.5 });
  const steel = metalMat(true);
  const gear = std({ color: 0x191A1C, roughness: 0.55, metalness: 0.2 });
  const gearHi = std({ color: 0x2A2C2F, roughness: 0.45, metalness: 0.25 });

  /* 데스크 — 우드 상판 + 스틸 프레임 */
  box(g, 2.60, 0.06, 0.98, wood, 0, 0.76, 0);
  [-1, 1].forEach(sd => {
    box(g, 0.05, 0.73, 0.88, steel, sd * 1.20, 0.36, 0, true, false);
    box(g, 0.05, 0.05, 0.88, steel, sd * 1.20, 0.05, 0, true, false);
  });
  box(g, 2.30, 0.04, 0.04, steel, 0, 0.13, -0.38, true, false);
  /* 케이블 트레이 */
  box(g, 2.10, 0.05, 0.10, std({ color: 0x0D0D0E, roughness: 0.9 }), 0, 0.62, -0.30, false, false);

  /* 콘솔(믹서) — 기울어진 컨트롤 서피스 */
  const cs = new THREE.Group();
  cs.position.set(0, 0.815, -0.02);
  cs.rotation.x = -0.13;
  g.add(cs);
  box(cs, 1.62, 0.09, 0.60, gear, 0, 0, 0);
  box(cs, 1.56, 0.004, 0.54, gearHi, 0, 0.048, 0);
  /* 페이더 24 · 노브 48 · 버튼 — 인스턴스 */
  const faderGeo = new THREE.BoxGeometry(0.014, 0.012, 0.052);
  const faderMat = std({ color: 0xD9D4C8, roughness: 0.5 });
  const faders = new THREE.InstancedMesh(faderGeo, faderMat, 24);
  const m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), v = new THREE.Vector3(), sc = new THREE.Vector3(1, 1, 1);
  let k = 0;
  for (let r = 0; r < 2; r++) for (let i = 0; i < 12; i++){
    v.set(-0.72 + i * 0.131, 0.052, 0.09 - r * 0.22);
    m4.compose(v, q, sc);
    faders.setMatrixAt(k++, m4);
  }
  faders.instanceMatrix.needsUpdate = true;
  faders.castShadow = false;
  cs.add(faders);
  const slotGeo = new THREE.BoxGeometry(0.006, 0.004, 0.12);
  const slots = new THREE.InstancedMesh(slotGeo, std({ color: 0x080808, roughness: 0.9 }), 24);
  k = 0;
  for (let r = 0; r < 2; r++) for (let i = 0; i < 12; i++){
    v.set(-0.72 + i * 0.131, 0.049, 0.09 - r * 0.22);
    m4.compose(v, q, sc);
    slots.setMatrixAt(k++, m4);
  }
  slots.instanceMatrix.needsUpdate = true;
  cs.add(slots);
  const knobGeo = new THREE.CylinderGeometry(0.0085, 0.0085, 0.012, 8);
  const knobs = new THREE.InstancedMesh(knobGeo, std({ color: 0xB9B3A6, roughness: 0.4, metalness: 0.3 }), 48);
  k = 0;
  for (let r = 0; r < 2; r++) for (let i = 0; i < 24; i++){
    v.set(-0.72 + i * 0.0655, 0.055, -0.10 - r * 0.10);
    m4.compose(v, q, sc);
    knobs.setMatrixAt(k++, m4);
  }
  knobs.instanceMatrix.needsUpdate = true;
  cs.add(knobs);
  const ledGeo = new THREE.SphereGeometry(0.0045, 6, 4);
  const leds = new THREE.InstancedMesh(ledGeo, new THREE.MeshBasicMaterial({ color: 0xFFB271 }), 30);
  k = 0;
  for (let i = 0; i < 30; i++){
    v.set(-0.74 + i * 0.052, 0.054, -0.24 + (i % 2 ? 0.012 : -0.012));
    m4.compose(v, q, sc);
    leds.setMatrixAt(k++, m4);
  }
  leds.instanceMatrix.needsUpdate = true;
  cs.add(leds);

  /* 스크린 2기 — 암 + 발광 패널 */
  [-1, 1].forEach(sx => {
    const arm = new THREE.Group();
    arm.position.set(sx * 0.44, 0.80, -0.30);
    g.add(arm);
    cyl(arm, 0.020, 0.024, 0.34, steel, 0, 0.17, 0, 12);
    box(arm, 0.05, 0.05, 0.16, steel, 0, 0.34, 0.06, false, false);
    const panel = new THREE.Group();
    panel.position.set(0, 0.52, 0.02);
    panel.rotation.x = -0.10;
    panel.rotation.y = -sx * 0.10;
    arm.add(panel);
    box(panel, 0.62, 0.37, 0.028, gear, 0, 0, 0, false, false);
    const face = new THREE.Mesh(new THREE.PlaneGeometry(0.585, 0.335), new THREE.MeshStandardMaterial({
      map: screenTex(), roughness: 0.35, emissive: new THREE.Color('#3A2A20'), emissiveIntensity: 0.75, emissiveMap: screenTex()
    }));
    face.position.set(0, 0, 0.016);
    panel.add(face);
  });

  /* 컴퓨터 키보드 · 마우스 · 헤드폰 */
  box(g, 0.42, 0.018, 0.14, gear, 0.42, 0.80, 0.30, false, false);
  box(g, 0.06, 0.022, 0.10, gearHi, 0.78, 0.797, 0.30, false, false);
  const hp = new THREE.Group();
  hp.position.set(1.00, 0.80, 0.16);
  g.add(hp);
  const band = new THREE.Mesh(new THREE.TorusGeometry(0.075, 0.012, 8, 22, Math.PI), std({ color: 0x1B1B1D, roughness: 0.6 }));
  band.rotation.z = Math.PI;
  band.position.y = 0.055;
  hp.add(band);
  [-1, 1].forEach(sd => {
    const cup = cyl(hp, 0.042, 0.042, 0.026, std({ color: 0x1B1B1D, roughness: 0.5 }), sd * 0.075, 0.035, 0, 16);
    cup.rotation.z = Math.PI / 2;
  });

  /* 프로듀서 체어 */
  const ch = new THREE.Group();
  ch.position.set(0, 0, 1.02);
  ch.rotation.y = Math.PI;
  g.add(ch);
  box(ch, 0.46, 0.07, 0.44, std({ color: 0x241C18, roughness: 0.85 }), 0, 0.48, 0);
  const back = box(ch, 0.44, 0.38, 0.06, std({ color: 0x241C18, roughness: 0.85 }), 0, 0.72, 0.21);
  back.rotation.x = 0.12;
  cyl(ch, 0.035, 0.035, 0.34, steel, 0, 0.29, 0, 12);
  for (let i = 0; i < 5; i++){
    const a = (i / 5) * Math.PI * 2;
    const leg = box(ch, 0.05, 0.03, 0.30, steel, Math.sin(a) * 0.15, 0.045, Math.cos(a) * 0.15, false, false);
    leg.rotation.y = a;
  }

  /* 근접 모니터 2기 — 데스크 양옆 */
  studioMonitor(g, -1.34, 0.34, 0.20, 1.0);
  studioMonitor(g, 1.34, 0.34, -0.20, 1.0);
}

/* ---------- 아웃보드 랙 ---------- */
function buildRack(root){
  const g = new THREE.Group();
  g.position.set(-4.62, ROOM.floorY, 0.45);
  g.rotation.y = 0.92;
  root.add(g);
  const frame = std({ color: 0x0E0D0C, roughness: 0.5, metalness: 0.45, envMapIntensity: 0.8 });
  const face = std({ color: 0x1C1D20, roughness: 0.5, metalness: 0.3 });
  box(g, 0.66, 1.96, 0.52, frame, 0, 0.98, 0);
  box(g, 0.60, 1.86, 0.02, std({ color: 0x050505, roughness: 0.95 }), 0, 0.98, 0.262, false, false);
  const knobGeo = new THREE.CylinderGeometry(0.0105, 0.0105, 0.014, 8);
  const knobs = new THREE.InstancedMesh(knobGeo, std({ color: 0xC9C3B4, roughness: 0.35, metalness: 0.35 }), 8 * 5);
  const ledGeo = new THREE.SphereGeometry(0.0055, 6, 4);
  const leds = new THREE.InstancedMesh(ledGeo, new THREE.MeshBasicMaterial({ color: 0xFFB271 }), 8 * 3);
  const m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), v = new THREE.Vector3(), sc = new THREE.Vector3(1, 1, 1);
  let ki = 0, li = 0;
  for (let u = 0; u < 8; u++){
    const y = 0.22 + u * 0.215;
    box(g, 0.58, 0.185, 0.04, face, 0, y, 0.285, false, false);
    /* 유닛별 손잡이 */
    [-0.26, 0.26].forEach(sd => box(g, 0.030, 0.032, 0.030, metalMat(), sd, y, 0.312, false, false));
    /* 노브 5 + LED 3 */
    for (let i = 0; i < 5; i++){
      v.set(-0.14 + i * 0.052, y + 0.02, 0.312);
      m4.compose(v, q, sc);
      knobs.setMatrixAt(ki++, m4);
    }
    for (let i = 0; i < 3; i++){
      v.set(0.115 + i * 0.032, y + 0.03, 0.312);
      m4.compose(v, q, sc);
      leds.setMatrixAt(li++, m4);
    }
    /* 미터 · 스크린 */
    if (u % 3 === 0){
      const scr = new THREE.Mesh(new THREE.PlaneGeometry(0.20, 0.055), new THREE.MeshBasicMaterial({ color: 0x2E6E78 }));
      scr.position.set(0.02, y - 0.045, 0.312);
      g.add(scr);
    }
  }
  knobs.instanceMatrix.needsUpdate = true;
  leds.instanceMatrix.needsUpdate = true;
  knobs.castShadow = false;
  g.add(knobs); g.add(leds);
  /* 랙 위 앰프 헤드 */
  box(g, 0.58, 0.16, 0.44, std({ color: 0x17181A, roughness: 0.55 }), 0, 2.03, 0, true, false);
  box(g, 0.52, 0.012, 0.02, new THREE.MeshBasicMaterial({ color: 0xFFC07A }), 0, 1.99, 0.222, false, false);
}

/* ---------- 신디사이저 (스탠드) ---------- */
function buildSynth(root){
  const g = new THREE.Group();
  g.position.set(-4.28, ROOM.floorY, 2.05);
  g.rotation.y = 0.80;
  root.add(g);
  const steel = metalMat(true);
  const body = std({ color: 0x151618, roughness: 0.5, metalness: 0.18 });
  /* X 스탠드 */
  [-1, 1].forEach(sd => {
    const a = box(g, 0.045, 0.92, 0.045, steel, sd * 0.34, 0.42, 0, true, false);
    a.rotation.z = sd * 0.30;
    const b = box(g, 0.045, 0.92, 0.045, steel, sd * 0.34, 0.42, 0, true, false);
    b.rotation.x = 0.30;
    b.position.z = sd * 0.0;
  });
  box(g, 0.98, 0.09, 0.34, body, 0, 0.74, 0, true, false);
  /* 건반 */
  const keys = new THREE.Mesh(new THREE.PlaneGeometry(0.90, 0.17), new THREE.MeshStandardMaterial({
    map: keysTex(), roughness: 0.55, metalness: 0.02
  }));
  keys.rotation.x = -Math.PI / 2;
  keys.position.set(0, 0.787, 0.075);
  g.add(keys);
  /* 컨트롤 패널 · 노브 · LCD */
  box(g, 0.98, 0.02, 0.055, std({ color: 0x232427, roughness: 0.6 }), 0, 0.795, -0.135, false, false);
  const kn = new THREE.InstancedMesh(new THREE.CylinderGeometry(0.008, 0.008, 0.012, 8), std({ color: 0xC9C3B4, roughness: 0.35, metalness: 0.3 }), 10);
  const m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), v = new THREE.Vector3(), sc = new THREE.Vector3(1, 1, 1);
  for (let i = 0; i < 10; i++){
    v.set(-0.40 + i * 0.055, 0.808, -0.135);
    m4.compose(v, q, sc);
    kn.setMatrixAt(i, m4);
  }
  kn.instanceMatrix.needsUpdate = true;
  g.add(kn);
  const lcd = new THREE.Mesh(new THREE.PlaneGeometry(0.16, 0.045), new THREE.MeshBasicMaterial({ color: 0x2E7E86 }));
  lcd.rotation.x = -Math.PI / 2;
  lcd.position.set(0.24, 0.807, -0.135);
  g.add(lcd);
  /* 볼륨 · 피치 휠 */
  const wheel = cyl(g, 0.022, 0.022, 0.07, std({ color: 0x2A2B2E, roughness: 0.4 }), 0.40, 0.80, -0.02, 14);
  wheel.rotation.z = Math.PI / 2;
}

/* ---------- 레코드 선반 (오른쪽 벽) ---------- */
function buildShelf(root){
  const g = new THREE.Group();
  g.position.set(8.12, ROOM.floorY, -2.55);
  g.rotation.y = -Math.PI / 2;
  root.add(g);
  const wood = new THREE.MeshStandardMaterial({ map: oakTex('#4A3423', '#24160C'), color: 0xFFFFFF, roughness: 0.55, metalness: 0.04, envMapIntensity: 0.4 });
  const dark = std({ color: 0x0C0B0A, roughness: 0.9 });
  box(g, 2.20, 0.05, 0.40, wood, 0, 1.92, 0);
  box(g, 2.20, 0.05, 0.40, wood, 0, 0.06, 0);
  [-1, 1].forEach(sd => box(g, 0.05, 1.90, 0.40, wood, sd * 1.07, 0.99, 0, true, false));
  const rows = [0.42, 0.78, 1.14, 1.50];
  rows.forEach(y => box(g, 2.10, 0.035, 0.38, wood, 0, y, 0, true, false));
  box(g, 2.10, 1.86, 0.03, dark, 0, 0.99, -0.17, false, false);
  /* 레코드 — 인스턴스 (표지 색만 다르게) */
  const geo = new THREE.BoxGeometry(0.022, 0.30, 0.30);
  const mat = new THREE.MeshStandardMaterial({ roughness: 0.86, metalness: 0.02 });
  const rec = new THREE.InstancedMesh(geo, mat, 88);
  const m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), v = new THREE.Vector3(), sc = new THREE.Vector3(1, 1, 1);
  const cols = [0xB9A38B, 0x7A3B36, 0x35495C, 0xC8BFA9, 0x3C4A3B, 0x2A2A2C, 0x8E6B3F, 0xD6CDB8];
  let n = 0;
  rows.forEach((y, ri) => {
    for (let i = 0; i < 22; i++){
      v.set(-1.00 + i * 0.024 + (ri % 2) * 0.006, y + 0.175, 0.02 + (i % 3) * 0.004);
      m4.compose(v, q, sc);
      rec.setMatrixAt(n, m4);
      rec.setColorAt(n, new THREE.Color(cols[(i + ri * 3) % cols.length]));
      n++;
    }
  });
  rec.instanceMatrix.needsUpdate = true;
  if (rec.instanceColor) rec.instanceColor.needsUpdate = true;
  rec.castShadow = true; rec.receiveShadow = true;
  g.add(rec);
  /* 위 — 턴테이블 */
  box(g, 0.46, 0.10, 0.36, std({ color: 0x1A1A1C, roughness: 0.45, metalness: 0.25 }), -0.55, 1.99, 0, true, false);
  const platter = cyl(g, 0.155, 0.155, 0.016, metalMat(true), -0.55, 2.045, 0, 28);
  cyl(g, 0.012, 0.012, 0.10, metalMat(), -0.40, 2.06, 0.06, 8);
}

/* ---------- 은은한 스튜디오 플로어 조명 ---------- */
function buildFloorLights(root){
  [-5.28, -1.86, 1.86, 5.28].forEach(x => {
    const g = new THREE.Group();
    g.position.set(x, ROOM.floorY, ROOM.zBack + 0.55);
    root.add(g);
    cyl(g, 0.075, 0.085, 0.09, std({ color: 0x1A1A1C, roughness: 0.5, metalness: 0.4 }), 0, 0.045, 0, 18);
    const lens = new THREE.Mesh(new THREE.CircleGeometry(0.055, 18), new THREE.MeshBasicMaterial({ color: 0xFFD9A6 }));
    lens.rotation.x = -Math.PI / 2;
    lens.position.y = 0.092;
    g.add(lens);
    const halo = new THREE.Mesh(new THREE.PlaneGeometry(1.1, 1.1), new THREE.MeshBasicMaterial({
      map: GLOW, color: 0xFFC07A, transparent: true, opacity: 0.30, blending: THREE.AdditiveBlending, depthWrite: false
    }));
    halo.rotation.x = -Math.PI / 2;
    halo.position.y = 0.10;
    g.add(halo);
  });
  /* 무대 좌우 가장자리 — 낮은 기둥 조명 */
  [-1, 1].forEach(sd => {
    const g = new THREE.Group();
    g.position.set(sd * 5.85, ROOM.floorY, 0.4);
    root.add(g);
    cyl(g, 0.05, 0.06, 0.85, std({ color: 0x151516, roughness: 0.55, metalness: 0.35 }), 0, 0.43, 0, 14);
    const b = new THREE.Mesh(sphGeo(0.048, 14, 10), new THREE.MeshBasicMaterial({ color: 0xFFD9A6 }));
    b.position.y = 0.87;
    g.add(b);
    const halo = new THREE.Mesh(new THREE.PlaneGeometry(0.9, 0.9), new THREE.MeshBasicMaterial({
      map: GLOW, color: 0xFFC07A, transparent: true, opacity: 0.4, blending: THREE.AdditiveBlending, depthWrite: false
    }));
    halo.position.set(0, 0.87, 0.01);
    g.add(halo);
  });
}

/* ---------- 공중에 떠다니는 미세 먼지 — 깊이감 ---------- */
function buildDust(root){
  const N = 220;
  const pos = new Float32Array(N * 3);
  for (let i = 0; i < N; i++){
    pos[i * 3] = (Math.random() - 0.5) * 15.5;
    pos[i * 3 + 1] = Math.random() * 4.2 + 0.1;
    pos[i * 3 + 2] = (Math.random() - 0.5) * 14 + 1.0;
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  const mat = new THREE.PointsMaterial({
    color: 0xFFD6A6, size: 0.022, transparent: true, opacity: 0.5,
    blending: THREE.AdditiveBlending, depthWrite: false, sizeAttenuation: true
  });
  const pts = new THREE.Points(geo, mat);
  root.add(pts);
  world.dust = pts;
}

/* ---------- 조명 — 실시간 광원 4기 (이전 19기) ----------
   아이패드 GPU 병목의 본체는 픽셀마다 도는 조명 BRDF 루프였다. 씬이 정적이므로
   «빛이 닿아 밝아 보이는 부분»은 이미 깔아 둔 발광 플레인(LED 띠·글로우·바닥 웅덩이·
   벽 워시)이 그리고, 실시간 조명은 형태를 잡는 4기만 남긴다:
     ① HemisphereLight — 하늘/바닥 앰비언트(가장 싼 광원). 지운 스포트들이 받치던
        그림자 속·벽 하단을 여기서 올려 받는다.
     ② DirectionalLight(주광) — 유일한 그림자 광원. 부스 윤곽·긴 그림자 담당.
     ③ DirectionalLight(림) — 뒤에서 잡아 부스 윤곽을 배경과 분리(필·바운스 흡수).
     ④ SpotLight(무대 워시) — 부스 4기 앞면과 앞바닥을 한 번에 받치는 넓은 웜 스포트.
        부스마다 따로 두던 스포트 4기 · 데스크/랙/옆벽/뒤벽 워시 5기를 이 하나로 합쳤다.
   셰이더 조명 루프: 19기 → 4기(부스 내부 3기는 닫혀 있으면 0). */
function buildLights(){
  const hemi = new THREE.HemisphereLight(0x3A4155, 0x14100C, 0.95);
  scene.add(hemi);

  /* 주광 — 왼쪽 앞 높은 곳에서 비껴 들어와 부스 오른쪽·뒤로 긴 그림자를 남긴다 */
  keyLight = new THREE.DirectionalLight(0xFFEACC, 1.72);
  keyLight.position.set(-5.6, 9.2, 7.2);
  keyLight.target.position.set(0.5, 0.85, -0.7);
  keyLight.castShadow = true;
  const small = window.innerWidth < 700 || isTouchDevice();
  keyLight.shadow.mapSize.set(small ? 1024 : 2048, small ? 1024 : 2048);
  const sc = keyLight.shadow.camera;
  sc.left = -8.4; sc.right = 8.4; sc.top = 8.4; sc.bottom = -8.4; sc.near = 1; sc.far = 30;
  keyLight.shadow.bias = -0.00055;
  keyLight.shadow.normalBias = 0.026;
  keyLight.shadow.radius = small ? 1.6 : 3;
  scene.add(keyLight);
  scene.add(keyLight.target);

  /* 뒤에서 잡아 주는 림 — 부스 윤곽이 배경과 분리된다 (필·바운스 흡수) */
  const rim = new THREE.DirectionalLight(0xFFC98E, 0.74);
  rim.position.set(1.5, 5.0, -8.5);
  scene.add(rim);

  /* 무대 워시 — 부스 4기 앞면·앞바닥을 한 번에 받치는 웜 스포트 */
  const stage = new THREE.SpotLight(0xFFD2A0, 43, 20, 0.86, 1.0, 1.12);
  stage.position.set(1.25, 4.9, 5.3);
  stage.target.position.set(1.35, 1.55, -0.9);
  scene.add(stage); scene.add(stage.target);
  world.stageSpot = stage;

  /* 부스 내부 조명 — 한 번에 한 부스만 열리므로 3기를 만들어 열린 부스 자리로 옮겨 쓴다.
     부스마다 조명을 두면 (1) 닫힌 부스의 조명 12기가 매 프레임 셰이더에서 계산되고
     (2) 안을 여는 순간 조명 개수가 달라져 장면의 모든 재질 프로그램이 다시 컴파일된다.
     두 경우 모두 진입 순간의 멈칫거림·프레임 드랍의 원인이 된다. */
  const innerSpot = new THREE.SpotLight(0xFFD9AE, 0, 5.0, 1.05, 0.95, 1.15);
  const innerFill = new THREE.PointLight(0xFFD2A4, 0, 3.0, 1.5);
  const innerBounce = new THREE.PointLight(0xFFB87E, 0, 2.4, 1.8);
  scene.add(innerSpot); scene.add(innerSpot.target);
  scene.add(innerFill); scene.add(innerBounce);
  world.innerLights = { spot: innerSpot, fill: innerFill, bounce: innerBounce };
}

function buildWorld(){
  const root = new THREE.Group();
  root.name = 'showroom';
  scene.add(root);
  world.root = root;

  /* 접지 그림자 텍스처 — 부스 아래 부드러운 타원 */
  const aoTex = new THREE.CanvasTexture((() => {
    const S = 256, c = cv2d(S, S), g = c.getContext('2d');
    const gr = g.createRadialGradient(S / 2, S / 2, S * 0.1, S / 2, S / 2, S / 2);
    gr.addColorStop(0, 'rgba(0,0,0,.55)');
    gr.addColorStop(0.68, 'rgba(0,0,0,.2)');
    gr.addColorStop(1, 'rgba(0,0,0,0)');
    g.fillStyle = gr; g.fillRect(0, 0, S, S);
    return c;
  })());
  world.aoTex = aoTex;

  buildRoom(root);
  buildBackWall(root);
  buildSideWalls(root);
  buildStage(root);
  /* 믹싱 콘솔은 4기 라인업에서 04 자리를 비켜 주고, 쇼룸 전경이 비지 않게 잠시 내린다 */
  buildRack(root);
  buildSynth(root);
  buildShelf(root);
  buildFloorLights(root);
  buildDust(root);
  buildLights();

  world.tweens = [];
}

/* ============================ [3] 부스 ================================== */

const Y = new THREE.Vector3(0, 1, 0);

/* ---- 문 (원점 = 외벽 바깥면, z는 실내 쪽이 +) ---- */
function buildDoor(parent, w, hinge, dbl){
  const jamb = 0.045;
  const white = whiteMat();
  const gasket = std({ color: 0x141618, roughness: 0.92 });
  const met = metalMat();
  const zMid = -WALL_T / 2;
  const unit = new THREE.Group();
  parent.add(unit);

  /* 문틀 안쪽면은 아래 buildBooth의 개구부 단면(portal) 라이닝이 벽 두께 전체로
     대신 감싼다 — 문틀박스를 따로 두면 단면이 겹쳐 보인다. */

  const arch = 0.042;
  box(unit, arch, OPEN_H + arch, 0.012, white, -(w / 2 + arch / 2), (OPEN_H + arch) / 2, 0.005, true, false);
  box(unit, arch, OPEN_H + arch, 0.012, white, (w / 2 + arch / 2), (OPEN_H + arch) / 2, 0.005, true, false);
  box(unit, w + arch * 2, arch, 0.012, white, 0, OPEN_H + arch / 2, 0.005, true, false);

  const transH = 0.15;
  const transY = OPEN_H - jamb - transH / 2;
  box(unit, w - 0.005, transH, 0.055, white, 0, transY, zMid + 0.022);
  box(unit, w - 0.004, 0.012, 0.04, gasket, 0, transY - transH / 2 - 0.006, zMid + 0.022, false, false);

  const leafH = OPEN_H - jamb - transH - 0.006;
  const glassH = 1.18;
  const glassCy = 0.36 + glassH / 2;
  const fr = std({ color: 0x191C1F, roughness: 0.7, metalness: 0.2 });
  const spills = [];
  const leaves = [];

  /* ---- 문짝 한 장 ----
     경첩 축(pivot)을 문틀 안쪽에 두고, 문짝은 경첩에서 ext 방향(+1 오른쪽 / -1 왼쪽)으로 뻗습니다.
     손잡이는 경첩 반대쪽(문이 만나는) 모서리에 달아, 두 짝이면 가운데에서 마주 봅니다.
     swing=false 이면 문짝을 만들되 여닫이 애니메이션에서 닫힌 채 유지합니다(2짝의 안짝). */
  function addLeaf(pivotX, ext, leafW, glassW, swing = true){
    const pivot = new THREE.Group();
    pivot.position.set(pivotX, 0.014, zMid);
    unit.add(pivot);

    const x0 = ext > 0 ? 0 : -leafW;
    const x1 = ext > 0 ? leafW : 0;
    const glassCx = (x0 + x1) / 2 + ext * 0.02;

    const shape = new THREE.Shape();
    shape.moveTo(x0, 0); shape.lineTo(x1, 0);
    shape.lineTo(x1, leafH); shape.lineTo(x0, leafH); shape.closePath();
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

    box(pivot, glassW + 0.026, 0.012, 0.052, fr, glassCx, glassCy + glassH / 2 + 0.006, 0, false, false);
    box(pivot, glassW + 0.026, 0.012, 0.052, fr, glassCx, glassCy - glassH / 2 - 0.006, 0, false, false);
    box(pivot, 0.012, glassH + 0.026, 0.052, fr, glassCx - glassW / 2 - 0.006, glassCy, 0, false, false);
    box(pivot, 0.012, glassH + 0.026, 0.052, fr, glassCx + glassW / 2 + 0.006, glassCy, 0, false, false);

    const hx = ext < 0 ? x0 + 0.072 : x1 - 0.072;
    box(pivot, 0.026, 0.20, 0.008, met, hx, 1.00, 0.030, false, false);
    box(pivot, 0.10, 0.017, 0.020, met, hx + ext * 0.036, 1.03, 0.044, false, false);

    [0.34, 1.0, 1.60].forEach(y => box(pivot, 0.018, 0.10, 0.022, met, 0, y, -0.026, false, false));

    const spill = new THREE.Mesh(new THREE.PlaneGeometry(Math.max(0.12, glassW - 0.02), glassH - 0.02), new THREE.MeshBasicMaterial({
      color: 0xFFCF9A, transparent: true, opacity: 0.25, blending: THREE.AdditiveBlending, depthWrite: false
    }));
    spill.position.set(glassCx, glassCy, -0.01);
    pivot.add(spill);
    spills.push(spill);

    /* 정면 오픈형 — 부스에 들어가면 문짝이 짧게 열렸다가 앞벽과 함께 사라진다.
       흐려질 때 되돌릴 수 있게 문짝 재질의 기준 상태를 따로 보관한다. */
    const mats = [];
    pivot.traverse(o => {
      if (!o.isMesh || !o.material) return;
      (Array.isArray(o.material) ? o.material : [o.material]).forEach(m => {
        if (!m) return;
        if (!m.userData.leafBase) m.userData.leafBase = { op: m.opacity, t: m.transparent, dw: m.depthWrite };
        mats.push(m);
      });
    });

    leaves.push({ pivot, ext: swing ? ext : 0, mats });
    return pivot;
  }

  if (dbl){
    /* 도어 2짝 — blueprint A-101 기준: 두 짝은 **같은 경첩 기둥**에 든다
     (앞짝 = 개구부 문, 안짝 = 2중 벽 면의 안쪽 문 — configurator buildInnerDoor 와 같은 구조).
     안짝은 닫힌 채 앞짝과 함께 흐려진다.
     (예전의 좌우 분할 여닫이는 문 하나가 양쪽으로 열리는 것처럼 보인다는 대표님 지시 — 2026-12-07 정정) */
    const px = hinge * (w / 2 - 0.016);
    addLeaf(px, -hinge, w - 0.028, 0.30);
    const inner = addLeaf(px, -hinge, w - 0.028, 0.30, false);
    inner.position.z = -(WALL_T + 0.03);   // 2중 벽 안쪽 면 — 앞짝 바로 뒤
  } else {
    addLeaf(hinge * (w / 2 - 0.016), -hinge, w - 0.028, 0.30);
  }

  const frameMats = [white, gasket, fr, met];
  frameMats.forEach(m => { m.transparent = true; m.opacity = 1; });
  unit.userData.frameMats = frameMats;
  unit.userData.spills = spills;
  unit.userData.spill = spills[0];
  unit.userData.pivots = leaves;
  unit.userData.pivot = leaves[0] ? leaves[0].pivot : null;
  return unit;
}

/* ---- 악기 · 소품 ---- */
function micStand(parent, x, z, mouthY, aimY){
  const M = { metal: metalMat(true), dark: std({ color: 0x26292C, roughness: 0.6 }) };
  const grp = new THREE.Group();
  grp.position.set(x, 0, z);
  grp.rotation.y = aimY || 0;
  grp.userData.prop = 'mic';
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
  const M = { metal: metalMat(true), paper: std({ color: 0xCFC6B4, roughness: 0.94 }), sheet: std({ color: 0x2E2C29, roughness: 0.9 }) };
  const grp = new THREE.Group();
  grp.position.set(x, 0, z);
  grp.rotation.y = 0.24;
  grp.userData.prop = 'music';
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
    cushion: std({ color: 0x3A2A22, roughness: 0.9 }),
    wood: std({ color: 0x3A342E, roughness: 0.5 })
  };
  const grp = new THREE.Group();
  grp.userData.prop = 'piano';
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
  grp.userData.prop = 'mididesk';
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


/* ---- 드럼 키트 (더블 부스 · 합주) ---- */
function drumKit(outer){
  /* 악기 묶음을 한 그룹으로 — 정면 개방 시 벽·문틀과의 간섭을 자동 검사하기 위한 표식 */
  const parent = new THREE.Group();
  parent.userData.prop = 'drum';
  outer.add(parent);
  const shell = std({ color: 0x5A1D22, roughness: 0.42, metalness: 0.08, envMapIntensity: 0.5 });
  const shellDk = std({ color: 0x2A1114, roughness: 0.5, metalness: 0.06 });
  const head = std({ color: 0xE9E3D5, roughness: 0.72 });
  const chrome = metalMat();
  const cym = new THREE.MeshStandardMaterial({ color: 0x8A6A38, roughness: 0.4, metalness: 0.8, envMapIntensity: 0.8, side: THREE.DoubleSide });

  const kick = cyl(parent, 0.255, 0.255, 0.30, shell, 0.06, 0.30, -0.42, 30);
  kick.rotation.x = Math.PI / 2;
  const kickHead = cyl(parent, 0.248, 0.248, 0.012, head, 0.06, 0.30, -0.265, 30);
  kickHead.rotation.x = Math.PI / 2;
  const kickHoop = new THREE.Mesh(new THREE.TorusGeometry(0.252, 0.012, 8, 34), chrome);
  kickHoop.position.set(0.06, 0.30, -0.262);
  parent.add(kickHoop);
  /* 스퍼 */
  [-1, 1].forEach(sd => {
    const leg = box(parent, 0.016, 0.30, 0.016, chrome, 0.06 + sd * 0.22, 0.16, -0.34, false, false);
    leg.rotation.z = sd * 0.35;
  });

  /* 스네어 */
  const snare = cyl(parent, 0.175, 0.175, 0.125, chrome, 0.42, 0.55, -0.06, 26);
  cyl(parent, 0.178, 0.178, 0.012, head, 0.42, 0.618, -0.06, 26);
  ['-1','1'].forEach(() => {});
  [0, 1, 2].forEach(i => {
    const a = (i / 3) * Math.PI * 2;
    const leg = box(parent, 0.012, 0.52, 0.012, chrome, 0.42 + Math.sin(a) * 0.10, 0.28, -0.06 + Math.cos(a) * 0.10, false, false);
    leg.rotation.x = Math.cos(a) * 0.22; leg.rotation.z = -Math.sin(a) * 0.22;
  });

  /* 톰 (킥 위) */
  const tom = cyl(parent, 0.128, 0.128, 0.15, shell, -0.10, 0.74, -0.44, 24);
  cyl(parent, 0.130, 0.130, 0.012, head, -0.10, 0.818, -0.44, 24);
  cyl(parent, 0.014, 0.014, 0.26, chrome, -0.10, 0.60, -0.44, 8);
  /* 플로어 톰 */
  cyl(parent, 0.19, 0.19, 0.30, shell, -0.46, 0.44, -0.20, 26);
  cyl(parent, 0.192, 0.192, 0.012, head, -0.46, 0.596, -0.20, 26);
  [0, 1, 2].forEach(i => {
    const a = (i / 3) * Math.PI * 2 + 0.4;
    box(parent, 0.012, 0.30, 0.012, chrome, -0.46 + Math.sin(a) * 0.14, 0.16, -0.20 + Math.cos(a) * 0.14, false, false);
  });

  /* 하이햇 */
  cyl(parent, 0.011, 0.011, 0.86, chrome, 0.56, 0.43, 0.22, 8);
  [0.80, 0.845].forEach(y => {
    const c = cyl(parent, 0.165, 0.165, 0.004, cym, 0.56, y, 0.22, 30);
    c.rotation.x = 0.045;
  });
  /* 크래시 */
  cyl(parent, 0.011, 0.011, 1.20, chrome, -0.60, 0.60, 0.14, 8);
  const cr = cyl(parent, 0.205, 0.205, 0.004, cym, -0.60, 1.22, 0.14, 32);
  cr.rotation.z = 0.12; cr.rotation.x = 0.06;

  /* 드럼 스툴 */
  cyl(parent, 0.155, 0.155, 0.05, std({ color: 0x1B1A1C, roughness: 0.8 }), 0.02, 0.56, 0.22, 20);
  cyl(parent, 0.02, 0.02, 0.52, chrome, 0.02, 0.28, 0.22, 10);
  [0, 1, 2].forEach(i => {
    const a = (i / 3) * Math.PI * 2;
    const leg = box(parent, 0.016, 0.014, 0.22, chrome, 0.02 + Math.sin(a) * 0.09, 0.03, 0.22 + Math.cos(a) * 0.09, false, false);
    leg.rotation.y = a; leg.rotation.x = 0.26;
  });

  /* (드럼 부스는 좁아 악보대 생략 — 앰프와 키트만) */
}

function ampBox(parent, x, z){
  const g = new THREE.Group();
  g.position.set(x, 0, z);
  g.rotation.y = 0.18;
  g.userData.prop = 'amp';
  parent.add(g);
  const body = std({ color: 0x17161A, roughness: 0.72, metalness: 0.05 });
  box(g, 0.56, 0.56, 0.28, body, 0, 0.30, 0);
  const grill = new THREE.Mesh(new THREE.PlaneGeometry(0.48, 0.44), std({ color: 0x241F1B, roughness: 0.95 }));
  grill.position.set(0, 0.31, 0.142);
  g.add(grill);
  box(g, 0.52, 0.035, 0.02, std({ color: 0xB9A37E, roughness: 0.6 }), 0, 0.575, 0.141, false, false);
  [0, 1, 2, 3, 4, 5].forEach(i => cyl(g, 0.011, 0.011, 0.012, std({ color: 0xD9D2C2, roughness: 0.4 }), -0.22 + i * 0.088, 0.505, 0.144, 8));
  const led = new THREE.Mesh(sphGeo(0.012, 8, 6), new THREE.MeshBasicMaterial({ color: 0xE0603C }));
  led.position.set(0.24, 0.52, 0.146);
  g.add(led);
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
  const plinthMat = std({ color: 0x111013, roughness: 0.62, metalness: 0.06, envMapIntensity: 0.4 });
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

  /* 정면 2중(02·03) — 문 개구부 뒤로 앞벽을 한 겹 더 세웁니다.
     개구부 좌우·상단에 벽 두 겹과 에어갭이 단면으로 드러나 팻말의 '정면 2중'과 맞습니다. */  const second = b.doors === 'double';
  const airGap = 0.03;
  if (second){
    const z2 = frontZ - WALL_T - airGap;
    box(front, pierL, OPEN_H, WALL_T, frontMat, xL + pierL / 2, OPEN_H / 2, z2);
    box(front, pierR, OPEN_H, WALL_T, frontMat, dx + DOOR_W / 2 + pierR / 2, OPEN_H / 2, z2);
    box(front, W, H_OUT - OPEN_H, WALL_T, frontMat, 0, OPEN_H + (H_OUT - OPEN_H) / 2, z2);
  }

  /* 개구부 단면 — 벽체가 1중(0.11m)인지 2중(0.25m)인지 좌우·상단 프레임에서
     한눈에 읽히도록 화이트 라이닝을 벽 두께 전체로 감쌉니다.
     닫힌 모습에서는 등급별 구조 차이를 보여 주고, 부스에 들어가면 앞벽과 함께 완전히 걷힙니다. */
  const portal = new THREE.Group();
  portal.name = 'portal';
  portal.userData.part = 'portal';
  g.add(portal);
  const portalMats = [];
  {
    const outerZ = D / 2 - 0.004;                                  // 앞면 아키트레이브 뒤로 살짝 물러나게
    const innerZ = second ? frontZ - WALL_T - airGap - WALL_T / 2 : frontZ - WALL_T / 2;
    const rd = outerZ - innerZ;                                    // 1중 0.11 / 2중 0.25
    const rz = (outerZ + innerZ) / 2;
    const band = 0.032;
    const lining = whiteMat();
    [-1, 1].forEach(sg => {
      box(portal, band, OPEN_H, rd, lining, dx + sg * (DOOR_W / 2 + band / 2), OPEN_H / 2, rz, true, true);
    });
    box(portal, DOOR_W + band * 2, band, rd, lining, dx, OPEN_H - band / 2, rz, true, true);
  }
  /* 개구부 라이닝도 부스에 들어가면 앞벽과 함께 완전히 걷힌다 — 완전 개방(단면 쇼룸)에서는
     정면 개구부를 세로 기둥·상인방이 단 하나도 가리지 않아야 한다(2026-12-07 대표님 지시). */
  portal.traverse(o => {
    if (o.isMesh && o.material){
      o.material.transparent = true;
      o.material.opacity = 1;
      o.material.userData.forceT = true;
      portalMats.push(o.material);
    }
  });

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

  /* 하단 놋쇠 걸레받이 · 문턱 라이트 */
  box(front, W - 0.02, 0.022, 0.014, brassMat(), 0, 0.032, D / 2 + 0.004, false, false);
  box(front, DOOR_W - 0.10, 0.008, 0.010, new THREE.MeshBasicMaterial({ color: 0xFFC98E }), dx, 0.020, D / 2 + 0.006, false, false);
  /* 문 앞 놋쇠 번호 인레이 */
  const inlay = new THREE.Mesh(new THREE.PlaneGeometry(0.42, 0.24), new THREE.MeshStandardMaterial({
    map: numTex(b.idx), roughness: 0.36, metalness: 0.55
  }));
  inlay.rotation.x = -Math.PI / 2;
  inlay.position.set(dx, 0.004, D / 2 + 0.19);
  inlay.receiveShadow = true;
  g.add(inlay);

  /* 앞면 그룹 전체(배지·홈·몰딩까지)를 한 번에 걷어 낼 수 있게 재질을 분리 */
  front.traverse(o => {
    if (o.isMesh && o.material){
      o.material = o.material.clone();
      o.material.transparent = true;
      o.material.opacity = 1;
      o.material.userData.forceT = true;
      if (!frontParts.includes(o)) frontParts.push(o);
    }
  });

  /* ---- 문 ---- */
  const door = buildDoor(g, DOOR_W, b.hinge, b.doors === 'double');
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
    map: floorT, roughness: 0.62, metalness: 0.03, envMapIntensity: 0.32, color: 0xFFF8EC
  }));
  fl.rotation.x = -Math.PI / 2;
  fl.position.y = 0.012;
  fl.receiveShadow = true;
  inner.add(fl);

  const ceilMat = std({ color: 0x2A2622, roughness: 0.92 });
  box(inner, Wi, 0.05, Di, ceilMat, 0, H_IN, 0, false, false);

  /* COB 매립등 2기 + 천장 라인 간접조명 */
  const warm = new THREE.MeshBasicMaterial({ color: 0xFFF0D4 });
  const cobRingMat = std({ color: 0x8C8478, roughness: 0.35, metalness: 0.6 });
  [-Wi * 0.24, Wi * 0.24].forEach(lx => {
    const lamp = new THREE.Mesh(new THREE.CircleGeometry(0.062, 26), warm);
    lamp.rotation.x = Math.PI / 2;
    lamp.position.set(lx, H_IN - 0.028, 0.02);
    inner.add(lamp);
    const ring = new THREE.Mesh(new THREE.TorusGeometry(0.075, 0.008, 8, 26), cobRingMat);
    ring.rotation.x = Math.PI / 2;
    ring.position.copy(lamp.position);
    inner.add(ring);
    const halo = new THREE.Mesh(new THREE.PlaneGeometry(0.62, 0.62), new THREE.MeshBasicMaterial({
      map: GLOW, color: 0xFFD9A8, transparent: true, opacity: 0.4, blending: THREE.AdditiveBlending, depthWrite: false
    }));
    halo.rotation.x = Math.PI / 2;
    halo.position.set(lx, H_IN - 0.032, 0.02);
    inner.add(halo);
  });
  /* 천장 가장자리 코브 — 벽을 따라 은은하게 */
  [[-1, 0], [1, 0], [0, -1], [0, 1]].forEach(([sx, sz]) => {
    const w = sx ? 0.02 : Wi - 0.08;
    const d = sz ? 0.02 : Di - 0.08;
    box(inner, w, 0.012, d, new THREE.MeshBasicMaterial({ color: 0xFFC890 }),
      sx * (Wi / 2 - 0.05), H_IN - 0.035, sz * (Di / 2 - 0.05), false, false);
  });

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

  /* 내부 조명은 buildLights()의 공용 3기를 열린 부스로 옮겨 쓴다 (applyInnerLights) */
  const rig = { glowPlane, char: null, own: [] };
  const char = buildCharacter();
  char.userData.prop = 'char';
  char.scale.setScalar(b.key === 'custom' ? 0.94 : 0.92);
  inner.add(char);
  rig.char = char;

  if (b.setup === 'vocal'){
    char.position.set(-0.14, 0, -0.30);
    char.rotation.y = -0.26;
    poseCharacter(char, 'sing');
    micStand(inner, 0.36, 0.02, 1.34, 0.34);
    musicStand(inner, 0.42, -0.55, 0.96);
  } else if (b.setup === 'piano'){
    uprightPiano(inner, -Di / 2 + 0.09, Wi);
    char.position.set(0.62, 0, 0.24);
    char.rotation.y = -0.26;
    poseCharacter(char, 'pianoSide');
    micStand(inner, -0.48, 0.26, 1.30, 0.10);
  } else if (b.setup === 'midi'){
    midiDesk(inner, -Di / 2 + 0.03);
    char.position.set(0.52, 0, 0.26);
    char.rotation.y = -0.34;
    poseCharacter(char, 'pianoSide');
    micStand(inner, -0.58, 0.30, 1.34, 0.30);
  } else if (b.setup === 'drum'){
    drumKit(inner);
    char.visible = false;
    ampBox(inner, 0.64, -Di / 2 + 0.34);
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

  /* ---- 문 앞 빛 웅덩이 — 바닥에 닿는 조명(접지감) ---- */
  const pool = new THREE.Mesh(new THREE.PlaneGeometry(W + 1.6, D + 1.4), new THREE.MeshBasicMaterial({
    map: GLOW, color: 0xFFC489, transparent: true, opacity: 0.30, blending: THREE.AdditiveBlending, depthWrite: false
  }));
  pool.rotation.x = -Math.PI / 2;
  pool.position.set(dx * 0.4, 0.012, D / 2 + 0.50);
  g.add(pool);
  /* 등급 포인트가 살짝 깔리는 바닥 라인(문 앞) */
  const zoneLine = new THREE.Mesh(new THREE.RingGeometry(0.56, 0.575, 56), new THREE.MeshBasicMaterial({
    color: new THREE.Color(b.zone || '#4FA391'), transparent: true, opacity: 0.30, side: THREE.DoubleSide, depthWrite: false
  }));
  zoneLine.rotation.x = -Math.PI / 2;
  zoneLine.position.set(dx, 0.014, D / 2 + 0.60);
  g.add(zoneLine);

  /* ---- 접지 그림자(플린스에 바짝 붙는 진한 그림자) ---- */
  const ao = new THREE.Mesh(new THREE.PlaneGeometry(W + 0.55, D + 0.55), new THREE.MeshBasicMaterial({
    map: world.aoTex, transparent: true, opacity: 0.82, depthWrite: false, color: 0x030303
  }));
  ao.rotation.x = -Math.PI / 2;
  ao.position.set(0, 0.006, 0.02);
  g.add(ao);

  /* ---- 히트박스(클릭) — 본체 어디를 눌러도 같은 부스 ---- */
  const hit = new THREE.Mesh(new THREE.BoxGeometry(W + 0.24, H_OUT + 0.16, D + 0.55), new THREE.MeshBasicMaterial({ visible: false }));
  hit.position.set(0, (H_OUT + 0.16) / 2, 0.10);
  hit.userData.booth = b;
  hit.userData.boothIndex = BOOTHS.indexOf(b);
  g.add(hit);

  /* 선택되지 않은 부스를 흐리게 만들기 위한 재질 목록(기준 불투명도 보관) */
  const matSet = new Set();
  g.traverse(o => {
    if (!o.isMesh || !o.material) return;
    (Array.isArray(o.material) ? o.material : [o.material]).forEach(m => {
      if (!m || m.userData.baseOp != null) return;
      m.userData.baseOp = m.opacity;
      m.userData.baseDW = m.depthWrite;
      matSet.add(m);
    });
  });

  /* 문 위치(월드) — 부스 워크인 카메라 계산용 */
  const c = Math.cos(b.yaw), s = Math.sin(b.yaw);
  const doorWorld = new THREE.Vector3(
    b.x + dx * c + (D / 2) * s,
    b.base,
    b.z - dx * s + (D / 2) * c
  );

  return {
    data: b, group: g, front, frontParts, portal, portalMats, door, doorGlow, inner, rig, hit, zoneLine, mats: [...matSet], dim: 0,
    W, D, Wi, Di,
    x: b.x, z: b.z, yaw: b.yaw, base: b.base,
    center: new THREE.Vector3(b.x, b.base, b.z),
    doorWorld,
    normal: new THREE.Vector3(Math.sin(b.yaw), 0, Math.cos(b.yaw))
  };
}

/* ---- 04 나만의 커스텀 — 완제품이 아니라 «설계 콘셉트» 모형 ----
   반투명 글래스 + 골드 프레임, 내부 치수 가이드, 빛나는 골드 엣지.
   실제 부스와 같은 자리(무대 오른편 연장선)에 서되, 안이 비쳐 보이게 만든다. */
function buildCustomBooth(b){
  const g = new THREE.Group();
  g.position.set(b.x, b.base, b.z);
  g.rotation.y = b.yaw;
  g.name = 'booth-' + b.key;
  scene.add(g);

  const W = b.w, D = b.d, H = H_OUT;

  /* ---- 바닥 데크 — 콘크리트 위에 놓인 설계 모형 받침 ---- */
  const deckMat = std({ color: 0x14110E, roughness: 0.48, metalness: 0.18, envMapIntensity: 0.55 });
  box(g, W + 0.34, 0.14, D + 0.34, deckMat, 0, -0.07, 0, false, true);
  const rim = new THREE.Mesh(boxGeo(W + 0.37, 0.012, D + 0.37), brassMat());
  rim.position.y = -0.142;
  rim.castShadow = false; rim.receiveShadow = false;
  g.add(rim);
  const deckGlow = new THREE.Mesh(new THREE.PlaneGeometry(W + 1.5, D + 1.4), new THREE.MeshBasicMaterial({
    map: GLOW, color: 0xFFC98E, transparent: true, opacity: 0.16, blending: THREE.AdditiveBlending, depthWrite: false
  }));
  deckGlow.rotation.x = -Math.PI / 2;
  deckGlow.position.set(0, 0.004, 0.28);
  g.add(deckGlow);

  /* ---- 골드 프레임 — 4 기둥 + 상·하 테두리 ---- */
  const frameMat = new THREE.MeshStandardMaterial({
    color: 0xC9A45A, metalness: 0.88, roughness: 0.26, envMapIntensity: 1.15,
    emissive: 0x8A6428, emissiveIntensity: 0.75
  });
  const t = 0.032;
  [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(([sx, sz]) => {
    box(g, t, H, t, frameMat, sx * (W / 2), H / 2, sz * (D / 2), false, false);
  });
  [[H, 0], [0.012, 0]].forEach(([y]) => {
    box(g, W + t, t, t, frameMat, 0, y, -D / 2, false, false);
    box(g, W + t, t, t, frameMat, 0, y, D / 2, false, false);
    box(g, t, t, D + t, frameMat, -W / 2, y, 0, false, false);
    box(g, t, t, D + t, frameMat, W / 2, y, 0, false, false);
  });

  /* ---- 빛나는 골드 엣지 (위에서 보면 윤곽이 빛난다) ---- */
  const edgeMat = new THREE.LineBasicMaterial({ color: 0xFFE3B0, transparent: true, opacity: 0.85 });
  const edgeGeo = new THREE.EdgesGeometry(new THREE.BoxGeometry(W, H, D));
  const edges = new THREE.LineSegments(edgeGeo, edgeMat);
  edges.position.y = H / 2;
  g.add(edges);
  const edgeFloor = new THREE.LineSegments(
    new THREE.EdgesGeometry(new THREE.BoxGeometry(W + 0.34, 0.02, D + 0.34)),
    new THREE.LineBasicMaterial({ color: 0xE2C68E, transparent: true, opacity: 0.9 })
  );
  edgeFloor.position.y = 0.006;
  g.add(edgeFloor);

  /* ---- 반투명 패널 — 뒤·좌·우는 유리처럼, 앞은 비워 둔다 ---- */
  const glassMat = new THREE.MeshStandardMaterial({
    color: 0x9FBEB8, transparent: true, opacity: 0.16, roughness: 0.35, metalness: 0.02,
    side: THREE.DoubleSide, depthWrite: false, envMapIntensity: 1.3
  });
  box(g, W, H, 0.008, glassMat, 0, H / 2, -D / 2, false, false);
  box(g, 0.008, H, D, glassMat, -W / 2, H / 2, 0, false, false);
  box(g, 0.008, H, D, glassMat, W / 2, H / 2, 0, false, false);
  box(g, W, 0.008, D, glassMat, 0, H - 0.02, 0, false, false);

  /* ---- 안쪽 벽 — 뒤 배경이 비쳐 보이지 않게 안쪽을 잠근다 ---- */
  const backMat = new THREE.MeshStandardMaterial({
    color: 0x241B13, roughness: 0.95, metalness: 0.02,
    transparent: true, opacity: 0.94, side: THREE.DoubleSide
  });
  box(g, W - 0.08, H - 0.08, 0.02, backMat, 0, H / 2, -D / 2 + 0.03, false, true);
  const sideMat = new THREE.MeshStandardMaterial({
    color: 0x241B13, roughness: 0.95, metalness: 0.02,
    transparent: true, opacity: 0.34, side: THREE.DoubleSide
  });
  box(g, 0.02, H - 0.08, D - 0.08, sideMat, -W / 2 + 0.03, H / 2, 0, false, true);
  box(g, 0.02, H - 0.08, D - 0.08, sideMat, W / 2 - 0.03, H / 2, 0, false, true);

  /* ---- 안쪽 바닥 패널 — 뒤 배경이 비쳐 보이지 않게 모형 안을 정돈 ---- */
  const innerFloor = new THREE.Mesh(new THREE.PlaneGeometry(W - 0.16, D - 0.16), new THREE.MeshStandardMaterial({
    map: woodTex(b.floor, '#8E7048', 5), color: 0xFFF3E2, roughness: 0.6, metalness: 0.03,
    transparent: true, opacity: 0.9
  }));
  innerFloor.rotation.x = -Math.PI / 2;
  innerFloor.position.y = 0.018;
  innerFloor.receiveShadow = true;
  g.add(innerFloor);
  box(g, W - 0.16, 0.014, 0.02, brassMat(), 0, 0.014, -D / 2 + 0.12, false, false);
  box(g, W - 0.16, 0.014, 0.02, brassMat(), 0, 0.014, D / 2 - 0.12, false, false);

  /* ---- 앞면 도어 프레임 — 문이 들어갈 자리를 보여 주는 골드 라인 ---- */
  const doorW = 0.90, doorH = 1.95, doorX = 0.34;
  const doorLineMat = new THREE.MeshBasicMaterial({ color: 0xE2C68E, transparent: true, opacity: 0.9 });
  box(g, t, doorH, t, doorLineMat, doorX - doorW / 2, doorH / 2, D / 2, false, false);
  box(g, t, doorH, t, doorLineMat, doorX + doorW / 2, doorH / 2, D / 2, false, false);
  box(g, doorW + t, t, t, doorLineMat, doorX, doorH, D / 2, false, false);
  const threshold = new THREE.Mesh(new THREE.PlaneGeometry(doorW, 0.05), new THREE.MeshBasicMaterial({
    color: 0xFFD9A8, transparent: true, opacity: 0.85
  }));
  threshold.rotation.x = -Math.PI / 2;
  threshold.position.set(doorX, 0.014, D / 2 + 0.02);
  g.add(threshold);

  /* ---- 내부 치수 가이드 — 점선 박스 + 중심선 (설계 도면) ---- */
  const guideMats = [];
  const guideMat = new THREE.LineDashedMaterial({ color: 0xE2C68E, dashSize: 0.09, gapSize: 0.07, transparent: true, opacity: 0.8 });
  guideMats.push(guideMat);
  const guideLine = (a, c) => {
    const geo = new THREE.BufferGeometry().setFromPoints([a, c]);
    const line = new THREE.Line(geo, guideMat);
    line.computeLineDistances();
    g.add(line);
    return line;
  };
  const iW = W - 0.30, iD = D - 0.30;
  const yF = 0.02, yC = H - 0.06;
  /* 바닥·상단 안쪽 박스 */
  [[-1, -1], [1, -1], [1, 1], [-1, 1]].forEach(([ax, az], i, arr) => {
    const [bx, bz] = arr[(i + 1) % arr.length];
    guideLine(new THREE.Vector3(ax * iW / 2, yF, az * iD / 2), new THREE.Vector3(bx * iW / 2, yF, bz * iD / 2));
    guideLine(new THREE.Vector3(ax * iW / 2, yC, az * iD / 2), new THREE.Vector3(bx * iW / 2, yC, bz * iD / 2));
    guideLine(new THREE.Vector3(ax * iW / 2, yF, az * iD / 2), new THREE.Vector3(ax * iW / 2, yC, az * iD / 2));
  });
  /* 중심선 */
  guideLine(new THREE.Vector3(-W / 2, yF, 0), new THREE.Vector3(W / 2, yF, 0));
  guideLine(new THREE.Vector3(0, yF, -D / 2), new THREE.Vector3(0, yF, D / 2));

  /* ---- 중앙의 설계 코어 — 천천히 도는 골드 와이어 큐브 ---- */
  const core = new THREE.LineSegments(
    new THREE.EdgesGeometry(new THREE.BoxGeometry(0.40, 0.40, 0.40)),
    new THREE.LineBasicMaterial({ color: 0xE2C68E, transparent: true, opacity: 0.9 })
  );
  core.position.set(0, 1.52, 0.12);
  core.rotation.set(0.36, 0.62, 0.1);
  g.add(core);
  const coreGlow = new THREE.Mesh(new THREE.PlaneGeometry(0.9, 0.9), new THREE.MeshBasicMaterial({
    map: GLOW, color: 0xFFD9A8, transparent: true, opacity: 0.20, blending: THREE.AdditiveBlending, depthWrite: false
  }));
  coreGlow.position.set(0, 1.52, 0.12);
  coreGlow.rotation.y = 0.42;
  g.add(coreGlow);

  /* ---- 안쪽 바닥 놋쇠 번호 인레이 ---- */
  const inlay = new THREE.Mesh(new THREE.PlaneGeometry(0.44, 0.26), new THREE.MeshStandardMaterial({
    map: numTex(b.idx), roughness: 0.36, metalness: 0.55
  }));
  inlay.rotation.x = -Math.PI / 2;
  inlay.position.set(0, 0.006, D / 2 + 0.26);
  inlay.receiveShadow = true;
  g.add(inlay);

  /* ---- 등급 포인트 링 ---- */
  const zoneLine = new THREE.Mesh(new THREE.RingGeometry(0.72, 0.745, 64), new THREE.MeshBasicMaterial({
    color: new THREE.Color(b.zone || '#C9A45A'), transparent: true, opacity: 0.34, side: THREE.DoubleSide, depthWrite: false
  }));
  zoneLine.rotation.x = -Math.PI / 2;
  zoneLine.position.set(0, 0.014, D / 2 + 0.62);
  g.add(zoneLine);

  /* ---- 접지 그림자 ---- */
  const ao = new THREE.Mesh(new THREE.PlaneGeometry(W + 0.75, D + 0.75), new THREE.MeshBasicMaterial({
    map: world.aoTex, transparent: true, opacity: 0.78, depthWrite: false, color: 0x030303
  }));
  ao.rotation.x = -Math.PI / 2;
  ao.position.set(0, 0.002, 0.02);
  g.add(ao);

  /* ---- 안쪽 온기 ---- */
  const lamp = new THREE.PointLight(0xFFC98E, 1.35, 5.2, 1.8);
  lamp.position.set(0, 1.62, 0.1);
  g.add(lamp);
  const lowLamp = new THREE.PointLight(0xFFB87E, 0.9, 3.0, 2.0);
  lowLamp.position.set(0, 0.42, 0.2);
  g.add(lowLamp);

  /* ---- 히트박스(클릭·스와이프 선택) ---- */
  const hit = new THREE.Mesh(new THREE.BoxGeometry(W + 0.34, H + 0.16, D + 0.5), new THREE.MeshBasicMaterial({ visible: false }));
  hit.position.set(0, (H + 0.16) / 2, 0.06);
  hit.userData.booth = b;
  hit.userData.boothIndex = BOOTHS.indexOf(b);
  g.add(hit);

  /* 선택되지 않은 부스 흐림용 재질 목록 */
  const matSet = new Set([glassMat]);
  g.traverse(o => {
    if (!o.isMesh && !o.isLine) return;
    (Array.isArray(o.material) ? o.material : [o.material]).forEach(m => {
      if (!m || m.userData.baseOp != null) return;
      m.userData.baseOp = m.opacity;
      m.userData.baseDW = m.depthWrite;
      matSet.add(m);
    });
  });

  return {
    data: b, group: g, custom: true,
    front: new THREE.Group(), frontParts: [], door: null, doorGlow: null, inner: null,
    rig: { spot: null, fill: null, bounce: null, glowPlane: null, core, lamp, lowLamp, edgeMat, guideMat },
    hit, zoneLine, mats: [...matSet], dim: 0,
    W, D, Wi: W - 0.2, Di: D - 0.2,
    x: b.x, z: b.z, yaw: b.yaw, base: b.base,
    center: new THREE.Vector3(b.x, b.base, b.z),
    doorWorld: new THREE.Vector3(b.x, b.base, b.z + D / 2),
    normal: new THREE.Vector3(Math.sin(b.yaw), 0, Math.cos(b.yaw))
  };
}

/* ============================ [4] 카메라 · 상태 ========================== */

const view = {
  mode: 'overview',
  idx: -1,
  p: 0, pTarget: 0,
  orbitAz: 0, orbitEl: 0, orbitAzT: 0, orbitElT: 0,
  /* 전시장 전체 뷰 — 사선 기본 앵글에서 좌우로 둘러보는 시점 이동 */
  ovAz: 0, ovEl: 0, ovAzT: 0, ovElT: 0,
  hover: -1,
  parallax: { x: 0, y: 0, tx: 0, ty: 0 },
  active: true
};

/* 기본 카메라 — 정면이 아니라 왼쪽 앞에서 비스듬히 들어온 대각선 앵글 */
const OVW = { az: -0.44, el: 0.255, fov: 38, azM: -0.50, elM: 0.14, fovM: 60 };

let booths = [];
const camPos = new THREE.Vector3();
const camTgt = new THREE.Vector3();
const tmpV = new THREE.Vector3();
const tmpV2 = new THREE.Vector3();

/* 시네마틱 이징 — smootherstep (cubic-bezier(.65,0,.35,1) 계열) */
const easeCinema = t => { const x = clamp(t, 0, 1); return x * x * x * (x * (x * 6 - 15) + 10); };

function layoutBooths(){
  booths = BOOTHS.map(b => (b.setup === 'custom' ? buildCustomBooth(b) : buildBooth(b)));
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

/* ---------- 정적 지오메트리 병합 (드로우콜 감소) ----------
   아이패드 Safari 는 WebGL 드로우콜 하나에 드는 비용이 커서, 같은 재질·같은 그림자
   설정의 정적 메시를 하나로 합치면 프레임이 눈에 띄게 가벼워집니다. 문·앞벽·내부처럼
   개별로 움직이거나 투명도가 바뀌는 것은 건드리지 않습니다(2026-12-07). */
function matSignature(m){
  return [m.type, m.color ? m.color.getHexString() : '',
    m.roughness != null ? m.roughness.toFixed(2) : '',
    m.metalness != null ? m.metalness.toFixed(2) : '',
    m.map ? m.map.uuid : '',
    m.emissive ? m.emissive.getHexString() : '',
    m.emissiveIntensity != null ? m.emissiveIntensity.toFixed(2) : '',
    (m.opacity != null ? m.opacity.toFixed(2) : ''), m.side, m.blending].join('|');
}

/* position·normal·uv 만 남겨 서로 다른 지오메트리를 이어붙일 수 있게 */
function bakeGeometry(src, matrix){
  const g = src.index ? src.toNonIndexed() : src.clone();
  const n = g.attributes.position.count;
  if (!g.attributes.normal){
    g.computeVertexNormals();
  }
  if (!g.attributes.uv){
    g.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(n * 2), 2));
  }
  const out = new THREE.BufferGeometry();
  for (const k of ['position', 'normal', 'uv']){
    const a = g.attributes[k];
    const arr = new Float32Array(a.count * a.itemSize);
    for (let i = 0; i < a.count; i++){
      for (let c = 0; c < a.itemSize; c++) arr[i * a.itemSize + c] = a.array[i * a.itemSize + c];
    }
    out.setAttribute(k, new THREE.BufferAttribute(arr, a.itemSize));
  }
  if (matrix) out.applyMatrix4(matrix);
  return out;
}

function concatGeometries(list){
  let total = 0;
  list.forEach(g => { total += g.attributes.position.count; });
  const pos = new Float32Array(total * 3), nor = new Float32Array(total * 3), uv = new Float32Array(total * 2);
  let p = 0;
  list.forEach(g => {
    pos.set(g.attributes.position.array, p * 3);
    nor.set(g.attributes.normal.array, p * 3);
    uv.set(g.attributes.uv.array, p * 2);
    p += g.attributes.position.count;
  });
  const out = new THREE.BufferGeometry();
  out.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  out.setAttribute('normal', new THREE.BufferAttribute(nor, 3));
  out.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
  out.computeBoundingSphere();
  return out;
}

function mergeStatics(root, skipMeshes){
  if (!root) return 0;
  root.updateMatrixWorld(true);
  const toRoot = new THREE.Matrix4().copy(root.matrixWorld).invert();
  const buckets = new Map();
  root.traverse(o => {
    if (!o.isMesh || o.isInstancedMesh || o.isSkinnedMesh) return;
    if (skipMeshes && skipMeshes.has(o)) return;
    if (o.userData.booth !== undefined) return;          // 클릭 히트박스는 그대로
    if (Array.isArray(o.material)) return;
    const m = o.material;
    if (!m || m.transparent || m.visible === false) return;
    const g = o.geometry;
    if (!g || !g.attributes || !g.attributes.position) return;
    if (g.morphAttributes && Object.keys(g.morphAttributes).length) return;
    if (o.isLine || o.isPoints || o.isSprite) return;
    const key = matSignature(m) + '|' + (o.castShadow ? 1 : 0) + (o.receiveShadow ? 1 : 0) + '|' + (o.renderOrder || 0);
    let b = buckets.get(key);
    if (!b) buckets.set(key, b = { mat: m, cast: o.castShadow, recv: o.receiveShadow, order: o.renderOrder || 0, list: [] });
    b.list.push(o);
  });

  let removed = 0;
  const mm = new THREE.Matrix4();
  buckets.forEach(b => {
    if (b.list.length < 2) return;
    const parts = [];
    b.list.forEach(o => {
      mm.multiplyMatrices(toRoot, o.matrixWorld);
      parts.push(bakeGeometry(o.geometry, mm));
    });
    const geo = concatGeometries(parts);
    parts.forEach(g => g.dispose());
    const mesh = new THREE.Mesh(geo, b.mat);
    mesh.castShadow = b.cast;
    mesh.receiveShadow = b.recv;
    mesh.renderOrder = b.order;
    mesh.name = 'merged';
    b.list.forEach(o => { o.parent && o.parent.remove(o); o.geometry.dispose(); });
    removed += b.list.length - 1;
    root.add(mesh);
  });
  return removed;
}

/* 부스·쇼룸 배경의 정적 메시만 합친다 — 문·앞벽·내부·캐릭터·애니메이션 부품은 제외 */
function mergeStaticWorld(){
  const removedList = [];
  booths.forEach(bt => {
    const skip = new Set();
    const add = root => { if (root) root.traverse(o => { if (o.isMesh) skip.add(o); }); };
    add(bt.front);
    add(bt.inner);
    (bt.frontParts || []).forEach(m => skip.add(m));
    if (bt.door && bt.door.userData.pivots){
      bt.door.userData.pivots.forEach(p => add(p.pivot));
    }
    if (bt.rig){
      ['core'].forEach(k => { if (bt.rig[k]) skip.add(bt.rig[k]); });
      bt.group && bt.group.traverse(o => {
        if (o.isMesh && o.material && (o.material === bt.rig.edgeMat || o.material === bt.rig.guideMat)) skip.add(o);
      });
    }
    removedList.push(mergeStatics(bt.group, skip));
  });
  if (world.root) removedList.push(mergeStatics(world.root, null));
  return removedList.reduce((a, b) => a + b, 0);
}

/* 쇼룸 전체가 안전 영역에 들어오는 카메라를 계산한다.
   - 부스 3기 + 무대 앞 모서리 + 뒤벽 디퓨저 상단을 프레임에 담는다
   - 상·하단 UI(인트로·독)를 피해 거리(d)를 반복 보정 */
function frameSamples(portrait){
  const pts = [];
  booths.forEach(bt => {
    const hw = bt.W / 2 + 0.06, hd = bt.D / 2 + 0.06;
    const c = Math.cos(bt.yaw), s = Math.sin(bt.yaw);
    for (const sx of [-1, 1]){
      for (const sz of [-1, 1]){
        const lx = sx * hw, lz = sz * hd;
        for (const y of [bt.base + 0.05, bt.base + H_OUT + 0.08]){
          pts.push(new THREE.Vector3(bt.x + lx * c + lz * s, y, bt.z - lx * s + lz * c));
        }
      }
    }
  });
  /* 무대 앞 모서리 · 뒤벽 라인타공 상단 — 가로 화면에서만 룸을 넓게 담는다 */
  if (!portrait){
    pts.push(new THREE.Vector3(-ROOM.platW / 2 + 0.2, 0.02, ROOM.platD / 2));
    pts.push(new THREE.Vector3(ROOM.platW / 2 - 0.2, 0.02, ROOM.platD / 2));
    pts.push(new THREE.Vector3(-5.2, 3.05, ROOM.zBack + 0.3));
    pts.push(new THREE.Vector3(5.2, 3.05, ROOM.zBack + 0.3));
  }
  return pts;
}

let ovCache = { key: '', val: null };
let ovLog = null;

/* 화면 측정값 — 매 프레임 getBoundingClientRect·offsetHeight 를 읽으면, 라벨 위치를
   쓰는 순간 브라우저가 레이아웃을 강제로 다시 계산한다(레이아웃 스래싱).
   크기가 바뀔 때(리사이즈·모드 전환)와 0.2초에 한 번만 다시 읽고 루프는 저장값만 쓴다.
   다만 부스 이름표가 막 보이거나 사라지는 순간(add/remove 클래스 직후)에는 레이아웃이
   바뀌었을 수 있으니 즉시 다시 읽는다 — 그렇지 않으면 오래된 높이로 카메라 여백이
   계산되어 전환이 끝나지 않는 프레임이 생긴다. */
const uiM = { t: -1e9, W: 0, H: 0, barBottom: 72, intro: null, dockTop: 0, plateW: [], plateH: [], labelH: 40 };
function measureUI(force){
  const now = performance.now();
  const wrap = document.getElementById('plates');
  const platesShown = (typeof view !== 'undefined' && view) ? (view.mode === 'overview' && view.p < 0.35) : false;
  if (wrap && uiM.shown !== platesShown){ uiM.shown = platesShown; force = true; }
  if (!force && now - uiM.t < 200) return uiM;
  const W = window.innerWidth, H = Math.max(1, window.innerHeight);
  uiM.W = W; uiM.H = H; uiM.t = now;
  uiM.barBottom = el.bar ? el.bar.getBoundingClientRect().bottom : 64;
  uiM.intro = el.intro ? el.intro.getBoundingClientRect() : null;
  uiM.dockTop = el.dock ? el.dock.getBoundingClientRect().top : H;
  /* 이름표는 이름 길이에 따라 폭이 다르다 — 기기별로 따로 재어 둔다 */
  let lh = 0;
  (world.plateEls || []).forEach((pe, i) => {
    const r = pe.getBoundingClientRect();
    uiM.plateW[i] = r.width || 150;
    uiM.plateH[i] = r.height || 44;
    lh = Math.max(lh, pe.offsetHeight || 0);
  });
  uiM.labelH = lh || 40;
  return uiM;
}

/* 상단 히어로(인트로) 제목과 이름표가 차지하는 실제 높이 — 해상도와 무관하게
   카메라 프레이밍이 그 아래에서 시작하도록 픽셀 값을 그대로 읽어 쓴다. */
function topPadInfo(){
  const W = window.innerWidth, H = Math.max(1, window.innerHeight);
  const m = measureUI();
  const barB = m.barBottom || 64;
  const ir = m.intro;
  const fullW = !!ir && ir.width > W * 0.60;
  const labelH = m.labelH || 40;
  const base = W / H < 0.95 ? 0.155 : 0.075;
  if (!fullW) return { topPad: base, key: base.toFixed(3) };
  const needPx = Math.max(barB, ir.bottom) + labelH + 26;
  const topPad = clamp(needPx / H, base, 0.50);
  return { topPad, key: topPad.toFixed(3) };
}

function overviewSetup(){
  const W = window.innerWidth, H = window.innerHeight;
  const aspect = W / Math.max(1, H);
  const portrait = aspect < 0.95;
  const az = (portrait ? OVW.azM : OVW.az) + view.ovAz;
  const key = W + 'x' + H + '|' + az.toFixed(3) + '|' + view.ovEl.toFixed(3) + '|' + topPadInfo().key;
  if (ovCache.key === key && ovCache.val) return ovCache.val;

  let fov = portrait ? OVW.fovM : OVW.fov;
  let elev = (portrait ? OVW.elM : OVW.el) + view.ovEl;

  /* 세로 화면도 네 부스가 양끝 잘림 없이 한눈에 들어오도록 좌우 여백을 둔다 */
  const padX = portrait ? 0.045 : 0.02;
  const tp = topPadInfo();
  const topPad = tp.topPad;
  const botPad = portrait ? 0.215 : 0.19;
  const halfX = 1 - padX * 2;
  const halfY = 1 - topPad - botPad;
  const cyNdc = (topPad - botPad) - (portrait ? 0.06 : 0.0);

  const dirFor = (e) => new THREE.Vector3(Math.sin(az) * Math.cos(e), Math.sin(e), Math.cos(az) * Math.cos(e)).normalize();
  let dir = dirFor(elev);
  const samples = frameSamples(portrait);

  /* 부스 4기가 화면 안에서 고르게 앉도록, 샘플의 실제 폭·깊이 중심을 목표로 잡는다 */
  let sx0 = Infinity, sx1 = -Infinity;
  samples.forEach(p => { sx0 = Math.min(sx0, p.x); sx1 = Math.max(sx1, p.x); });
  const cx = isFinite(sx0) ? (sx0 + sx1) / 2 : 0;
  const tgtX = portrait ? cx : cx * 0.72 + 0.06;
  const tgtY = 1.24, tgtZ = -0.20;   // 사선 구도의 무게중심

  const cam = new THREE.PerspectiveCamera(fov, aspect, 0.06, 120);

  function measure(t, d0){
    let d = d0, needX = 1, needY = 1, minY = 1, maxY = -1, minX = 1, maxX = -1;
    const v = new THREE.Vector3();
    for (let i = 0; i < 12; i++){
      cam.position.copy(t).addScaledVector(dir, d);
      cam.fov = fov;
      cam.lookAt(t);
      cam.updateMatrixWorld(true);
      cam.updateProjectionMatrix();
      needX = 0; minY = 1; maxY = -1; minX = 1; maxX = -1;
      for (const p of samples){
        v.copy(p).project(cam);
        needX = Math.max(needX, Math.abs(v.x));
        minY = Math.min(minY, v.y);
        maxY = Math.max(maxY, v.y);
        minX = Math.min(minX, v.x);
        maxX = Math.max(maxX, v.x);
      }
      needY = ((maxY - minY) / 2) / halfY;
      const need = Math.max(needX / halfX, needY);
      if (ovLog) ovLog.push({ i, d: +d.toFixed(2), needX: +(needX / halfX).toFixed(2), needY: +needY.toFixed(2) });
      if (Math.abs(need - 1) < 0.004) break;
      d *= need;
    }
    return { d, cy: (minY + maxY) / 2, cx: (minX + maxX) / 2 };
  }

  const tgt = new THREE.Vector3(tgtX, tgtY, tgtZ);
  const halfH = () => Math.tan(fov * Math.PI / 360);

  let r = measure(tgt, portrait ? 16 : 13);
  /* 콘텐츠 세로 중심을 안전 영역에 — 한 번만, 높이는 과하지 않게 */
  tgt.y = clamp(tgt.y + (r.cy - cyNdc) * halfH() * r.d, 0.95, 2.05);
  /* 콘텐츠가 좌우로 고르게 앉도록 목표를 카메라 오른쪽 방향으로 한 번 보정 */
  if (Math.abs(r.cx) > 0.02){
    const right = new THREE.Vector3().crossVectors(Y, dir).normalize();
    const halfW = halfH() * aspect * r.d;
    tgt.addScaledVector(right, r.cx * halfW);
  }
  r = measure(tgt, r.d);

  /* 천장(4.62m) 아래로 카메라를 붙잡는다 — 지붕 위에서 내려다보면 룸이 가려진다 */
  const MAX_Y = 4.16;
  if (tgt.y + Math.sin(elev) * r.d > MAX_Y){
    elev = Math.asin(clamp((MAX_Y - tgt.y) / r.d, 0.04, 0.95));
    dir = dirFor(elev);
    r = measure(tgt, r.d);
  }
  let pos = tgt.clone().addScaledVector(dir, r.d);
  if (pos.y > MAX_Y){
    const d = Math.max(6, (MAX_Y - tgt.y) / dir.y);
    pos = tgt.clone().addScaledVector(dir, d);
  }
  /* 시점을 옆으로 돌려도 옆벽 밖으로 나가지 않게 — 시선을 유지한 채 안쪽으로 당긴다 */
  const LIMX = 7.6, LIMZ = 14.8;
  let k = 1;
  if (pos.x > LIMX) k = Math.min(k, (LIMX - tgt.x) / (pos.x - tgt.x));
  if (pos.x < -LIMX) k = Math.min(k, (-LIMX - tgt.x) / (pos.x - tgt.x));
  if (pos.z > LIMZ) k = Math.min(k, (LIMZ - tgt.z) / (pos.z - tgt.z));
  if (k < 1 && k > 0.35){
    pos = tgt.clone().addScaledVector(pos.clone().sub(tgt), k);
  }
  /* 방 경계에 걸려 더 물러나지 못하면 자리를 지키고 화각을 넓혀 프레임을 맞춘다
     — 카메라를 당겨 부스 끝이 잘리는 대신 네 부스가 여백까지 그대로 담긴다 */
  const dAct = pos.distanceTo(tgt);
  if (dAct < r.d - 0.01 && dAct > 1){
    const need = measure(tgt, dAct).d / dAct;
    if (need > 1.002){
      fov = Math.min(72, 2 * Math.atan(Math.tan(fov * Math.PI / 360) * need) * 180 / Math.PI);
      r = measure(tgt, dAct);
    }
  }

  const out = { pos, tgt, fov, d: r.d };
  ovCache = { key, val: out };
  return out;
}

/* 부스 선택 뷰 — 캐시: 키가 같은(같은 부스·같은 화면) 때는 다시 계산하지 않는다.
   거리(d)는 드래그로 시점을 돌릴 수 있는 범위 전체에서 한 번만 구해 고정한다 —
   예전에는 오빗 각도마다 매 프레임 다시 맞춰서, 스와이프하는 동안 거리가 계속
   흘렀다(묵직하게 느껴지는 원인). 이제는 카메라가 같은 반경으로 선회한다. */
let bsCache = { key: '', out: null, idx: -1 };
const bsPos = new THREE.Vector3(), bsTgt = new THREE.Vector3();
const bsDir = new THREE.Vector3(), bsFwd = new THREE.Vector3();
const bsRight = new THREE.Vector3(), bsUp = new THREE.Vector3();

/* 한 각도에서 부스 경계 8점이 안전 영역에 꼭 맞는 카메라 거리 */
function fitAt(center, pts, az, el, fov, aspect, halfX, halfY, cam, v, d0){
  const dir = new THREE.Vector3(Math.sin(az) * Math.cos(el), Math.sin(el), Math.cos(az) * Math.cos(el)).normalize();
  let d = d0;
  for (let k = 0; k < 16; k++){
    cam.position.copy(center).addScaledVector(dir, d);
    cam.lookAt(center);
    cam.updateMatrixWorld(true);
    cam.updateProjectionMatrix();
    let need = 1;
    for (const p of pts){
      v.copy(p).project(cam);
      need = Math.max(need, Math.abs(v.x) / halfX, Math.abs(v.y) / halfY);
    }
    if (Math.abs(need - 1) < 0.008) return d;
    d *= need;
    if (!isFinite(d)) return d0;
  }
  return d;
}

function boothFit(i){
  const bt = booths[i];
  if (!bt) return null;
  const W = window.innerWidth, H = Math.max(1, window.innerHeight);
  const key = i + '|' + W + 'x' + H;
  if (bsCache.key === key && bsCache.out) return bsCache.out;
  const portrait = W / H < 0.95;
  const aspect = W / H;
  const fov = portrait ? 50 : 40;
  /* 부스마다 «이웃 부스가 시야를 가리지 않는 쪽»에서 선다 (데이터의 viewAz) */
  const az0 = bt.data.viewAz != null ? bt.data.viewAz : bt.yaw + 0.26;
  const el0 = portrait ? 0.12 : 0.10;
  const center = new THREE.Vector3(bt.x, bt.base + H_OUT * 0.47, bt.z);

  /* 부스 경계 8점을 안전 영역에 꼭 맞추는 거리 계산 */
  const pts = [];
  const hw = bt.W / 2 + 0.10, hd = bt.D / 2 + 0.10;
  const c = Math.cos(bt.yaw), s = Math.sin(bt.yaw);
  for (const sx of [-1, 1]){
    for (const sz of [-1, 1]){
      const lx = sx * hw, lz = sz * hd;
      for (const y of [bt.base + 0.02, bt.base + H_OUT + 0.10]){
        pts.push(new THREE.Vector3(bt.x + lx * c + lz * s, y, bt.z - lx * s + lz * c));
      }
    }
  }
  const halfX = portrait ? 1.12 : 0.58;        // PC는 오른쪽 정보 카드를 비워 둔다
  const halfY = portrait ? 0.40 : 0.72;
  const cam = new THREE.PerspectiveCamera(fov, aspect, 0.06, 70);
  const v = new THREE.Vector3();
  /* 드래그로 돌아갈 수 있는 각도(오빗 ±0.42rad · 높이 -0.10~0.24rad)의 요구 거리를
     미리 표로 만든다 — 매 프레임 반복 계산하던 것을 표 사이 보간으로 대체한다.
     오빗 0(기본 시점)의 값은 예전과 같은 거리라, 가만히 있을 때 화면은 그대로다. */
  const AZ = [-0.42, -0.21, 0, 0.21, 0.42], EL = [-0.10, 0, 0.24];
  const gridD = [];
  for (const dz of AZ){
    for (const de of EL){
      gridD.push(fitAt(center, pts, az0 + dz, el0 + de, fov, aspect, halfX, halfY, cam, v, portrait ? 4.6 : 4.2));
    }
  }

  const out = { az0, el0, fov, aspect, center, portrait, gridD, AZ, EL,
                wantX: portrait ? 0 : -0.12, wantY: portrait ? 0.30 : 0.02 };
  out.d = gridD[2 * EL.length + 1];   // 기본 시점(오빗 0)
  bsCache = { key, out, idx: i };
  return out;
}

/* 표 사이 보간 — 오빗 각도에 따른 카메라 거리 (매 프레임 가볍게) */
function fitDist(b, azOff, elOff){
  const seg = (arr, v) => {
    const n = arr.length;
    if (v <= arr[0]) return { i: 0, t: 0 };
    if (v >= arr[n - 1]) return { i: n - 2, t: 1 };
    let i = 0;
    while (i < n - 2 && v > arr[i + 1]) i++;
    return { i, t: (v - arr[i]) / (arr[i + 1] - arr[i]) };
  };
  const za = seg(b.AZ, azOff), ze = seg(b.EL, elOff);
  const E = b.EL.length;
  const g = (i, j) => b.gridD[i * E + j];
  const d00 = g(za.i, ze.i), d10 = g(za.i + 1, ze.i);
  const d01 = g(za.i, ze.i + 1), d11 = g(za.i + 1, ze.i + 1);
  const top = d00 + (d10 - d00) * za.t;
  const bot = d01 + (d11 - d01) * za.t;
  return Math.max(2.35, (top + (bot - top) * ze.t) * 1.01);   // 표 사이 오차 여유 1%
}

/* 현재 오빗 각도로 부스 카메라 위치·표적을 계산 (매 프레임 비용 최소) */
function boothCam(b, outPos, outTgt){
  const az = b.az0 + view.orbitAz, el = b.el0 + view.orbitEl;
  const d = fitDist(b, view.orbitAz, view.orbitEl);
  bsDir.set(Math.sin(az) * Math.cos(el), Math.sin(el), Math.cos(az) * Math.cos(el)).normalize();
  outTgt.copy(b.center);
  outPos.copy(b.center).addScaledVector(bsDir, d);
  /* 화면 안 배치 — PC는 카드 왼쪽에, 모바일은 하단 시트 위쪽에 */
  bsFwd.copy(outTgt).sub(outPos).normalize();
  const right = bsRight.crossVectors(bsFwd, Y).normalize();
  const up = bsUp.crossVectors(right, bsFwd).normalize();
  const halfH = Math.tan(b.fov * Math.PI / 360) * d;
  const halfW = halfH * b.aspect;
  const sx = -b.wantX * halfW, sy = -b.wantY * halfH;
  outPos.addScaledVector(right, sx).addScaledVector(up, sy);
  outTgt.addScaledVector(right, sx).addScaledVector(up, sy);
}

function applyCamera(dt){
  const ov = overviewSetup();
  const p = view.p;
  const e = easeCinema(p);
  const bt = view.idx >= 0 ? boothFit(view.idx) : null;

  if (bt){
    boothCam(bt, bsPos, bsTgt);
    /* 완만한 호 — 중간 지점을 살짝 띄워 문 앞으로 미끄러지듯 이동(과확대 없음) */
    const mx = (ov.pos.x + bsPos.x) * 0.5;
    const my = (ov.pos.y + bsPos.y) * 0.5 + 0.42;
    const mz = (ov.pos.z + bsPos.z) * 0.5;
    const a = (1 - e) * (1 - e), b = 2 * (1 - e) * e, c = e * e;
    tmpV.set(
      ov.pos.x * a + mx * b + bsPos.x * c,
      ov.pos.y * a + my * b + bsPos.y * c,
      ov.pos.z * a + mz * b + bsPos.z * c
    );
    tmpV.x += view.parallax.x * (1 - p);
    tmpV.y += view.parallax.y * (1 - p);
    tmpV2.copy(ov.tgt).lerp(bsTgt, easeCinema(clamp(p * 1.12, 0, 1)));
  } else {
    tmpV.copy(ov.pos);
    tmpV.x += view.parallax.x * (1 - p);
    tmpV.y += view.parallax.y * (1 - p);
    tmpV2.copy(ov.tgt);
  }

  /* 손가락을 더 가깝게 따라오도록 부스 시점의 추종을 올린다 */
  const k = 1 - Math.exp(-dt * (view.mode === 'overview' ? 6.0 : 9.0));
  camPos.lerp(tmpV, k);
  camTgt.lerp(tmpV2, k);
  if (camPos.distanceToSquared(tmpV) < 1e-6) camPos.copy(tmpV);
  if (camTgt.distanceToSquared(tmpV2) < 1e-6) camTgt.copy(tmpV2);

  const fov = lerp(ov.fov, bt ? bt.fov : ov.fov, e);
  if (Math.abs(camera.fov - fov) > 0.01){ camera.fov = fov; camera.updateProjectionMatrix(); }

  camera.position.copy(camPos);
  camera.lookAt(camTgt);
}

/* 부스 내부 조명 — 공용 3기를 열린 부스의 좌표계로 옮긴다 (재질 결과는 기존과 동일) */
function applyInnerLights(bt, lit){
  const L = world.innerLights;
  if (!L || !bt) return;
  const c = Math.cos(bt.yaw), s = Math.sin(bt.yaw);
  const put = (o, lx, ly, lz) => o.position.set(bt.x + lx * c + lz * s, bt.base + ly, bt.z - lx * s + lz * c);
  put(L.spot, 0, H_IN - 0.06, 0.1);
  put(L.spot.target, 0, 0, -0.12);
  put(L.fill, 0, 1.42, 0.25);
  put(L.bounce, 0, 0.35, -0.3);
  L.spot.intensity = 24 * lit;
  L.fill.intensity = 5.0 * lit;
  L.bounce.intensity = 2.6 * lit;
}

function updateBoothVisuals(dt){
  const p = view.p;
  booths.forEach((bt, i) => {
    const active = view.idx === i;
    const t = active ? p : 0;

    /* 선택되지 않은 부스는 옆에 남은 채 시야를 가리지 않도록 흐려진다.
       더 들어간 뒤에는 아예 감춰서 이웃 부스 잔상이 화면에 걸리지 않게 한다. */
    if (!active && bt.mats){
      const dim = smooth(0.5, 0.9, p);
      if (Math.abs(dim - bt.dim) > 0.004){
        bt.dim = dim;
        bt.mats.forEach(m => {
          m.transparent = true;
          m.opacity = (m.userData.baseOp == null ? 1 : m.userData.baseOp) * (1 - dim);
          m.depthWrite = dim > 0.02 ? false : m.userData.baseDW;
        });
      }
    } else if (active && bt.dim !== 0 && bt.mats){
      bt.dim = 0;
      bt.mats.forEach(m => {
        m.transparent = m.userData.baseOp < 1 || m.userData.forceT === true;
        m.opacity = m.userData.baseOp == null ? 1 : m.userData.baseOp;
        m.depthWrite = m.userData.baseDW;
      });
    }

    /* 완전히 들어간 뒤에는 이웃 부스를 렌더에서 빼 잔상·그림자 간섭을 없앤다 */
    const away = !active && !bt.custom && p > 0.9;
    if (bt.group.visible === away) bt.group.visible = !away;
    if (away) return;
    const dimK = active ? 1 : 1 - smooth(0.5, 0.9, p);
    const fade = smooth(0.50, 0.92, t);
    if (bt.custom){
      /* 설계 모형 — 선택되면 골드 엣지가 밝아지고 코어가 돌아간다 */
      const lit = active ? smooth(0.05, 0.6, t) : 0;
      bt.rig.edgeMat.opacity = (0.55 + lit * 0.4) * Math.max(0.06, dimK);
      if (bt.rig.guideMat) bt.rig.guideMat.opacity = (0.45 + lit * 0.4) * Math.max(0.06, dimK);
      bt.rig.lamp.intensity = (1.0 + lit * 1.8) * Math.max(0.05, dimK);
      bt.rig.lowLamp.intensity = (0.6 + lit * 1.0) * Math.max(0.05, dimK);
      if (bt.rig.core){
        bt.rig.core.rotation.y += dt * 0.35;
        bt.rig.core.rotation.x = 0.36 + Math.sin(clockT * 0.5) * 0.06;
        bt.rig.core.material.opacity = (0.6 + lit * 0.35);
      }
      if (bt.zoneLine){
        bt.zoneLine.material.opacity = (0.24 + lit * 0.4) * Math.max(0.08, dimK);
      }
      return;
    }
    bt.front.visible = fade < 0.995;
    bt.frontParts.forEach(m => {
      /* 앞벽은 걷어 내고 정면 오픈형으로 — 안이 한눈에 보이게 */
      m.material.opacity = (1 - fade) * dimK;
      m.material.depthWrite = fade < 0.35;
      m.material.castShadow = fade < 0.5;
    });
    (bt.door.userData.frameMats || []).forEach(m => {
      /* 문틀·상인방·트랜섬까지 완전히 걷어 낸다 — 완전 개방에서 정면 가운데를 가리는 것은 문짝뿐이 아니다 */
      m.opacity = (1 - fade) * dimK;
      m.depthWrite = fade < 0.35;
      m.castShadow = fade < 0.5;
    });
    (bt.portalMats || []).forEach(m => {
      /* 개구부 단면 라이닝(세로 밴드·상인방) — 개방 시 잔상도 남기지 않는다 */
      m.opacity = (1 - fade) * dimK;
      m.depthWrite = fade < 0.35;
    });
    bt.door.visible = fade < 0.995;
    if (bt.portal) bt.portal.visible = fade < 0.995;
    if (bt.doorGlow) bt.doorGlow.material.opacity = 0.28 * (1 - smooth(0.05, 0.4, t)) * dimK;

    /* 정면 오픈형 — 문짝은 짧게 열렸다가(각도 55°) 앞벽이 걷히기 전에 함께 사라진다.
       열린 문짝이 부스 안(피아노·캐릭터·라인타공·조명)을 가리지 않게 하는 핵심. */
    const leafOpen = smooth(0.06, 0.34, t);
    const leafFade = smooth(0.16, 0.46, t);
    (bt.door.userData.pivots || []).forEach(({ pivot, ext, mats }) => {
      pivot.visible = leafFade < 0.995;
      pivot.rotation.y = -ext * DOOR_SWING * leafOpen;
      mats.forEach(m => {
        const base = m.userData.leafBase || { op: 1, t: false, dw: true };
        m.transparent = base.t || leafFade > 0.01;
        m.opacity = base.op * (1 - leafFade) * dimK;
        m.depthWrite = leafFade < 0.02 ? base.dw : false;
      });
    });
    (bt.door.userData.spills || []).forEach(sp => { sp.material.opacity = 0.25 * (1 - leafFade); });

    const showInner = t > 0.02;
    bt.inner.visible = showInner;
    if (showInner && bt.rig){
      const lit = smooth(0.16, 0.86, t);
      applyInnerLights(bt, lit);
      if (bt.rig.glowPlane) bt.rig.glowPlane.material.opacity = 0.34 * lit;
      if (bt.rig.ring) bt.rig.ring.material.opacity = 0.55 * lit;
      if (bt.rig.wire) bt.rig.wire.material.opacity = 0.7 * lit;
    } else if (bt.rig){
      /* 부스가 닫혀 내부가 보이지 않으면 공용 조명도 꾸어 둔다 */
      applyInnerLights(bt, 0);
    }
    /* 문 앞 구역 라인 — 선택되면 밝게 */
    if (bt.zoneLine){
      const on = active ? smooth(0.05, 0.5, t) : 0;
      bt.zoneLine.material.opacity = (0.22 + on * 0.42) * dimK;
    }

  });
}

function setBooth(i){
  if (!booths.length) return;
  i = ((i % booths.length) + booths.length) % booths.length;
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

/* 샥샥 넘기기 — 선택 상태에서 좌우로 다음/이전 등급 */
function stepBooth(dir){
  if (!booths.length) return;
  if (view.mode !== 'booth' || view.idx < 0) { setBooth(dir > 0 ? 0 : booths.length - 1); return; }
  setBooth(view.idx + dir);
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
const plateV = new THREE.Vector3();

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
    /* 라벨을 눌러도 3D 부스 본체를 누른 것과 똑같이 선택·이동 */
    el.addEventListener('click', (ev) => { ev.stopPropagation(); setBooth(i); });
    wrap.appendChild(el);
    /* 부스 지붕 위 — 방 안에서 가장 읽기 좋은 높이 */
    const anchor = new THREE.Vector3(b.x, b.base + H_OUT + 0.34, b.z);
    plates[b.key] = { el, anchor, below: false, dx: 0 };
  });
  world.plateEls = BOOTHS.map(b => plates[b.key].el);
}

function updatePlates(){
  const wrap = el.wrap || (el.wrap = document.getElementById('plates'));
  if (!wrap) return;
  /* 숨길 때는 DOM 을 읽기 전에 빠져나간다 */
  const show = view.mode === 'overview' && view.p < 0.35;
  /* 보임 상태가 바뀌는 순간에는 레이아웃이 다시 계산되므로 측정값을 즉시 새로 잡는다 */
  if (uiM.shown !== show){ uiM.shown = show; measureUI(true); }
  wrap.classList.toggle('is-hidden', !show);
  if (!show) return;

  const m = uiM;
  const W = m.W, H = m.H;
  const limitY = Math.min(H - 8, m.dockTop - 10);
  const barBottom = m.barBottom || 72;
  /* 히어로 제목(.intro)과 겹치지 않도록 실제 DOM 사각형을 안전 경계로 쓴다 */
  const introR = m.intro;

  const v = plateV;
  const items = [];
  BOOTHS.forEach((b, i) => {
    const pl = plates[b.key];
    if (!pl) return;
    v.copy(pl.anchor).project(camera);
    const w = (m.plateW && m.plateW[i]) || 150, h = (m.plateH && m.plateH[i]) || 44;
    let x = (v.x * 0.5 + 0.5) * W + (pl.dx || 0);
    let y = (-v.y * 0.5 + 0.5) * H;
    x = clamp(x, w / 2 + 8, W - w / 2 - 8);
    items.push({ el: pl.el, x, y, w, h, i, below: pl.below });
  });

  /* 라벨이 제목과 같은 가로 구간에 있으면 제목 아래로 내려야 한다 */
  const minTopFor = (x0, x1) => {
    let top = barBottom + 10;
    if (introR && introR.height > 0 && x1 > introR.left - 10 && x0 < introR.right + 10){
      top = Math.max(top, introR.bottom + 12);
    }
    return top;
  };
  const box = it => (it.below
    ? [it.x - it.w / 2, it.y, it.x + it.w / 2, it.y + it.h]
    : [it.x - it.w / 2, it.y - it.h, it.x + it.w / 2, it.y]);

  /* 1차 — 각 라벨을 허용 범위 안에 앉힌다 */
  items.forEach(it => {
    it.minTop = minTopFor(it.x - it.w / 2, it.x + it.w / 2);
    it.maxTop = Math.max(it.minTop, limitY - it.h);
    let top = it.below ? it.y : it.y - it.h;
    top = clamp(top, it.minTop, it.maxTop);
    it.y = it.below ? top : top + it.h;
  });

  /* 2차 — 라벨끼리 겹치면 아래쪽 라벨을 더 내리고, 자리가 없으면 위 라벨을 올린다 */
  for (let pass = 0; pass < 6; pass++){
    let moved = false;
    for (let k = 0; k < items.length; k++){
      for (let j = 0; j < k; j++){
        const A = items[j], B = items[k];
        const a = box(A), c = box(B);
        const ox = Math.min(a[2], c[2]) - Math.max(a[0], c[0]);
        const oy = Math.min(a[3], c[3]) - Math.max(a[1], c[1]);
        if (ox <= 4 || oy <= -6) continue;
        moved = true;
        const push = oy + 6;
        /* 아래쪽(B)을 내려 본다 */
        const bTop = c[1] + push;
        if (bTop <= B.maxTop + 0.5){
          const delta = bTop - c[1];
          B.y += B.below ? delta : delta;
          B.minTop = Math.max(B.minTop, minTopFor(B.x - B.w / 2, B.x + B.w / 2));
        } else {
          /* 아래가 막혔으면 위쪽(A)을 위로 */
          const aTop = a[1] - push;
          if (aTop >= A.minTop - 0.5){
            A.y -= push;
          } else if (bTop <= limitY - B.h + 0.5){
            B.y += (limitY - B.h) - c[1];
          }
        }
      }
    }
    /* 다시 허용 범위로 */
    items.forEach(it => {
      it.minTop = Math.max(it.minTop, minTopFor(it.x - it.w / 2, it.x + it.w / 2));
      let top = it.below ? it.y : it.y - it.h;
      top = clamp(top, it.minTop, it.maxTop);
      it.y = it.below ? top : top + it.h;
    });
    if (!moved) break;
  }

  /* 최종 — 어떤 경우에도 제목과 1px도 겹치지 않게 한 번 더 보정 */
  items.forEach(it => {
    if (!introR) return;
    const b = box(it);
    const hx = Math.min(b[2], introR.right) - Math.max(b[0], introR.left);
    const hy = Math.min(b[3], introR.bottom) - Math.max(b[1], introR.top);
    if (hx > 0 && hy > 0){
      const top = Math.min(introR.bottom + 12, limitY - it.h);
      it.y = it.below ? top : top + it.h;
    }
  });

  items.forEach(it => {
    const tr = it.below ? 'translate(-50%, 0)' : 'translate(-50%, -100%)';
    /* 같은 자리면 DOM 을 다시 쓰지 않는다 — 스타일 재계산·합성 비용을 아낀다 */
    const lp = it.el.__lp;
    if (!lp || Math.abs(lp[0] - it.x) > 0.4 || Math.abs(lp[1] - it.y) > 0.4 || lp[2] !== tr){
      it.el.style.transform = `${tr} translate(${it.x.toFixed(1)}px, ${it.y.toFixed(1)}px)`;
      it.el.style.left = '0px';
      it.el.style.top = '0px';
      it.el.__lp = [it.x, it.y, tr];
    }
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
  el.cardCtaTx = document.getElementById('cardCtaTx');
  el.cardPos = document.getElementById('cardPos');
  el.cardPrev = document.getElementById('cardPrev');
  el.cardNext = document.getElementById('cardNext');
  el.cardNote = document.getElementById('cardNote');
  el.cardBack = document.getElementById('cardBack');
  el.chips = [...document.querySelectorAll('.chip')];
  el.allBtn = document.getElementById('allBtn');
  el.hint = document.getElementById('hint');
  el.hintTx = document.getElementById('hintTx');
  el.dock = document.querySelector('.dock');
  el.bar = document.querySelector('.bar');
  el.boot = document.getElementById('boot');
  el.bootBar = document.getElementById('bootBar');
  el.bootTx = document.getElementById('bootTx');
}

function syncUI(){
  const on = view.mode === 'booth' && view.idx >= 0;
  document.body.classList.toggle('booth-open', on);
  el.chips.forEach((c, i) => c.setAttribute('aria-pressed', String(on && view.idx === i)));
  BOOTHS.forEach((b, i) => {
    const pl = plates[b.key];
    if (!pl) return;
    pl.el.classList.toggle('is-active', on && view.idx === i);
    pl.el.setAttribute('aria-pressed', String(on && view.idx === i));
  });
  el.allBtn.disabled = !on;
  el.intro.classList.toggle('is-out', on);
  el.hint.classList.toggle('is-out', on);
  /* 모드가 바뀌면 제목·독 위치가 달라진다 — 측정값을 다시 잡아 둔다 */
  measureUI(true);
  if (on){
    const b = BOOTHS[view.idx];
    el.card.hidden = false;
    el.cardK.textContent = `${b.idx} / ${b.en}`;
    el.cardTag.textContent = b.tag || (b.key === 'db' ? '4면 2중' : b.key === 'ssp' ? '정면 2중' : '스튜디오');
    el.cardName.textContent = b.name;
    el.cardSize.textContent = b.size;
    el.cardDesc.textContent = b.desc;
    el.cardTags.innerHTML = b.tags.map(t => `<li>${t}</li>`).join('');
    /* 쇼룸에서 고른 등급·규격이 그대로 넘어갔다는 것을 시뮬레이터가 알려 줄 수 있게 표시 (2026-12-09) */
    el.cardCta.href = b.link + (b.link.indexOf('?') >= 0 ? '&' : '?') + 'from=showroom';
    if (el.cardCtaTx) el.cardCtaTx.textContent = b.cta || '이 등급으로 3D 견적 맞춰보기';
    if (el.cardPos) el.cardPos.textContent = `${view.idx + 1} / ${BOOTHS.length}`;
    const cl = document.getElementById('customLink');
    if (cl) cl.setAttribute('aria-pressed', String(on && view.idx === BOOTHS.length - 1));
    /* 칩 독이 접히는 폭(≤900)에서는 카드가 유일한 조작부 — 넘기는 방법을 여기서 알려 줍니다 */
    el.cardNote.textContent = window.matchMedia('(max-width:900px)').matches
      ? '좌우로 넘겨 다음 부스 · 안을 드래그해 둘러보기'
      : b.note;
    el.hintTx.textContent = '좌우로 넘겨 다음 부스 · 드래그로 둘러보기';
    requestAnimationFrame(() => el.card.classList.add('is-in'));
  } else {
    el.card.classList.remove('is-in');
    el.card.hidden = true;
    el.hintTx.textContent = '부스를 누르면 안이 열립니다 · 드래그로 둘러보기';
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
  const custom = document.getElementById('customLink');
  if (custom){
    custom.addEventListener('click', () => {
      if (view.mode === 'booth' && view.idx === BOOTHS.length - 1) setOverview();
      else setBooth(BOOTHS.length - 1);
    });
  }
  if (el.cardPrev) el.cardPrev.addEventListener('click', (e) => { e.stopPropagation(); stepBooth(-1); });
  if (el.cardNext) el.cardNext.addEventListener('click', (e) => { e.stopPropagation(); stepBooth(1); });

  /* 카드를 좌우로 샥샥 — 버튼·링크를 누르는 탭과는 구분한다 */
  if (el.card){
    let cx0 = 0, cy0 = 0, ct0 = 0, tracking = false;
    el.card.addEventListener('touchstart', e => {
      if (e.touches.length !== 1) { tracking = false; return; }
      tracking = true;
      cx0 = e.touches[0].clientX; cy0 = e.touches[0].clientY; ct0 = performance.now();
    }, { passive: true });
    el.card.addEventListener('touchend', e => {
      if (!tracking) return;
      tracking = false;
      const t = e.changedTouches[0]; if (!t) return;
      const dx = t.clientX - cx0, dy = t.clientY - cy0, dt = performance.now() - ct0;
      if (dt < 700 && Math.abs(dx) > 44 && Math.abs(dx) > Math.abs(dy) * 1.6){
        stepBooth(dx < 0 ? 1 : -1);
        e.preventDefault();
      }
    });
    el.card.addEventListener('pointerdown', e => {
      if (e.pointerType === 'touch') return;
      cx0 = e.clientX; cy0 = e.clientY; ct0 = performance.now(); tracking = true;
    });
    el.card.addEventListener('pointerup', e => {
      if (!tracking || e.pointerType === 'touch') return;
      tracking = false;
      const dx = e.clientX - cx0, dy = e.clientY - cy0, dt = performance.now() - ct0;
      if (dt < 700 && Math.abs(dx) > 54 && Math.abs(dx) > Math.abs(dy) * 1.6) stepBooth(dx < 0 ? 1 : -1);
    });
  }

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
let downX = 0, downY = 0, downT = 0;

function pickBooth(){
  if (!booths.length) return -1;
  ray.setFromCamera(pointer, camera);
  const hits = ray.intersectObjects(booths.map(b => b.hit), false);
  if (!hits.length) return -1;
  return booths.findIndex(b => b.hit === hits[0].object);
}

function bindPointer(){
  const c = canvas;
  /* 캔버스는 화면을 꽉 채운다 — pointermove 마다 getBoundingClientRect 를 읽어
     레이아웃을 다시 계산시키지 않고 뷰포트 크기를 그대로 쓴다 */
  const rect = () => ({ left: 0, top: 0, width: window.innerWidth, height: window.innerHeight });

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
      view.orbitAzT = clamp(view.orbitAzT - dx * 0.0050, -lim, lim);
      view.orbitElT = clamp(view.orbitElT + dy * 0.0030, -0.10, 0.24);
      view.active = true;
      invalidate(3);
      return;
    }

    /* 전시장 전체 뷰 — 끌어서 시점을 옆으로 돌려 본다 */
    if (dragging && view.mode === 'overview'){
      const dx = e.clientX - lastX;
      dragMoved += Math.abs(dx) + Math.abs(e.clientY - lastY);
      lastX = e.clientX; lastY = e.clientY;
      view.ovAzT = clamp(view.ovAzT - dx * 0.0042, -0.30, 0.30);
      view.active = true;
      invalidate(3);
      return;
    }

    /* 라벨이 손끝을 피해 움직이지 않도록 전체 뷰에서는 시차 이동을 두지 않는다 */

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
    downX = e.clientX; downY = e.clientY; downT = performance.now();
    c.classList.add('is-grabbing');
    try { c.setPointerCapture(e.pointerId); } catch (err){}
  });

  /* 터치 — 한 손가락 좌우 스와이프는 다음/이전 등급 (세로·느린 드래그는 시점 회전) */
  let tX0 = 0, tY0 = 0, tT0 = 0;
  c.addEventListener('touchstart', e => {
    if (e.touches.length !== 1) return;
    tX0 = e.touches[0].clientX; tY0 = e.touches[0].clientY; tT0 = performance.now();
  }, { passive: true });
  c.addEventListener('touchend', e => {
    const t = e.changedTouches[0];
    if (!t) return;
    const dx = t.clientX - tX0, dy = t.clientY - tY0, dt = performance.now() - tT0;
    if (view.mode === 'booth' && dt < 800 && Math.abs(dx) > 48 && Math.abs(dx) > Math.abs(dy) * 1.6){
      dragging = false;
      stepBooth(dx < 0 ? 1 : -1);
    }
  }, { passive: true });

  c.addEventListener('pointerup', e => {
    if (!dragging) return;
    dragging = false;
    c.classList.remove('is-grabbing');
    try { c.releasePointerCapture(e.pointerId); } catch (err){}

    /* 마우스 — 짧고 빠른 좌우 플릭은 다음/이전 등급 (터치는 touchend 담당) */
    const fdx = e.clientX - downX, fdy = e.clientY - downY, fdt = performance.now() - downT;
    if (e.pointerType === 'mouse' && view.mode === 'booth' && fdt < 800 && Math.abs(fdx) > 58 && Math.abs(fdx) > Math.abs(fdy) * 1.7){
      stepBooth(fdx < 0 ? 1 : -1);
      return;
    }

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
let shadowP = -1;
let rafId = 0;

/* ---------- 적응형 해상도 (터치 기기) ----------
   기기·화면·발열 상태에 따라 같은 3D 도 실제 프레임 예산이 다르다. 프레임 시간을
   재서 20ms 를 넘으면 그리기 해상도를 한 단계 낮추고(최저 0.68배), 여유가 생기면
   다시 올린다. 정지 화면은 항상 최상 해상도로 그려 화질을 지키고, 움직이는 동안만
   부드러움을 우선한다 → 기기별로 자동으로 맞춰지므로 "아직 버벅인다"가 반복되지 않는다.
   (2026-12-07 대표님 "태블릿 아직 버벅이던데") */
let renderScale = 1;
let scaleAcc = 0, scaleN = 0, scaleCool = 0;
function applyRenderScale(){
  if (!renderer) return;
  const base = pixelRatioFor(window.innerWidth, window.innerHeight);
  renderer.setPixelRatio(Math.max(0.75, base * renderScale));
  renderer.setSize(window.innerWidth, window.innerHeight, false);
  camera.aspect = window.innerWidth / Math.max(1, window.innerHeight);
  camera.updateProjectionMatrix();
  /* setSize 는 드로잉 버퍼를 비운다 — 바로 한 장 다시 그려 검은 화면이 남지 않게 */
  invalidate(2);
}
function adaptResolution(dtMs){
  if (!isTouchDevice()) return;
  if (/noadapt/.test(location.search)) return;   // QA — 배율 고정
  if (scaleCool > 0){ scaleCool -= dtMs; return; }
  scaleAcc += dtMs; scaleN++;
  if (scaleAcc < 900) return;              // 약 1초 동안 평균으로 판단
  const avg = scaleAcc / scaleN;
  scaleAcc = 0; scaleN = 0;
  if (avg > 20 && renderScale > 0.70){
    renderScale = Math.max(0.68, renderScale - 0.16);
    scaleCool = 1400; applyRenderScale();
  } else if (avg < 13 && renderScale < 1){
    renderScale = Math.min(1, renderScale + 0.08);
    scaleCool = 2200; applyRenderScale();
  }
}
/* 루프 — 화면이 움직이는 동안만 프레임을 돌리고, 멈추면 루프를 끝낸다(demand 렌더).
   스케줄링은 rAF 콜백(frame)이, 그리기는 loop 가 나눠 담는다 — 그리기가 오래 걸린
   프레임 뒤에 예약된 rAF 가 이미 대기 중이면 이번 틱은 건너뛰어 프레임이 몰아서
   튀는 것을 막는다(저사양 기기의 스터터 방지). */
function loop(t){
  rafId = 0;
  const now = t || performance.now();
  const rawDt = now - (lastT || now);
  const dt = Math.min(0.05, rawDt / 1000);
  lastT = now;
  if (!view.active) return;
  clockT += dt;
  adaptResolution(rawDt);

  view.p += (view.pTarget - view.p) * (1 - Math.exp(-dt * 5.2));
  if (Math.abs(view.pTarget - view.p) < 0.0012) view.p = view.pTarget;
  view.orbitAz += (view.orbitAzT - view.orbitAz) * (1 - Math.exp(-dt * 18));
  view.orbitEl += (view.orbitElT - view.orbitEl) * (1 - Math.exp(-dt * 18));
  view.ovAz += (view.ovAzT - view.ovAz) * (1 - Math.exp(-dt * 12));
  view.ovEl += (view.ovElT - view.ovEl) * (1 - Math.exp(-dt * 12));
  view.parallax.x += (view.parallax.tx - view.parallax.x) * (1 - Math.exp(-dt * 4));
  view.parallax.y += (view.parallax.ty - view.parallax.y) * (1 - Math.exp(-dt * 4));

  applyCamera(dt);
  updateBoothVisuals(dt);
  updatePlates();

  /* 먼지 — 아주 느리게 떠다니는 공기 (드래그 중에는 쉬어 프레임을 아낸다) */
  if (world.dust && !dragging){
    const pa = world.dust.geometry.attributes.position;
    for (let i = 0; i < pa.count; i++){
      pa.setY(i, pa.getY(i) + Math.sin(clockT * 0.6 + i) * 0.00035);
    }
    pa.needsUpdate = true;
    world.dust.rotation.y = Math.sin(clockT * 0.06) * 0.02;
  }

  /* 그림자 맵은 문이 움직일 때만 다시 그린다 — 정지 화면 비용 절감
     (전환 중에도 매 프레임이 아니라 문짝 각도가 눈에 띄게 바뀔 때만 갱신) */
  if (Math.abs(view.p - shadowP) > 0.06){
    renderer.shadowMap.needsUpdate = true;
    shadowP = view.p;
  }
  renderer.render(scene, camera);

  const settled =
    view.p === view.pTarget &&
    Math.abs(view.orbitAzT - view.orbitAz) < 0.0008 &&
    Math.abs(view.orbitElT - view.orbitEl) < 0.0008 &&
    Math.abs(view.ovAzT - view.ovAz) < 0.0008 &&
    Math.abs(view.ovElT - view.ovEl) < 0.0008 &&
    Math.abs(view.parallax.tx - view.parallax.x) < 0.001 &&
    Math.abs(view.parallax.ty - view.parallax.y) < 0.001;
  if (settled){
    /* 화면이 멈추면 루프 자체를 끈다 — 유휴 상태에서 초당 60~120번 깨어나던 빈 프레임 제거 */
    view.active = false;
    /* 움직이는 동안 낮춘 해상도는 정지 시점에 반드시 최상으로 돌려놓는다 —
       멈춘 화면은 화질이 우선(기기가 느리면 다시 자동으로 내려간다) */
    if (renderScale < 0.999){
      renderScale = 1;
      renderer.setPixelRatio(pixelRatioFor(window.innerWidth, window.innerHeight));
      renderer.setSize(window.innerWidth, window.innerHeight, false);
    }
    renderer.shadowMap.needsUpdate = true;
    renderer.render(scene, camera);
    return;
  }
  if (rafId) return;
  rafId = requestAnimationFrame(frame);
}

function frame(t){
  rafId = 0;
  loop(t);
}

function invalidate(n = 1){
  if (!view.active){
    view.active = true;
    lastT = 0;
  }
  if (!rafId) rafId = requestAnimationFrame(frame);
}

function resize(){
  const w = window.innerWidth, h = window.innerHeight;
  renderer.setPixelRatio(Math.max(0.75, pixelRatioFor(w, h) * renderScale));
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

/* 부팅 워밍업 — 진입 순간에 한꺼번에 일어나던 GPU 준비 작업을 로딩 화면 뒤에서 끝낸다.
   ① 장면의 모든 재질 프로그램을 미리 컴파일 (renderer.compile)
   ② 아직 열리지 않은 부스의 내부·문까지 한 프레임 그려 텍스처를 GPU 에 올린다
   → 부스를 누른 직후 첫 프레임이 멈칫하던 현상(셰이더 컴파일·텍스처 업로드 블로킹) 제거 */
function prewarmGPU(){
  const t0 = performance.now();
  const culled = [], vis = [];
  scene.traverse(o => {
    if (o.isMesh || o.isPoints || o.isLine || o.isSprite){
      culled.push(o, o.frustumCulled);
      o.frustumCulled = false;       // 카메라 밖 재질·텍스처까지 한 번에 준비
    }
  });
  booths.forEach(bt => {
    vis.push(bt.group, bt.group.visible); bt.group.visible = true;
    if (bt.inner){ vis.push(bt.inner, bt.inner.visible); bt.inner.visible = true; }
    const piv = bt.door && bt.door.userData.pivots;
    if (piv) piv.forEach(p => { vis.push(p.pivot, p.pivot.visible); p.pivot.visible = true; });
  });

  /* 워밍업 그려보기는 작은 뷰포트로 — 셰이더·텍스처 준비는 해상도와 무관하고
     로딩 화면 뒤에서 큰 화면을 두 번 그리면 저사양 폰에서 첫 진입만 느려진다 */
  const w0 = Math.max(1, window.innerWidth), h0 = Math.max(1, window.innerHeight);
  const pr0 = renderer.getPixelRatio();
  renderer.setPixelRatio(1);
  renderer.setSize(320, 200, false);
  camera.aspect = 320 / 200;
  camera.updateProjectionMatrix();

  renderer.compile(scene, camera);
  renderer.render(scene, camera);

  renderer.setPixelRatio(pr0);
  renderer.setSize(w0, h0, false);
  camera.aspect = w0 / h0;
  camera.updateProjectionMatrix();

  for (let i = 0; i < culled.length; i += 2) culled[i].frustumCulled = culled[i + 1];
  for (let i = 0; i < vis.length; i += 2) vis[i].visible = vis[i + 1];
  return Math.round(performance.now() - t0);
}

function boot(){
  cacheEls();
  makeRenderer();
  makeScene();
  buildWorld();
  layoutBooths();
  const mergedN = mergeStaticWorld();
  window.__showroomMerged = mergedN;   // QA — 병합으로 줄어든 메시 수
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
  el.bootTx.innerHTML = '셰이더·텍스처 준비 중 <b>02</b>';
  /* 이 작업이 끝난 뒤에 로딩 화면을 걷어야 진입하자마자 뻣뻣해지지 않는다 */
  const warmMs = prewarmGPU();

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

  rafId = requestAnimationFrame(loop);
  window.__showroomWarm = warmMs;

  /* 웹폰트가 늦게 붙으면 제목·이름표 높이가 바뀐다 — 붙은 뒤 한 번 다시 재어
     라벨 위치와 카메라 여백을 실제 화면에 맞춘다 (로딩 직후 1회) */
  const settleUI = () => { measureUI(true); invalidate(3); };
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(settleUI).catch(() => {});
  setTimeout(settleUI, 1200);
  /* 디버그 · 캡처용 */
  window.__showroom = {
    scene, camera, renderer, view, booths, BOOTHS, world,
    /* QA — 적응형 해상도 배율 고정 (1 = 최대) */
    setRenderScale(v){ renderScale = Math.max(0.6, Math.min(1, v)); applyRenderScale(); return { scale: renderScale, pr: renderer.getPixelRatio() }; },
    getRenderScale(){ return { scale: renderScale, pr: renderer.getPixelRatio(), w: renderer.domElement.width, h: renderer.domElement.height }; },
    go: i => setBooth(i), all: setOverview,
    /* 전환 중간 프레임 검수용 — p 를 고정해 한 장면을 그린다 */
    snapP(i, p){
      view.mode = i >= 0 ? 'booth' : 'overview';
      view.idx = i;
      view.p = p; view.pTarget = p;
      view.orbitAz = view.orbitAzT = 0; view.orbitEl = view.orbitElT = 0;
      view.parallax.x = view.parallax.y = view.parallax.tx = view.parallax.ty = 0;
      applyCamera(10); applyCamera(10);
      updateBoothVisuals(0.5);
      updatePlates();
      syncUI();
      el.card.classList.toggle('is-in', i >= 0);
      renderer.shadowMap.needsUpdate = true;
      renderer.render(scene, camera);
    },
    labels: world.plateEls || [],
    fit(i){ const b = boothFit(i); return b ? { d: +b.d.toFixed(2), az0: +b.az0.toFixed(2), el0: +b.el0.toFixed(2), gridD: b.gridD.map(v => +v.toFixed(2)) } : null; },
    /* QA용 — 지정한 시점(오빗 각도)으로 한 장면을 그린다 */
    pose(i, az, el2){
      view.mode = i >= 0 ? 'booth' : 'overview';
      view.idx = i; view.p = i >= 0 ? 1 : 0; view.pTarget = view.p;
      view.orbitAz = view.orbitAzT = az || 0;
      view.orbitEl = view.orbitElT = el2 || 0;
      view.parallax.x = view.parallax.y = view.parallax.tx = view.parallax.ty = 0;
      applyCamera(10); applyCamera(10);
      updateBoothVisuals(0.5);
      updatePlates();
      syncUI(); el.card.classList.toggle('is-in', i != null && i >= 0);
      renderer.shadowMap.needsUpdate = true;
      renderer.render(scene, camera);
    },
    snap(i){
      if (i == null || i < 0){ view.mode = 'overview'; view.idx = -1; view.p = 0; view.pTarget = 0; }
      else { view.mode = 'booth'; view.idx = i; view.p = 1; view.pTarget = 1; }
      view.orbitAz = view.orbitAzT = 0; view.orbitEl = view.orbitElT = 0;
      view.parallax.x = view.parallax.y = view.parallax.tx = view.parallax.ty = 0;
      applyCamera(10); applyCamera(10);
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
