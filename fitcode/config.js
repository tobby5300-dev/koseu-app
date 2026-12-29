/*!
 * 메이저핏(MAJORFIT) 공개 웹 설정 파일  —  config.js
 * ------------------------------------------------------------------
 * 이 파일 하나만 고치면 사이트 내용이 바뀝니다. (index.html 수정 불필요)
 * 값이 비어 있으면(기본 상태) 모든 구매 버튼은 수수료가 없는
 * "일반 검색 링크"로 연결되며, 사이트에는 "일반 검색 링크"라고 정직하게 표시됩니다.
 *
 * ▶ 제휴 링크 연결 방법 (쿠팡파트너스 / 무신사 큐레이터 / 네이버 · 테무 · 알리)
 *   1) 각 플랫폼 제휴 프로그램에서 링크를 만듭니다.
 *      예) 쿠팡파트너스 → https://link.coupang.com/a/AbCdE
 *   2) 아래 links 의 해당 코디 ID · 플랫폼 자리에 붙여넣습니다.
 *      예: "daily-1": { "musinsaUrl": "https://...", "coupangUrl": "https://link.coupang.com/a/..." }
 *      비워 둔 코디/플랫폼은 자동으로 일반 검색 링크로 열립니다.
 *   3) links 에 해당 플랫폼 링크가 하나라도 채워지거나, platforms[플랫폼].affiliateId 가
 *      채워진 플랫폼에 한해서만 "이 링크로 구매하면 수수료를 받을 수 있습니다" 문구가
 *      버튼 가까이에 표시됩니다. 비어 있는 플랫폼은 "일반 검색 링크"로 표시됩니다.
 *
 * ▶ 코디 ID 목록
 *   남성: daily-1(주말·카페)  work-1(출근·비즈니스)  date-1(소개팅·모임)  formal-1(하객·격식)
 *   여성: f-daily-1            f-work-1                f-date-1              f-formal-1
 */
window.MAJORFIT_CONFIG = {
  /* ── 1. 첫 화면 기본 입력값 (누구나 쉽게 수정) ───────────────── */
  //  나이·키·몸무게는 모두 빈칸("")으로 두어 예시 placeholder만 보입니다. (특정 스펙 고정 금지)
  defaults: {
    gender: "M",   // "M" 남성 / "F" 여성
    age: "",       // 입력 전 빈칸 상태 — 첫 단계 필수 입력(0~99세), placeholder "예: 32"
    height: "",    // 빈칸 = 필수 입력 (placeholder "예: 175") — cm
    weight: "",    // 빈칸 = 필수 입력 (placeholder "예: 70") — kg
    season: "auto",          // "auto" = 현재 월 기준 자동 선택(12월=겨울) / "spring"·"summer"·"fall"·"winter" 고정
    taste: "minimal",        // "minimal" 미니멀 / "casual" 캐주얼 / "dandy" 댄디
    budgetTier: "basic"      // 예산 등급 기본값: low(알뜰) / basic(기본 7~15만) / solid(든든 15~30만) / premium(프리미엄 30만+)
  },

  /* ── 2. 플랫폼별 설정 ─────────────────────────────────────────
   *   affiliateId : 제휴 프로그램 가입·승인이 확인된 경우에만 채워 주세요. 비워 두면 아무 효과 없습니다.
   *   searchTemplate : 제휴 링크가 없을 때 연결되는 일반 검색 주소 ({query} 자리에 키워드 삽입) */
  platforms: {
    musinsa:  { name: "무신사",  affiliateId: "", searchTemplate: "https://www.musinsa.com/search/goods?keyword={query}" },
    naver:    { name: "네이버",  affiliateId: "", searchTemplate: "https://search.shopping.naver.com/search/all?query={query}" },
    coupang:  { name: "쿠팡",    affiliateId: "", searchTemplate: "https://www.coupang.com/np/search?q={query}&channel=user&component=&eventCategory=SRP" },
    temu:     { name: "테무",    affiliateId: "", searchTemplate: "https://www.temu.com/search_result.html?search_key={query}" },
    ali:      { name: "알리",    affiliateId: "", searchTemplate: "https://ko.aliexpress.com/wholesale?SearchText={query}" },
    official: { name: "공식몰",  affiliateId: "", searchTemplate: "https://search.naver.com/search.naver?query={query}" }
  },

  /* (이전 버전 호환용) 제휴 식별자 — 비어 있으면 아무 효과 없습니다. */
  COUPANG_PARTNERS_ID: "",
  MUSINSA_CURATOR_ID: "",

  /* ── 3. 코디별 · 플랫폼별 제휴 링크 슬롯 ───────────────────────
   *   비어 있으면 → 일반 검색 링크 사용 (수수료 없음 · 화면에 "일반 검색 링크" 표시)
   *   http(s) 주소를 넣으면 → 그 링크로 열림 (rel="sponsored" 자동 적용 + 수수료 안내 표시) */
  links: {
    "daily-1":    { musinsaUrl: "", naverUrl: "", coupangUrl: "", temuUrl: "", aliUrl: "", officialUrl: "" },
    "work-1":     { musinsaUrl: "", naverUrl: "", coupangUrl: "", temuUrl: "", aliUrl: "", officialUrl: "" },
    "date-1":     { musinsaUrl: "", naverUrl: "", coupangUrl: "", temuUrl: "", aliUrl: "", officialUrl: "" },
    "formal-1":   { musinsaUrl: "", naverUrl: "", coupangUrl: "", temuUrl: "", aliUrl: "", officialUrl: "" },
    "f-daily-1":  { musinsaUrl: "", naverUrl: "", coupangUrl: "", temuUrl: "", aliUrl: "", officialUrl: "" },
    "f-work-1":   { musinsaUrl: "", naverUrl: "", coupangUrl: "", temuUrl: "", aliUrl: "", officialUrl: "" },
    "f-date-1":   { musinsaUrl: "", naverUrl: "", coupangUrl: "", temuUrl: "", aliUrl: "", officialUrl: "" },
    "f-formal-1": { musinsaUrl: "", naverUrl: "", coupangUrl: "", temuUrl: "", aliUrl: "", officialUrl: "" }
  },

  /* ── 4. 일반 검색 주소 템플릿 (제휴 링크가 없을 때) ─────────── */
  searchUrlTemplates: {
    musinsa: "https://www.musinsa.com/search/goods?keyword={query}",
    naver: "https://search.shopping.naver.com/search/all?query={query}",
    coupang: "https://www.coupang.com/np/search?q={query}&channel=user&component=&eventCategory=SRP",
    temu: "https://www.temu.com/search_result.html?search_key={query}",
    ali: "https://ko.aliexpress.com/wholesale?SearchText={query}",
    official: "https://search.naver.com/search.naver?query={query}"
  },

  /* ── 5. 제휴(대가성) 안내 문구 ───────────────────────────────
   *   실제 제휴 링크가 연결된 플랫폼의 버튼 가까이에만 자동 표시됩니다.
   *   제휴 링크가 없는 플랫폼은 "일반 검색 링크"라고 표시합니다.
   *   mode: "auto"(기본) / "always" / "never" */
  disclosure: {
    mode: "auto",
    affiliateText: "이 링크로 구매하면 수수료를 받을 수 있습니다",
    normalText: "일반 검색 링크"
  }
};
