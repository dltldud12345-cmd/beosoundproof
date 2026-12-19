/* ============================================================================
   BEO SOUNDPROOF — 3D 캐릭터 v2  (2026-12-12 · feat/3d-character-v2)
   2026-12-19 — 정식 configurator.js · 베타 configurator-beta.js 공용으로 반영.
   정식의 손목(wrL/R)·손가락(fingL/R)·발(footL/R) 관절 그룹을 추가해 기존
   연주 모션(건반·스틱·페달)과 IK가 그대로 동작합니다.
   ----------------------------------------------------------------------------
   대표님 피드백(#dev #2292~#2295) — 기존 캐릭터가 '우드 관절 인형 / 마네킹'처럼
   보인다는 지적을 해결하는 고도화 프로토타입입니다.

   · 관절 링·구(球) 조인트 제거 — 소매·커프스·무릎이 옷처럼 이어지는 연속 실루엣
   · 성인 아티스트 비율(머리 1/7.8 · 어깨 0.43m) · 손가락이 있는 손
   · 표정 — 눈꺼풀 깜빡임 · 시선 · 눈썹 · 입꼬리
   · 방음 체감 리액션 — 부스 문이 닫히면 눈을 감고 리듬, 열리면 고개를 돌리고
     헤드폰 컵을 살짝 들어 바깥 소리를 듣는 자세
   · 코드로 그린 CanvasTexture PBR 맵(니트·코튼 노멀/러프니스, 가죽, 브러시드 메탈,
     헤어 결, 피부) + 피부 MeshPhysical sheen · 소매 sheen · 림 셸
   · 외부 에셋 다운로드 0 — 텍스처는 실행 중 생성(캐시)하므로 전송량 증가 없음

   2026-12-12b (대표님 검수 지적 4건 보정)
   · 목·머리 분리(턱 밑 틈) — 목을 두개골 안쪽까지 연장하고 넓혀 턱선과 잇고,
     턱 밑 그늘 텍스처로 목 길이 인상을 줄임
   · 헤어 볼륨 — 두피 곡면을 따라가는 시트 + 겹친 앞머리 가닥 13장 + 옆·뒷머리
   · 문 열림 역광 — 캐릭터 그룹 내부 보조광(눈높이 포인트·헤미) + 피부 미세 발광,
     흰자 톤·거칠기 하향, 속눈썹·눈꺼풀 톤 정리
   · 관절 이음새 띠 — 라테 점 순서(위→아래)로 법선이 안쪽을 향하던 것을 바로잡고
     끝단을 둥근 캡으로 바꿔 소매·바지가 이어지게

   골격 계약(root.userData.j)은 v1과 **완전히 동일**합니다. configurator-beta 의
   서기·앉기·연주 모션과 IK(LAB_ARM_LIFT)가 그대로 동작하도록 어깨·팔꿈치·손목·
   고관절·무릎 좌표와 뼈 길이는 한 치도 바꾸지 않았습니다.
   ========================================================================= */
import * as THREE from './three.module.min.js';

export const CHAR_V2_VERSION = '2026-12-12b';

/* 골격 — v1 과 동일 (건드리지 말 것: IK·악기 접점이 이 값에 맞춰져 있음) */
export const RIG = {
  bodyY: 0.95,
  shoulder: { x: 0.156, y: 0.352 },
  elbowY: -0.288,
  wristY: -0.272,
  hip: { x: 0.078, y: -0.006 },
  kneeY: -0.46,
  headY: 0.486
};

const PAL = {
  wine: '#641C26',
  wineHi: '#7A2630',
  wineDk: '#43101A',
  ivory: '#F4F0E7',
  cream: '#EAE2D4',
  pants: '#33363B',
  pantsDk: '#26282C',
  shoe: '#F1ECE1',
  sole: '#D5CDBC',
  skin: '#B3835F',
  skinDk: '#96684A',
  skinSh: '#B87C5C',
  hair: '#1B1510',
  hairHi: '#3A2C22',
  lip: '#B7716A',
  lipDk: '#9C544E',
  mouthIn: '#6B3030',
  eyeWhite: '#F6F2EC',
  cup: '#23262B',
  pad: '#3A2A2C',
  metal: '#B9BEC4',
  band: '#EFEAE0',
  logo: '#F4F0E7'
};

/* ============================ 0. 텍스처 유틸 ============================ */
let _seed = 20261212;
function rnd() {
  _seed = (_seed * 1664525 + 1013904223) % 4294967296;
  return _seed / 4294967296;
}
function cv(w, h) {
  const c = document.createElement('canvas');
  c.width = w; c.height = h || w;
  return c;
}
/* 높이맵 캔버스 → 탄젠트 공간 노멀맵 */
function normalFromHeight(hc, strength) {
  const w = hc.width, h = hc.height;
  const src = hc.getContext('2d').getImageData(0, 0, w, h).data;
  const out = cv(w, h), og = out.getContext('2d');
  const img = og.createImageData(w, h), d = img.data;
  const at = (x, y) => src[(((y + h) % h) * w + ((x + w) % w)) * 4] / 255;
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const dx = (at(x + 1, y) - at(x - 1, y)) * strength;
      const dy = (at(x, y + 1) - at(x, y - 1)) * strength;
      const inv = 1 / Math.sqrt(dx * dx + dy * dy + 1);
      const i = (y * w + x) * 4;
      d[i] = (-dx * inv * 0.5 + 0.5) * 255;
      d[i + 1] = (dy * inv * 0.5 + 0.5) * 255;
      d[i + 2] = (inv * 0.5 + 0.5) * 255;
      d[i + 3] = 255;
    }
  }
  og.putImageData(img, 0, 0);
  return out;
}
function toTex(canvas, { repeat = [1, 1], srgb = false } = {}) {
  const t = new THREE.CanvasTexture(canvas);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.repeat.set(repeat[0], repeat[1]);
  t.anisotropy = 4;
  if (srgb) t.colorSpace = THREE.SRGBColorSpace;
  /* 모듈 캐시 텍스처 — configurator 의 labDisposeTree 가 캐릭터를 걷어 낼 때 map.dispose() 로
     지우지 않게 _keep (다음 리그가 이미 지운 텍스처를 다시 올리지 않도록, 2026-12-19). */
  t.userData._keep = true;
  return t;
}
function grayCanvas(size, fn) {
  const c = cv(size), g = c.getContext('2d');
  const img = g.createImageData(size, size), d = img.data;
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const v = Math.max(0, Math.min(255, fn(x / size, y / size, x, y)));
      const i = (y * size + x) * 4;
      d[i] = d[i + 1] = d[i + 2] = v; d[i + 3] = 255;
    }
  }
  g.putImageData(img, 0, 0);
  return c;
}

/* ---- 맵 세트 (한 번만 생성해 재사용) ---- */
let _maps = null;
function maps() {
  if (_maps) return _maps;
  /* 니트(스웨트셔츠) — 세로 웨일 + 가로 코스 */
  const knitH = grayCanvas(256, (u, v) => {
    const wx = Math.sin(u * Math.PI * 2 * 13);
    const cy = Math.sin(v * Math.PI * 2 * 9 + wx * 0.8);
    return 128 + 44 * (0.58 * wx + 0.42 * cy) + (rnd() - 0.5) * 16;
  });
  /* 코튼(셔츠 안감 · 커프스) — 잔결 */
  const cottonH = grayCanvas(128, (u, v) => {
    const a = Math.sin(u * Math.PI * 2 * 26) * 0.5 + Math.sin(v * Math.PI * 2 * 30) * 0.5;
    return 128 + 26 * a + (rnd() - 0.5) * 26;
  });
  /* 트윌(팬츠) — 대각선 능직 */
  const twillH = grayCanvas(256, (u, v) => {
    const a = Math.sin((u * 18 + v * 18) * Math.PI * 2 * 0.5);
    return 128 + 34 * a + (rnd() - 0.5) * 14;
  });
  /* 가죽(헤드폰 컵) — 세포 모양 돌기 */
  const leatherH = grayCanvas(128, (u, v) => {
    let n = 0;
    for (let i = 0; i < 46; i++) {
      const cx = (i * 0.618) % 1, cy = (i * 0.397) % 1;
      const dd = Math.hypot((u - cx) * 1.0, (v - cy) * 1.0);
      n += Math.exp(-(dd * dd) / 0.0022);
    }
    return 118 + Math.min(70, n * 26) + (rnd() - 0.5) * 12;
  });
  /* 브러시드 메탈 — 가는 긁힘 */
  const brushH = grayCanvas(128, (u, v) => {
    return 128 + 20 * Math.sin(v * Math.PI * 2 * 40 + Math.sin(u * 9) * 2) + (rnd() - 0.5) * 30;
  });
  /* 헤어 — 세로 결 */
  const hairH = grayCanvas(256, (u, v) => {
    const strands = Math.sin(u * Math.PI * 2 * 22) * 0.6 + Math.sin(u * Math.PI * 2 * 47 + v * 6) * 0.4;
    return 128 + 46 * strands + (rnd() - 0.5) * 10;
  });
  /* 피부 — 아주 잔 모공 */
  const skinH = grayCanvas(128, (u, v) => 128 + (rnd() - 0.5) * 18);

  _maps = {
    knitN: toTex(normalFromHeight(knitH, 1.6), { repeat: [9, 7] }),
    knitR: toTex(grayCanvas(128, (u, v) => 128 + 26 * Math.sin(u * Math.PI * 2 * 13)), { repeat: [9, 7] }),
    cottonN: toTex(normalFromHeight(cottonH, 1.1), { repeat: [6, 6] }),
    twillN: toTex(normalFromHeight(twillH, 1.5), { repeat: [7, 9] }),
    leatherN: toTex(normalFromHeight(leatherH, 2.0), { repeat: [3, 3] }),
    brushN: toTex(normalFromHeight(brushH, 1.0), { repeat: [2, 2] }),
    hairN: toTex(normalFromHeight(hairH, 1.4), { repeat: [7, 5] }),
    skinN: toTex(normalFromHeight(skinH, 0.5), { repeat: [3, 3] })
  };
  return _maps;
}

/* 목 텍스처 — 턱 밑 그늘을 그라데이션으로. 그림자맵 normalBias(2cm) 때문에
   턱 그림자가 목에 지지 않아 목이 길고 밋밋해 보이던 것을 보완합니다. */
let _neckTex = null;
function neckTex() {
  if (_neckTex) return _neckTex;
  const c = cv(8, 128), g = c.getContext('2d');
  const grd = g.createLinearGradient(0, 0, 0, 128);
  grd.addColorStop(0.00, '#8A6346');
  grd.addColorStop(0.20, '#9A7050');
  grd.addColorStop(0.45, '#AC805B');
  grd.addColorStop(0.72, '#B3835F');
  grd.addColorStop(1.00, '#B3835F');
  g.fillStyle = grd;
  g.fillRect(0, 0, 8, 128);
  _neckTex = new THREE.CanvasTexture(c);
  _neckTex.colorSpace = THREE.SRGBColorSpace;
  _neckTex.userData._keep = true;   /* 모듈 캐시 — labDisposeTree 가 지우지 않게 */
  return _neckTex;
}

/* 로고 텍스처 — 가슴 BEO 워드마크 */
let _logoTex = null;
function logoTex() {
  if (_logoTex) return _logoTex;
  const c = cv(256, 112), g = c.getContext('2d');
  g.clearRect(0, 0, 256, 112);
  g.fillStyle = PAL.logo;
  g.font = '800 62px Pretendard, "Apple SD Gothic Neo", system-ui, sans-serif';
  g.textAlign = 'center'; g.textBaseline = 'middle';
  g.fillText('BEO', 128, 60);
  _logoTex = new THREE.CanvasTexture(c);
  _logoTex.colorSpace = THREE.SRGBColorSpace;
  _logoTex.userData._keep = true;   /* 모듈 캐시 — labDisposeTree 가 지우지 않게 */
  return _logoTex;
}
/* 눈 — 홍채·동공·캐치라이트를 한 장에 */
let _eyeTex = null;
function eyeTex(hex) {
  if (_eyeTex) return _eyeTex;
  const s = 128, c = cv(s), g = c.getContext('2d');
  g.clearRect(0, 0, s, s);
  const cx = s / 2, cy = s / 2;
  const grd = g.createRadialGradient(cx, cy, s * 0.10, cx, cy, s * 0.5);
  grd.addColorStop(0, '#2A1A12');
  grd.addColorStop(0.34, '#4A2C1C');
  grd.addColorStop(0.52, hex || '#6B4227');
  grd.addColorStop(0.88, '#8A5A34');
  grd.addColorStop(1, '#241610');
  g.fillStyle = grd;
  g.beginPath(); g.arc(cx, cy, s * 0.5, 0, Math.PI * 2); g.fill();
  /* 동공 */
  g.fillStyle = '#140D09';
  g.beginPath(); g.arc(cx, cy, s * 0.19, 0, Math.PI * 2); g.fill();
  /* 캐치라이트 */
  g.fillStyle = 'rgba(255,255,255,0.92)';
  g.beginPath(); g.arc(cx - s * 0.15, cy - s * 0.16, s * 0.075, 0, Math.PI * 2); g.fill();
  g.fillStyle = 'rgba(255,255,255,0.35)';
  g.beginPath(); g.arc(cx + s * 0.17, cy + s * 0.15, s * 0.045, 0, Math.PI * 2); g.fill();
  _eyeTex = new THREE.CanvasTexture(c);
  _eyeTex.colorSpace = THREE.SRGBColorSpace;
  _eyeTex.userData._keep = true;   /* 모듈 캐시 — labDisposeTree 가 지우지 않게 */
  return _eyeTex;
}

/* ============================ 1. 지오메트리 유틸 ============================ */
const TAU = Math.PI * 2;

function mesh(geo, mat, x, y, z) {
  const m = new THREE.Mesh(geo, mat);
  if (x != null) m.position.set(x, y || 0, z || 0);
  m.castShadow = true; m.receiveShadow = true;
  return m;
}
/* 라테 양 끝을 점으로 닫기 — 열린 단면이 소매·바지 속처럼 보이는 것을 막습니다 */
function closeEnds(pts){
  const a = pts[0], b = pts[pts.length - 1];
  /* 점을 같은 높이에 두면 법선이 축 방향으로 꺾여 밝은 띠가 생깁니다 —
     1.5mm 만 띄워 완만한 원뿔로 닫습니다 */
  return [[0.0008, a[1] - 0.0018]].concat(pts, [[0.0008, b[1] + 0.0018]]);
}
/* 축 방향으로 둥글게 닫히는 캡 — r0 에서 quarter-ellipse 로 0 에 수렴합니다.
   dir=-1 이면 아래로, +1 이면 위로. 끝단을 짧은 원뿔 대신 이 캡으로 닫아야
   소매·바지가 관절에서 짙은 가로 띠 없이 이어집니다. */
function capPts(r0, y0, depth, dir, steps = 6){
  const out = [];
  for (let i = 1; i <= steps; i++){
    const a = (i / steps) * Math.PI * 0.5;
    out.push([Math.max(0.0009, r0 * Math.cos(a)), y0 + dir * depth * Math.sin(a)]);
  }
  return out;
}
/* 라테 — [r, y] 를 아래→위 순서로. 위→아래로 들어와도 자동으로 뒤집습니다.
   (순서가 뒤집히면 법선이 안쪽을 향해 소매가 안쪽 면으로 비춰지고, 관절마다
    짙은 가로 음영 띠가 생기던 원인) */
function latheMesh(pts, mat, seg = 48, o = {}) {
  let list = pts;
  if (list.length > 2 && list[1][1] < list[0][1]) list = list.slice().reverse();
  const v = list.map(([r, y]) => new THREE.Vector2(Math.max(0.0008, r), y));
  const m = new THREE.Mesh(new THREE.LatheGeometry(v, seg, o.phiStart || 0, o.phiLen || TAU), mat);
  if (o.scale) m.scale.set(o.scale[0], o.scale[1], o.scale[2]);
  if (o.pos) m.position.set(o.pos[0], o.pos[1], o.pos[2]);
  m.castShadow = true; m.receiveShadow = true;
  return m;
}
/* 길이·반지름 프로파일로 매끈한 팔다리 — 관절 구를 쓰지 않습니다 */
function limb(len, prof, mat, seg = 22, n = 16) {
  const pts = [];
  for (let i = 0; i <= n; i++) {
    const t = i / n;                 // 0 = 위(어깨), 1 = 아래(손목)
    pts.push([Math.max(0.0008, prof(t)), -len * t]);
  }
  pts.reverse();                     // 아래→위
  return latheMesh(closeEnds(pts), mat, seg);
}
function blob(r, mat, x, y, z, sx = 1, sy = 1, sz = 1, seg = 18) {
  const m = new THREE.Mesh(new THREE.SphereGeometry(r, seg, Math.max(10, Math.round(seg * 0.62))), mat);
  m.position.set(x, y, z);
  m.scale.set(sx, sy, sz);
  m.castShadow = true; m.receiveShadow = true;
  return m;
}
function shell(r, mat, o = {}) {
  const geo = new THREE.SphereGeometry(
    r, o.seg || 32, o.rows || 18,
    o.ps == null ? 0 : o.ps, o.pl == null ? TAU : o.pl,
    o.ts == null ? 0 : o.ts, o.tl == null ? Math.PI * 0.5 : o.tl
  );
  const m = new THREE.Mesh(geo, mat);
  if (o.pos) m.position.set(o.pos[0], o.pos[1], o.pos[2]);
  if (o.scale) m.scale.set(o.scale[0], o.scale[1], o.scale[2]);
  if (o.rot) m.rotation.set(o.rot[0], o.rot[1], o.rot[2]);
  m.castShadow = o.shadow !== false; m.receiveShadow = true;
  return m;
}
/* 지오메트리 병합(손가락·머리 결처럼 같은 재질의 작은 조각을 한 메시로) */
function mergeGeos(list) {
  const parts = list.map(g => (g.index ? g.toNonIndexed() : g));
  let count = 0;
  parts.forEach(g => { count += g.attributes.position.count; });
  const pos = new Float32Array(count * 3);
  const nor = new Float32Array(count * 3);
  const uv = new Float32Array(count * 2);
  let o3 = 0, o2 = 0;
  parts.forEach(g => {
    const p = g.attributes.position.array;
    const n = g.attributes.normal ? g.attributes.normal.array : null;
    const u = g.attributes.uv ? g.attributes.uv.array : null;
    pos.set(p, o3);
    if (n) nor.set(n, o3);
    if (u) uv.set(u, o2);
    o3 += p.length; o2 += (u ? u.length : g.attributes.position.count * 2);
  });
  const out = new THREE.BufferGeometry();
  out.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  out.setAttribute('normal', new THREE.BufferAttribute(nor, 3));
  out.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
  out.computeBoundingSphere();
  return out;
}
function xform(geo, pos, rot, scale) {
  const m = new THREE.Matrix4();
  const q = new THREE.Quaternion();
  if (rot) q.setFromEuler(new THREE.Euler(rot[0] || 0, rot[1] || 0, rot[2] || 0));
  m.compose(
    new THREE.Vector3(pos ? pos[0] : 0, pos ? pos[1] : 0, pos ? pos[2] : 0),
    q,
    new THREE.Vector3(scale ? scale[0] : 1, scale ? scale[1] : 1, scale ? scale[2] : 1)
  );
  geo.applyMatrix4(m);
  return geo;
}

/* ============================ 2. 재질 ============================ */
function buildMaterials() {
  const M = maps();
  const P = PAL;
  const skin = new THREE.MeshPhysicalMaterial({
    envMapIntensity: 0.46,
    color: new THREE.Color(P.skin),
    roughness: 0.76, metalness: 0,
    /* 부스 문이 열려 키라이트가 문짝에 가려져도 얼굴이 시커멓게 죽지 않도록
       아주 약한 자체 발광을 섞습니다(그림자 안에서도 피부 톤 유지) */
    emissive: new THREE.Color('#8A5C40'), emissiveIntensity: 0.085,
    sheen: 0.10, sheenRoughness: 0.82, sheenColor: new THREE.Color('#E8B694'),
    clearcoat: 0.02, clearcoatRoughness: 0.8,
    normalMap: M.skinN, normalScale: new THREE.Vector2(0.18, 0.18)
  });
  const skinDk = new THREE.MeshPhysicalMaterial({
    envMapIntensity: 0.38,
    color: new THREE.Color(P.skinDk), roughness: 0.58, metalness: 0,
    sheen: 0.25, sheenRoughness: 0.8, sheenColor: new THREE.Color('#E9B892')
  });
  const skinSh = new THREE.MeshStandardMaterial({ color: new THREE.Color(P.skinSh), roughness: 0.66 });
  const top = new THREE.MeshPhysicalMaterial({
    envMapIntensity: 0.22,
    color: new THREE.Color(P.wine),
    roughness: 0.94, metalness: 0,
    sheen: 0.55, sheenRoughness: 0.9, sheenColor: new THREE.Color(P.wineHi),
    normalMap: M.knitN, normalScale: new THREE.Vector2(0.55, 0.55),
    roughnessMap: M.knitR
  });
  const topDk = new THREE.MeshPhysicalMaterial({
    envMapIntensity: 0.22,
    color: new THREE.Color(P.wineDk),
    roughness: 0.96, metalness: 0,
    sheen: 0.45, sheenRoughness: 0.95, sheenColor: new THREE.Color(P.wine),
    normalMap: M.cottonN, normalScale: new THREE.Vector2(0.7, 0.7)
  });
  const pants = new THREE.MeshStandardMaterial({
    envMapIntensity: 0.20,
    color: new THREE.Color(P.pants), roughness: 0.90, metalness: 0,
    normalMap: M.twillN, normalScale: new THREE.Vector2(0.5, 0.5)
  });
  const pantsDk = new THREE.MeshStandardMaterial({
    color: new THREE.Color(P.pantsDk), roughness: 0.92, normalMap: M.cottonN,
    normalScale: new THREE.Vector2(0.4, 0.4)
  });
  const shoe = new THREE.MeshPhysicalMaterial({
    envMapIntensity: 0.35,
    color: new THREE.Color(P.shoe), roughness: 0.55, metalness: 0,
    clearcoat: 0.25, clearcoatRoughness: 0.55,
    normalMap: M.leatherN, normalScale: new THREE.Vector2(0.35, 0.35)
  });
  const sole = new THREE.MeshStandardMaterial({ color: new THREE.Color(P.sole), roughness: 0.82, envMapIntensity: 0.25 });
  const hair = new THREE.MeshPhysicalMaterial({
    envMapIntensity: 0.30,
    color: new THREE.Color(P.hair), roughness: 0.70, metalness: 0,
    clearcoat: 0.10, clearcoatRoughness: 0.6,
    sheen: 0.30, sheenRoughness: 0.7, sheenColor: new THREE.Color(P.hairHi),
    normalMap: M.hairN, normalScale: new THREE.Vector2(1.05, 1.05),
    side: THREE.DoubleSide
  });
  const cup = new THREE.MeshPhysicalMaterial({
    envMapIntensity: 0.5,
    color: new THREE.Color(P.cup), roughness: 0.52, metalness: 0.05,
    clearcoat: 0.4, clearcoatRoughness: 0.35,
    normalMap: M.leatherN, normalScale: new THREE.Vector2(0.9, 0.9)
  });
  const pad = new THREE.MeshPhysicalMaterial({
    envMapIntensity: 0.3,
    color: new THREE.Color(P.pad), roughness: 0.85, metalness: 0,
    sheen: 0.4, sheenRoughness: 0.9, sheenColor: new THREE.Color('#6E3A3E'),
    normalMap: M.leatherN, normalScale: new THREE.Vector2(0.6, 0.6)
  });
  const metal = new THREE.MeshStandardMaterial({
    envMapIntensity: 1.0,
    color: new THREE.Color(P.metal), roughness: 0.30, metalness: 0.95,
    normalMap: M.brushN, normalScale: new THREE.Vector2(0.5, 0.5)
  });
  const band = new THREE.MeshPhysicalMaterial({
    envMapIntensity: 0.35,
    color: new THREE.Color(P.band), roughness: 0.55, metalness: 0,
    clearcoat: 0.3, clearcoatRoughness: 0.5,
    normalMap: M.leatherN, normalScale: new THREE.Vector2(0.4, 0.4)
  });
  /* 눈꺼풀 껍질 — 얼굴과 같은 피부 톤이되 살짝 가라앉힌 톤으로, 구(球)가 독립적으로
     빛나 보이지 않게 roughness 를 높입니다 */
  const lid = new THREE.MeshPhysicalMaterial({
    color: new THREE.Color('#A87A57'), roughness: 0.88, metalness: 0,
    emissive: new THREE.Color('#8A5C40'), emissiveIntensity: 0.055,
    envMapIntensity: 0.26
  });
  const eyeWhite = new THREE.MeshPhysicalMaterial({
    /* 흰자 — roughness 를 올리고 톤을 살짝 누렸습니다. 문이 열려 얼굴이 어두워질 때
       흰자만 형광등처럼 떠 보이던 문제(어색·무서운 눈) 보정 */
    color: new THREE.Color('#CFC5B8'), roughness: 0.56, metalness: 0,
    clearcoat: 0.25, clearcoatRoughness: 0.4
  });
  const iris = new THREE.MeshBasicMaterial({ map: eyeTex(), transparent: true, depthWrite: false });
  const lidLine = new THREE.MeshStandardMaterial({ color: new THREE.Color('#3A2418'), roughness: 0.7 });
  const brow = new THREE.MeshStandardMaterial({ color: new THREE.Color('#2A2018'), roughness: 0.8 });
  const lip = new THREE.MeshPhysicalMaterial({
    color: new THREE.Color(P.lip), roughness: 0.42, metalness: 0,
    clearcoat: 0.5, clearcoatRoughness: 0.3
  });
  const lipDk = new THREE.MeshStandardMaterial({ color: new THREE.Color(P.lipDk), roughness: 0.55 });
  const mouthIn = new THREE.MeshStandardMaterial({ color: new THREE.Color(P.mouthIn), roughness: 0.85 });
  const rim = new THREE.MeshBasicMaterial({
    color: new THREE.Color('#FFF1DC'), transparent: true, opacity: 0.05,
    blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.BackSide
  });
  const logo = new THREE.MeshStandardMaterial({
    map: logoTex(), transparent: true, roughness: 0.9, metalness: 0,
    depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2
  });
  const neckSkin = new THREE.MeshPhysicalMaterial({
    color: new THREE.Color('#FFFFFF'), map: neckTex(),
    roughness: 0.78, metalness: 0,
    emissive: new THREE.Color('#8A5C40'), emissiveIntensity: 0.055,
    sheen: 0.08, sheenRoughness: 0.84, sheenColor: new THREE.Color('#E8B694'),
    envMapIntensity: 0.42
  });
  /* 두상 피부 — 얼굴 그림(눈썹·입술·볼터치·코 그늘)을 두상 UV 한 장에 직접 그립니다.
     별도 데칼 판이 없어 판 경계가 톤 차이로 드러나지 않습니다. */
  const headSkin = new THREE.MeshPhysicalMaterial({
    color: new THREE.Color('#FFFFFF'),
    roughness: 0.76, metalness: 0,
    emissive: new THREE.Color('#8A5C40'), emissiveIntensity: 0.085,
    sheen: 0.10, sheenRoughness: 0.82, sheenColor: new THREE.Color('#E8B694'),
    clearcoat: 0.02, clearcoatRoughness: 0.8, envMapIntensity: 0.46,
    normalMap: M.skinN, normalScale: new THREE.Vector2(0.18, 0.18),
    map: faceTexture()
  });
  return { skin, skinDk, skinSh, headSkin, neckSkin, lid, top, topDk, pants, pantsDk, shoe, sole, hair, cup, pad, metal, band, eyeWhite, iris, lidLine, brow, lip, lipDk, mouthIn, rim, logo };
}

/* ============================ 3. 몸통 · 옷 ============================ */
function buildTorso(body, MA) {
  /* 스웨트셔츠 몸통 — 어깨로 갈수록 넓어지고 목선에서 부드럽게 닫힙니다.
     가슴 폭 0.32m · 깊이 0.24m (성인 남성 상의 실루엣) */
  const torso = latheMesh([
    [0.0008, -0.0570], [0.1180, -0.056], [0.1290, -0.036], [0.1340, -0.012], [0.1345, 0.012],
    [0.1320, 0.040], [0.1285, 0.072], [0.1270, 0.104], [0.1280, 0.138],
    [0.1310, 0.172], [0.1355, 0.204], [0.1410, 0.236], [0.1455, 0.268],
    [0.1485, 0.296], [0.1495, 0.318], [0.1480, 0.338], [0.1430, 0.356],
    [0.1330, 0.372], [0.1180, 0.388], [0.1000, 0.402], [0.0800, 0.415],
    [0.0680, 0.426], [0.0580, 0.438]
  ], MA.top, 56, { scale: [1.09, 1, 0.80] });
  torso.name = 'char-torso';
  body.add(torso);


  /* 밑단 리브 — 옷이 자연스럽게 조여진 부분 */
  body.add(latheMesh([
    [0.1150, -0.062], [0.1215, -0.054], [0.1245, -0.042], [0.1235, -0.030]
  ], MA.topDk, 44, { scale: [1.09, 1, 0.80] }));

  /* 크루넥 리브 — 목을 감싸는 두꺼운 목선(링이 아니라 옷깃 단면) */
  body.add(latheMesh([
    [0.0662, 0.4180], [0.0634, 0.4290], [0.0610, 0.4420], [0.0598, 0.4560],
    [0.0592, 0.4690], [0.0578, 0.4800]
  ], MA.topDk, 40, { scale: [1.06, 1, 0.97] }));

  /* 가슴 BEO 워드마크 — 몸통 곡률에 맞춘 곡면 */
  const chest = new THREE.Group();
  chest.scale.set(1.09, 1, 0.80);
  body.add(chest);
  const logo = new THREE.Mesh(
    new THREE.CylinderGeometry(0.1482, 0.1482, 0.030, 26, 1, true, -0.30, 0.60),
    MA.logo
  );
  logo.position.set(0, 0.268, 0);
  logo.castShadow = false; logo.receiveShadow = false;
  chest.add(logo);

  /* 목 — 턱 아래로 이어지는 기둥. 상단을 두개골 안쪽(0.604)까지 올려 연장해
     턱 밑으로 배경이 비치던 틈을 없애고, 성인 목 비율로 조금 넓혔습니다. */
  body.add(latheMesh([
    [0.0600, 0.3720], [0.0572, 0.4060], [0.0548, 0.4400], [0.0526, 0.4740],
    [0.0510, 0.5050], [0.0498, 0.5300], [0.0474, 0.5520], [0.0400, 0.5740],
    [0.0250, 0.5920], [0.0009, 0.6040]
  ], MA.neckSkin, 30, { scale: [1.10, 1, 0.96] }));
  /* 턱밑은 목 텍스처의 그늘(neckTex)로 마무리합니다 — 별도 덩어리를 얹으면
     링처럼 도드라져 보였습니다. */

  /* 골반 — 팬츠 허리, 셔츠 밑단 아래로 살짝 보입니다 */
  body.add(latheMesh([
    [0.0990, -0.098], [0.1055, -0.074], [0.1080, -0.048], [0.1070, -0.022],
    [0.1050, 0.000], [0.1010, 0.020]
  ], MA.pants, 40, { scale: [1.12, 1, 0.88] }));

  return torso;
}

/* ============================ 4. 머리 ============================
   v2 머리는 '구를 쌓아 만든 인형'이 아니라, 하나의 연속 곡면을 조각(sculpt)하고
   그 위에 얼굴 데칼(눈썹·입술·볼터치)을 곡면에 맞춰 얹습니다.
   · 두개골·턱·광대·코·입·눈두덩은 모두 한 메시의 변형 — 이음선 없음
   · 눈알은 별도 구(진짜 구면) — 빛을 받아 표정이 살아 있습니다
   · 눈꺼풀은 눈알을 감싸는 껍질 — 깜빡임
   ================================================================ */
const SK = { x: 0.0780, y: 0.1080, z: 0.0940, cy: 0.1720, cz: -0.0040 };

/* 얼굴 랜드마크 — y(스컬프 스페이스 m) ↔ 파라메트릭 v/u 를 정확히 맞춥니다 */
const vAt = y => Math.acos(Math.min(1, Math.max(-1, y / SK.y))) / Math.PI;
const uAt = (x, y) => {
  const th = vAt(y) * Math.PI;
  return Math.acos(Math.min(1, Math.max(-1, -x / (SK.x * Math.sin(th))))) / TAU;
};
const EYE = { x: 0.0335, y: 0.0065 };
const MOUTH_Y = -0.0575;

/* 코·광대·입술 같은 굴곡 — 스컬프 스페이스(두개골 중심 기준, m) */
const FACE_BUMPS = [
  { c: [0.000, 0.030, 0.060], r: [0.056, 0.017, 0.032], a: 0.0065 },   // 미간 눈두덩
  { c: [0.000, 0.004, 0.066], r: [0.011, 0.040, 0.020], a: 0.0060 },   // 콧대
  { c: [0.000, -0.038, 0.076], r: [0.010, 0.012, 0.014], a: 0.0170 },  // 코끝
  { c: [0.013, -0.042, 0.073], r: [0.009, 0.008, 0.012], a: 0.0062 },  // 콧방울
  { c: [-0.013, -0.042, 0.073], r: [0.009, 0.008, 0.012], a: 0.0062 },
  { c: [0.000, -0.050, 0.072], r: [0.011, 0.013, 0.014], a: -0.0026 }, // 인중 우묵
  { c: [0.000, -0.058, 0.068], r: [0.026, 0.008, 0.014], a: 0.0050 },  // 윗입술
  { c: [0.000, -0.070, 0.066], r: [0.022, 0.009, 0.014], a: 0.0058 },  // 아랫입술
  { c: [0.000, -0.064, 0.070], r: [0.030, 0.004, 0.010], a: -0.0024 }, // 입 오므린 선
  { c: [0.000, -0.096, 0.052], r: [0.030, 0.017, 0.022], a: 0.0060 },  // 턱
  { c: [0.050, -0.058, 0.020], r: [0.024, 0.022, 0.028], a: 0.0040 },  // 턱선 각
  { c: [-0.050, -0.058, 0.020], r: [0.024, 0.022, 0.028], a: 0.0040 },
  { c: [0.050, -0.004, 0.038], r: [0.030, 0.026, 0.030], a: 0.0042 },  // 광대
  { c: [-0.050, -0.004, 0.038], r: [0.030, 0.026, 0.030], a: 0.0042 },
  { c: [0.036, 0.012, 0.058], r: [0.021, 0.015, 0.016], a: -0.0075 },  // 눈두덩 우묵
  { c: [-0.036, 0.012, 0.058], r: [0.021, 0.015, 0.016], a: -0.0075 },
  { c: [0.072, 0.026, 0.008], r: [0.020, 0.032, 0.030], a: -0.0038 },  // 관자놀이
  { c: [-0.072, 0.026, 0.008], r: [0.020, 0.032, 0.030], a: -0.0038 }
];

/* 단위 구 → 얼굴 곡면 (스컬프 스페이스) */
const _v3 = new THREE.Vector3();
function sculpt(nx, ny, nz) {
  const t = Math.max(0, -ny);
  /* 턱으로 갈수록 좁아지지만 0.30 은 이마 대비 턱이 너무 뾰족해 계란형으로 보였습니다
     — 하악골 폭을 살려 성인 얼굴 비율로 */
  const tw = 1 - 0.215 * Math.pow(t, 2.05);
  const dz = 1 - 0.08 * Math.pow(t, 1.6) - Math.max(0, ny) * 0.03;
  let x = nx * SK.x * tw * (1 - 0.05 * Math.max(0, ny) * Math.max(0, ny));
  let y = ny * SK.y;
  let z = nz * SK.z * dz;
  /* 뒤통수는 살짝 눌러 납작하게(실제 두개골) */
  if (nz < 0) z *= 1 + nz * 0.10;
  _v3.set(x, y, z);
  /* 굴곡 더하기 — 법선 방향으로 */
  const nl = Math.hypot(x / (SK.x * SK.x), y / (SK.y * SK.y), z / (SK.z * SK.z)) || 1;
  const ux = (x / (SK.x * SK.x)) / nl, uy = (y / (SK.y * SK.y)) / nl, uz = (z / (SK.z * SK.z)) / nl;
  for (let i = 0; i < FACE_BUMPS.length; i++) {
    const b = FACE_BUMPS[i];
    const dx = (x - b.c[0]) / b.r[0], dy = (y - b.c[1]) / b.r[1], dzz = (z - b.c[2]) / b.r[2];
    const d2 = dx * dx + dy * dy + dzz * dzz;
    if (d2 > 9) continue;
    const w = Math.exp(-d2 * 1.35) * b.a;
    x += ux * w; y += uy * w; z += uz * w;
  }
  return _v3.set(x, y, z);
}
/* 파라메트릭 (u: 겉돌기 0..1, 앞면 0.25 / v: 꼭대기 0 → 턱 1) */
function headPoint(u, v, out) {
  const th = v * Math.PI, ph = u * TAU;
  const st = Math.sin(th);
  const p = sculpt(-Math.cos(ph) * st, Math.cos(th), Math.sin(ph) * st);
  return (out || new THREE.Vector3()).copy(p);
}

/* 머리카락 시트 — 두피 곡면(sculpt)을 그대로 따라가는 얇은 판.
   구를 단순히 확대한 껍질은 턱이 좁아진 두상과 어긋나 모자처럼 뜨므로,
   실제 두피 점에서 법선 방향으로 두께를 밀어 올려 앞머리·옆머리·뒷머리를
   한 덩어리씩 붙입니다. th(tu,tv) 는 그 지점의 두께(m).
   vFn(tu,tv) 로 헤어라인을 곡선으로 만들고, uv 는 결 텍스처용입니다. */
function hairSheet(o) {
  const nu = o.nu || 20, nv = o.nv || 14;
  const pos = [], uvs = [], idx = [];
  const p = new THREE.Vector3(), q = new THREE.Vector3();
  for (let j = 0; j <= nv; j++) {
    const tv = j / nv;
    for (let i = 0; i <= nu; i++) {
      const tu = i / nu;
      let u = o.u0 + (o.u1 - o.u0) * tu;
      if (o.bend) u += o.bend(tu, tv);
      const v = o.vFn ? o.vFn(tu, tv) : o.v0 + (o.v1 - o.v0) * tv;
      headPoint(u, v, p);
      headPoint(u, Math.min(1, v + 0.0011), q);
      const nx = q.x - p.x, ny = q.y - p.y, nz = q.z - p.z;
      const l = Math.hypot(nx, ny, nz) || 1;
      const t = o.th ? o.th(tu, tv) : 0.012;
      pos.push(p.x + nx / l * t, p.y + ny / l * t, p.z + nz / l * t);
      uvs.push(u * 2.6, (1 - v) * 2.2);
    }
  }
  for (let j = 0; j < nv; j++) {
    for (let i = 0; i < nu; i++) {
      const a = j * (nu + 1) + i, b = a + 1, c = a + nu + 1, d = c + 1;
      idx.push(a, c, b, b, c, d);
    }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
  g.setIndex(idx);
  g.computeVertexNormals();
  const m = new THREE.Mesh(g, o.mat);
  /* headPoint 는 두개골 중심(스컬프) 좌표라, 머리 그룹에서는 SK.cy/cz 만큼 올려야 합니다 */
  m.position.set(0, SK.cy, SK.cz);
  m.castShadow = o.shadow === true; m.receiveShadow = true;
  m.userData.noCast = o.shadow !== true;
  if (o.name) m.name = o.name;
  return m;
}

/* 얼굴 텍스처 — 두상 UV 전체(u 0..1 겉돌기 · v 0..1 꼭대기→턱)에 피부 톤과
   눈썹·입술·볼터치·코 그늘을 한 장으로 그립니다. 예전에는 곡면 위에 데칼 판을
   따로 얹었는데, 판이 덮는 사각형 경계가 톤 차이(음영)로 드러나 얼굴에 네모 자국이
   보였습니다. 두상 자체에 그리면 이음선이 없는 한 장의 피부가 됩니다.
   좌우(u)·상하(v) 해상도가 다르므로 mm 좌표계로 변환해 같은 비율로 그립니다. */
const FACE_TEX = { W: 2048, H: 2048, SX: 4.39, SY: 6.04 };   /* px/mm (가로·세로) */
let _faceTex = null;
function faceTexture() {
  if (_faceTex) return _faceTex;
  const { W, H, SX, SY } = FACE_TEX;
  const c = cv(W, H), g = c.getContext('2d');
  g.setTransform(1, 0, 0, 1, 0, 0);
  g.fillStyle = PAL.skin;
  g.fillRect(0, 0, W, H);
  /* 이후 모든 좌표는 mm */
  g.setTransform(SX, 0, 0, SY, 0, 0);
  const PX = (x, y) => [uAt(x, y) * W / SX, vAt(y) * H / SY];
  const MM = 1;
  const eyeL = PX(-EYE.x, EYE.y), eyeR = PX(EYE.x, EYE.y);
  const mouth = PX(0, MOUTH_Y);
  const browY = PX(0, 0.0315)[1];
  const cheekY = PX(0, -0.026)[1];

  /* --- 볼터치 --- */
  [eyeL[0], eyeR[0]].forEach((x, i) => {
    const cx = x + (i ? 1 : -1) * 9 * MM;
    const gr = g.createRadialGradient(cx, cheekY, 4, cx, cheekY, 18 * MM);
    gr.addColorStop(0, 'rgba(206,124,106,0.14)');
    gr.addColorStop(0.55, 'rgba(206,124,106,0.06)');
    gr.addColorStop(1, 'rgba(206,124,106,0)');
    g.fillStyle = gr;
    g.beginPath(); g.ellipse(cx, cheekY, 18 * MM, 12 * MM, 0, 0, TAU); g.fill();
  });
  /* --- 눈 밑 그늘 --- */
  [eyeL, eyeR].forEach(e => {
    const gr = g.createRadialGradient(e[0], e[1] + 4 * MM, 2, e[0], e[1] + 4 * MM, 11 * MM);
    gr.addColorStop(0, 'rgba(146,92,74,0.13)');
    gr.addColorStop(1, 'rgba(146,92,74,0)');
    g.fillStyle = gr;
    g.beginPath(); g.ellipse(e[0], e[1] + 4 * MM, 11 * MM, 5.5 * MM, 0, 0, TAU); g.fill();
  });
  /* --- 눈썹 --- */
  const brow = (cx, dir) => {
    const w = 21 * MM;                  /* 눈썹 길이 42mm — 두 눈썹이 이어지지 않게 */
    g.save();
    g.translate(cx, browY);
    g.rotate(dir * -0.05);
    const grd = g.createLinearGradient(-w * dir, 0, w * dir, 0);
    grd.addColorStop(0, 'rgba(46,34,26,0.42)');
    grd.addColorStop(0.30, 'rgba(38,27,20,0.88)');
    grd.addColorStop(0.72, 'rgba(34,24,18,0.80)');
    grd.addColorStop(1, 'rgba(40,29,22,0.28)');
    g.fillStyle = grd;
    g.beginPath();
    g.moveTo(-w * dir, 3.6 * MM);
    g.quadraticCurveTo(-2 * MM * dir, -6.4 * MM, w * dir, 0.6 * MM);
    g.quadraticCurveTo(-2 * MM * dir, -1.6 * MM, -w * dir, 6.4 * MM);
    g.closePath();
    g.fill();
    g.strokeStyle = 'rgba(30,22,16,0.14)';
    g.lineWidth = 0.14;
    for (let i = 0; i < 26; i++) {
      const t = i / 25;
      const x = (-w + t * 2 * w) * dir;
      const y0 = 3.4 * MM - Math.sin(t * Math.PI) * 6.2 * MM;
      g.beginPath(); g.moveTo(x, y0 + 1.2 * MM); g.lineTo(x + dir * 1.4 * MM, y0 + 4.2 * MM); g.stroke();
    }
    g.restore();
  };
  brow(eyeL[0] - 5 * MM, 1);
  brow(eyeR[0] + 5 * MM, -1);

  /* --- 코 그늘 --- */
  const noseY = PX(0, -0.020)[1];
  const noseTop = PX(0, 0.010)[1];
  const noseBot = PX(0, -0.048)[1];
  const nx = PX(0, 0)[0];
  g.save();
  const ng = g.createLinearGradient(nx - 16 * MM, 0, nx + 16 * MM, 0);
  ng.addColorStop(0, 'rgba(148,94,72,0)');
  ng.addColorStop(0.26, 'rgba(148,94,72,0.17)');
  ng.addColorStop(0.5, 'rgba(148,94,72,0)');
  ng.addColorStop(0.74, 'rgba(148,94,72,0.17)');
  ng.addColorStop(1, 'rgba(148,94,72,0)');
  g.fillStyle = ng;
  g.beginPath();
  g.moveTo(nx - 13 * MM, noseTop); g.quadraticCurveTo(nx, noseTop - 6 * MM, nx + 13 * MM, noseTop);
  g.quadraticCurveTo(nx + 11 * MM, noseBot, nx, noseBot + 1 * MM);
  g.quadraticCurveTo(nx - 11 * MM, noseBot, nx - 13 * MM, noseTop);
  g.fill();
  /* 콧구멍 그늘 */
  [-1, 1].forEach(s => {
    const cx = nx + s * 5.4 * MM, cy = noseBot - 1.2 * MM;
    const gr = g.createRadialGradient(cx, cy, 1, cx, cy, 3.6 * MM);
    gr.addColorStop(0, 'rgba(112,64,48,0.62)');
    gr.addColorStop(1, 'rgba(112,64,48,0)');
    g.fillStyle = gr;
    g.beginPath(); g.ellipse(cx, cy, 3.6 * MM, 2.1 * MM, 0, 0, TAU); g.fill();
  });
  g.restore();

  /* --- 입술 ---
     가로(u)·세로(v) 해상도 차이 때문에 턱 부근에서는 가로가 약 1.35배 넓게
     그려집니다 — 입술은 그 보정을 넣어 42mm 로 맞춥니다. */
  const [mx, my] = mouth;
  g.save();
  g.translate(mx, my);
  const LW = 21 * MM;                   /* 입술 폭 42mm (가로 보정 포함) */
  g.scale(0.74, 1);
  /* 윗입술 */
  const up = g.createLinearGradient(0, -4.6 * MM, 0, 0.6 * MM);
  up.addColorStop(0, '#BC7A72');
  up.addColorStop(0.55, '#B26C66');
  up.addColorStop(1, '#9C5852');
  g.fillStyle = up;
  g.beginPath();
  g.moveTo(-LW, -0.3 * MM);
  g.bezierCurveTo(-0.78 * LW, -4.2 * MM, -0.44 * LW, -5.4 * MM, -0.19 * LW, -3.0 * MM);
  g.quadraticCurveTo(-0.09 * LW, -1.9 * MM, 0, -2.7 * MM);
  g.quadraticCurveTo(0.09 * LW, -1.9 * MM, 0.19 * LW, -3.0 * MM);
  g.bezierCurveTo(0.44 * LW, -5.4 * MM, 0.78 * LW, -4.2 * MM, LW, -0.3 * MM);
  g.bezierCurveTo(0.6 * LW, 0.8 * MM, -0.6 * LW, 0.8 * MM, -LW, -0.3 * MM);
  g.closePath(); g.fill();
  /* 아랫입술 */
  const lo = g.createLinearGradient(0, 0, 0, 7.2 * MM);
  lo.addColorStop(0, '#AE625C');
  lo.addColorStop(0.32, '#C67A71');
  lo.addColorStop(0.70, '#BB6F68');
  lo.addColorStop(1, '#9A574F');
  g.fillStyle = lo;
  g.beginPath();
  g.moveTo(-LW * 0.95, 0.1 * MM);
  g.bezierCurveTo(-0.5 * LW, 1.5 * MM, 0.5 * LW, 1.5 * MM, LW * 0.95, 0.1 * MM);
  g.bezierCurveTo(0.82 * LW, 6.0 * MM, 0.40 * LW, 8.0 * MM, 0, 7.8 * MM);
  g.bezierCurveTo(-0.40 * LW, 8.0 * MM, -0.82 * LW, 6.0 * MM, -LW * 0.95, 0.1 * MM);
  g.closePath(); g.fill();
  /* 입술 사이 그림자 */
  g.strokeStyle = 'rgba(92,44,42,0.55)';
  g.lineWidth = 0.30;
  g.beginPath();
  g.moveTo(-LW, -0.2 * MM);
  g.quadraticCurveTo(0, 1.8 * MM, LW, -0.2 * MM);
  g.stroke();
  /* 입술 하이라이트 */
  const hl = g.createRadialGradient(-2 * MM, 4.4 * MM, 1, -2 * MM, 4.4 * MM, 7.5 * MM);
  hl.addColorStop(0, 'rgba(255,226,216,0.22)');
  hl.addColorStop(1, 'rgba(255,226,216,0)');
  g.fillStyle = hl;
  g.beginPath(); g.ellipse(-2 * MM, 4.4 * MM, 7.5 * MM, 2.6 * MM, 0, 0, TAU); g.fill();
  g.restore();

  _faceTex = new THREE.CanvasTexture(c);
  _faceTex.colorSpace = THREE.SRGBColorSpace;
  _faceTex.userData._keep = true;   /* 모듈 캐시 — labDisposeTree 가 지우지 않게 */
  _faceTex.anisotropy = 4;
  return _faceTex;
}

function buildHead(body, MA) {
  const head = new THREE.Group();
  head.position.set(0, RIG.headY, 0);
  body.add(head);

  /* ---- 두개골 곡면 (단일 메시) ---- */
  const SEG = 76, ROW = 52;
  const geo = new THREE.SphereGeometry(1, SEG, ROW);
  const pa = geo.attributes.position;
  const v = new THREE.Vector3();
  for (let i = 0; i < pa.count; i++) {
    v.fromBufferAttribute(pa, i).normalize();
    const p = sculpt(v.x, v.y, v.z);
    pa.setXYZ(i, p.x, p.y + SK.cy, p.z + SK.cz);
  }
  geo.computeVertexNormals();
  const skull = new THREE.Mesh(geo, MA.headSkin);
  skull.castShadow = true; skull.receiveShadow = true;
  skull.name = 'char-head';
  head.add(skull);

  /* ---- 눈 ---- */
  const EYE_U = uAt(EYE.x, EYE.y), EYE_V = vAt(EYE.y);
  const eyes = {};
  [-1, 1].forEach(s => {
    const side = s < 0 ? 'L' : 'R';
    const u = 0.25 + s * (0.25 - EYE_U);
    const P = new THREE.Vector3();
    headPoint(u, EYE_V, P);
    /* 표면보다 뒤로 넣어 눈알이 눈두덩 안에 자리잡게 */
    const dir = P.clone().normalize();
    const center = P.clone().sub(dir.multiplyScalar(0.0052));
    center.y += SK.cy; center.z += SK.cz;

    const g = new THREE.Group();
    g.position.copy(center);
    head.add(g);

    const white = blob(0.0138, MA.eyeWhite, 0, 0, 0, 1.0, 0.99, 0.92, 26);
    white.castShadow = false;
    g.add(white);
    const ir = new THREE.Mesh(new THREE.CircleGeometry(0.0062, 24), MA.iris);
    ir.position.set(0, 0, 0.0125);
    ir.castShadow = false; ir.receiveShadow = false;
    g.add(ir);

    /* 윗눈꺼풀 — 눈알을 감싸는 껍질. 회전으로 감습니다 */
    const lidPivot = new THREE.Group();
    g.add(lidPivot);
    const lid = shell(0.0148, MA.lid, {
      ps: 0, pl: TAU, ts: 0, tl: 1.075,
      seg: 28, rows: 14, shadow: false
    });
    lidPivot.add(lid);
    /* 속눈썹 — 눈꺼풀 끝단(원) */
    const lashR = 0.0148 * Math.sin(1.075);
    const lashY = 0.0148 * Math.cos(1.075);
    const lash = new THREE.Mesh(new THREE.TorusGeometry(lashR, 0.00052, 5, 30), MA.lidLine);
    lash.rotation.x = Math.PI * 0.5;
    lash.position.y = lashY;
    lash.castShadow = false;
    lidPivot.add(lash);
    /* 아래 눈꺼풀 */
    const low = shell(0.0148, MA.lid, {
      ps: 0, pl: TAU, ts: 1.95, tl: Math.PI - 1.95,
      seg: 26, rows: 10, shadow: false
    });
    g.add(low);

    eyes['lid' + side] = lidPivot;
    eyes['eye' + side] = g;
    eyes['iris' + side] = ir;
  });

  /* ---- 입 (표정용) — 데칼 입술 위에 얇게 ---- */
  const mouth = new THREE.Group();
  const mP = new THREE.Vector3();
  headPoint(0.25, vAt(MOUTH_Y), mP);
  mouth.position.set(0, mP.y + SK.cy, mP.z + SK.cz + 0.0012);
  mouth.name = 'char-mouth';
  head.add(mouth);
  /* 입은 데칼(입술 그림)이 담당합니다. 표정용으로 아주 작은 어두운 조각만 두고
     평소에는 숨겨 둡니다 — 3D 덩어리가 입술 위에 얹히면 인형 입처럼 보입니다. */
  const inner = blob(0.0085, MA.mouthIn, 0, 0, 0.0006, 1.20, 0.20, 0.14, 18);
  inner.name = 'char-mouth-inner';
  inner.visible = false;
  mouth.add(inner);

  /* ---- 귀 ---- */
  [-1, 1].forEach(s => {
    const ear = blob(1, MA.skin, s * SK.x * 0.985, SK.cy + 0.002, SK.cz - 0.006,
      0.0075, 0.0205, 0.0145, 20);
    ear.rotation.z = -s * 0.12;
    head.add(ear);
    const inner = blob(1, MA.skinDk, s * (SK.x * 0.985 + 0.0035), SK.cy + 0.001, SK.cz - 0.005,
      0.0030, 0.0118, 0.0080, 14);
    inner.castShadow = false;
    head.add(inner);
  });

  /* ---- 헤어: 짧은 아티스트 컷 ----
     v1 의 구 껍질은 앞에서 보면 이마가 훤한 대머리·계란형으로 보였습니다.
     지금은 두피 곡면을 따라가는 시트로 (1) 정수리·뒷머리 덩어리,
     (2) 이마를 덮는 앞머리 가닥 7장, (3) 관자놀이 옆머리를 겹쳐 올립니다. */
  const hairGroup = new THREE.Group();
  hairGroup.name = 'char-hair';
  head.add(hairGroup);

  /* 헤어라인 — 앞(정수리 앞)은 이마 중간, 관자놀이는 눈썹 위, 뒤는 목덜미까지 */
  const hairEdge = (tu) => {
    const a = (tu - 0.25) * TAU;
    return 0.278 + 0.222 * (1 - Math.cos(a)) * 0.5;
  };
  hairGroup.add(hairSheet({
    u0: 0, u1: 1, nu: 64, nv: 16, mat: MA.hair, name: 'char-hair-cap', shadow: false,
    vFn: (tu, tv) => tv * hairEdge(tu),
    th: (tu, tv) => 0.0026 + 0.0150 * Math.pow(1 - tv, 0.72)
  }));

  /* 앞머리 가닥 — 가르마(오른쪽 u≈0.30)를 기준으로 좌우로 빚은 잔머리.
     끝은 눈썹 바로 위에서 가늘게 떨어지고, 뿌리는 정수리 덩어리 속에 묻힙니다.
     가닥 사이로 이마가 보이지 않도록 폭을 넓혀 서로 겹치게 깔았습니다. */
  const LOCKS = [];
  {
    const N = 13;
    for (let i = 0; i < N; i++) {
      const f = i / (N - 1);                 /* 0 = 왼 관자, 1 = 오른 관자 */
      const u = 0.142 + 0.262 * f;
      const arch = Math.sin(Math.PI * Math.min(1, Math.max(0, (f - 0.04) / 0.92)));
      const right = f > 0.60 ? 1 : 0;        /* 가르마 오른쪽은 조금 짧게 */
      const end = 0.298 + 0.062 * arch * (right ? 0.88 : 1) + 0.004 * Math.sin(i * 2.1);
      LOCKS.push({
        u, w: 0.036, end,
        sw: (f - 0.60) * 0.10,
        len: 0.0082 + 0.0030 * arch
      });
    }
  }
  LOCKS.forEach((k, i) => {
    hairGroup.add(hairSheet({
      u0: k.u - k.w * 0.5, u1: k.u + k.w * 0.5, nu: 10, nv: 10,
      mat: MA.hair, name: 'char-hair-lock' + i, shadow: false,
      bend: (tu, tv) => k.sw * Math.pow(tv, 1.5) * (0.35 + tu * 0.65),
      /* 가닥 끝을 V 자로 만들어(가운데가 가장 길게) 사각 계단이 아닌 머리카락 끝이 되게 */
      vFn: (tu, tv) => (0.150 + ((k.end - 0.150) + 0.011 * Math.abs(tu - 0.5) * 2) * Math.pow(tv, 0.90)),
      th: (tu, tv) => 0.0012 + 0.0032 * (1 - tv) + k.len * Math.pow(Math.sin(Math.PI * Math.min(1, tu * 0.92 + 0.04)), 0.6) * Math.pow(1 - tv, 0.60)
    }));
  });

  /* 뒤통수·옆머리 덩어리 — 관자놀이(얼굴) 쪽은 짧게, 뒤로 갈수록 목덜미까지 길게.
     전에는 옆머리가 턱까지 내려와 여성 봄 단발처럼 보였습니다. */
  hairGroup.add(hairSheet({
    u0: 0.36, u1: 0.76, nu: 40, nv: 14, mat: MA.hair, name: 'char-hair-backR', shadow: false,
    vFn: (tu, tv) => 0.150 + ((0.415 + 0.215 * tu) - 0.150) * tv,
    th: (tu, tv) => 0.0020 + 0.0130 * Math.pow(1 - tv, 0.55)
  }));
  hairGroup.add(hairSheet({
    u0: 0.74, u1: 1.14, nu: 40, nv: 14, mat: MA.hair, name: 'char-hair-backL', shadow: false,
    vFn: (tu, tv) => 0.150 + ((0.630 - 0.215 * tu) - 0.150) * tv,
    th: (tu, tv) => 0.0020 + 0.0130 * Math.pow(1 - tv, 0.55)
  }));

  /* 구레나룻 */
  [-1, 1].forEach(s => {
    hairGroup.add(blob(1, MA.hair, s * (SK.x * 0.945), SK.cy + 0.004, SK.cz + 0.020,
      0.0060, 0.0165, 0.0130, 12));
  });
  /* 목덜미 숱 */
  hairGroup.add(blob(1, MA.hair, 0, SK.cy - 0.070, SK.cz - 0.062, 0.0430, 0.0190, 0.0230, 18));

  /* ---- 스튜디오 헤드폰 ---- */
  const phones = new THREE.Group();
  phones.name = 'char-headphones';
  phones.traverse(o => { if (o.isMesh) o.userData.noCast = true; });
  head.add(phones);
  const bandR = 0.0965;
  const band = new THREE.Mesh(new THREE.TorusGeometry(bandR, 0.0098, 10, 40, Math.PI), MA.band);
  band.position.set(0, SK.cy - 0.002, SK.cz - 0.002);
  band.scale.set(1, 1.17, 1.14);
  band.castShadow = true;
  phones.add(band);
  const cups = {};
  [-1, 1].forEach(s => {
    const side = s < 0 ? 'L' : 'R';
    const cg = new THREE.Group();
    cg.position.set(s * 0.0885, SK.cy + 0.002, SK.cz - 0.002);
    phones.add(cg);
    const yoke = mesh(new THREE.BoxGeometry(0.009, 0.046, 0.012), MA.metal, 0, 0.030, 0);
    yoke.rotation.z = -s * 0.05;
    cg.add(yoke);
    const cupBody = mesh(new THREE.CylinderGeometry(0.0375, 0.0395, 0.023, 26), MA.cup, 0, 0, 0);
    cupBody.rotation.z = Math.PI * 0.5;
    cg.add(cupBody);
    const pad = mesh(new THREE.CylinderGeometry(0.0325, 0.0305, 0.015, 24), MA.pad, -s * 0.0155, 0, 0);
    pad.rotation.z = Math.PI * 0.5;
    cg.add(pad);
    const plate = mesh(new THREE.CylinderGeometry(0.0270, 0.0270, 0.0042, 26), MA.metal, s * 0.0125, 0, 0);
    plate.rotation.z = Math.PI * 0.5;
    cg.add(plate);
    const dot = mesh(new THREE.CylinderGeometry(0.0095, 0.0095, 0.0020, 18), MA.pad, s * 0.0148, 0, 0);
    dot.rotation.z = Math.PI * 0.5;
    cg.add(dot);
    cups[side] = cg;
  });

  return {
    head,
    face: {
      lidL: eyes.lidL, lidR: eyes.lidR,
      eyeL: eyes.eyeL, eyeR: eyes.eyeR,
      irisL: eyes.irisL, irisR: eyes.irisR,
      browL: null, browR: null,
      mouth, inner,
      cupL: cups.L, cupR: cups.R,
      band, phones
    }
  };
}

/* ============================ 5. 팔 ============================ */
function buildArm(body, MA, s) {
  const side = s < 0 ? 'L' : 'R';
  const sh = new THREE.Group();
  sh.name = 'char-sh-' + side;
  sh.position.set(s * RIG.shoulder.x, RIG.shoulder.y, 0);
  body.add(sh);

  /* 어깨 → 팔꿈치 : 소매 한 덩어리(관절 구 없음).
     어깨 끝은 회전체로 부드럽게 닫고, 팔꿈치 끝은 앞팔 속에 완전히 숨는
     둥근 캡으로 닫아 이음새 띠가 겉으로 드러나지 않게 합니다.
     점 목록은 캡 끝(위) → 어깨 → 팔꿈치 → 캡 끝(아래) 순서로 y 가 줄어드는 순서입니다. */
  const upper = latheMesh(
    capPts(0.0190, 0.0462, 0.0072, 1).reverse().concat([
      [0.0300, 0.0372], [0.0396, 0.0262], [0.0452, 0.0130],
      [0.0486, 0.0000], [0.0498, -0.0250], [0.0490, -0.0550],
      [0.0479, -0.0900], [0.0476, -0.1250], [0.0477, -0.1600], [0.0474, -0.1950],
      [0.0470, -0.2250], [0.0466, -0.2520], [0.0462, -0.2720], [0.0458, -0.2880]
    ], capPts(0.0458, -0.2880, 0.0290, -1)), MA.top, 26);
  sh.add(upper);

  const el = new THREE.Group();
  el.position.set(0, RIG.elbowY, 0);
  sh.add(el);

  /* 팔꿈치 → 손목 : 팔꿈치 평면의 반지름(0.0458)을 윗팔 끝과 일치시켜
     실루엣이 끊기지 않고, 위로 솟는 둥근 캡은 윗팔 속에 숨습니다. */
  const fore = latheMesh(
    capPts(0.0458, 0.0000, 0.0275, 1).reverse().concat([
      [0.0452, -0.0140], [0.0446, -0.0450],
      [0.0432, -0.0950], [0.0416, -0.1300], [0.0392, -0.1700], [0.0364, -0.2020],
      [0.0338, -0.2280], [0.0312, -0.2500], [0.0300, -0.2620]
    ], capPts(0.0300, -0.2620, 0.0090, -1)), MA.top, 24);
  el.add(fore);
  /* 소매 커프스 — 리브 조직으로 조여진 끝단 */
  el.add(latheMesh([
    [0.0300, -0.2780], [0.0298, -0.2700], [0.0292, -0.2600], [0.0286, -0.2500]
  ], MA.topDk, 22, {}));

  /* 손목 관절 그룹 — 소매 끝(커프스)에서 손 전체가 함께 돕니다.
     정식 configurator.js 의 손목 꺾임(J.wrL/J.wrR)이 이 그룹을 돌립니다. */
  const wr = new THREE.Group();
  wr.name = 'char-wrist-' + side;
  wr.position.set(0, RIG.wristY, 0.004);
  el.add(wr);

  /* 손 — 손바닥 · 손가락 4 · 엄지 */
  const hand = new THREE.Group();
  hand.name = 'char-hand-' + side;
  wr.add(hand);

  const palm = blob(1, MA.skin, 0, -0.0255, 0.001, 0.0330, 0.0300, 0.0190, 22);
  hand.add(palm);
  /* 손가락 — 한 메시로 병합. 손가락 그룹의 원점을 너클(손가락 뿌리)에 두어
     정식 configurator.js 의 손가락 굽힘(J.fingL/J.fingR)이 손가락만 접습니다. */
  const fGeos = [];
  const fingerY = -0.0465;
  for (let i = 0; i < 4; i++) {
    const fx = (i - 1.5) * 0.0138;
    const len = 0.0300 - Math.abs(i - 1.15) * 0.0026;
    const curl = 0.34 + Math.abs(i - 1.5) * 0.10;
    const g = new THREE.CapsuleGeometry(0.0069, len, 4, 10);
    xform(g, [fx, -len * 0.45, 0.0000], [curl, 0, (i - 1.5) * 0.09]);
    fGeos.push(g);
    const tip = new THREE.SphereGeometry(0.0069, 10, 8);
    xform(tip, [fx, -len * 0.95, 0.0060], [0, 0, 0]);
    fGeos.push(tip);
  }
  const fing = new THREE.Group();
  fing.name = 'char-fingers-' + side;
  fing.position.set(0, fingerY, 0.0045);
  hand.add(fing);
  const fingers = new THREE.Mesh(mergeGeos(fGeos), MA.skin);
  fingers.castShadow = true; fingers.receiveShadow = true;
  fing.add(fingers);
  /* 엄지 — 손바닥 안쪽에서 비스듬히 (손가락 그룹 밖 — 굽힘에 끌려가지 않습니다) */
  const th = new THREE.CapsuleGeometry(0.0068, 0.0240, 4, 10);
  xform(th, [-s * 0.0255, -0.0250, 0.0075], [0.30, -s * 0.30, s * 0.55]);
  const thumb = new THREE.Mesh(th, MA.skin);
  thumb.castShadow = true; thumb.receiveShadow = true;
  hand.add(thumb);

  return { sh, el, wr, hand, fing };
}

/* ============================ 6. 다리 ============================ */
function buildLeg(body, MA, s) {
  const side = s < 0 ? 'L' : 'R';
  const hip = new THREE.Group();
  hip.position.set(s * RIG.hip.x, RIG.hip.y, 0);
  body.add(hip);

  /* 허벅지 — 팬츠. 무릎 끝은 정강이 속으로 숨는 둥근 캡 */
  const thigh = latheMesh(
    capPts(0.0290, 0.0070, 0.0090, 1).reverse().concat([
      [0.0450, 0.0020], [0.0540, -0.0050], [0.0620, -0.0170], [0.0680, -0.0380],
      [0.0722, -0.0700], [0.0712, -0.1200], [0.0690, -0.1700], [0.0666, -0.2200],
      [0.0642, -0.2700], [0.0624, -0.3200], [0.0610, -0.3700], [0.0600, -0.4100],
      [0.0586, -0.4400], [0.0560, -0.4600]
    ], capPts(0.0560, -0.4600, 0.0240, -1)), MA.pants, 26);
  hip.add(thigh);
  /* 밑위 — 몸통과 이어지는 곡면(관절 구 없음) */
  const seat = blob(1, MA.pants, s * 0.004, -0.014, -0.002, 0.0640, 0.0600, 0.0640, 20);
  hip.add(seat);

  const kn = new THREE.Group();
  kn.position.set(0, RIG.kneeY, 0);
  hip.add(kn);

  /* 정강이 — 무릎 평면의 반지름을 허벅지 끝과 맞추고, 위로 솟는 캡은 허벅지 속에 숨습니다 */
  const shin = latheMesh(
    capPts(0.0562, 0.0000, 0.0300, 1).reverse().concat([
      [0.0570, -0.0100], [0.0578, -0.0450],
      [0.0562, -0.0900], [0.0540, -0.1400], [0.0512, -0.1800], [0.0486, -0.2200],
      [0.0458, -0.2600], [0.0436, -0.3000], [0.0428, -0.3400], [0.0432, -0.3900],
      [0.0442, -0.4200], [0.0448, -0.4360]
    ], capPts(0.0448, -0.4360, 0.0100, -1)), MA.pants, 24);
  kn.add(shin);
  /* 밑단 — 발목에서 살짝 걷힌 팬츠 */
  kn.add(latheMesh([
    [0.0468, -0.4380], [0.0478, -0.4240], [0.0470, -0.4080]
  ], MA.pantsDk, 22, {}));

  /* 스니커즈 — 발목(피아노 페달 밟기 J.footR 회전)이 이 그룹을 돌립니다 */
  const shoe = new THREE.Group();
  shoe.name = 'char-foot-' + side;
  shoe.position.set(0, -0.4440, 0);
  kn.add(shoe);
  /* 밑창 */
  const soleGeo = new THREE.CapsuleGeometry(0.0455, 0.1480, 5, 14);
  const sole = new THREE.Mesh(soleGeo, MA.sole);
  sole.rotation.set(Math.PI * 0.5, 0, 0);
  sole.scale.set(0.98, 1, 0.42);
  sole.position.set(0, -0.0020, 0.0480);
  sole.castShadow = true; sole.receiveShadow = true;
  shoe.add(sole);
  /* 갑피 */
  const upper = blob(1, MA.shoe, 0, 0.0055, 0.0455, 0.0425, 0.0330, 0.0900, 24);
  shoe.add(upper);
  /* 토 캡 */
  shoe.add(blob(1, MA.shoe, 0, -0.0010, 0.1080, 0.0355, 0.0210, 0.0430, 20));
  /* 발목 칼라 */
  shoe.add(blob(1, MA.shoe, 0, 0.0150, -0.0040, 0.0390, 0.0330, 0.0330, 20));
  /* 설포 · 끈 */
  const tongue = mesh(new THREE.BoxGeometry(0.030, 0.0055, 0.038), MA.shoe, 0, 0.0230, 0.0430);
  tongue.rotation.x = -0.35;
  shoe.add(tongue);
  const lace = mesh(new THREE.BoxGeometry(0.024, 0.0028, 0.020), MA.pantsDk, 0, 0.0290, 0.0400);
  lace.rotation.x = -0.35;
  shoe.add(lace);

  return { hip, kn, shoe };
}

/* ============================ 7. 조립 ============================ */
export function buildCharacter(opts = {}) {
  const MA = buildMaterials();
  const root = new THREE.Group();
  root.name = 'beo-character';

  const body = new THREE.Group();
  body.position.y = RIG.bodyY;
  root.add(body);

  const torso = buildTorso(body, MA);
  const { head, face } = buildHead(body, MA);
  const armL = buildArm(body, MA, -1);
  const armR = buildArm(body, MA, 1);
  const legL = buildLeg(body, MA, -1);
  const legR = buildLeg(body, MA, 1);

  /* 림 셸 — 실루엣 가장자리에 얇은 빛(가짜 림 라이트). 조명을 더하지 않아
     부스·배경의 기존 조명 밸런스는 그대로입니다. */
  if (opts.rim !== false) {
    const rimT = new THREE.Mesh(torso.geometry, MA.rim);
    rimT.scale.set(1.010, 1.003, 1.013);
    rimT.castShadow = false; rimT.receiveShadow = false;
    rimT.renderOrder = 2;
    body.add(rimT);
    const rimH = new THREE.Mesh(new THREE.SphereGeometry(0.0795, 24, 16), MA.rim);
    rimH.scale.set(1.018, 1.40, 1.21);
    rimH.position.set(0, RIG.headY + 0.172, -0.004);
    rimH.castShadow = false; rimH.receiveShadow = false;
    rimH.renderOrder = 2;
    body.add(rimH);
  }

  /* 골격 계약은 정식 configurator.js 의 v1(안 A 마네킹)·베타 캐릭터와 같습니다.
     정식은 손목(wrL/R)·손가락(fingL/R)·발(footL/R)까지 모션에 씁니다 —
     건반 누르기·스틱 잡기·피아노 페달(J.footR)이 그대로 돕니다. */
  root.userData.j = {
    root, body, head, torso,
    shL: armL.sh, elL: armL.el, wrL: armL.wr, handL: armL.hand, fingL: armL.fing,
    shR: armR.sh, elR: armR.el, wrR: armR.wr, handR: armR.hand, fingR: armR.fing,
    hipL: legL.hip, knL: legL.kn, footL: legL.shoe,
    hipR: legR.hip, knR: legR.kn, footR: legR.shoe
  };

  /* 캐릭터 전용 보조광 — 부스 문이 열려 장면 키라이트가 문짝·벽에 가려져도
     얼굴이 시커멓게 타지 않도록 캐릭터 그룹 안에서만 빛을 보탭니다.
     거리를 1.6m 로 끊어 벽·알판에는 거의 닿지 않게 했습니다(부스 톤 불변). */
  if (opts.fillLight !== false) {
    const faceFill = new THREE.PointLight(0xFFF1E2, 0.52, 1.8, 2);
    /* 얼굴 높이에, 얼굴 정면보다 살짝 위·옆에서 — 턱 밑에서 빛나 눈이 떠 보이던
       문제를 막기 위해 반드시 눈높이 이상에 둡니다 */
    faceFill.position.set(0.10, RIG.headY + 0.21, 0.38);
    faceFill.name = 'char-fill';
    body.add(faceFill);
    const skyFill = new THREE.HemisphereLight(0xF3F1EC, 0x6B5A4A, 0.26);
    skyFill.name = 'char-sky';
    body.add(skyFill);
  }
  root.userData.v2 = {
    version: CHAR_V2_VERSION,
    face,
    blink: 0, nextBlink: 1.6, gazeT: 0,
    openK: -1, browK: 0,
    state: 'idle'
  };
  root.traverse(o => {
    if (o.isMesh) {
      /* 텍스처가 얇은 시트(머리카락)·헤드폰은 그림자맵 편차(normalBias 2cm) 때문에
         이마에 넓은 그림자 띠를 만들었습니다 — 이 두 가지는 그림자를 만들지 않습니다 */
      const noCast = o.userData.noCast === true;
      o.castShadow = !noCast;
      o.receiveShadow = true;
      if (o.material === MA.rim || o.material === MA.iris) {
        o.castShadow = false; o.receiveShadow = false;
      }
      /* 손·손목·손가락은 그림자 패스에서 뺍니다 — 본체·머리·팔다리만 그림자를 던지면
         실루엣은 그대로면서 그림자맵 재계산 비용이 줄어듭니다 (정식 2026-12-19 최적화와 같은 규칙). */
      if (o.castShadow) {
        let q = o.parent;
        while (q && q !== root) {
          const nm = q.name || '';
          if (nm.indexOf('char-fingers') === 0 || nm.indexOf('char-wrist') === 0 || nm.indexOf('char-hand') === 0) {
            o.castShadow = false; break;
          }
          q = q.parent;
        }
      }
    }
  });
  return root;
}

/* ============================ 8. 표정 · 모션 ============================
   labTick 이 관절을 다 맞춘 뒤 매 프레임 호출합니다.
   st = { open:boolean(부스 문), playing:boolean, stand:boolean, dt:ms }
   ===================================================================== */
const _lerp = (a, b, k) => a + (b - a) * k;

export function updateCharacter(ch, t, st = {}) {
  const V = ch && ch.userData && ch.userData.v2;
  if (!V) return;
  const F = V.face;
  const dt = Math.min(80, st.dt == null ? 16 : st.dt) / 1000;

  /* 부스 문 상태 — 열림 1 / 닫힘 0 (부드럽게 따라감) */
  const wantOpen = st.open ? 1 : 0;
  if (V.openK < 0) V.openK = wantOpen;
  V.openK = _lerp(V.openK, wantOpen, 1 - Math.exp(-dt / 0.42));
  const o = V.openK;

  /* 깜빡임 — 2.6~5.2초 간격 */
  V.nextBlink -= dt;
  if (V.nextBlink <= 0 && V.blink <= 0) {
    V.blink = 1;
    V.nextBlink = 2.6 + Math.random() * 2.6;
  }
  if (V.blink > 0) {
    V.blink -= dt / (V.blink > 0.55 ? 0.055 : 0.10);
    if (V.blink < 0) V.blink = 0;
  }
  const blinkK = V.blink > 0 ? Math.sin(Math.min(1, V.blink) * Math.PI) : 0;

  /* 눈꺼풀 각도 — 0 이 뜬 눈, 0.62 면 감은 눈. 문이 열리면 눈이 커집니다 */
  const lidBase = -0.055 * o + 0.075 * (1 - o);   // 열림: 살짝 더 크게 / 닫힘: 편안하게
  const lidAngle = lidBase + blinkK * 0.62;
  if (F.lidL) F.lidL.rotation.x = lidAngle;
  if (F.lidR) F.lidR.rotation.x = lidAngle;

  /* 시선 — 작은 사카드. 문이 열리면 문 쪽(오른쪽)으로 */
  V.gazeT -= dt;
  if (V.gazeT <= 0) { V.gazeT = 1.2 + Math.random() * 2.4; V.gazeX = (Math.random() - 0.5) * 0.0018; }
  const gx = (V.gazeX || 0) + o * 0.0016;
  if (F.irisL) { F.irisL.position.x = _lerp(F.irisL.position.x, gx, 0.18); F.irisL.position.y = _lerp(F.irisL.position.y, o * 0.0006, 0.18); }
  if (F.irisR) { F.irisR.position.x = _lerp(F.irisR.position.x, gx, 0.18); F.irisR.position.y = _lerp(F.irisR.position.y, o * 0.0006, 0.18); }

  /* 입 — 데칼 입술은 그대로, 안쪽 어두운 구멍만 벌어집니다 */
  const openMouth = st.playing ? Math.abs(Math.sin(t * 2.4)) : 0;
  if (F.inner) {
    F.inner.visible = openMouth > 0.05;
    F.inner.scale.set(1.20, 0.14 + openMouth * 0.42, 0.10 + openMouth * 0.12);
  }
  if (F.mouth) F.mouth.rotation.x = -0.02 - o * 0.04;

  /* 헤드폰 — 문이 열리면 오른쪽 컵을 살짝 들어 바깥 소리를 듣습니다 */
  const k = 1 - Math.exp(-dt / 0.35);
  if (F.cupR) {
    F.cupR.position.x = _lerp(F.cupR.position.x, 0.0865 + o * 0.0105, k);
    F.cupR.position.y = _lerp(F.cupR.position.y, SK.cy + 0.004 + o * 0.0080, k);
    F.cupR.rotation.z = _lerp(F.cupR.rotation.z, o * 0.30, k);
  }
  if (F.cupL) {
    F.cupL.position.x = _lerp(F.cupL.position.x, -0.0865 - o * 0.0025, k);
  }
  if (F.band) {
    F.band.scale.x = _lerp(F.band.scale.x, 1 + o * 0.04, k);
  }
  V.state = st.open ? 'open' : 'closed';
}

export default buildCharacter;
