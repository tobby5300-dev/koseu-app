# 핏코드 FITCODE — 공개 웹앱 (PWA)

나이·키·몸무게를 입력하면 체형·BMI를 분석해 **계절(봄·여름·가을·겨울)** 과 **취향(미니멀·캐주얼·댄디)** 에 맞춘 코디 4가지(주말·카페 / 출근·비즈니스 / 소개팅·모임 / 하객·격식)와 상의·하의·기장 사이즈를 추천하는 무료 정적 웹앱입니다.

- 현재 공개 주소(임시): **https://tobby5300-dev.github.io/koseu-app/fitcode/**
- GitHub: `tobby5300-dev/koseu-app` → `fitcode/` 폴더

> ⚠️ **수익화 상태**: `config.js`의 제휴 ID·링크가 모두 비어 있어 **아직 제휴 수익화는 연결되지 않았습니다.** 지금은 무신사·쿠팡의 일반 검색 링크로만 연결됩니다. (아래 2번 참고)

## 파일 구성

| 파일 | 설명 |
| --- | --- |
| `index.html` | 앱 본체 (HTML + CSS + JS) |
| `config.js` | **설정 파일** — 기본값, 제휴 ID/링크 슬롯, 공정위 문구 |
| `manifest.json` | PWA 매니페스트 (홈 화면 설치용) |
| `sw.js` | Service Worker (오프라인 캐시) |
| `icon-192.png` `icon-512.png` `icon-maskable-512.png` | PWA 앱 아이콘 |
| `apple-touch-icon.png` `favicon.svg` `favicon-32.png` | iOS 홈 화면 아이콘·파비콘 |
| `og-image.png` | SNS 공유 이미지 (1200×630) |
| `assets/look-{m,f}-{daily,work,date,formal}.webp/.jpg` | AI 생성 **참고 룩북** 이미지 (720×960, webp 우선·jpg 대체) |
| `assets/look-*.png` | 위 이미지 원본(864×1152) — 배포 폴더에는 webp/jpg만 올림 |
| `robots.txt` `sitemap.xml` | 검색엔진용 |
| `README.md` | 이 문서 |

## 1. 기본값 (모두 빈칸)

`config.js`의 `defaults`는 **나이·키·몸무게가 모두 빈칸(`""`)** 입니다. 화면에는 placeholder(`예: 32`, `예: 175`, `예: 70`)만 보입니다.

- 키·몸무게를 비운 채 [매칭하기]를 누르면 “키와 몸무게를 입력해 주세요” 안내만 뜨고 결과를 만들지 않습니다.
- 나이는 선택 입력 — 비워 두면 키·몸무게 기준으로만 추천하고, 입력하면 20대~50대+ 연령대별 톤이 더해집니다.
- 계절은 현재 월 기준 자동 선택(12월=겨울)이고, 칩을 누르면 그 계절로 고정됩니다.
- 특정 기본값을 원하면 `defaults`에 숫자를 넣으세요 (예: `height: 175, weight: 70`).

## 2. 제휴 링크 연결 (현재 비어 있음 — 사용자가 채워야 할 값)

| 채울 곳 (`config.js`) | 무엇을 넣나 | 비고 |
| --- | --- | --- |
| `COUPANG_PARTNERS_ID` | 쿠팡파트너스 파트너 ID (예: `AF1234567`) | 채우면 “제휴 활동 중”으로 보고 대가성 문구 자동 표시 |
| `MUSINSA_CURATOR_ID` | 무신사 큐레이터 샵/계정 코드 | 동일 |
| `links["daily-1"].coupangUrl` 등 8개 코디별 슬롯 | 쿠팡파트너스에서 만든 `https://link.coupang.com/a/...` 링크 | 비어 있으면 일반 검색 링크 |
| `links["daily-1"].musinsaUrl` 등 | 무신사 큐레이터 상품/샵 링크 | 비어 있으면 일반 검색 링크 |
| `disclosure.mode` | `auto`(기본) / `always` / `never` | 제휴 ID·링크가 하나라도 채워지면 자동 표시 |

- **파트너 ID만으로는 검색 결과 추적 링크가 자동 생성되지 않습니다.** 실제 수익 추적은 코디별 링크 슬롯에 파트너스 링크를 넣는 방식으로 연결됩니다.
- GA4 등 통계 ID도 **아직 연결되지 않았습니다.**

## 3. 기능 요약

- **계절 칩**: 봄/여름/가을/겨울 — 계절별 아우터·상의·하의·신발·소재·검색 키워드 변경 (여름은 반팔·아우터 없음, 대체 SVG도 반팔)
- **취향 칩**: 미니멀/캐주얼/댄디 — 컬러 팔레트·추천 문구·검색 키워드에 반영
- **참고 룩북**: AI 생성 이미지 8장을 코디 카드 상단에 표시. 사진 위에 **`참고 룩북`** 배지 + alt + 푸터 안내로 실제 스펙 사진과 구분
- **실제 스펙 착장 보기**: 진단 카드와 모든 코디 카드에 `{나이대} · {키}cm · {몸무게}kg · {성별} · {계절}` 스펙이 박힌 링크 3종
  - 무신사 검색 · 네이버 이미지 · 구글 이미지 (나이가 비면 나이대 생략)
  - 1차 `30대 190cm 85kg 남성 겨울 코디` → 2차 `190cm 85kg 남성 겨울 코디` 자동 전환. 3차 `190cm 남성 코디` 확장 여지 있음.
- **핏 가이드 탭**: 사이즈·기장 가이드 + 접이식 **내 옷장 체크**(기본템 6개 → “지금 사야 할 핵심 1벌” 1줄 + 검색 링크)
- **룩북 이미지 저장 (PNG)**: 1080×1350 요약 이미지 (스펙·사이즈·컬러·추천 코디·참고 룩북 사진)
- **PWA**: manifest + Service Worker + 아이콘. 홈 화면에 추가하면 앱처럼 실행(오프라인 캐시)
- **제휴 안내**: 제휴 ID·링크가 채워지면 공정위 대가성 문구가 상·하단에 자동 표시 (지금은 숨김)

## 4. 배포 방법

### 지금 배포된 곳 (임시)
`tobby5300-dev/koseu-app` 저장소의 `fitcode/` 폴더 → GitHub Pages
→ https://tobby5300-dev.github.io/koseu-app/fitcode/

### 전용 저장소 `fitcode-web`으로 옮기기 (권장 — 주소가 깔끔해짐)
1. github.com → New repository → 이름 `fitcode-web` → Public → Create.
2. 이 폴더의 파일들(`index.html`, `config.js`, `manifest.json`, `sw.js`, 아이콘, `assets/*.webp`, `assets/*.jpg`, …)을 업로드하고 Commit.
3. Settings → Pages → Source: `Deploy from a branch` / `main` / `/ (root)` → Save.
4. **주소 바꿀 곳**: `index.html`의 `canonical`·`og:url`·`og:image`·`twitter:image`, `sitemap.xml`, `robots.txt`의 URL을 새 주소로 교체.
5. 1~2분 뒤 https://tobby5300-dev.github.io/fitcode-web/ 접속 확인.

### 수정 후 다시 올리기
```bash
git add fitcode/ && git commit -m "fitcode update" && git push
```
GitHub Pages가 1분 안에 자동 재빌드합니다. (Service Worker 캐시 이름도 `sw.js`의 `CACHE`를 올려 주면 즉시 갱신됩니다.)
