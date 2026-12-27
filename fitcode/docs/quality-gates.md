# MAJORFIT quality gates

## 목적
상품 데이터 변경과 앱 UI/추천 로직 변경을 배포 전에 자동 점검한다. 검증하지 않은 가격·재고·URL·이미지의 실물 일치 여부를 구조 검사 통과만으로 보증하지 않는다.

## 자동 검사
GitHub Actions workflow: `.github/workflows/majorfit-quality.yml`

1. Python 상품 카탈로그 검사: 3개 JSON의 필수 필드, 타입, 태그, HTTPS URL 형식, ID/URL 중복, 메타데이터 count를 검사한다.
2. 앱 회귀 검사: HTML ID 중복, 2단계 온보딩 입력 위치, 필수 기능 연결, 앱 자산 존재 여부를 확인한다.
3. 인라인 JavaScript 문법 검사: Node.js `--check`로 HTML 내 실행 스크립트를 검사한다.

## 배포 전 수동 승인
- iOS Safari, Android Chrome, 데스크톱 Chrome/Firefox에서 온보딩·뒤로가기·건너뛰기·추천 결과·사진 선택·저장값 삭제를 확인한다.
- PWA 설치/오프라인 fallback 및 Service Worker 캐시 갱신을 확인한다.
- 상품 URL 접속, 판매 페이지 가격, 배송비, 판매 상태, 썸네일과 상품 일치 여부는 별도 표본 또는 전수 검증으로 기록한다.
- 실제 사용자 실측·착용 피드백이 없는 사이즈는 추정값으로만 표시한다. 통계적 정확도나 핏 확률을 임의로 만들지 않는다.
- 외부 API·서버·AI 모델·결제 연결은 비용·약관·개인정보·보안 승인을 받기 전까지 추가하지 않는다.

## PR 완료 조건
자동 품질 게이트 통과, 수동 회귀 테스트 기록, 데이터 검증 한계 고지, PR 리뷰 후에만 main 병합 및 공개 배포한다.
