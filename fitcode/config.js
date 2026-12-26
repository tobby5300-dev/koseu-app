/*!
 * 메이저핏(MAJORFIT) 공개 웹 설정 파일  —  config.js
 * ------------------------------------------------------------------
 * 이 파일 하나만 고치면 사이트 내용이 바뀝니다. (index.html 수정 불필요)
 * 값이 비어 있으면(기본 상태) 모든 버튼은 실제로 작동하는
 * 무신사·쿠팡 "일반 검색 링크"로 연결됩니다.
 *
 * ▶ 제휴 링크 연결 방법 (쿠팡파트너스 / 무신사 큐레이터)
 *   1) 쿠팡파트너스(partners.coupang.com) 로그인 → 링크 생성 → "짧은 링크 복사"
 *      예) https://link.coupang.com/a/AbCdE
 *   2) 무신사 큐레이터(influencer.musinsa.com) → 상품/샵 링크 복사
 *   3) 아래 links 의 해당 코디 ID 자리에 붙여넣기 → 저장 → 재배포
 *      - 예: "daily-1": { musinsaUrl: "https://...", coupangUrl: "https://link.coupang.com/a/..." }
 *      - 비워 둔 코디/판매처는 자동으로 일반 검색 링크로 열립니다.
 *   4) 제휴 ID(COUPANG_PARTNERS_ID / MUSINSA_CURATOR_ID)나 링크가 하나라도 채워지면
 *      공정위(표시광고법) 대가성 안내 문구가 상·하단에 자동으로 표시됩니다.
 *
 * ▶ 코디 ID 목록
 *   남성: daily-1(주말·카페)  work-1(출근·비즈니스)  date-1(소개팅·모임)  formal-1(하객·격식)
 *   여성: f-daily-1            f-work-1                f-date-1              f-formal-1
 */
window.MAJORFIT_CONFIG = {
  /* ── 1. 첫 화면 기본 입력값 (누구나 쉽게 수정) ───────────────── */
  //  나이·키·몸무게는 모두 빈칸("")으로 두어 예시 placeholder만 보입니다. (특정 스펙 고정 금지)
  //  필요하면 숫자를 넣어 기본값으로 지정할 수 있습니다 — 예: age: 40, height: 175, weight: 70
  defaults: {
    gender: "M",   // "M" 남성 / "F" 여성
    age: "",       // 빈칸 = 선택 입력 (placeholder "예: 32")
    height: "",    // 빈칸 = 필수 입력 (placeholder "예: 175") — cm
    weight: "",    // 빈칸 = 필수 입력 (placeholder "예: 70") — kg
    season: "auto",          // "auto" = 현재 월 기준 자동 선택(12월=겨울) / "spring"·"summer"·"fall"·"winter" 고정
    taste: "minimal"         // "minimal" 미니멀 / "casual" 캐주얼 / "dandy" 댄디
  },

  /* ── 2. 제휴(어필리에이트) 식별자 ─────────────────────────────
   *   · 실제 계정 ID가 확인된 경우에만 채워 주세요. 비워 두면 아무 효과 없습니다.
   *   · 쿠팡파트너스: lptag의 "AF1234567" 형태 / 무신사: 큐레이터 샵 코드
   *   · 파트너 ID만으로는 검색 결과 추적 링크가 자동 생성되지 않으므로,
   *     실제 수익 추적은 아래 links 에 링크를 넣는 방식으로 연결됩니다.
   *     (ID가 채워져 있으면 제휴 활동 중으로 보고 대가성 문구를 표시합니다.) */
  COUPANG_PARTNERS_ID: "",
  MUSINSA_CURATOR_ID: "",

  /* ── 3. 코디별 제휴 링크 슬롯 ─────────────────────────────────
   *   비어 있으면 → 일반 검색 링크 사용 (수익 미발생)
   *   http(s) 주소를 넣으면 → 그 링크로 열림 (rel="sponsored" 자동 적용) */
  links: {
    "daily-1":   { musinsaUrl: "", coupangUrl: "" },
    "work-1":    { musinsaUrl: "", coupangUrl: "" },
    "date-1":    { musinsaUrl: "", coupangUrl: "" },
    "formal-1":  { musinsaUrl: "", coupangUrl: "" },
    "f-daily-1": { musinsaUrl: "", coupangUrl: "" },
    "f-work-1":  { musinsaUrl: "", coupangUrl: "" },
    "f-date-1":  { musinsaUrl: "", coupangUrl: "" },
    "f-formal-1":{ musinsaUrl: "", coupangUrl: "" }
  },

  /* ── 4. 제휴 링크가 없을 때 쓰는 "실제 검색" 주소 ──────────────
   *   {query} 자리에 코디 검색어가 URL 인코딩되어 들어갑니다. */
  searchUrlTemplates: {
    musinsa: "https://www.musinsa.com/search/goods?keyword={query}",
    coupang: "https://www.coupang.com/np/search?q={query}"
  },

  /* ── 5. 공정위 대가성(제휴마케팅) 안내 문구 ───────────────────
   *   mode: "auto"   → 제휴 ID 또는 링크가 하나라도 채워지면 자동 표시 (기본)
   *         "always" → 항상 표시
   *         "never"  → 표시 안 함
   *   top / bottom: 상단·하단 각각 표시 여부 */
  disclosure: {
    mode: "auto",
    top: true,
    bottom: true,
    text: "이 페이지에는 쿠팡파트너스·무신사 큐레이터 등 제휴 마케팅 링크가 포함되어 있으며, 해당 링크를 통해 구매하실 경우 운영자는 일정액의 수수료를 제공받을 수 있습니다. 구매 가격에는 영향이 없습니다."
  }
};
