/* =========================================================================
   BEO SOUNDPROOF — 시공사례 다중 컷 갤러리 (베타 전용)
   -------------------------------------------------------------------------
   목록(`#gallery .shot`)은 현장당 대표 1장만 두고, 카드를 누르면 그 현장의
   여러 컷을 좌우 스와이프 · 화살표 · 점 인디케이터로 넘겨 봅니다.

   · 사진은 이미 저장소 `assets/` 에 있는 같은 현장 컷만 묶었습니다.
     (없는 사진을 지어내지 않습니다 — 컷이 1장인 현장은 1장 그대로.)
   · 현장을 추가하려면 아래 CASES 에 항목을 넣고, index-beta.html 의
     해당 <figure> 에 data-case="키" 만 붙이면 됩니다.
   · 2026-12-08
   ========================================================================= */
(function () {
  'use strict';

  var A = 'assets/';

  /* 2026-12-10 사진 경량화 — case-*.jpg 는 700w · 1000w WebP 파생본을 함께 둡니다.
     모달은 크게 보는 화면이라 두 폭을 srcset 으로 넘겨 기기·배율에 맞게 고르게 하고,
     파생본이 없는 사진(다른 작업 구역의 jpg)은 지금처럼 원본을 그대로 씁니다. */
  var CAN_WEBP = (function () {
    try {
      var c = document.createElement('canvas');
      c.width = c.height = 1;
      return c.toDataURL && c.toDataURL('image/webp').indexOf('data:image/webp') === 0;
    } catch (e) { return false; }
  })();
  var WEBP_RE = /^(assets\/(?:case|bcase)-[a-z0-9-]+)\.jpg(\?[^\s"']*)?$/i;
  function webpPair(src) {
    var m = CAN_WEBP ? WEBP_RE.exec(src || '') : null;
    if (!m) return null;
    return { small: m[1] + '-700.webp', large: m[1] + '-1000.webp' };
  }
  /* srcset 이 있으면 브라우저가 그 후보로 받습니다 — src 는 WebP 를 못 읽는 환경의 폴백 */
  function setPhoto(im, src) {
    var p = webpPair(src);
    if (p) {
      im.srcset = p.small + ' 700w, ' + p.large + ' 1000w';
      im.sizes = '(max-width:760px) 100vw, 1000px';
    }
    im.src = src;
  }
  function preload(src) {
    if (!src) return;
    var im = new Image();
    setPhoto(im, src);
  }

  var CASES = {
    /* 수원 세류동 보컬학원 — 외관 + 내부 2컷 */
    'suwon-seoryu': {
      title: '수원 세류동 · 보컬학원',
      cuts: [
        { src: A + 'exterior-complete.jpg', alt: '수원 세류동 보컬학원 부스 외관. 백색 알판 코너와 시스템도어, 열린 문 너머 내부.', cap: '복도 외관 — 백색 알판과 시스템도어, 모서리까지 같은 톤' },
        { src: A + 'interior-academy.jpg', alt: '수원 세류동 보컬학원 부스 내부. 메이플 톤 라인타공과 아트보드, 방음창과 매립등.', cap: '내부 — 메이플 라인타공 한 면과 아트보드 세 면, 방음창' },
        { src: A + 'interior-academy-clean.jpg', alt: '수원 세류동 보컬학원 부스 내부를 반대편에서 본 모습. 라인타공 벽과 아트보드, 창.', cap: '내부 반대편 — 창을 낸 벽과 아트보드 마감' },
        { src: A + 'case-suwon-booth-door.jpg', alt: '수원 세류동 학원 부스 앞. 흰 시스템도어를 열어 안쪽이 보인다.', cap: '외관 앞 — 문을 열면 내부 리브 벽이 바로 보입니다' },
        { src: A + 'case-suwon-interior-window.jpg', alt: '수원 세류동 학원 부스 내부. 창이 난 벽과 우드 톤 라인타공, 매립등.', cap: '내부 — 창 낸 벽과 매립등, 같은 톤 마루' }
      ]
    },
    /* 서울 성동구 프로젝트창 — 2025-09-22 현장 (2026-12-21 1현장 1카드 정정) */
    'seongdong-window': {
      title: '서울 성동구 · 프로젝트창',
      cuts: [
        { src: A + 'project-window-main.jpg', alt: '다크 톤 부스 내부. 천장에 개폐형 프로젝트창이 열려 있고 그 너머로 시스템에어컨이 보인다.', cap: '천장 개폐형 프로젝트창 — 열어 두면 시스템에어컨 바람이 들어옵니다' },
        { src: A + 'bcase-seongdong-window-1.jpg', alt: '서울 성동구 프로젝트창 현장. 천장 창이 열린 내부.', cap: '천장 프로젝트창 — 열린 상태' },
        { src: A + 'bcase-seongdong-window-2.jpg', alt: '서울 성동구 프로젝트창 현장 내부. 화이트 라인타공과 매립등.', cap: '내부 — 화이트 라인타공과 매립등' }
      ]
    },
    /* 서울 강남구 청력검사실 — 외관 + 내부(검사시창) */
    'gangnam-clinic': {
      title: '서울 강남구 · 청력검사실',
      cuts: [
        { src: A + 'clinic-exterior.jpg?v=7', alt: '서울 강남구 청력검사실 부스 외관. 흰 창틀 검사시창과 시스템도어, 우드 톤 하부 마감.', cap: '외관 — 흰 창틀 검사시창과 시스템도어' },
        { src: A + 'clinic-interior-window.jpg', alt: '청력검사실 내부. 검사시창과 선반, 화이트 라인타공 벽.', cap: '내부 — 검사시창 맞은편 선반과 라인타공 마감' },
        { src: A + 'case-clinic-hana-wall.jpg', alt: '청력검사실 내부. 화이트 라인타공 벽과 천장 매립등 두 구.', cap: '내부 — 화이트 라인타공 벽과 매립등' },
        { src: A + 'case-clinic-hana-rib.jpg', alt: '청력검사실 내부. 화이트 라인타공 벽이 매립등 빛을 받는 모습.', cap: '내부 — 라인타공 벽과 매립등' },
        { src: A + 'case-clinic-hana-corner.jpg', alt: '청력검사실 내부 코너. 화이트 라인타공 벽과 아트보드 벽이 만나는 모서리.', cap: '코너 — 리브 벽과 아트보드' }
      ]
    },
    /* 서울 강남구 청력검사실 — 창가 코너 (2026-12-21 Drive 미사용 컷 추가) */
    'gangnam-clinic-window': {
      title: '서울 강남구 · 창가 청력검사실',
      cuts: [
        { src: A + 'case-clinic-window-corner.jpg', alt: '큰 창가 옆에 세운 화이트 청력검사실. 도어와 검사시창, 창밖 도시 전경.', cap: '창가 코너 — 큰 창 옆에 세운 검사실' },
        { src: A + 'case-clinic-window-door.jpg', alt: '같은 창가 청력검사실을 다른 각도에서 본 모습. 도어와 검사시창.', cap: '다른 각도 — 도어와 검사시창' },
        { src: A + 'case-clinic-window-side.jpg', alt: '창가 청력검사실 도어 쪽 클로즈업. 유리 도어와 복도.', cap: '도어 쪽 — 유리 도어와 복도' }
      ]
    },
    /* 천안 — 방송용 내부 + 블랙 패널/화이트 리브 */
    'cheonan': {
      title: '천안 · 방송용 부스',
      cuts: [
        { src: A + 'interior-door.jpg?v=2', alt: '천안 아파트 방송용 부스 내부. 세 면은 블랙 아트보드, 한 면은 흰 라인타공, 매립 조명.', cap: '내부 — 블랙 아트보드 세 면과 흰 라인타공 한 면' },
        { src: A + 'case-black-panel-rib.jpg', alt: '천안 부스 내부 정면. 검정 천장과 벽 사이로 흰 라인타공 벽이 서 있다.', cap: '정면 — 검정 패널과 흰 리브, COB 매립등' },
        { src: A + 'case-cheonan-exterior-door.jpg', alt: '천안 부스 바깥. 문을 열면 복도 빛이 안쪽까지 들어온다.', cap: '바깥에서 — 문을 열면 복도 빛이 안까지 들어옵니다' },
        { src: A + 'case-cheonan-rib-light.jpg', alt: '천안 부스 내부. 블랙 벽과 화이트 라인타공, 매립등 두 구.', cap: '내부 — 블랙 벽과 화이트 리브, 매립등 두 구' }
      ]
    },
    /* 경기 성남 분당 연오크 청력검사실 — 도어/창 + 벽 톤 */
    'bundang-oak-clinic': {
      title: '경기 성남 분당 · 연오크 검사실',
      cuts: [
        { src: A + 'case-light-oak-corner-door.jpg', alt: '연오크로 마감한 검사실 외관. 열린 도어와 흰 블라인드 창, 흰 하부 마감.', cap: '도어와 시창 — 연오크 상부와 흰 하부, 블라인드' },
        { src: A + 'case-light-oak-wall-tone.jpg', alt: '연오크 검사실 외관을 옆에서 본 모습. 같은 창과 벽 톤.', cap: '옆에서 본 벽 톤 — 같은 창틀과 스커트' }
      ]
    },
    /* 인천 부평구 오크 검사실 — 정면 + 코너 */
    'bupyeong-oak-clinic': {
      title: '인천 부평구 · 오크 검사실',
      cuts: [
        { src: A + 'case-oak-front-window.jpg', alt: '오크로 마감한 인천 부평구 검사실 외관. 가운데 창에 흰 블라인드.', cap: '정면 — 오크 아트보드와 블라인드 창' },
        { src: A + 'case-oak-corner-door-window.jpg', alt: '같은 오크 검사실을 코너에서 본 모습. 열린 도어와 창.', cap: '코너 — 열린 도어 너머까지 같은 오크 톤' },
        { src: A + 'case-oak-side.jpg', alt: '오크 마감 검사실을 옆에서 본 모습. 도어와 시창, 흰 벽.', cap: '옆면 — 도어와 시창, 오크 패널' },
        { src: A + 'case-oak-corner.jpg', alt: '오크 검사실 앞면. 도어와 시창을 함께 둔 구성.', cap: '정면 — 도어와 시창, 오크 패널' }
      ]
    },
    /* 서울 광진구 화이트 리브 — 선반 두 개 벽 */
    'gwangjin-rib': {
      title: '서울 광진구 · 청력검사실',
      cuts: [
        { src: A + 'case-white-rib-shelf-pair.jpg', alt: '서울 광진구 화이트 리브 부스 내부. 흰 리브 벽과 선반 두 개, 아트보드.', cap: '내부 — 흰 리브 벽과 선반 두 개' },
        { src: A + 'case-gwangjin-rib-shelf.jpg', alt: '화이트 라인타공 벽과 선반을 담은 부스 내부.', cap: '내부 — 화이트 리브 벽과 선반' },
        { src: A + 'case-gwangjin-rib-window.jpg', alt: '창을 낸 벽과 화이트 리브 벽이 만나는 부스 내부.', cap: '창 난 벽 — 리브와 아트보드가 만나는 모서리' },
        { src: A + 'case-shelf-1in.jpg', alt: '화이트 라인타공 벽과 벽걸이 선반을 둔 서울 광진구 청력검사실 내부.', cap: '내부 — 화이트 리브 벽에 선반을 같은 높이로' }
      ]
    },
    /* 서울 영등포구 · 1인 부스 — 화이트 리브와 벽선반 2개 (2026-12-19 미사용 컷 2장 보충) */
    'yeongdeungpo-1in': {
      title: '서울 영등포구 · 1인 부스',
      cuts: [
        { src: A + 'case-shelf-1in.jpg', alt: '화이트 라인타공 벽 한 면과 벽걸이 선반을 둔 1인 부스 내부.', cap: '내부 — 화이트 리브와 작은 선반 두 개' },
        { src: A + 'case-interior-slat-shelves.jpg', alt: '같은 1인 부스 내부를 다른 각도에서 본 모습. 화이트 라인타공 벽과 선반 두 개, 콘센트.', cap: '다른 각도 — 선반과 세로 2구 콘센트' },
        { src: A + 'case-interior-slat-cob.jpg', alt: '화이트 라인타공 벽과 아트보드가 만나는 1인 부스 내부. 매립등 두 구.', cap: '내부 — 리브 벽과 매립등' }
      ]
    },
    /* 인천 남동 → 서울 금천 이전 설치 — 3컷 (2026-12-19 외관 컷 1장 보충) */
    'move-namdong-geumcheon': {
      title: '인천 남동 → 서울 금천',
      cuts: [
        { src: A + 'case-move-12.jpg', alt: '인천 남동에서 철거해 서울 금천에 다시 세운 부스. 열린 도어 너머 책상과 창.', cap: '재설치 — 열린 도어 너머 작업 공간' },
        { src: A + 'case-move-13.jpg', alt: '같은 부스 내부. 책상과 모니터, 창.', cap: '내부 — 책상과 모니터, 기존 창 위치 그대로' },
        { src: A + 'case-move-8.jpg', alt: '사무실에 나란히 다시 세운 블랙 외관 방음부스 두 실. 문 두 짝이 모두 열려 내부 책상과 모니터가 보인다.', cap: '외관 — 두 문을 모두 연 모습' }
      ]
    },
    /* 서울 구로 → 부천 이전 설치 — 2컷 */
    'move-guro-bucheon': {
      title: '서울 구로 → 부천 · 사무실 재설치',
      cuts: [
        { src: A + 'case-move-27.jpg', alt: '서울 구로에서 옮겨 부천 사무실에 다시 세운 흰 부스. 유리 파티션 옆.', cap: '재설치 — 사무실 유리 파티션 옆에 다시 세운 부스' },
        { src: A + 'case-move-28.jpg', alt: '같은 부스의 글라스 도어. 문 너머로 조명 켜진 내부.', cap: '글라스 도어 — 문 너머까지 그대로 살린 마감' }
      ]
    },
    /* 구리 — 베이지 아트보드 코너 2컷 추가 (2026-12-09) */
    'guri-beige': {
      title: '구리 · 베이지 아트보드 코너',
      cuts: [
        { src: A + 'case-beige-rib-corner.jpg', alt: '베이지 아트보드와 우드 라인타공이 만나는 코너. 원형등과 매립등, 2구 콘센트.', cap: '코너 — 베이지 아트보드와 우드 리브가 만나는 모서리' },
        { src: A + 'case-guri-rib-detail.jpg', alt: '부스 내부. 우드 라인타공 벽과 베이지 아트보드, 매립등 두 구.', cap: '내부 — 리브 벽과 아트보드, 매립등 두 구' },
        { src: A + 'case-guri-rib-window.jpg', alt: '창을 낸 벽과 우드 리브 벽이 만나는 부스 내부 모서리.', cap: '창 난 벽 — 같은 톤으로 맞춘 모서리' }
      ]
    },
    /* 인천 연수구 — 쿨그레이 패널 */
    'yeonsu-coolgrey': {
      title: '인천 연수구 · 쿨그레이 패널',
      cuts: [
        { src: A + 'case-coolgrey-rib-corner.jpg', alt: '쿨그레이 아트보드와 우드 라인타공이 만나는 부스 내부. 정사각 매립등과 밝은 마루.', cap: '코너 — 쿨그레이 아트보드와 우드 리브' },
        { src: A + 'case-yeonsu-window-door.jpg', alt: '창과 유리 도어를 한 컷에 담은 부스 내부. 우드 리브 벽과 화이트 패널.', cap: '창과 도어 — 두 면을 한 컷에' },
        { src: A + 'case-yeonsu-corner-detail.jpg', alt: '우드 리브 벽과 쿨그레이 패널이 만나는 모서리. 매립등 두 구.', cap: '내부 — 리브 벽과 아트보드 마감' }
      ]
    },
    /* 경기 안양 동안 — 창 두 개 · 문 두 개 (외관 컷 추가 2026-12-09, 두 면 창 컷 보충 2026-12-19) */
    'anyang-window': {
      title: '경기 안양 동안 · 창 두 개, 문 두 개',
      cuts: [
        { src: A + 'case-anyang-doors.jpg', alt: '경기 안양 동안 검사실 내부. 창 두 개와 문 두 개, 흰 라인타공 벽과 선반, 밝은 마루.', cap: '두 문이 각각 다른 쪽으로 열리는 구조입니다' },
        { src: A + 'case-anyang-exterior.jpg', alt: '검사실 바깥에서 본 정면. 백색 알판 패널 가운데 검사시창과 아래 우드 걸레받이.', cap: '외관 정면 — 바깥 마감이 걸레받이까지 이어집니다' },
        { src: A + 'case-anyang-window-rib.jpg', alt: '검사시창 옆 화이트 라인타공 벽과 선반을 담은 청력검사실 내부.', cap: '내부 — 검사시창 옆 리브 벽과 선반' },
        { src: A + 'case-anyang-window-side.jpg', alt: '청력검사실 내부를 옆에서 본 모습. 창과 선반, 라인타공 벽.', cap: '다른 각도 — 창과 선반' },
        { src: A + 'case-rib-double-window.jpg', alt: '두 면에 창을 낸 청력검사실 내부. 화이트 라인타공 벽과 선반, 창밖으로 도시가 보인다.', cap: '두 면 창 — 화이트 리브와 선반' }
      ]
    },
    /* 남가좌동 — 피아노 스튜디오 */
    'namgajwa-piano': {
      title: '남가좌동 · 피아노 스튜디오',
      cuts: [
        { src: A + 'case-piano-upright-room.jpg', alt: '업라이트 피아노 정면과 세로 라인타공 벽, 매립등.', cap: '피아노 정면 — 리브 벽과 매립등' },
        { src: A + 'case-namgajwa-room-wide.jpg', alt: '창 두 개와 업라이트 피아노를 함께 담은 부스 내부.', cap: '넓게 — 창 두 개와 피아노' },
        { src: A + 'case-namgajwa-piano-window.jpg', alt: '창가 쪽에서 본 부스 내부. 피아노와 창, 리브 벽.', cap: '창가 쪽 — 피아노와 창' }
      ]
    },
    /* 남양주 — 상담실 */
    'namyangju-consult': {
      title: '남양주 · 검사실 내부',
      cuts: [
        { src: A + 'case-consult-room.jpg', alt: '청력검사실 내부. 검사시창과 유리 도어를 낸 안쪽, 도어 너머로 복도가 보인다.', cap: '검사시창과 유리 도어 — 복도가 그대로 보입니다' },
        { src: A + 'case-namyangju-window-door.jpg', alt: '검사시창과 도어를 한 컷에 담은 청력검사실 내부.', cap: '내부 — 시창과 도어를 한 컷에' },
        { src: A + 'case-namyangju-rib-corner.jpg', alt: '화이트 라인타공 벽과 아트보드가 만나는 청력검사실 모서리.', cap: '코너 — 리브 벽과 아트보드' },
        { src: A + 'case-namyangju-window-view.jpg', alt: '검사실 내부. 화이트 라인타공 벽과 검사시창, 창밖 거리.', cap: '창가 — 시창 밖으로 보이는 거리' },
        { src: A + 'case-namyangju-rib-wall.jpg', alt: '검사실 내부. 화이트 라인타공 벽과 베이지 아트보드가 만나는 모서리.', cap: '내부 — 화이트 라인타공 벽과 아트보드' }
      ]
    },
    /* 남양주 · 검사실 외관 — 통창 앞 + 독립형 2컷 (2026-12-19 독립형 컷 보충) */
    'namyangju-clinic': {
      title: '남양주 · 검사실',
      cuts: [
        { src: A + 'case-white-glass-door.jpg', alt: '화이트 패널 청력검사실 외관. 유리 도어와 검사시창, 뒤로 통창과 도시 전경.', cap: '외관 — 유리 도어와 검사시창' },
        { src: A + 'case-white-freestanding.jpg', alt: '빈 사무실 한가운데 세운 화이트 청력검사실 독립형. 유리 도어와 검사시창.', cap: '독립형 — 방 한가운데 세운 구성' },
        { src: A + 'case-namyangju-wide.jpg', alt: '큰 통창 옆에 세운 화이트 검사실 전경. 도어와 검사시창, 사무실 바닥.', cap: '전체 — 큰 창가에 세운 검사실' },
        { src: A + 'case-namyangju-corner.jpg', alt: '통창 앞 검사실을 가까이에서 본 모습. 유리 도어와 검사시창.', cap: '가까이 — 유리 도어와 검사시창' }
      ]
    },
    /* 인천 검단 — 피아노방 */
    'geomdan-piano': {
      title: '인천 검단 · 피아노방',
      cuts: [
        { src: A + 'case-piano-upright.jpg', alt: '업라이트 피아노 뒤로 세로 라인타공 벽과 베이지 아트보드로 마감한 피아노방 내부.', cap: '피아노 — 리브 벽을 등지고' },
        { src: A + 'case-geomdan-piano-wide.jpg', alt: '피아노 옆 책상까지 한 컷에 담은 피아노방 내부.', cap: '넓게 — 피아노와 책상' },
        { src: A + 'case-geomdan-door-view.jpg', alt: '문밖에서 본 피아노방. 서가 너머로 부스 문과 피아노가 보인다.', cap: '문밖에서 — 서가 너머 피아노방' }
      ]
    },
    /* 인천 송도 — 연구실 */
    'songdo-lab': {
      title: '인천 송도 · 연구실',
      cuts: [
        { src: A + 'interior-lab.jpg', alt: '인천 송도 연구실 부스 내부. 라인타공 포인트 벽과 아트보드, 매립 조명.', cap: '내부 — 리브 벽과 회색 패널' },
        { src: A + 'case-songdo-door-rib.jpg', alt: '도어 안쪽에서 본 연구실 부스. 우드 리브 벽과 밝은 마루.', cap: '도어 안쪽 — 리브 벽과 마루' },
        { src: A + 'case-songdo-rib-corner.jpg', alt: '우드 리브 벽과 패널이 만나는 연구실 부스 모서리.', cap: '코너 — 리브와 패널이 만나는 자리' }
      ]
    },
    /* 화성 — 작업실 */
    'hwaseong-workspace': {
      title: '화성 · 작업실',
      cuts: [
        { src: A + 'case-workspace-shelf-desk.jpg', alt: '우드 라인타공 벽에 철제 선반과 나무 상판 책상을 붙인 작업실 내부.', cap: '책상과 선반 — 리브 벽에 붙여 재단' },
        { src: A + 'case-hwaseong-shelf-desk.jpg', alt: '작업실 내부를 다른 각도에서 본 모습. 선반과 나무 상판 책상, 리브 벽.', cap: '다른 각도 — 선반과 상판' },
        { src: A + 'case-hwaseong-door-view.jpg', alt: '문밖에서 본 작업실. 유리 도어 너머로 선반과 책상이 보인다.', cap: '문밖에서 — 작은 방 전체' }
      ]
    },
    /* 경기 시흥 — 우드 리브 부스 (2026-12-09 신규 카드) */
    'siheung-new': {
      title: '경기 시흥 · 우드 리브 부스',
      cuts: [
        { src: A + 'case-siheung-rib-corner.jpg', alt: '우드 라인타공 벽과 화이트 패널이 만나는 부스 내부 코너. 매립등 두 구.', cap: '코너 — 우드 리브와 화이트 패널' },
        { src: A + 'case-siheung-rib-room.jpg', alt: '우드 라인타공 한 면과 화이트 패널 세 면으로 마감한 부스 내부.', cap: '내부 — 리브 벽과 화이트 패널 마감' },
        { src: A + 'case-siheung-door-open.jpg', alt: '흰 시스템도어를 열고 본 부스 내부. 유리 도어와 리브 벽.', cap: '문을 열면 — 흰 외관과 유리 도어' }
      ]
    },
    /* 서울 구로 — 피아노 스튜디오 */
    'guro-piano': {
      title: '서울 구로 · 피아노 스튜디오',
      cuts: [
        { src: A + 'case-guro-piano-room.jpg', alt: '업라이트 피아노와 책상, 우드 라인타공 벽과 창을 담은 부스 내부.', cap: '업라이트 피아노 — 리브 벽과 창' },
        { src: A + 'case-guro-piano-window.jpg', alt: '창가 쪽에서 본 부스 내부. 업라이트 피아노와 책상, 리브 벽.', cap: '창가 쪽 — 피아노와 책상' },
        { src: A + 'case-guro-grand-bench.jpg', alt: '업라이트 피아노 옆 검정 벤치와 창, 우드 라인타공 벽을 담은 부스 내부.', cap: '벤치 쪽 — 피아노 옆 검정 상판과 창' },
        { src: A + 'case-guro-grand-window.jpg', alt: '창가 쪽에서 업라이트 피아노를 정면으로 담은 부스 내부.', cap: '피아노 정면 — 창과 리브 벽, 밝은 마루' }
      ]
    },
    /* 화성 동탄 — 소형 부스 */
    'dongtan-new': {
      title: '화성 동탄 · 소형 부스',
      cuts: [
        { src: A + 'case-dongtan-door-view.jpg', alt: '유리 도어를 열고 본 소형 부스. 우드 리브 벽과 밝은 마루.', cap: '문을 열면 — 리브 벽이 바로 보입니다' },
        { src: A + 'case-dongtan-rib-corner.jpg', alt: '우드 리브 벽과 패널이 만나는 소형 부스 모서리.', cap: '내부 — 리브와 패널 모서리' }
      ]
    },
    /* 서울 중구 다산동 — 우드 리브 */
    'dasan-junggu': {
      title: '서울 중구 다산동 · 우드 리브',
      cuts: [
        { src: A + 'case-dasan-rib-shelf.jpg', alt: '우드 라인타공 벽 한 면과 화이트 톤 패널 세 면으로 마감한 부스 내부. 천장 매립등이 켜져 있다.', cap: '내부 — 리브 벽과 매립등' },
        { src: A + 'case-dasan-rib-room.jpg', alt: '우드 리브 벽과 화이트 패널이 만나는 부스 코너.', cap: '코너 — 리브와 패널' }
      ]
    },
    /* 경기 광주 — 천장 개폐창 */
    'gwangju-ceiling': {
      title: '경기 광주 · 천장 개폐창',
      cuts: [
        { src: A + 'case-gwangju-ceiling-open.jpg', alt: '문을 열고 본 부스 내부. 천장 개폐창이 열려 있고 우드 리브 벽이 보인다.', cap: '천장 창 — 열면 위로 바람이 통합니다' },
        { src: A + 'project-window-open.jpg', alt: '우드 톤 라인타공 천장에 설치한 개폐창이 완전히 열린 모습.', cap: '개폐창 — 활짝 연 상태' },
        { src: A + 'project-window-closed.jpg', alt: '개폐창을 닫은 부스 내부.', cap: '개폐창 — 닫은 상태' },
        { src: A + 'case-gwangju-ceiling-room.jpg', alt: '천장 개폐창이 열린 부스 내부. 우드 리브 벽과 선반.', cap: '내부 — 리브 벽과 천장 창' }
      ]
    },
    /* 서울 동작 상도동 — 창 낸 부스 */
    'sangdo-new': {
      title: '서울 동작 상도동 · 창 낸 부스',
      cuts: [
        { src: A + 'case-sangdo-rib-room.jpg', alt: '우드 리브 벽과 매립등, 밝은 마루로 마감한 부스 내부.', cap: '내부 — 리브 벽과 매립등' },
        { src: A + 'case-sangdo-rib-window.jpg', alt: '창을 낸 벽과 우드 리브 벽을 함께 담은 부스 내부.', cap: '창 난 벽 — 리브와 창틀' }
      ]
    },
    /* 서울 용산 — 유리 도어 부스 */
    'yongsan-new': {
      title: '서울 용산 · 유리 도어 부스',
      cuts: [
        { src: A + 'case-yongsan-glass-room.jpg', alt: '우드 리브 벽과 유리 도어를 낸 빈 부스 내부. 매립등.', cap: '내부 — 리브 벽과 유리 도어' },
        { src: A + 'case-yongsan-rib-corner.jpg', alt: '우드 리브 벽과 화이트 패널이 만나는 부스 코너. 창밖 빛.', cap: '코너 — 리브와 패널' }
      ]
    },
    /* 김포 양촌 — 우드 리브 */
    'gimpo-yangchon': {
      title: '김포 양촌 · 우드 리브',
      cuts: [
        { src: A + 'case-gimpo-rib-room.jpg', alt: '우드 라인타공 벽과 화이트 패널로 마감한 부스 내부. 매립등.', cap: '내부 — 리브 벽과 매립등' },
        { src: A + 'case-gimpo-rib-corner.jpg', alt: '우드 리브 벽과 패널이 만나는 부스 모서리.', cap: '코너 — 리브와 패널' }
      ]
    },
    /* 경기 부천 — 우드 리브 */
    'bucheon-new': {
      title: '경기 부천 · 우드 리브',
      cuts: [
        { src: A + 'case-bucheon-rib-room.jpg', alt: '우드 라인타공 벽과 화이트 패널로 마감한 부스 내부. 창 난 쪽.', cap: '내부 — 리브 벽과 창 난 쪽' },
        { src: A + 'case-bucheon-rib-corner.jpg', alt: '우드 리브 벽과 패널이 만나는 부스 코너.', cap: '코너 — 리브와 패널' }
      ]
    },
    /* 남양주 와부 — 피아노방 */
    'wabu-piano': {
      title: '남양주 와부 · 피아노방',
      cuts: [
        { src: A + 'case-wabu-piano-room.jpg', alt: '업라이트 피아노와 우드 라인타공 벽, 매립등을 담은 피아노방 내부.', cap: '피아노 — 리브 벽과 매립등' },
        { src: A + 'case-wabu-piano-door.jpg', alt: '문밖 복도에서 본 피아노방. 열린 문 너머로 피아노가 보인다.', cap: '문밖에서 — 복도 너머 피아노방' }
      ]
    },
    /* 서울 강남 → 성남 분당 — 유리 도어 (추가 컷) */
    'move-gangnam-bundang': {
      title: '서울 강남 → 성남 분당',
      cuts: [
        { src: A + 'case-move-26.jpg', alt: '유리 도어를 열고 본 부스 내부. 라인타공 벽과 트랙 조명, 밝은 마루.', cap: '유리 도어를 열고 — 안쪽까지' },
        { src: A + 'case-move-bundang-interior.jpg', alt: '다시 세운 부스 내부. 리브 벽과 매립등, 마루.', cap: '내부 — 리브 벽과 트랙 조명' },
        { src: A + 'case-move-bundang-window.jpg', alt: '창을 낸 벽과 트랙 조명을 담은 부스 내부.', cap: '창 난 벽 — 리브와 창' }
      ]
    },
    /* 서울 마포 → 김포 — 우드 라인타공 (추가 컷) */
    'move-mapo-gimpo': {
      title: '서울 마포 → 김포',
      cuts: [
        { src: A + 'case-move-24.jpg', alt: '이전 설치를 마친 부스 내부. 창가 쪽 우드 라인타공 벽과 트랙 조명, 밝은 마루.', cap: '내부 — 창가 리브 벽과 트랙 조명' },
        { src: A + 'case-move-gimpo-window.jpg', alt: '창을 낸 벽을 마주한 부스 내부. 우드 리브 벽과 창.', cap: '창 난 벽 — 같은 자리로 다시 맞춘 창' },
        { src: A + 'case-move-gimpo-rib.jpg', alt: '우드 리브 벽이 만나는 부스 코너와 매립등.', cap: '코너 — 리브 벽 마감' }
      ]
    },
    /* 서울 강남 — 기존 부스 이전 (2026-12-09 신규 카드) */
    'move-gangnam-new': {
      title: '서울 강남 · 기존 부스 이전',
      cuts: [
        { src: A + 'case-gangnam-move-room.jpg', alt: '창가 자리에 다시 세운 흰 부스. 시창이 난 도어와 도시 뷰.', cap: '재설치 — 창가에 다시 세운 부스' },
        { src: A + 'case-gangnam-move-window.jpg', alt: '흰 부스의 도어와 시창을 옆에서 본 모습. 복도까지 보인다.', cap: '도어와 시창 — 옮겨 온 그대로' },
        { src: A + 'case-gangnam-move-interior.jpg', alt: '문을 열고 본 부스 내부. 화이트 패널과 매립등.', cap: '내부 — 문을 열면 보이는 마감' }
      ]
    },
    /* 서울 성북구 — 블랙 아트보드 + 화이트 세로 리브 (2026-12-14 신규) */
    'seongbuk-panel': {
      title: '서울 성북구 · 블랙 패널',
      cuts: [
        { src: A + 'case-seongbuk-panel-room.jpg', alt: '서울 성북구 부스 내부. 검정 아트보드 세 면과 천장, 흰 세로 리브 벽에 검정 선반 두 개.', cap: '내부 — 검정 아트보드 세 면과 흰 세로 리브, 검정 선반 두 개' },
        { src: A + 'case-seongbuk-door-view.jpg', alt: '문을 열고 본 같은 부스. 흰 세로 리브 벽과 검정 선반, 안쪽 검정 벽과 매립등.', cap: '문을 열면 — 흰 리브와 검정 벽이 바로 보입니다' }
      ]
    },
    /* 전남 광양 — 우드 라인타공 + 유리 도어 (2026-12-14 신규) */
    'gwangyang-rib': {
      title: '전남 광양 · 우드 리브',
      cuts: [
        { src: A + 'case-gwangyang-rib-room.jpg', alt: '전남 광양 부스 내부. 우드 라인타공 한 면과 크림 톤 아트보드 세 면, 밝은 마루.', cap: '내부 — 우드 라인타공 한 면과 크림 아트보드' },
        { src: A + 'case-gwangyang-glass-door.jpg', alt: '우드 라인타공 벽과 유리 도어를 함께 담은 같은 부스 내부.', cap: '유리 도어 — 우드 톤 문틀까지 같은 결' },
        { src: A + 'case-gwangyang-door-outside.jpg', alt: '문밖에서 문을 열고 본 부스 내부. 우드 라인타공 벽과 밝은 마루.', cap: '문밖에서 — 열린 문 너머로 우드 톤' }
      ]
    },
    /* 전북 정읍 — 화이트 세로 리브 (2026-12-14 신규) */
    'jeongeup-rib': {
      title: '전북 정읍 · 화이트 리브',
      cuts: [
        { src: A + 'case-jeongeup-rib-room.jpg', alt: '전북 정읍 부스 내부. 흰 세로 리브 한 면과 화이트 아트보드 세 면, 천장 원형등.', cap: '내부 — 흰 세로 리브 한 면과 화이트 패널' },
        { src: A + 'case-jeongeup-panel-corner.jpg', alt: '같은 부스 내부를 문 쪽에서 본 모습. 흰 리브 벽과 화이트 패널이 만나는 모서리.', cap: '코너 — 리브 벽과 패널이 만나는 자리' },
        { src: A + 'case-jeongeup-door-view.jpg', alt: '문을 열고 본 같은 부스. 흰 리브 벽과 화이트 패널, 밝은 마루.', cap: '문을 열면 — 흰 톤으로 정리된 내부' }
      ]
    },

    /* 서울 연남동 · 오크 라인타공 (2026-12-14 추가) */
    'yeonnam-oak': {
      title: '서울 연남동 · 오크 라인타공',
      cuts: [
        { src: A + 'case-yeonnam-door.jpg', alt: '서울 연남동 부스 앞. 글라스 도어를 열어 오크 라인타공 내부가 보인다.', cap: '외관 — 글라스 도어를 열면 오크 리브 벽이 바로 보입니다' },
        { src: A + 'case-yeonnam-rib.jpg', alt: '서울 연남동 부스 내부. 오크 라인타공 한 면과 아이보리 아트보드 세 면, 매립등과 밝은 마루.', cap: '내부 — 오크 라인타공 한 면과 아이보리 패널' }
      ]
    },
    /* 서울 은평 연신내 · 화이트 리브 (2026-12-14 추가) */
    'yeonsinnae-rib': {
      title: '서울 은평 연신내 · 화이트 리브',
      cuts: [
        { src: A + 'case-yeonsinnae-rib.jpg', alt: '서울 은평 연신내 부스 내부. 화이트 라인타공 한 면과 아이보리 아트보드 세 면, 매립등과 밝은 마루.', cap: '내부 — 화이트 리브 한 면과 아이보리 패널 세 면' }
      ]
    },
    /* 경기 동두천 · 라운지 부스 (2026-12-14 추가) */
    'dongducheon-lounge': {
      title: '경기 동두천 · 라운지 부스',
      cuts: [
        { src: A + 'case-dongducheon-door.jpg', alt: '경기 동두천 라운지에 세운 부스 외관. 글라스 도어 너머로 우드 톤 내부가 보인다.', cap: '외관 — 글라스 도어 너머 우드 톤 내부' },
        { src: A + 'case-dongducheon-rib.jpg', alt: '경기 동두천 부스 내부. 우드 라인타공 벽과 베이지 아트보드, 매립등.', cap: '내부 — 우드 라인타공과 베이지 패널' },
        { src: A + 'case-dongducheon-room.jpg', alt: '경기 동두천 부스 내부를 다른 각도에서 본 모습. 리브 벽과 매립등, 밝은 마루.', cap: '내부 — 리브 벽이 만나는 모서리' }
      ]
    },
    /* 충남 서산 · 사무실 부스 (2026-12-14 추가) */
    'seosan-office': {
      title: '충남 서산 · 사무실 부스',
      cuts: [
        { src: A + 'case-seosan-interior.jpg', alt: '충남 서산 사무실 부스 내부. 화이트 라인타공 벽과 선반 두 개, 매립등.', cap: '내부 — 화이트 리브와 선반 두 개' }
      ]
    },
    /* 천안 · 블랙 스터디룸 (2026-12-14 추가) — 조용한청년들 이전설치(해체·이전) 현장 (2026-12-19 정정) */
    'cheonan-black-study': {
      title: '천안 · 블랙 스터디룸 (이전설치 · 조용한청년들)',
      cuts: [
        { src: A + 'case-cheonan-black-room.jpg', alt: '천안 스터디룸 부스 내부. 조용한청년들 이전설치 현장으로 검정 아트보드 벽과 창, 트랙 조명 두 구.', cap: '이전설치 · 조용한청년들 — 내부 블랙 아트보드와 창, 트랙 조명' },
        { src: A + 'case-cheonan-black-window.jpg', alt: '천안 스터디룸 부스 내부를 창 쪽에서 본 모습. 조용한청년들 이전설치 현장, 검정 벽과 우드 포인트.', cap: '이전설치 · 조용한청년들 — 창 쪽 블랙 벽과 우드 포인트' },
        { src: A + 'case-cheonan-black-corner.jpg', alt: '천안 스터디룸 부스 내부 모서리. 조용한청년들 이전설치 현장으로 검정 아트보드와 우드 라인타공 포인트.', cap: '이전설치 · 조용한청년들 — 코너 블랙 벽과 리브 포인트' }
      ]
    },
    /* 인천 연수구 · 화이트 도어 (2026-12-14 추가) */
    'yeonsu-white': {
      title: '인천 연수구 · 화이트 도어',
      cuts: [
        { src: A + 'case-yeonsu-white-door.jpg', alt: '인천 연수구 부스 외관. 흰 패널과 글라스 도어, 옆면 창.', cap: '외관 — 글라스 도어와 옆 창' },
        { src: A + 'case-yeonsu-white-rib.jpg', alt: '인천 연수구 부스 내부. 우드 라인타공 벽과 아이보리 패널, 밝은 마루.', cap: '내부 — 우드 리브와 아이보리 패널' },
        { src: A + 'case-yeonsu-white-room.jpg', alt: '인천 연수구 부스 내부를 다른 각도에서 본 모습. 우드 라인타공과 아이보리 패널, 매립등.', cap: '내부 — 리브 벽과 매립등' }
      ]
    },
    /* 화성 · 화이트 도어 (2026-12-14 추가) */
    'hwaseong-white': {
      title: '화성 · 화이트 도어',
      cuts: [
        { src: A + 'case-hwaseong-white-door.jpg', alt: '화성 부스 문을 열고 본 안쪽. 흰 도어와 우드 라인타공 내부.', cap: '문을 열면 — 우드 톤 내부' }
      ]
    },
    /* 경기 광주 · 우드 리브 (2026-12-14 추가) */
    'gwangju-rib': {
      title: '경기 광주 · 우드 리브',
      cuts: [
        { src: A + 'case-gwangju-rib-room.jpg', alt: '경기 광주 부스 내부. 우드 라인타공 한 면과 아이보리 패널, 천장 매립등.', cap: '내부 — 우드 리브 한 면과 아이보리 패널' },
        { src: A + 'case-gwangju-rib-door.jpg', alt: '경기 광주 부스 내부를 문 쪽에서 본 모습. 리브 벽과 복도가 보인다.', cap: '문 쪽 — 리브 벽과 복도' }
      ]
    },
    /* 청주 · 보청기센터 청력검사실 (2026-12-21 분류 정정 — Drive 2026-05-07 현장, 신규 설치 청력검사실) */
    'cheongju-clinic': {
      title: '청주 · 보청기센터 청력검사실',
      cuts: [
        { src: A + 'case-oak-office-booth.jpg', alt: '보청기센터 청력검사실로 쓴 오크 마감 방음부스 외관. 가운데 시창에 블라인드를 달았다.', cap: '외관 — 오크 마감과 검사시창' },
        { src: A + 'case-oak-window-front.jpg', alt: '오크 아트보드로 마감한 검사실 외관. 가운데 검사시창에 블라인드를 달았다.', cap: '시창 — 가운데 창과 블라인드' },
        { src: A + 'case-cheongju-move-booth.jpg', alt: '청주 보청기센터 청력검사실 정면. 시창과 글라스 도어.', cap: '정면 — 문을 닫은 모습' },
        { src: A + 'case-cheongju-move-door.jpg', alt: '청주 보청기센터 청력검사실 문을 연 모습. 프레임과 개구부, 화이트 패널 내부.', cap: '문을 열면 — 프레임과 개구부' },
        { src: A + 'case-cheongju-move-interior.jpg', alt: '청주 보청기센터 청력검사실 내부. 화이트 라인타공 벽과 선반.', cap: '내부 — 화이트 라인타공과 선반' }
      ]
    },
    /* 서울 마포 · 오피스 부스 이전 (2026-12-14 추가) */
    'mapo-office-move': {
      title: '서울 마포 · 오피스 부스 이전',
      cuts: [
        { src: A + 'case-mapo-office-pair.jpg', alt: '서울 마포 오피스에 다시 세운 부스 두 대. 나란히 놓인 글라스 도어.', cap: '재설치 — 두 대를 나란히' },
        { src: A + 'case-mapo-office-window.jpg', alt: '서울 마포 오피스 창가에 다시 세운 부스. 도어 너머 책상과 도시 뷰.', cap: '외관 — 창가 쪽 부스' },
        { src: A + 'case-mapo-office-desk.jpg', alt: '서울 마포 오피스 부스 문을 열면 책상과 사무 공간이 보인다.', cap: '문을 열면 — 책상과 사무 공간' }
      ]
    },
    /* 경기 시흥 · 기존 부스 이전 (2026-12-14 추가) */
    'siheung-move': {
      title: '경기 시흥 · 기존 부스 이전',
      cuts: [
        { src: A + 'case-siheung-pink-booth.jpg', alt: '경기 시흥에 다시 세운 기존 부스. 블랙 프레임과 코랄 톤 패널.', cap: '재설치 — 기존 부스를 그대로 옮겨 세웠습니다' },
        { src: A + 'case-siheung-pink-interior.jpg', alt: '경기 시흥 부스 내부. 헤링본 마루와 블랙 트림, 패널 벽.', cap: '내부 — 헤링본 마루와 패널' }
      ]
    },
    /* 인천 부평 · 이전 설치 (2026-12-14 추가) */
    'bupyeong-move': {
      title: '인천 부평 · 이전 설치',
      cuts: [
        { src: A + 'case-bupyeong-move-view.jpg', alt: '인천 부평 창가에 다시 세운 부스. 도어 너머로 도시 뷰가 보인다.', cap: '재설치 — 창가 자리에 다시 세운 부스' }
      ]
    },
    /* 서울 강남 · 로비 부스 이전 (2026-12-14 추가) */
    'gangnam-lobby-move': {
      title: '서울 강남 · 로비 부스 이전',
      cuts: [
        { src: A + 'case-gangnam-lobby.jpg', alt: '서울 강남 로비에 다시 세운 부스. 블랙 패널과 우드 톤 내부, 유리 출입문 옆.', cap: '재설치 — 로비 유리문 옆 자리' }
      ]
    },
    /* 인천 · 이전 설치 (2026-12-14 추가) */
    'incheon-move': {
      title: '인천 · 이전 설치',
      cuts: [
        { src: A + 'case-incheon-move-booth.jpg', alt: '인천 사무실에 다시 세운 흰 부스. 도어를 열면 우드 톤 내부가 보인다.', cap: '재설치 — 도어를 열면 우드 톤 내부' },
        { src: A + 'case-incheon-move-rib.jpg', alt: '인천 부스 내부. 우드 라인타공 벽과 아이보리 패널, 트랙 조명.', cap: '내부 — 우드 리브와 트랙 조명' }
      ]
    },
    /* 경기 용인 · 이전 설치 (2026-12-14 추가) */
    'yongin-move': {
      title: '경기 용인 · 이전 설치',
      cuts: [
        { src: A + 'case-yongin-move-booth.jpg', alt: '경기 용인에 다시 세운 흰 부스. 창 난 도어와 매립 조명.', cap: '재설치 — 창 난 도어와 흰 패널' }
      ]
    },
    /* 전주 · 기존 부스 이전 (2026-12-14 추가) */
    'jeonju-move': {
      title: '전주 · 기존 부스 이전',
      cuts: [
        { src: A + 'case-jeonju-move-booth.jpg', alt: '전주 복도에 다시 세운 기존 부스. 시창이 난 도어와 체커 마루.', cap: '재설치 — 기존 부스 그대로' },
        { src: A + 'case-jeonju-move-interior.jpg', alt: '전주 부스 내부. 우드 라인타공 벽과 트랙 조명, 밝은 마루.', cap: '내부 — 리브 벽과 트랙 조명' }
      ]
    },
    /* 경기 수원 · 이전 설치 (2026-12-14 추가) */
    'suwon-move': {
      title: '경기 수원 · 이전 설치',
      cuts: [
        { src: A + 'case-suwon-move-door.jpg', alt: '경기 수원에 다시 세운 흰 부스. 도어와 화이트 패널.', cap: '재설치 — 도어와 화이트 패널' }
      ]
    },
    /* 고양 일산 · 이전 설치 (2026-12-14 추가) */
    'ilsan-move': {
      title: '고양 일산 · 이전 설치',
      cuts: [
        { src: A + 'case-ilsan-move-booth.jpg', alt: '고양 일산에 다시 세운 흰 부스. 글라스 도어와 흰 패널.', cap: '재설치 — 글라스 도어 부스' }
      ]
    },
    /* 서울 성북 · 유리 도어 부스 이전 (2026-12-30 추가) */
    'seongbuk-glass': {
      title: '서울 성북 · 유리 도어 부스 이전',
      cuts: [
        { src: A + 'case-seongbuk-glass-exterior.jpg', alt: '서울 성북 · 유리 도어 부스 이전 — 외관 — 문을 활짝 연 유리 도어', cap: '외관 — 문을 활짝 연 유리 도어' },
        { src: A + 'case-seongbuk-glass-interior.jpg', alt: '서울 성북 · 유리 도어 부스 이전 — 내부 — 흡음 마감 벽과 매립등', cap: '내부 — 흡음 마감 벽과 매립등' },
        { src: A + 'case-seongbuk-glass-desk.jpg', alt: '서울 성북 · 유리 도어 부스 이전 — 책상 — 벽면 콘센트와 선반 책상', cap: '책상 — 벽면 콘센트와 선반 책상' },
        { src: A + 'case-seongbuk-glass-ceiling.jpg', alt: '서울 성북 · 유리 도어 부스 이전 — 천장 — 매립등과 천장 패널', cap: '천장 — 매립등과 천장 패널' }
      ]
    },
    /* 서울 강남 → 역삼 · 사무실 부스 이전 (2026-12-30 추가) */
    'yeoksam-move': {
      title: '서울 강남 → 역삼 · 사무실 부스 이전',
      cuts: [
        { src: A + 'case-yeoksam-move-exterior.jpg', alt: '서울 강남 → 역삼 · 사무실 부스 이전 — 외관 — 새 자리에 세운 화이트 부스', cap: '외관 — 새 자리에 세운 화이트 부스' },
        { src: A + 'case-yeoksam-move-interior.jpg', alt: '서울 강남 → 역삼 · 사무실 부스 이전 — 내부 — 문을 연 자리에서 본 흡음 마감 벽', cap: '내부 — 문을 연 자리에서 본 흡음 마감 벽' },
        { src: A + 'case-yeoksam-move-assembly.jpg', alt: '서울 강남 → 역삼 · 사무실 부스 이전 — 조립 — 새 자리에서 프레임 조립', cap: '조립 — 새 자리에서 프레임을 세우는 중' },
        { src: A + 'case-yeoksam-move-before.jpg', alt: '서울 강남 → 역삼 · 사무실 부스 이전 — 이전 전 — 원래 사무실의 부스', cap: '이전 전 — 원래 사무실의 부스' }
      ]
    }
  };

  function ready(fn) {
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', fn);
    else fn();
  }

  ready(function () {
    var gallery = document.getElementById('gallery');
    if (!gallery) return;

    var shots = Array.prototype.slice.call(gallery.querySelectorAll('.shot'));
    if (!shots.length) return;

    var SVG = {
      close: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M18 6 6 18"/><path d="M6 6l12 12"/></svg>',
      prev: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 5l-7 7 7 7"/></svg>',
      next: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 5l7 7-7 7"/></svg>',
      stack: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 8h11a5 5 0 0 1 0 10H9"/></svg>'
    };

    var modal = document.createElement('div');
    modal.className = 'cg-modal';
    modal.setAttribute('role', 'dialog');
    modal.setAttribute('aria-modal', 'true');
    modal.setAttribute('aria-label', '시공사례 사진 크게 보기');
    modal.innerHTML =
      '<div class="cg-shell">' +
        '<div class="cg-top">' +
          '<span class="cg-kicker">Site Gallery</span>' +
          '<h2 class="cg-title" id="cgTitle"></h2>' +
          '<span class="cg-count" id="cgCount"></span>' +
          '<button type="button" class="cg-close" id="cgClose" aria-label="닫기">' + SVG.close + '</button>' +
        '</div>' +
        '<div class="cg-stage" id="cgStage">' +
          '<div class="cg-track" id="cgTrack"></div>' +
          '<button type="button" class="cg-arrow prev" id="cgPrev" aria-label="이전 사진">' + SVG.prev + '</button>' +
          '<button type="button" class="cg-arrow next" id="cgNext" aria-label="다음 사진">' + SVG.next + '</button>' +
        '</div>' +
        '<div class="cg-bottom">' +
          '<p class="cg-caption" id="cgCap"></p>' +
          '<div class="cg-dots" id="cgDots" role="tablist" aria-label="사진 선택"></div>' +
          '<span class="cg-hint">좌우로 넘겨 보세요</span>' +
        '</div>' +
        '<div class="cg-cta" id="cgCta">' +
          '<div class="cg-cta-t"><b>이 현장, 내 공간에 맞춰 만들면?</b><span>같은 톤·마감으로 내 방 치수에 맞춘 기본 정가를 바로 확인해 보세요.</span></div>' +
          '<div class="cg-cta-b">' +
            '<a class="cg-cta-a solid" id="cgQuote" href="quote.html?from=portfolio-modal">견적 신청 <span aria-hidden="true">→</span></a>' +
            '<a class="cg-cta-a line" id="cg3d" href="configurator.html?from=portfolio-modal">3D로 조합해 보기</a>' +
          '</div>' +
        '</div>' +
      '</div>';
    document.body.appendChild(modal);

    var elTitle = modal.querySelector('#cgTitle');
    var elCount = modal.querySelector('#cgCount');
    var elTrack = modal.querySelector('#cgTrack');
    var elStage = modal.querySelector('#cgStage');
    var elPrev = modal.querySelector('#cgPrev');
    var elNext = modal.querySelector('#cgNext');
    var elDots = modal.querySelector('#cgDots');
    var elCap = modal.querySelector('#cgCap');
    var elClose = modal.querySelector('#cgClose');

    var cuts = [];
    var idx = 0;
    var lastFocus = null;

    /* 현장별 여러 컷이 묶인 카드만 이 갤러리가 맡는다.
       data-case 가 없는 카드는 기존 라이트박스(#lbox)가 그대로 열어 전체 사진을 넘겨 봅니다. */
    shots.forEach(function (shot) {
      var img = shot.querySelector('img');
      if (!img) return;
      var caseId = shot.getAttribute('data-case');
      var data = caseId && CASES[caseId];
      if (!data) return;
      shot.setAttribute('role', 'button');
      shot.setAttribute('tabindex', '0');
      shot.setAttribute('aria-label', ((shot.querySelector('figcaption b') || {}).textContent || '시공사례') + ' 사진 크게 보기');
      /* 이 카드는 이 갤러리가 맡는다 — index-beta 의 라이트박스(#lbox)가 같이 열려
         X 를 두 번 눌러야 닫히던 문제 방지 (2026-12-09) */
      shot.setAttribute('data-cg', '1');

      var count = data.cuts.length;
      if (count > 1) {
        var badge = document.createElement('span');
        badge.className = 'cg-badge';
        badge.textContent = '사진 ' + count;
        var ph = shot.querySelector('.ph');
        if (ph) ph.appendChild(badge);
      }

      function open() {
        cuts = data.cuts.slice();
        idx = Math.max(0, Math.min(cuts.length - 1, parseInt(shot.getAttribute('data-cut') || '0', 10) || 0));
        elTitle.textContent = data.title;
        renderDots();
        go(idx, true);
        openModal();
        preloadAll();
      }

      shot.addEventListener('click', function (e) { e.preventDefault(); open(); });
      shot.addEventListener('keydown', function (e) {
        if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(); }
      });
    });

    function renderDots() {
      elDots.innerHTML = '';
      elDots.style.display = cuts.length > 1 ? '' : 'none';
      if (cuts.length < 2) return;
      cuts.forEach(function (c, i) {
        var b = document.createElement('button');
        b.type = 'button';
        b.className = 'cg-dot';
        b.setAttribute('role', 'tab');
        b.setAttribute('aria-label', (i + 1) + '번째 사진');
        b.addEventListener('click', function () { go(i); });
        elDots.appendChild(b);
      });
    }

    /* 이 현장의 컷을 미리 받아 두어 넘길 때 빈 화면이 뜨지 않게 */
    function preloadAll() {
      cuts.forEach(function (c) {
        if (c && c.src) preload(c.src);
      });
    }

    function go(i, silent) {
      if (i < 0) i = 0;
      if (i > cuts.length - 1) i = cuts.length - 1;
      idx = i;
      var cut = cuts[i] || { src: '', alt: '', cap: '' };
      /* 슬라이드는 처음 열 때 만들고, 그 뒤로는 이미지 교체 없이 트랙만 움직인다 */
      if (elTrack.children.length !== cuts.length) {
        elTrack.innerHTML = '';
        cuts.forEach(function (c, n) {
          var d = document.createElement('div');
          d.className = 'cg-slide';
          var im = document.createElement('img');
          im.loading = n > 1 ? 'lazy' : 'eager';
          im.decoding = 'async';
          setPhoto(im, c.src);
          im.alt = c.alt || '';
          d.appendChild(im);
          elTrack.appendChild(d);
        });
      }
      elTrack.style.transform = 'translate3d(' + (-100 * idx) + '%,0,0)';
      var capHTML = '<b>' + (elTitle.textContent || '') + '</b>' + (cut.cap || '');
      if (!silent && modal.classList.contains('is-in') && elCap) {
        elCap.classList.add('is-switching');
        clearTimeout(capTimer);
        capTimer = setTimeout(function () {
          elCap.innerHTML = capHTML;
          elCap.classList.remove('is-switching');
        }, 130);
      } else {
        elCap.innerHTML = capHTML;
        elCap.classList.remove('is-switching');
      }
      elCount.innerHTML = '<b>' + (idx + 1) + '</b> / ' + cuts.length;
      elPrev.disabled = idx === 0;
      elNext.disabled = idx === cuts.length - 1;
      /* 양옆 컷도 미리 받아 둔다 */
      [idx - 1, idx + 1].forEach(function (n) {
        var c = cuts[n];
        if (c && c.src) preload(c.src);
      });
      Array.prototype.forEach.call(elDots.children, function (d, n) {
        d.setAttribute('aria-current', n === idx ? 'true' : 'false');
      });
      if (!silent) {
        var cur = elTrack.children[idx] && elTrack.children[idx].querySelector('img');
        if (cur && !cur.complete) cur.loading = 'eager';
      }
    }

    function openModal() {
      lastFocus = document.activeElement;
      modal.classList.add('is-open');
      document.body.classList.add('cg-locked');
      /* 두 프레임 뒤에 opacity 를 올려야 전환이 걸린다 */
      requestAnimationFrame(function () {
        requestAnimationFrame(function () { modal.classList.add('is-in'); });
      });
      elClose.focus({ preventScroll: true });
    }

    function closeModal() {
      modal.classList.remove('is-in');
      document.body.classList.remove('cg-locked');
      window.setTimeout(function () {
        modal.classList.remove('is-open');
        elTrack.innerHTML = '';
        cuts = [];
      }, 260);
      if (lastFocus && lastFocus.focus) lastFocus.focus({ preventScroll: true });
    }

    elClose.addEventListener('click', closeModal);
    elPrev.addEventListener('click', function () { go(idx - 1); });
    elNext.addEventListener('click', function () { go(idx + 1); });
    /* 사진 바깥(스테이지 여백·상단 바)을 한 번 누르면 닫힘 — 모바일에선 셸이 화면을 꽉 채워도
       사진 밖을 누르면 닫히게 (2026-12-09: X 한 번·바깥 한 번·Esc 한 번이면 모두 닫혀야 함) */
    modal.addEventListener('click', function (e) {
      if (tapMoved) return;   /* 스와이프 끝의 클릭은 닫기로 보지 않습니다 */
      if (e.target.closest('.cg-close, .cg-arrow, .cg-dot, .cg-slide img, .cg-bottom, .cg-cta')) return;
      closeModal();
    });

    document.addEventListener('keydown', function (e) {
      if (!modal.classList.contains('is-open')) return;
      if (e.key === 'Escape') { e.preventDefault(); closeModal(); }
      else if (e.key === 'ArrowLeft') { e.preventDefault(); go(idx - 1); }
      else if (e.key === 'ArrowRight') { e.preventDefault(); go(idx + 1); }
    });

    /* 좌우 스와이프 — 손가락·마우스 드래그 모두 */
    var dragX = null, dragY = null, dragging = false, tapMoved = false, capTimer = null;
    elStage.addEventListener('pointerdown', function (e) {
      if (e.pointerType === 'mouse' && e.button !== 0) return;
      if (cuts.length < 2) return;
      dragX = e.clientX; dragY = e.clientY; dragging = true;
      elStage.classList.add('is-dragging');
    });
    elStage.addEventListener('pointermove', function (e) {
      if (!dragging) return;
      var dx = e.clientX - dragX, dy = e.clientY - dragY;
      if (Math.abs(dy) > Math.abs(dx) && Math.abs(dy) > 24) return;
      /* 첫·마지막 컷에서는 손가락이 덜 따라오게(저항) — 끝이라는 느낌을 줍니다 */
      var atEdge = (idx === 0 && dx > 0) || (idx === cuts.length - 1 && dx < 0);
      var move = atEdge ? dx * 0.32 : dx;
      elTrack.style.transform = 'translate3d(calc(' + (-100 * idx) + '% + ' + move + 'px),0,0)';
    });
    function endDrag(e) {
      if (!dragging) return;
      dragging = false;
      elStage.classList.remove('is-dragging');
      var dx = (e.clientX || 0) - dragX;
      var atEdge = (idx === 0 && dx > 0) || (idx === cuts.length - 1 && dx < 0);
      if (atEdge) {
        go(idx);
      } else if (Math.abs(dx) > 44) {
        if (dx < 0) go(idx + 1); else go(idx - 1);
      } else {
        go(idx);
      }
      /* 스와이프 뒤에 따라오는 클릭은 '바깥 누르기'로 보지 않습니다 */
      tapMoved = Math.abs(dx) > 8;
      window.setTimeout(function () { tapMoved = false; }, 80);
      dragX = dragY = null;
    }
    elStage.addEventListener('pointerup', endDrag);
    elStage.addEventListener('pointercancel', endDrag);
    elStage.addEventListener('pointerleave', endDrag);
  });
})();
