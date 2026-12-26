# 핏코드 FITCODE — 공개 웹앱

나이·키·몸무게만 입력하면 체형·BMI를 분석해 상황별 코디 4가지와 상의·하의·기장 사이즈를 추천하는 무료 정적 웹앱입니다.

## 파일 구성

| 파일 | 설명 |
| --- | --- |
| `index.html` | 앱 본체 (HTML + CSS + JS, 외부 의존은 무료 CDN 폰트뿐) |
| `config.js` | **설정 파일** — 기본 입력값, 제휴 ID, 코디별 제휴 링크 슬롯, 공정위 문구 |
| `og-image.png` | SNS 공유 미리보기 이미지 (1200×630) |
| `favicon.svg` | 사이트 아이콘 |
| `robots.txt` / `sitemap.xml` | 검색엔진용 |
| `README.md` | 이 문서 |

## 1. 기본값 바꾸기

`config.js` 맨 위 `defaults`만 고치면 됩니다.

```js
defaults: {
  gender: "M",   // "M" 남성 / "F" 여성
  age: "",       // 기본은 비움(선택 입력). 숫자를 넣으면 그 값이 기본값이 됨 — 예: 40
  height: 190,
  weight: 85
}
```

> 나이는 비워 두면 "선택" 입력칸으로 표시되고, 키·몸무게만으로 핏·사이즈를 계산합니다.
> 나이를 입력하면 20대~50대+ 연령대별 톤 추천이 더해집니다.

## 2. 제휴 링크(쿠팡파트너스·무신사 큐레이터) 연결하기

지금은 아무 ID도 채워져 있지 않아서, 코디 카드의 **무신사 찾기 / 쿠팡 찾기** 버튼은 실제 검색 결과 페이지로 열립니다.

1. **쿠팡파트너스** (partners.coupang.com) 로그인 → 상품/키워드 검색 → `링크 생성` → **짧은 링크 복사** (`https://link.coupang.com/a/...`) → 아래 `links[코디ID].coupangUrl`에 붙여넣기.
2. **무신사 큐레이터** (influencer.musinsa.com) → 승인 후 상품·큐레이션 샵 링크 복사 → `links[코디ID].musinsaUrl`에 붙여넣기.
3. `COUPANG_PARTNERS_ID`(예: `AF1234567`)와 `MUSINSA_CURATOR_ID`에도 본인 ID를 적어 두면 "제휴 활동 중"으로 인식됩니다.
4. 저장 → 다시 배포(아래 3번).

```js
links: {
  "daily-1": { musinsaUrl: "https://...", coupangUrl: "https://link.coupang.com/a/..." },
  ...
}
```

- 값이 **비어 있으면** → 일반 검색 링크 (`https://www.musinsa.com/search/goods?keyword=...`, `https://www.coupang.com/np/search?q=...`)
- 값이 **http(s) 주소면** → 그 링크로 열리고 자동으로 `rel="sponsored noopener noreferrer"`가 붙습니다.

### 대가성(공정위) 안내 문구

`config.js`의 `disclosure`에서 조절합니다.

- `mode: "auto"` (기본) — 제휴 ID나 코디별 링크가 **하나라도 채워지면** 상단·하단에 자동 표시, 비어 있으면 숨김
- `mode: "always"` — 항상 표시 / `mode: "never"` — 숨김
- `top` / `bottom` — 상단·하단 각각 표시 여부
- `text` — 문구 직접 수정

## 3. 배포

정적 파일 5개뿐이라 어디에나 무료로 올릴 수 있습니다.

### 방법 A — 전용 GitHub 저장소 `fitcode-web` (권장, 주소가 깔끔해짐)

1. github.com 에서 New repository → 이름 `fitcode-web` → **Public** → Create.
2. 이 폴더의 파일 5개(`index.html`, `config.js`, `og-image.png`, `favicon.svg`, `robots.txt`, `sitemap.xml`)를 `Add file → Upload files`로 올리고 Commit.
3. Settings → Pages → Source: `Deploy from a branch` → Branch `main` / `/ (root)` → Save.
4. 1~2분 뒤 **https://tobby5300-dev.github.io/fitcode-web/** 로 접속.
5. `index.html`의 `canonical` / `og:url` / `og:image` / `sitemap.xml` / `robots.txt` 주소를 새 주소로 바꿔 주세요(현재는 임시 주소 `https://tobby5300-dev.github.io/koseu-app/fitcode/` 기준).

### 방법 B — Render Static Site (기존 Render 계정, 무료)

New → Static Site → 위 저장소 연결 → Build Command 비움, Publish Directory `.` → Create.

### 방법 C — 지금 올라가 있는 임시 주소

현재는 기존 공개 저장소 `tobby5300-dev/koseu-app`의 `fitcode/` 폴더로 배포되어 있습니다.
→ https://tobby5300-dev.github.io/koseu-app/fitcode/

## 4. 수정 후 다시 올리기

```bash
git add fitcode/            # 또는 fitcode-web 저장소 루트
git commit -m "fitcode config update"
git push
```

GitHub Pages가 1분 안에 자동 재빌드합니다.
