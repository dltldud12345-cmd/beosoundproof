/* ============================================================================
   BEO SOUNDPROOF — 3D 캐릭터 v3 'BEO 토이'  (2026-12-30a)
   2026-12-30 — 실기기 캡처 기준 팔·무릎 관절 각짐(마네킹 현상) 보정.
   · 어깨·팔꿈치·손목·고관절·무릎 마디를 `limb()` 회전체 하나로 다시 만듭니다.
     두 마디의 끝 반구가 **관절 피벗을 같은 중심으로 공유**하도록 길이·위치를 맞춰,
     팔꿈치를 100° 굽혀도 구슬이 튀어나오거나 잘록한 이음매 없이 한 덩어리로 이어집니다.
     (예전엔 윗소매 반구 중심이 팔꿈치보다 48mm 위에 있어 팔꿈치마다 두 구슬이 겹친
      '꼬치' 모양이 됐고, 무릎은 세 덩어리(허벅지 캡·무릎 구슬·정강이 캡)가 겹쳐
      구슬 목걸이처럼 보였습니다.)
   · 소매·바지는 위→아래로 살짝 가늘어지는 테이퍼(어깨 52→팔꿈치 49→손목 42mm,
     허벅지 63→무릎 61→정강이 52mm)로 스튜디오 피규어의 정돈된 실루엣을 냅니다.
   · 무릎 구슬 메시 2개 제거 · 커프스 토러스 축소 · 정점/삼각형 수는 기존 이하.
   · 골격 계약(root.userData.j 20키)·관절 좌표·뼈 길이·목·헤드폰·얼굴·발 접지는 그대로.
   ----------------------------------------------------------------------------
   BEO SOUNDPROOF — 3D 캐릭터 v3 'BEO 토이'  (2026-12-21d)
   2026-12-21 — 사람 얼굴 형태를 벗어나 피규어 스타일로 전면 교체.
   ----------------------------------------------------------------------------
   · 사람 얼굴 흉내(아몬드 눈·눈꺼풀·속눈썹·코·입술·볼살)를 전부 버리고
     매트 세라믹/비닐 질감의 미니멀 디자이너 토이 피규어로 새로 만듭니다.
   · 깔짝한 둥근 두상 + 알약형 도트 눈(#1E1815) + 코 생략 + 짧은 미소
     + 볼륨 가르마 헤어(2026-12-21d: 두상 밖 18~28mm 입체 덩어리 + 가르마에서 오른쪽으로 넘는 두툼한 쉼표 앞머리·구레나룻·뒤통수 레이어, 밴드는 헤어 위로 걸침)
     + 스튜디오 헤드폰 + 오버핏 버건디 니트 + 바지.
   · 목 노출 최소화 — 턱 밑을 롤 칼라가 감쌉니다.
   · 골격 계약(root.userData.j 20개 키)과 관절 좌표·뼈 길이는 v2와 100% 동일.
     configurator.js 의 연주 모션(IK·건반·스틱·페달)과 문 열림 리액션이 그대로 돕니다.
   · 텍스처 없음(단색 매트 재질), 얇은 지오메트리 — 아이패드 3D 부담을 더 줄입니다.
   ========================================================================= */
import * as THREE from './three.module.min.js';

export const CHAR_V3_VERSION = '20270102a';

/* v2와 동일한 골격 계약 — 관절 좌표를 바꾸면 연주 모션·악기 접점이 어긋납니다. */
export const RIG = {
  bodyY: 0.95,
  shoulder: { x: 0.156, y: 0.352 },
  elbowY: -0.288,
  wristY: -0.272,
  hip: { x: 0.078, y: -0.006 },
  kneeY: -0.46,
  headY: 0.443
};

/* 머리 중심(머리 그룹 로컬) — 턱 밑을 칼라에 거의 붙여 목 노출을 최소화 */
const HEAD_C = { x: 0, y: 0.144, z: 0.004 };
const HEAD_R = 0.118;

/* 2027-01-02 — 매트 실루엣 톤(사용자 승인): 밝은 버건디 니트와 고대비 만화 눈을 건어내고,
   호박 광택·참나무 부스 옆에 녹아드는 절제된 건축 마네킹 톤(웜 뉴트럴 · 웜 차콜)으로 정리.
   색·거칠기 값만 교체 — 지오메트리·관절·골격 계약은 그대로(추가 비용 0). */
const PAL = {
  skin: '#CFC2B1',       // 매트 세라믹 피부 — 웜 그레이지(부스 조명에서도 하얗게 타지 않음)
  hair: '#3A342F',       // 웜 차콜 매트
  eye: '#4B433D',        // 도트형 알약 눈 — 부드러운 웜 차콜(고대비 만화 눈 제거)
  mouth: '#6C5E53',
  knit: '#3B3835',       // 웜 차콜 오버핏 니트
  knitDk: '#2C2A27',
  pants: '#55504A',
  shoe: '#E6DFD2',
  sole: '#BDB3A3',
  cup: '#262524',
  pad: '#393632',
  band: '#E4DCCE',
  metal: '#ADA79D',
  badge: '#E4DCCE'
};

function std(color, o = {}) {
  return new THREE.MeshStandardMaterial({
    color: new THREE.Color(color),
    roughness: o.roughness == null ? 0.8 : o.roughness,
    metalness: o.metalness == null ? 0 : o.metalness,
    envMapIntensity: o.env == null ? 0.35 : o.env
  });
}

function addMesh(parent, geo, mat, x = 0, y = 0, z = 0, name) {
  const m = new THREE.Mesh(geo, mat);
  m.position.set(x, y, z);
  m.castShadow = true; m.receiveShadow = true;
  if (name) m.name = name;
  parent.add(m);
  return m;
}

/* 축별로 늘린 둥근 덩어리 — 매끈한 피규어 표면의 기본 단위 */
function blob(parent, mat, x, y, z, rx, ry, rz, seg = 12, name) {
  const g = new THREE.SphereGeometry(1, seg, Math.max(8, Math.round(seg * 0.66)));
  const m = new THREE.Mesh(g, mat);
  m.position.set(x, y, z);
  m.scale.set(rx, ry, rz);
  m.castShadow = true; m.receiveShadow = true;
  if (name) m.name = name;
  parent.add(m);
  return m;
}

/* y축을 따라 내려가는 둥근 소매/바지 통 — CapsuleGeometry */
function capsule(parent, mat, r, len, y, z = 0, seg = 8, capSeg = 4) {
  const g = new THREE.CapsuleGeometry(r, len, capSeg, seg);
  const m = new THREE.Mesh(g, mat);
  m.position.set(0, y, z);
  m.castShadow = true; m.receiveShadow = true;
  parent.add(m);
  return m;
}

/* 팔다리 마디 — 관절 피벗을 중심으로 공유하는 매끈한 회전체.
   위 끝 반구의 중심 = y 0 (위 관절 피벗), 아래 끝 반구의 중심 = y -len (아래 관절 피벗).
   두 마디가 맞닿는 관절에서 앞 마디의 아래 반구와 뒤 마디의 위 반구가 같은 중심·
   같은 반지름으로 겹치므로, 어떤 각도로 굽혀도 실루엣이 구슬 하나로 이어집니다.
   rTop → rBot 으로 위에서 아래로 완만하게 가늘어져 관처럼 보이지 않습니다. */
function limb(parent, mat, rTop, rBot, len, seg = 14, n = 4) {
  const pts = [];
  for (let i = 0; i <= n; i++) {              // 아래 반구 (중심 y=-len)
    const a = -Math.PI * 0.5 + (i / n) * (Math.PI * 0.5);
    pts.push([rBot * Math.cos(a), -len + rBot * Math.sin(a)]);
  }
  for (let i = 1; i <= 2; i++) {              // 통 — 아주 살짝 배가 부른 테이퍼
    const k = i / 3;
    pts.push([rBot + (rTop - rBot) * k + Math.sin(Math.PI * k) * (rTop - rBot) * 0.08, -len + len * k]);
  }
  for (let i = 1; i <= n; i++) {              // 위 반구 (중심 y=0 = 관절 피벗)
    const a = (i / n) * (Math.PI * 0.5);
    pts.push([rTop * Math.cos(a), rTop * Math.sin(a)]);
  }
  const m = lathe(parent, pts, mat, seg);
  m.castShadow = true; m.receiveShadow = true;
  return m;
}

/* 회전체 — 몸통·목
   THREE.LatheGeometry 는 phi=0(정면) 과 phi=2π 에 같은 정점 열을 두 벌로 복제해 두어,
   정면 가슴 한가운데에 얇은 세로 이음선이 보였습니다(2026-12-21 육안 검수).
   여기서는 둘레 열을 한 바퀴 공유(정점 복제 0)하는 회전체를 직접 만들고
   정점 노멀을 computeVertexNormals 로 이어 붙여, 이음선이 생길 정점 자체를 없앴습니다. */
function lathe(parent, pts, mat, seg = 24, scale) {
  const P = pts.length;
  const N = Math.max(3, Math.floor(seg));
  const pos = new Float32Array(N * P * 3);
  const idx = [];
  for (let i = 0; i < N; i++) {
    const phi = (i / N) * Math.PI * 2;
    const sin = Math.sin(phi), cos = Math.cos(phi);
    for (let j = 0; j < P; j++) {
      const rr = Math.max(0.0008, pts[j][0]);
      const o = (i * P + j) * 3;
      pos[o] = rr * sin;
      pos[o + 1] = pts[j][1];
      pos[o + 2] = rr * cos;
    }
  }
  for (let i = 0; i < N; i++) {
    const i2 = (i + 1) % N;                 /* 마지막 열이 첫 열로 되돌아와 닫힘 — 복제 없음 */
    for (let j = 0; j < P - 1; j++) {
      const s = i * P + j, a = i2 * P + j, l = i * P + j + 1, o = i2 * P + j + 1;
      idx.push(s, a, l, o, l, a);
    }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  g.setIndex(idx);
  g.computeVertexNormals();
  const m = new THREE.Mesh(g, mat);
  if (scale) m.scale.set(scale[0], scale[1], scale[2]);
  m.castShadow = true; m.receiveShadow = true;
  parent.add(m);
  return m;
}

function buildMaterials() {
  return {
    skin: std(PAL.skin, { roughness: 0.84, env: 0.18 }),
    hair: std(PAL.hair, { roughness: 0.78, env: 0.20 }),
    eye: new THREE.MeshBasicMaterial({ color: new THREE.Color(PAL.eye) }),
    highlight: new THREE.MeshBasicMaterial({ color: new THREE.Color('#DDD5C7') }),
    mouth: std(PAL.mouth, { roughness: 0.82, env: 0.18 }),
    knit: std(PAL.knit, { roughness: 0.96, env: 0.14 }),
    knitDk: std(PAL.knitDk, { roughness: 0.97, env: 0.14 }),
    pants: std(PAL.pants, { roughness: 0.90, env: 0.18 }),
    shoe: std(PAL.shoe, { roughness: 0.78, env: 0.20 }),
    sole: std(PAL.sole, { roughness: 0.88, env: 0.18 }),
    cup: std(PAL.cup, { roughness: 0.70, env: 0.20 }),
    pad: std(PAL.pad, { roughness: 0.90, env: 0.16 }),
    band: std(PAL.band, { roughness: 0.78, env: 0.20 }),
    metal: std(PAL.metal, { roughness: 0.44, metalness: 0.85, env: 0.75 }),
    badge: std(PAL.badge, { roughness: 0.80, env: 0.20 })
  };
}

/* ============================ 몸통 (오버핏 버건디 니트) ============================ */
function buildTorso(body, M) {
  /* 오버핏 니트 실루엣 — 어깨(0.345)가 가장 넓고 아래로 둥글게 떨어지는 에그 셰이프.
     어깨 높이의 반폭(0.1943 × 1.08 ≈ 0.210)을 소매 바깥면(0.156 + 0.051 = 0.207)과 거의 맞춰,
     소매가 몸통 실루엣에서 각짐 없이 자연스럽게 이어져 나오도록 했습니다.
     어깨 위쪽(0.355~0.403)은 소매 캡슐 캡(반지름 0.051, 중심 0.352) 바깥을 지나도록 다듬어
     소매가 몸통 위로 튀어나와 생기던 '어깨 뿔' 을 없앴습니다. */
  const torso = lathe(body, [
    [0.1150, -0.075], [0.1280, -0.050], [0.1370, 0.010],
    [0.1470, 0.095], [0.1580, 0.180], [0.1680, 0.230],
    [0.1780, 0.270], [0.1860, 0.300], [0.1905, 0.320],
    [0.1933, 0.335], [0.1943, 0.345], [0.1941, 0.355],
    [0.1912, 0.370], [0.1843, 0.385], [0.1741, 0.395],
    [0.1593, 0.403], [0.1324, 0.415], [0.1000, 0.428],
    [0.0685, 0.440], [0.0444, 0.449], [0.0008, 0.452]
  ], M.knit, 36, [1.08, 1, 0.82]);
  torso.name = 'char-torso';

  /* 밑단 리브 */
  lathe(body, [
    [0.1180, -0.082], [0.1260, -0.072], [0.1310, -0.052], [0.1270, -0.040]
  ], M.knitDk, 28, [1.08, 1, 0.82]);

  /* 롤 칼라 — 턱 밑을 감싸 목 노출을 최소화 */
  const collar = new THREE.Mesh(new THREE.TorusGeometry(0.060, 0.0225, 10, 28), M.knitDk);
  collar.position.set(0, 0.453, 0.004);
  collar.rotation.x = Math.PI / 2;
  collar.scale.set(1.03, 0.98, 1);     // Torus 평면 기준: x 가로, y(z 깊이) 로 살짝 납작
  collar.castShadow = true; collar.receiveShadow = true;
  collar.name = 'char-collar';
  body.add(collar);

  /* 목 — 칼라·두상 안쪽에 거의 숨는 짧은 기둥 */
  lathe(body, [
    [0.0490, 0.400], [0.0470, 0.440], [0.0450, 0.470], [0.0430, 0.495], [0.0008, 0.505]
  ], M.skin, 16);

  /* 가슴 미니 배지 — 작은 아이보리 알약 (브랜드 포인트) */
  const badge = new THREE.Mesh(new THREE.CapsuleGeometry(0.0055, 0.012, 3, 8), M.badge);
  badge.rotation.z = Math.PI / 2;
  badge.position.set(0, 0.262, 0.122);
  badge.castShadow = false; badge.receiveShadow = true;
  body.add(badge);
  return torso;
}

/* ============================ 머리 (미니멀 토이) ============================ */
function buildHead(body, M) {
  const head = new THREE.Group();
  head.position.set(0, RIG.headY, 0);
  head.name = 'char-head-pivot';
  body.add(head);

  /* 둥근 세라믹 두상 */
  const skull = blob(head, M.skin, HEAD_C.x, HEAD_C.y, HEAD_C.z, HEAD_R * 1.03, HEAD_R * 1.08, HEAD_R * 1.0, 28, 'char-head');

  /* 알약형 도트 눈 — 좌우 한 쌍, 흰자 없음 */
  const eyes = {};
  [-1, 1].forEach(s => {
    const side = s < 0 ? 'L' : 'R';
    const eye = new THREE.Group();
    eye.name = 'v3-eye-' + side;
    eye.position.set(s * 0.049, HEAD_C.y + 0.006, HEAD_C.z + 0.109);
    eye.rotation.y = s * 0.10;
    head.add(eye);
    const e = new THREE.Mesh(new THREE.SphereGeometry(0.020, 12, 9), M.eye);
    e.scale.set(0.58, 1.13, 0.42);
    e.castShadow = false; e.receiveShadow = false;
    eye.add(e);
    /* 작은 캐치라이트 — 도트 눈에 생기만 살짝 */
    const hl = new THREE.Mesh(new THREE.SphereGeometry(0.0030, 8, 6), M.highlight);
    hl.position.set(-0.0032, 0.0082, 0.0080);
    hl.castShadow = false; hl.receiveShadow = false;
    eye.add(hl);
    eyes[side] = eye;
  });

  /* 짧은 미소 — 가느다란 아래 호 */
  const smileGeo = new THREE.TorusGeometry(0.0165, 0.0022, 6, 14, Math.PI * 0.58);
  const smile = new THREE.Mesh(smileGeo, M.mouth);
  smile.position.set(0, HEAD_C.y - 0.042, HEAD_C.z + 0.106);
  smile.rotation.z = -Math.PI / 2 - Math.PI * 0.58 / 2;
  smile.castShadow = false; smile.receiveShadow = false;
  head.add(smile);

  /* ── 볼륨 가르마 헤어 v2 (2026-12-21, '헬멧 느낌' 제거 재작업) ──
     ① 두꺼운 입체 헤어 덩어리: 스컬 바깥 18~28mm 의 두께장 T(θ,φ) + 뒤통수 레이어 ridge,
        헤어라인 0.84 부근에서 부풀었다가 u=1 에서 스컬로 말려 닫히는 롤드 림(얇은 판 끝 없음).
     ② 가르마(-34°)→오른쪽 관자로 흐르는 두툼한 쉼표 앞머리 + 왼쪽 짧은 로크(베이스에 반쯤 묻힘).
     밴드 통로를 파내지 않음 — 헤드폰 밴드가 헤어 정수리 위로 걸침.
     θ=정수리에서 잰 극각(도), φ=정면(+z)에서 캐릭터 왼쪽(+x, 화면 오른쪽)으로 도는 방위각(도).
     단일 원본: deliverables/2026-12-21-char-hair-v2/hairgen.py */
  const HAIR_PHI = [-177.0, -173.0, -168.0, -162.0, -156.0, -150.0, -144.0, -138.0, -132.0, -126.0, -121.0, -116.0, -112.0, -110.0, -106.0, -102.0, -98.0, -94.0, -90.0, -86.0, -82.0, -78.0, -76.0, -74.0, -72.5, -71.0, -70.0, -69.5, -68.0, -66.5, -66.0, -65.0, -63.5, -62.0, -60.5, -59.0, -58.0, -57.5, -56.0, -54.0, -52.0, -50.0, -48.0, -46.0, -44.0, -42.0, -40.0, -38.0, -34.0, -30.0, -26.0, -22.0, -18.0, -14.0, -10.0, -6.0, -2.0, 2.0, 6.0, 10.0, 14.0, 18.0, 22.0, 26.0, 30.0, 34.0, 38.0, 40.0, 42.0, 44.0, 46.0, 48.0, 50.0, 52.0, 54.0, 56.0, 57.5, 58.0, 59.0, 60.5, 62.0, 63.5, 65.0, 66.0, 66.5, 68.0, 69.5, 70.0, 71.0, 72.5, 74.0, 76.0, 78.0, 82.0, 86.0, 90.0, 94.0, 98.0, 102.0, 106.0, 110.0, 112.0, 116.0, 121.0, 126.0, 132.0, 138.0, 144.0, 150.0, 156.0, 162.0, 168.0, 173.0, 177.0];
  const HAIRLINE = [[-180,122],[-165,118],[-150,113],[-138,107],[-126,99],[-118,92],[-112,80],[-106,73],[-102,69],[-98,67],[-94,66],[-90,65.5],[-84,66],[-78,67],[-74,68],[-72,69],[-70,69.5],[-69,70],[-67.5,96],[-66.5,107],[-65,107],[-63,100],[-61,88],[-58,78],[-54,72],[-48,69],[-42,67.5],[-34,66.5],[-24,66],[-12,66],[0,66],[12,66.5],[24,67],[34,67.5],[42,68.5],[48,70],[54,72.5],[58,78.5],[61,89],[63,101],[65,107],[66.5,107],[67.5,96],[69,70],[70,69.5],[72,69],[74,68],[78,67],[84,66],[90,65.5],[94,66],[98,67],[102,69],[106,73],[112,80],[118,92],[126,99],[138,108],[150,113],[165,118],[180,122]];
  const HAIR_BUMPS = [[10,30,0,105,0.03],[32,24,12,46,0.072],[44,20,55,30,0.044],[96,30,180,62,0.058],[118,15,180,48,0.03],[62,14,90,15,0.01],[62,14,-90,15,0.01],[30,26,-34,8,-0.03]];
  const HAIR_RIDGES = [[86,7.0,0.034,180,74],[104,7.0,0.038,180,60],[120,6.0,0.028,180,44]];
  const BAND_PTS = [[-0.131,0.16,0.002], [-0.13,0.1844,0.002], [-0.127,0.2061,0.002], [-0.122,0.2263,0.002], [-0.1151,0.245,0.002], [-0.1064,0.2621,0.002], [-0.0959,0.2774,0.002], [-0.0838,0.2906,0.002], [-0.0702,0.3017,0.002], [-0.0552,0.3105,0.002], [-0.0388,0.3169,0.002], [-0.021,0.3207,0.002], [0.0,0.322,0.002], [0.021,0.3207,0.002], [0.0388,0.3169,0.002], [0.0552,0.3105,0.002], [0.0702,0.3017,0.002], [0.0838,0.2906,0.002], [0.0959,0.2774,0.002], [0.1064,0.2621,0.002], [0.1151,0.245,0.002], [0.122,0.2263,0.002], [0.127,0.2061,0.002], [0.13,0.1844,0.002], [0.131,0.16,0.002]];
  const BAND_TUBE = 0.0105;
  {
    const HR = { a: 0.12154, b: 0.12744, c: 0.118, cy: 0.144, cz: 0.004, nT: 22 };
    const D2R = Math.PI / 180;
    const tabLin = (tab, x) => {
      if (x <= tab[0][0]) return tab[0][1];
      if (x >= tab[tab.length - 1][0]) return tab[tab.length - 1][1];
      for (let i = 0; i < tab.length - 1; i++) {
        const x0 = tab[i][0], x1 = tab[i + 1][0];
        if (x >= x0 && x <= x1) return tab[i][1] + (tab[i + 1][1] - tab[i][1]) * ((x - x0) / (x1 - x0 || 1));
      }
      return tab[tab.length - 1][1];
    };
    const smooth = (x) => { x = Math.max(0, Math.min(1, x)); return x * x * (3 - 2 * x); };
    const angD = (a, b) => ((a - b + 540) % 360) - 180;
    const baseT = (th, phi) => {
      let tb = 0;
      for (let i = 0; i < HAIR_BUMPS.length; i++) {
        const q = HAIR_BUMPS[i];
        tb += q[4] * Math.exp(-0.5 * ((th - q[0]) / q[1]) ** 2) * Math.exp(-0.5 * (angD(phi, q[2]) / q[3]) ** 2);
      }
      for (let i = 0; i < HAIR_RIDGES.length; i++) {
        const r = HAIR_RIDGES[i], dp = Math.abs(angD(phi, r[3]));
        if (dp < r[4]) tb += r[2] * smooth((r[4] - dp) / 14) * Math.exp(-0.5 * ((th - r[0]) / r[1]) ** 2);
      }
      return 0.17 + tb * smooth(th / 22);
    };
    const uPeak = (phi) => {
      const g = Math.max(Math.exp(-0.5 * (angD(phi, 90) / 24.0) ** 2), Math.exp(-0.5 * (angD(phi, -90) / 24.0) ** 2));
      return 0.84 - 0.32 * g;
    };
    const env = (u, phi) => {
      const up = uPeak(phi);
      if (u <= up) return 1 + 0.08 * Math.sin(Math.PI * 0.5 * Math.min(1, u / up));
      const x = Math.min(1, (u - up) / (1 - up));
      const c = Math.max(0, Math.cos(Math.PI * 0.5 * x));
      return 0.06 + 1.02 * c;
    };
    /* 밴드가 닿는 곳만 부드럽게 눌러 앉히는 밴드 시트 (통로 파내기 아님) */
    const bandGap = (x, y, z) => {
      let best = 9;
      for (let i = 0; i < BAND_PTS.length - 1; i++) {
        const a = BAND_PTS[i], b = BAND_PTS[i + 1];
        const vx = b[0] - a[0], vy = b[1] - a[1], vz = b[2] - a[2], wx = x - a[0], wy = y - a[1], wz = z - a[2];
        const L2 = vx * vx + vy * vy + vz * vz;
        let k = L2 > 0 ? (wx * vx + wy * vy + wz * vz) / L2 : 0; k = k < 0 ? 0 : (k > 1 ? 1 : k);
        const dx = wx - vx * k, dy = wy - vy * k, dz = wz - vz * k, d = Math.sqrt(dx * dx + dy * dy + dz * dz);
        if (d < best) best = d;
      }
      return best - BAND_TUBE;
    };
    const ptAt = (th, phi, t) => {
      const s = 1 + t, st = Math.sin(th * D2R), ct = Math.cos(th * D2R), sp = Math.sin(phi * D2R), cp = Math.cos(phi * D2R);
      return [HR.a * st * sp * s, HR.cy + HR.b * ct * s, HR.cz + HR.c * st * cp * s];
    };
    const shellT = (th, phi, u) => {
      const e = env(u, phi), tRaw = baseT(th, phi) * e, k = Math.min(1, e / 0.8), floor = tRaw * 0.55;
      let t = tRaw;
      for (let i = 0; i < 5; i++) {
        const p = ptAt(th, phi, t), g = bandGap(p[0], p[1], p[2]);
        if (g >= 0.02) break;
        t = Math.max(floor, tRaw - 0.085 * smooth((0.02 - g) / 0.02) * k);
      }
      return t;
    };
    /* ① 입체 헤어 덩어리 */
    const nP = HAIR_PHI.length, nT = HR.nT, pos = [], idx = [];
    for (let i = 0; i < nP; i++) {
      const phi = HAIR_PHI[i], thmax = tabLin(HAIRLINE, phi);
      for (let j = 0; j < nT; j++) {
        const th = thmax * (j / (nT - 1));
        const p = ptAt(th, phi, shellT(th, phi, j / (nT - 1)));
        pos.push(p[0], p[1], p[2]);
      }
    }
    for (let i = 0; i < nP; i++) {
      const i2 = (i + 1) % nP;   /* 마지막 열(φ=177°) → 첫 열(φ=-177°)로 되돌아와 뒤통수 이음선 없음 */
      for (let j = 0; j < nT - 1; j++) {
        const s = i * nT + j, a = i2 * nT + j, l = i * nT + j + 1, o = i2 * nT + j + 1;
        idx.push(s, l, a, a, l, o);   /* 바깥 법선 */
      }
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    g.setIndex(idx); g.computeVertexNormals();
    const hairMesh = new THREE.Mesh(g, M.hair);
    hairMesh.name = 'char-hair';
    hairMesh.userData.hair = true;
    hairMesh.castShadow = true; hairMesh.receiveShadow = true;
    head.add(hairMesh);
  }
  /* ② 쉼표 로크 — 베이스 헤어 표면에 반쯤 묻혀 흐르는 두툼한 타원 단면 튜브 */
  {
    const D2R = Math.PI / 180;
    const skullPt = (phi, th, off) => {
      const f = 1 + off / 0.12, p = phi * D2R, t = th * D2R;
      return new THREE.Vector3(0.12154 * Math.sin(t) * Math.sin(p) * f, 0.144 + 0.12744 * Math.cos(t) * f, 0.004 + 0.118 * Math.sin(t) * Math.cos(p) * f);
    };
    const sweep = (nm, ctrl, offs, wArr, hArr, nRing, nRad) => {
      const curve = new THREE.CatmullRomCurve3(ctrl.map((c, k) => skullPt(c[0], c[1], offs[k])), false, 'centripetal', 0.5);
      const pr = (arr, u) => { const f = Math.min(0.9999, Math.max(0, u)) * (arr.length - 1); const i = Math.floor(f); return arr[i] + (arr[i + 1] - arr[i]) * (f - i); };
      const c = new THREE.Vector3(), T = new THREE.Vector3(), N = new THREE.Vector3(), B = new THREE.Vector3(), pos = [], idx = [];
      for (let i = 0; i < nRing; i++) {
        const u = i / (nRing - 1);
        curve.getPointAt(u, c); curve.getTangentAt(u, T);
        N.set(c.x / (0.12154 * 0.12154), (c.y - 0.144) / (0.12744 * 0.12744), (c.z - 0.004) / (0.118 * 0.118)).normalize();
        B.crossVectors(T, N).normalize();
        N.crossVectors(B, T).normalize();
        const w = pr(wArr, u), h = pr(hArr, u);
        for (let j = 0; j < nRad; j++) {
          const a = (j / nRad) * Math.PI * 2, cs = Math.cos(a) * w, sn = Math.sin(a) * h;
          pos.push(c.x + B.x * cs + N.x * sn, c.y + B.y * cs + N.y * sn, c.z + B.z * cs + N.z * sn);
        }
      }
      for (let i = 0; i < nRing - 1; i++) for (let j = 0; j < nRad; j++) {
        const j2 = (j + 1) % nRad, s = i * nRad + j, a = (i + 1) * nRad + j, l = i * nRad + j2, o = (i + 1) * nRad + j2;
        idx.push(s, a, l, o, l, a);
      }
      const cap = (ring, cIdx, flip) => {
        let cx = 0, cy = 0, cz = 0;
        for (let j = 0; j < nRad; j++) { const o = (ring * nRad + j) * 3; cx += pos[o]; cy += pos[o + 1]; cz += pos[o + 2]; }
        pos.push(cx / nRad, cy / nRad, cz / nRad);
        for (let j = 0; j < nRad; j++) { const j2 = (j + 1) % nRad, a = ring * nRad + j, b = ring * nRad + j2; if (flip) idx.push(cIdx, b, a); else idx.push(cIdx, a, b); }
      };
      cap(0, pos.length / 3, false); cap(nRing - 1, pos.length / 3, true);
      const g = new THREE.BufferGeometry();
      g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
      g.setIndex(idx); g.computeVertexNormals();
      const m = new THREE.Mesh(g, M.hair);
      m.name = nm; m.userData.hair = true; m.castShadow = true; m.receiveShadow = true;
      head.add(m);
    };
    sweep('char-hair-fringe', [[-36, 13], [-27, 18], [-14, 24], [2, 31], [18, 38], [34, 45], [49, 52], [59, 61], [65, 71], [67, 81]], [0.0148, 0.0212, 0.0262, 0.0286, 0.0297, 0.0305, 0.0286, 0.0254, 0.0241, 0.0167], [0.008, 0.022, 0.03, 0.036, 0.038, 0.037, 0.033, 0.027, 0.02, 0.008], [0.005, 0.011, 0.015, 0.017, 0.017, 0.016, 0.015, 0.013, 0.011, 0.005], 36, 12);
    sweep('char-hair-side', [[-39, 13], [-48, 21], [-55, 30], [-60, 41], [-63, 53], [-64.5, 65]], [0.0169, 0.0242, 0.0245, 0.0246, 0.0234, 0.0226], [0.005, 0.013, 0.016, 0.016, 0.013, 0.005], [0.004, 0.008, 0.01, 0.01, 0.009, 0.004], 24, 12);
  }
  /* ── 헤어 끝 ── */

  /* 스튜디오 헤드폰 — 아이보리 밴드 + 버건디 쿠션 + 다크그레이 셸 */
  const phones = new THREE.Group();
  phones.name = 'char-headphones';
  head.add(phones);
  /* ── 헤드폰 밴드 — 헤어 볼륨 위로 걸치는 아치 (2026-12-21 v2) ──
     타원 아치 A=0.131 B=0.162 중심 y=0.16 z=0.002 · 양 끝 (±0.131, 0.16) 는 기존 요크·컵 앵커 그대로,
     정수리 높이만 헤어 볼륨(최고 y≈0.30) 위로 올려 밴드 통로를 파낼 필요를 없앤 것. 튜브 반지름 0.0105 균일.
     BAND_PTS·BAND_TUBE 는 헤어 블록의 밴드 시트 계산과 공유. 단일 원본: deliverables/2026-12-21-char-hair-v2/hairgen.py */
  {
    const curve = new THREE.CatmullRomCurve3(BAND_PTS.map(p => new THREE.Vector3(p[0], p[1], p[2])), false, 'centripetal', 0.5);
    const band = new THREE.Mesh(new THREE.TubeGeometry(curve, 56, BAND_TUBE, 8, false), M.band);
    band.name = 'char-band';
    band.userData.bandPts = BAND_PTS; band.userData.bandTube = BAND_TUBE;
    band.castShadow = true; band.receiveShadow = true;
    phones.add(band);
  }
  /* ── 밴드 끝 ── */
  /* 밴드 끝 → 컵 연결 요크 */
  [-1, 1].forEach(s => {
    const yoke = new THREE.Mesh(new THREE.BoxGeometry(0.010, 0.032, 0.016), M.metal);
    yoke.position.set(s * 0.131, HEAD_C.y + 0.006, HEAD_C.z - 0.002);
    yoke.castShadow = true;
    phones.add(yoke);
  });
  const cups = {};
  [-1, 1].forEach(s => {
    const side = s < 0 ? 'L' : 'R';
    const cup = new THREE.Group();
    cup.name = 'v3-cup-' + side;
    cup.position.set(s * 0.132, HEAD_C.y + 0.000, HEAD_C.z);
    phones.add(cup);
    /* 셸 (바깥) */
    const shell = new THREE.Mesh(new THREE.CylinderGeometry(0.041, 0.041, 0.026, 16), M.cup);
    shell.rotation.z = Math.PI / 2;
    shell.castShadow = true; shell.receiveShadow = true;
    cup.add(shell);
    /* 바깥 캡 — 버건디 포인트 */
    const capOut = new THREE.Mesh(new THREE.CylinderGeometry(0.030, 0.033, 0.008, 14), M.pad);
    capOut.rotation.z = Math.PI / 2;
    capOut.position.x = s * 0.015;
    cup.add(capOut);
    /* 이어 패드 (안쪽, 얼굴 쪽) */
    const pad = new THREE.Mesh(new THREE.TorusGeometry(0.0285, 0.0115, 6, 14), M.pad);
    pad.rotation.y = Math.PI / 2;
    pad.position.x = -s * 0.0145;
    pad.castShadow = true; pad.receiveShadow = true;
    cup.add(pad);
    cups[side] = { grp: cup, baseX: cup.position.x };
  });

  return { head, eyes, cups, skull };
}

/* ============================ 팔 (오버핏 소매 + 미튼 손) ============================ */
function buildArm(body, M, s) {
  const side = s < 0 ? 'L' : 'R';
  const sh = new THREE.Group();
  sh.name = 'char-sh-' + side;
  sh.position.set(s * RIG.shoulder.x, RIG.shoulder.y, 0);
  body.add(sh);

  /* 윗소매 — 위 반구 = 어깨 피벗(0), 아래 반구 = 팔꿈치 피벗(RIG.elbowY)에 정확히 중심을 둡니다.
     어깨를 어느 각도로 돌려도 윗 반구는 피벗 제자리에서 돌고, 팔꿈치를 굽혀도
     아래 반구와 아랫소매 윗 반구가 같은 중심을 공유해 이음매·단차가 생기지 않습니다. */
  const upper = limb(sh, M.knit, 0.052, 0.049, -RIG.elbowY, 18, 5);
  upper.name = 'char-upper-arm-' + side;

  const el = new THREE.Group();
  el.position.set(0, RIG.elbowY, 0);
  sh.add(el);

  /* 아랫소매 — 위 반구 중심 = 팔꿈치 피벗(0), 아래 반구 중심 = 손목(RIG.wristY).
     윗소매(49mm)보다 한 치수 얇게(47→42mm)해 팔꿈치에서 아랫소매가 소매 안으로
     자연스럽게 파고들며, 굽힌 각도에서도 바깥 실루엣은 윗소매의 둥근 팔꿈치가 됩니다. */
  const fore = limb(el, M.knit, 0.047, 0.042, -RIG.wristY, 18, 5);
  fore.name = 'char-fore-arm-' + side;
  /* 소매 커프스 — 시보리처럼 소매 끝만 살짝 도톰하게 */
  const cuff = new THREE.Mesh(new THREE.TorusGeometry(0.0345, 0.0115, 8, 20), M.knitDk);
  cuff.rotation.x = Math.PI / 2;
  cuff.position.set(0, -0.252, 0);
  cuff.castShadow = true; cuff.receiveShadow = true;
  el.add(cuff);

  /* 손목 그룹 — configurator.js 손목 꺾임(J.wrL/R) */
  const wr = new THREE.Group();
  wr.name = 'char-wrist-' + side;
  wr.position.set(0, RIG.wristY, 0.004);
  el.add(wr);

  /* 미튼형 손 — 손바닥 한 덩어리 + 손가락 묶음 + 엄지 */
  const hand = new THREE.Group();
  hand.name = 'char-hand-' + side;
  wr.add(hand);
  blob(hand, M.skin, 0, -0.0255, 0.002, 0.0320, 0.0300, 0.0225, 12, 'char-hand-blob-' + side);

  const fing = new THREE.Group();
  fing.name = 'char-fingers-' + side;
  fing.position.set(0, -0.0465, 0.006);
  hand.add(fing);
  /* 손가락 묶음 — 미니멀 토이처럼 하나의 둥근 판 */
  blob(fing, M.skin, 0, -0.0090, 0.001, 0.0265, 0.0195, 0.0125, 10, 'char-fingers-blob-' + side);
  /* 엄지 — 손가락 그룹 밖(굽힘에 끌려가지 않음) */
  const th = new THREE.Mesh(new THREE.CapsuleGeometry(0.0076, 0.014, 3, 8), M.skin);
  th.position.set(-s * 0.0260, -0.0230, 0.0080);
  th.rotation.set(0.30, -s * 0.28, s * 0.58);
  th.castShadow = false; th.receiveShadow = true;
  hand.add(th);

  return { sh, el, wr, hand, fing };
}

/* ============================ 다리 (와이드 팬츠 + 청키 스니커즈) ============================ */
function buildLeg(body, M, s) {
  const side = s < 0 ? 'L' : 'R';
  const hip = new THREE.Group();
  hip.name = 'char-hip-' + side;
  hip.position.set(s * RIG.hip.x, RIG.hip.y, 0);
  body.add(hip);

  /* 허벅지 — 위 반구 = 고관절 피벗(0), 아래 반구 = 무릎 피벗(RIG.kneeY).
     2026-12-30: 예전 캡슐은 아래 반구 중심이 무릎보다 73mm 위에 있어, 무릎 구슬·
     정강이 캡과 함께 세 덩어리가 겹친 '구슬 목걸이' 무릎을 만들었습니다. 이제
     허벅지 아래 반구가 무릎 피벗에 정확히 중심을 둡니다. */
  limb(hip, M.pants, 0.0630, 0.0610, -RIG.kneeY, 16, 5).name = 'char-thigh-' + side;

  const kn = new THREE.Group();
  kn.position.set(0, RIG.kneeY, 0);
  hip.add(kn);

  /* 정강이 — 위 반구 중심 = 무릎 피벗(0) · 아래 반구 중심 = 발목(−0.383).
     무릎 구슬 메시는 없앴습니다 — 정강이 윗 반구(59mm)가 허벅지 아래 반구(61mm)
     안에 같은 중심으로 들어가, 무릎을 굽혀도 바깥 실루엣은 둥근 무릎 하나로 남습니다. */
  limb(kn, M.pants, 0.0590, 0.0520, 0.383, 16, 5).name = 'char-shin-' + side;
  /* 밑단 커프스 — 발목 밴드 */
  const cuff = new THREE.Mesh(new THREE.TorusGeometry(0.0375, 0.0105, 6, 14), M.pants);
  cuff.rotation.x = Math.PI / 2;
  cuff.position.set(0, -0.423, 0);
  cuff.castShadow = true; cuff.receiveShadow = true;
  kn.add(cuff);

  /* 스니커즈 — 발목 그룹(J.footR 페달 회전) */
  const shoe = new THREE.Group();
  shoe.name = 'char-foot-' + side;
  shoe.position.set(0, -0.4440, 0);
  kn.add(shoe);
  /* 밑창 — 두툼한 매트 */
  const sole = new THREE.Mesh(new THREE.CapsuleGeometry(0.0450, 0.100, 3, 12), M.sole);
  sole.rotation.x = Math.PI / 2;
  sole.scale.set(1.0, 1.0, 0.86);
  sole.position.set(0, -0.002, 0.046);
  sole.castShadow = true; sole.receiveShadow = true;
  shoe.add(sole);
  /* 갑피 — 둥근 앞코 */
  blob(shoe, M.shoe, 0, 0.013, 0.043, 0.0425, 0.0330, 0.0880, 12);
  blob(shoe, M.shoe, 0, 0.000, 0.103, 0.0350, 0.0230, 0.0400, 10);
  /* 발목 칼라 */
  blob(shoe, M.shoe, 0, 0.022, -0.002, 0.0360, 0.0270, 0.0320, 10);

  return { hip, kn, shoe };
}

/* ============================ 조립 ============================ */
export function buildCharacter(opts = {}) {
  const M = buildMaterials();
  const root = new THREE.Group();
  root.name = 'beo-character';

  const body = new THREE.Group();
  body.name = 'char-body';
  body.position.y = RIG.bodyY;
  root.add(body);

  const torso = buildTorso(body, M);
  const { head, eyes, cups, skull } = buildHead(body, M);
  const armL = buildArm(body, M, -1);
  const armR = buildArm(body, M, 1);
  const legL = buildLeg(body, M, -1);
  const legR = buildLeg(body, M, 1);

  /* 골격 계약 — v1·v2와 완전히 같은 20개 키 */
  root.userData.j = {
    root, body, head, torso,
    shL: armL.sh, elL: armL.el, wrL: armL.wr, handL: armL.hand, fingL: armL.fing,
    shR: armR.sh, elR: armR.el, wrR: armR.wr, handR: armR.hand, fingR: armR.fing,
    hipL: legL.hip, knL: legL.kn, footL: legL.shoe,
    hipR: legR.hip, knR: legR.kn, footR: legR.shoe
  };

  /* 기존 검수 스크립트 호환 — v2 슬롯을 유지하되 v3 내용을 담습니다 */
  const V3 = {
    version: CHAR_V3_VERSION,
    head, eyes, cups, skull,
    blink: 0, nextBlink: 1.8,
    openK: -1, state: 'idle'
  };
  root.userData.v2 = { version: CHAR_V3_VERSION, state: 'idle' };
  root.userData.v3 = V3;

  root.traverse(o => {
    if (o.isMesh) {
      o.receiveShadow = true;
      if (o.castShadow == null) o.castShadow = true;
      /* 손·손가락·눈·미소는 그림자 패스에서 제외 — 실루엣은 그대로, 그림자 비용 절감 */
      let q = o.parent;
      while (q && q !== root) {
        const nm = q.name || '';
        if (nm.indexOf('char-fingers') === 0 || nm.indexOf('char-wrist') === 0 || nm.indexOf('char-hand') === 0) {
          o.castShadow = false; break;
        }
        q = q.parent;
      }
      if (o.material === M.eye || o.material === M.mouth) {
        o.castShadow = false; o.receiveShadow = false;
      }
    }
  });

  return root;
}

/* ============================ 표정 · 리액션 ============================
   labTick 이 관절을 다 맞춘 뒤 매 프레임 호출합니다.
   st = { open:boolean(부스 문), playing:boolean, stand:boolean, dt:ms } */
const _lerp = (a, b, k) => a + (b - a) * k;

export function updateCharacter(ch, t, st = {}) {
  const V = ch && ch.userData && ch.userData.v3;
  if (!V) return;
  const dt = Math.min(80, st.dt == null ? 16 : st.dt) / 1000;

  /* 부스 문 상태 — 열림 1 / 닫힘 0 */
  const wantOpen = st.open ? 1 : 0;
  if (V.openK < 0) V.openK = wantOpen;
  V.openK = _lerp(V.openK, wantOpen, 1 - Math.exp(-dt / 0.42));
  const o = V.openK;

  /* 깜빡임 — 2.8~5.4초 간격, 알약 눈이 가느다란 선으로 */
  V.nextBlink -= dt;
  if (V.nextBlink <= 0 && V.blink <= 0) {
    V.blink = 1;
    V.nextBlink = 2.8 + Math.random() * 2.6;
  }
  if (V.blink > 0) {
    V.blink -= dt / (V.blink > 0.55 ? 0.055 : 0.10);
    if (V.blink < 0) V.blink = 0;
  }
  const blinkK = V.blink > 0 ? Math.sin(Math.min(1, V.blink) * Math.PI) : 0;
  const eyeSY = 1 - blinkK * 0.92;
  const eyeSX = 1 + o * 0.06;
  if (V.eyes.L){ V.eyes.L.scale.y = eyeSY; V.eyes.L.scale.x = eyeSX; }
  if (V.eyes.R){ V.eyes.R.scale.y = eyeSY; V.eyes.R.scale.x = eyeSX; }

  /* 스튜디오 헤드폰 — 문이 열리면 오른쪽 컵을 살짝 들어 바깥 소리를 듣습니다 */
  const k = 1 - Math.exp(-dt / 0.35);
  const cr = V.cups.R, cl = V.cups.L;
  if (cr) {
    cr.grp.position.x = _lerp(cr.grp.position.x, cr.baseX + o * 0.010, k);
    cr.grp.rotation.z = _lerp(cr.grp.rotation.z, o * 0.26, k);
  }
  if (cl) {
    cl.grp.position.x = _lerp(cl.grp.position.x, cl.baseX - o * 0.002, k);
  }
  V.state = st.open ? 'open' : 'closed';
}

export default buildCharacter;
