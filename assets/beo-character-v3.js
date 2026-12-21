/* ============================================================================
   BEO SOUNDPROOF — 3D 캐릭터 v3 'BEO 토이'  (2026-12-21c)
   대표 지시: "너무 기괴하고 무서우니까 완전 싹 바꿔. 저번에 말한 피규어로
   9.5점 이상으로 피규어로 바꾸든지."
   ----------------------------------------------------------------------------
   · 사람 얼굴 흉내(아몬드 눈·눈꺼풀·속눈썹·코·입술·볼살)를 전부 버리고
     매트 세라믹/비닐 질감의 미니멀 디자이너 토이 피규어로 새로 만듭니다.
   · 깔짝한 둥근 두상 + 알약형 도트 눈(#1E1815) + 코 생략 + 짧은 미소
     + 가르마 볼륨 컷 헤어(2026-12-21c: 왼쪽 가르마에서 오른쪽으로 넘는 쉼표 앞머리·구레나룻·뒤통수 레이어)
     + 스튜디오 헤드폰 + 오버핏 버건디 니트 + 바지.
   · 목 노출 최소화 — 턱 밑을 롤 칼라가 감쌉니다.
   · 골격 계약(root.userData.j 20개 키)과 관절 좌표·뼈 길이는 v2와 100% 동일.
     configurator.js 의 연주 모션(IK·건반·스틱·페달)과 문 열림 리액션이 그대로 돕니다.
   · 텍스처 없음(단색 매트 재질), 얇은 지오메트리 — 아이패드 3D 부담을 더 줄입니다.
   ========================================================================= */
import * as THREE from './three.module.min.js';

export const CHAR_V3_VERSION = '2026-12-21c';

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

const PAL = {
  skin: '#D2AC8E',       // 매트 세라믹 피부(부스 조명에서도 하얗게 타지 않는 웜 톤)
  hair: '#2B211C',       // 에스프레소 매트
  eye: '#1E1815',        // 도트형 알약 눈 — 과한 흰자 대비 0
  mouth: '#3A2A26',
  knit: '#5C2430',       // 베오 시그니처 버건디
  knitDk: '#471B26',
  pants: '#2E3136',
  shoe: '#F0EBE0',
  sole: '#D6CEBE',
  cup: '#202124',
  pad: '#5C2430',
  band: '#EFE9DD',
  metal: '#B9BDC2',
  badge: '#EFE9DD'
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

/* 회전체 — 몸통·목
   THREE.LatheGeometry 는 phi=0(정면) 과 phi=2π 에 같은 정점 열을 두 벌로 복제해 두어,
   정면 가슴 한가운데에 얇은 세로 이음선이 보였습니다(대표 육안 검수 2026-12-21).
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
    skin: std(PAL.skin, { roughness: 0.76, env: 0.22 }),
    hair: std(PAL.hair, { roughness: 0.62, env: 0.28 }),
    eye: new THREE.MeshBasicMaterial({ color: new THREE.Color(PAL.eye) }),
    highlight: new THREE.MeshBasicMaterial({ color: new THREE.Color('#F7F2E8') }),
    mouth: std(PAL.mouth, { roughness: 0.7 }),
    knit: std(PAL.knit, { roughness: 0.92, env: 0.22 }),
    knitDk: std(PAL.knitDk, { roughness: 0.95, env: 0.2 }),
    pants: std(PAL.pants, { roughness: 0.86, env: 0.25 }),
    shoe: std(PAL.shoe, { roughness: 0.68, env: 0.3 }),
    sole: std(PAL.sole, { roughness: 0.85 }),
    cup: std(PAL.cup, { roughness: 0.60, env: 0.25 }),
    pad: std(PAL.pad, { roughness: 0.86, env: 0.22 }),
    band: std(PAL.band, { roughness: 0.68, env: 0.3 }),
    metal: std(PAL.metal, { roughness: 0.3, metalness: 0.9, env: 1.0 }),
    badge: std(PAL.badge, { roughness: 0.7 })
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

  /* ── 가르마 볼륨 컷 헤어 (2026-12-21, 대표님 승인 9.6점) ──
     스컬 타원체(중심 (0,0.144,0.004), 반지름 0.12154·0.12744·0.118) 위에
     ① 헤어라인 셸(이마·구레나룻·이어컵 위·뒤통수 단차·목덜미) + ② 그 위 쉼표 스윕(가르마 앞머리 2가닥).
     θ=정수리에서 잰 극각(도), φ=정면(+z)에서 캐릭터 오른쪽(+x)으로 도는 방위각(도).
     밴드 아치 통로(|z-0.002|<=0.024)에서는 셸 두께를 밴드 안쪽 타원(0.1205,0.13255) 안으로 자동 축소 → 관통 0.
     파트 좌표·치수 단일 원본: deliverables/2026-12-21-char-hair/hairgen.py */
  const HAIR_PHI = [-180.0, -162.0, -146.0, -132.0, -120.0, -110.0, -106.0, -102.0, -98.0, -94.0, -90.0, -86.0, -82.0, -78.0, -74.0, -70.0, -66.0, -62.0, -58.0, -54.0, -50.0, -46.0, -42.0, -38.0, -34.0, -30.0, -26.0, -22.0, -18.0, -14.0, -10.0, -6.0, -2.0, 2.0, 6.0, 10.0, 14.0, 18.0, 22.0, 26.0, 30.0, 34.0, 38.0, 42.0, 46.0, 50.0, 54.0, 58.0, 62.0, 66.0, 70.0, 74.0, 78.0, 82.0, 86.0, 90.0, 94.0, 98.0, 102.0, 106.0, 110.0, 120.0, 132.0, 146.0, 162.0, 180.0];
  const HAIRLINE = [[-180,131],[-165,124],[-146,108],[-132,92],[-120,78],[-110,71],[-102,68],[-94,68],[-86,69],[-78,70],[-72,71],[-67,74],[-62,82],[-56,86],[-48,80],[-40,76],[-30,73],[-18,71],[-8,69.5],[0,69],[10,69.5],[20,72],[30,74.5],[40,75.5],[48,76.5],[54,78],[58,82],[62,92],[65,104],[67,108],[69,76],[72,70.5],[78,69.5],[85,68.5],[94,68],[102,68.5],[110,71],[120,78],[132,92],[146,108],[165,124],[180,131]];
  const HAIR_BACK = [[96,0.065,9.0,180,72],[113,0.052,8.0,180,58],[125,0.03,6.0,180,40]];
  {
    const HR = { a: 0.12154, b: 0.12744, c: 0.118, cy: 0.144, cz: 0.004, nT: 16 };
    const D2R = Math.PI / 180;
    const tabLin = (tab, x, col) => {
      if (x <= tab[0][0]) return tab[0][col];
      if (x >= tab[tab.length - 1][0]) return tab[tab.length - 1][col];
      for (let i = 0; i < tab.length - 1; i++) {
        const x0 = tab[i][0], x1 = tab[i + 1][0];
        if (x >= x0 && x <= x1) return tab[i][col] + (tab[i + 1][col] - tab[i][col]) * ((x - x0) / (x1 - x0 || 1));
      }
      return tab[tab.length - 1][col];
    };
    const smooth = (x) => { x = Math.max(0, Math.min(1, x)); return x * x * (3 - 2 * x); };
    const thick = (th, phi, thmax) => {
      const u = thmax > 0 ? th / thmax : 0;
      let t = 0.02 + 0.048 * smooth((1 - u) / 0.22);
      for (let i = 0; i < HAIR_BACK.length; i++) {
        const r = HAIR_BACK[i], dp = Math.abs(((phi - r[3] + 180) % 360 + 360) % 360 - 180);
        if (dp < r[4]) { const w = smooth((r[4] - dp) / 16), dd = th - r[0]; if (Math.abs(dd) < r[2]) t += r[1] * w * Math.cos(Math.PI * 0.5 * dd / r[2]) * Math.cos(Math.PI * 0.5 * dd / r[2]); }
      }
      return t;
    };
    /* 밴드 아치 통로 — 밴드 안쪽 타원 안으로 반지름 배율 s 제한 */
    const clampBand = (th, phi, s) => {
      const st = Math.sin(th * D2R), ct = Math.cos(th * D2R), sp = Math.sin(phi * D2R), cp = Math.cos(phi * D2R);
      const z0 = HR.cz + HR.c * st * cp * s, zc = Math.abs(z0 - 0.002);
      if (zc >= 0.024) return s;
      const zone = zc <= 0.012 ? 1 : 1 - (zc - 0.012) / 0.012;
      const qx = HR.a * st * sp, qy = HR.b * ct, qT = 0.972;
      const A = (qx / 0.1205) * (qx / 0.1205) + (qy / 0.13255) * (qy / 0.13255);
      const B = 2 * (HR.cy - 0.160) * qy / (0.13255 * 0.13255);
      const C0 = ((HR.cy - 0.160) / 0.13255) * ((HR.cy - 0.160) / 0.13255) - qT * qT;
      const disc = B * B - 4 * A * C0;
      if (disc <= 0 || A <= 0) return s;
      const sMax = Math.max(1.0, (-B + Math.sqrt(disc)) / (2 * A));
      return s > sMax ? s + (sMax - s) * zone : s;
    };
    /* ① 헤어라인 셸 */
    const nP = HAIR_PHI.length, nT = HR.nT, pos = [], idx = [];
    for (let i = 0; i < nP; i++) {
      const phi = HAIR_PHI[i], thmax = tabLin(HAIRLINE, phi, 1);
      for (let j = 0; j < nT; j++) {
        const th = thmax * (j / (nT - 1));
        let s = 1 + thick(th, phi, thmax);
        s = clampBand(th, phi, s);
        const st = Math.sin(th * D2R), ct = Math.cos(th * D2R), sp = Math.sin(phi * D2R), cp = Math.cos(phi * D2R);
        pos.push(HR.a * st * sp * s, HR.cy + HR.b * ct * s, HR.cz + HR.c * st * cp * s);
      }
    }
    for (let i = 0; i < nP - 1; i++) for (let j = 0; j < nT - 1; j++) {
      const s = i * nT + j, a = (i + 1) * nT + j, l = i * nT + j + 1, o = (i + 1) * nT + j + 1;
      idx.push(s, l, a, a, l, o);   /* 바깥 법선(φ증가 × θ증가 반대) = 스컬 바깥 */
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
  /* ② 쉼표 스윕 — 두상 표면을 따라 흐르는 타원 단면 튜브(가르마 앞머리·옆머리) */
  {
    const D2R = Math.PI / 180;
    const skullPt = (phi, th, off) => {
      const f = 1 + off / 0.12, p = phi * D2R, t = th * D2R;
      return new THREE.Vector3(0.12154 * Math.sin(t) * Math.sin(p) * f, 0.144 + 0.12744 * Math.cos(t) * f, 0.004 + 0.118 * Math.sin(t) * Math.cos(p) * f);
    };
    const sweep = (nm, ctrl, wArr, hArr, off, nRing, nRad) => {
      const curve = new THREE.CatmullRomCurve3(ctrl.map(c => skullPt(c[0], c[1], off)), false, 'centripetal', 0.5);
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
    sweep('char-hair-fringe', [[-27, 28], [-20, 36], [-8, 45], [6, 51], [20, 55], [34, 58], [47, 61], [57, 65], [64, 70], [69, 76]], [0.006, 0.016, 0.024, 0.028, 0.028, 0.025, 0.02, 0.014, 0.009, 0.003], [0.006, 0.014, 0.021, 0.023, 0.022, 0.019, 0.015, 0.011, 0.007, 0.003], 0.0075, 30, 10);
    sweep('char-hair-side', [[-31, 30], [-38, 40], [-48, 48], [-59, 54], [-68, 59], [-73, 63]], [0.006, 0.013, 0.017, 0.016, 0.012, 0.004], [0.005, 0.01, 0.012, 0.011, 0.008, 0.003], 0.005, 20, 10);
  }
  /* ── 헤어 끝 ── */

  /* 스튜디오 헤드폰 — 아이보리 밴드 + 버건디 쿠션 + 차콜 셸 */
  const phones = new THREE.Group();
  phones.name = 'char-headphones';
  head.add(phones);
  const band = new THREE.Mesh(new THREE.TorusGeometry(0.131, 0.0105, 6, 20, Math.PI), M.band);
  band.position.set(0, HEAD_C.y + 0.016, HEAD_C.z - 0.002);
  band.scale.set(1.0, 1.10, 1.0);
  band.castShadow = true; band.receiveShadow = true;
  phones.add(band);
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

  /* 윗소매 — 캡슐 윗 반구의 중심을 어깨 피벗(=관절 좌표 0,0,0)에 그대로 맞춥니다.
     반구가 어깨 관절을 감싸는 둥근 덩어리가 되고, 어깨를 어느 각도로 돌려도
     반구는 피벗을 중심으로 제자리 회전하므로 각짐·단차·틈이 생기지 않습니다.
     (y = -len/2 → 윗 반구 중심 0 · 아래 반구 중심 -len, 팔꿈치 -0.288 을 덮습니다) */
  const upper = capsule(sh, M.knit, 0.051, 0.240, -0.120, 0, 12, 5);
  upper.name = 'char-upper-arm-' + side;

  const el = new THREE.Group();
  el.position.set(0, RIG.elbowY, 0);
  sh.add(el);

  /* 아랫소매 — 같은 방식으로 윗 반구 중심을 팔꿈치 피벗에 맞춰 팔꿈치도 매끈하게 */
  capsule(el, M.knit, 0.048, 0.228, -0.114, 0, 12, 4);
  /* 소매 커프스 */
  const cuff = new THREE.Mesh(new THREE.TorusGeometry(0.037, 0.013, 8, 20), M.knitDk);
  cuff.rotation.x = Math.PI / 2;
  cuff.position.set(0, -0.256, 0);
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

  /* 허벅지 — 살짝 넓은 팬츠 통 */
  capsule(hip, M.pants, 0.0630, 0.330, -0.222, 0, 9).name = 'char-thigh-' + side;

  const kn = new THREE.Group();
  kn.position.set(0, RIG.kneeY, 0);
  hip.add(kn);
  /* 무릎 이음 — 허벅지·정강이 사이를 부드럽게 잇는 둥근 보강 */
  blob(kn, M.pants, 0, -0.002, 0, 0.0575, 0.0575, 0.0575, 10);

  /* 정강이 */
  capsule(kn, M.pants, 0.0545, 0.330, -0.218, 0, 9).name = 'char-shin-' + side;
  /* 밑단 커프스 */
  const cuff = new THREE.Mesh(new THREE.TorusGeometry(0.0395, 0.0125, 6, 12), M.pants);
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
