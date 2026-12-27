# MAJORFIT quality gates

## 목적
상품 데이터 변경과 앱 UI/추천 로직 변경을 배포 전에 자동 점검한다. 검증하지 않은 가격·재고·URL·이미지의 실물 일치 여부를 구조 검사 통과만으로 보증하지 않는다.

## 자동 검사
GitHub Actions workflow: `.github/workflows/majorfit-quality.yml`

1. Python 상품 카탈로그 검사: 3개 JSON의 필수 필드, 타입, 태그, HTTPS URL 형식, ID/URL 중복, 메타데이터 count를 검사한다.
2. 앱 회귀 검사: HTML ID 중복, 2단계 온보딩 입력 위치, 필수 기능 연결, 앱 자산 존재 여부를 확인한다.
3. 인라인 JavaScript 문법 검사: Node.js `--check`로 HTML 내 실행 스크립트를 검사한다.
4. Playwright Chromium 브라우저 검사: 모바일·데스크톱 뷰포트에서 실제 온보딩, 입력 유지, 건너뛰기, 추천 카드 렌더링을 확인한다.

## 배포 전 수동 승인
- iOS Safari, Android Chrome, 데스크톱 Chrome/Firefox에서 온보딩·뒤로가기·건너뛰기·추천 결과·사진 선택·저장값 삭제를 확인한다.
- PWA 설치/오프라인 fallback 및 Service Worker 캐시 갱신을 확인한다.
- 상품 URL 접속, 판매 페이지 가격, 배송비, 판매 상태, 썸네일과 상품 일치 여부는 별도 표본 또는 전수 검증으로 기록한다.
- 실제 사용자 실측·착용 피드백이 없는 사이즈는 추정값으로만 표시한다. 통계적 정확도나 핏 확률을 임의로 만들지 않는다.
- 외부 API·서버·AI 모델·결제 연결은 비용·약관·개인정보·보안 승인을 받기 전까지 추가하지 않는다.

## PR 완료 조건
자동 품질 게이트 통과, 수동 회귀 테스트 기록, 데이터 검증 한계 고지, PR 리뷰 후에만 main 병합 및 공개 배포한다.


## 카탈로그 계절 태그 정책
- `occ`(상황)는 최소 1개가 필요하다.
- `season`은 빈 배열을 허용한다. 빈 배열은 '올시즌'이 아니라 '계절별 근거가 입력되지 않음'을 뜻하며 경고로만 남긴다.
- 누락된 계절 태그를 임의로 전체 계절로 채우지 않는다. 상품 상세나 명시된 근거가 확보되면 그때 태그를 보정한다.

- 기존 데이터의 `autumn` 및 `spring/autumn` 태그는 앱 로더가 각각 `fall`, `spring+fall`로 정규화하므로 검증기에서는 호환 경고로 허용한다. 다른 미등록 태그는 오류다.


## count 메타데이터 정책
- `products.json`의 `count`는 해당 파일 배열 길이(8,306) 또는 전체 3개 카탈로그 병합 수(12,558)만 허용한다.
- 전체 카탈로그를 검사할 때 두 값 외의 수량은 오류로 처리한다. `products-ably.json`과 `products-temuali.json`은 각 파일 배열 길이와 일치해야 한다.


## 수동 URL 도달성 검사
- workflow `.github/workflows/majorfit-url-audit.yml`을 GitHub Actions에서 수동 실행할 수 있다. 기본은 카탈로그의 고유 HTTPS 상품 URL 및 외부 이미지 URL 전체 검사이며, 저속·호스트별 동시 1개로 제한한다.
- 결과 JSON/CSV는 30일 보관 아티팩트로 제공한다. 403/429는 차단/속도제한, 404/410은 not-found로 구분한다.
- HTTP 응답은 URL 도달성만 의미한다. 가격·재고·판매약관·이미지와 상품의 시각적 일치는 별도 확인이 필요하다. 카탈로그를 자동 수정하지 않는다.


## round58 — 실브라우저 회귀
- Playwright Chromium에서 .portal.hidden이 외부 에디토리얼 CSS의 .portal { display:block!important }에 덮이지 않도록 명시적 우선순위 규칙을 테스트한다.
- 모바일·데스크톱에서 2단계 화면 전환, 이전 단계 입력값 유지, 건너뛰기, 코디 카드 표시, uncaught page error 0건을 확인한다.
- URL 도달성 전수 점검은 별도 수동 workflow로 실행한다. 결과는 artifact로 보관하며, 차단/속도제한은 죽은 링크로 분류하지 않는다.
