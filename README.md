# MAJORFIT Style · Koseu App

## MAJORFIT Style — 무료 퍼스널 스타일 웹앱

**[MAJORFIT 공개 베타 소개](https://tobby5300-dev.github.io/koseu-app/fitcode/beta.html)** · [MAJORFIT Style 바로 체험하기](https://tobby5300-dev.github.io/koseu-app/fitcode/)** · [서비스 사용 가이드](https://tobby5300-dev.github.io/koseu-app/fitcode/guide.html) · [사용자 피드백](https://github.com/tobby5300-dev/koseu-app/issues/new?template=majorfit-feedback.yml)

체형·취향·예산과 이미 가진 옷을 함께 고려해 코디를 찾고, 실제 판매 상품과 브랜드별 사이즈·핏 참고 정보를 연결하는 한국어 웹 서비스입니다.

- 성별·나이·키·몸무게와 예산을 바탕으로 개인별 코디 기준 설정
- 계절과 상황, 취향을 고려한 코디 아이디어
- 실제 상품 후보와 판매처 상세 페이지 연결
- 보유 옷장과 개인별 핏 기록 관리
- 브라우저에서 바로 사용하며 회원가입 없이 시작 가능

**꼭 확인해 주세요:** 추천 사이즈는 참고 정보이며 실제 착용감을 보증하지 않습니다. 상품 가격·재고는 실시간으로 보장되지 않으므로 판매처에서 구매 전에 확인해야 합니다. 일부 AI 착장 기능은 별도 외부 전송 동의가 필요하며 처리 범위와 한계는 서비스 안내에 공개되어 있습니다.

---

# 코스 (Koseu) 풀스택 서버 + 프론트엔드

**FastAPI + SQLite** 백엔드와 프론트엔드를 하나로 묶은 실행 가능한 풀스택 패키지입니다.

## 로컬 실행 방법 (2줄)
```bash
pip install -r requirements.txt
uvicorn server:app --reload --port 8000
```
- **앱 화면**: `http://localhost:8000`
- **API 자동 문서(Swagger)**: `http://localhost:8000/docs`
- **관리자 PIN 기본값**: `1234` (환경변수 `KOSEU_ADMIN_PIN`으로 변경 가능)

## 포함된 API 엔드포인트
- `GET /api/health` — 서버 상태
- `GET /api/profiles` — 추천 프로필 목록
- `GET /api/invites` — 초대장 전체/상태별 조회
- `POST /api/invites` — 새 코스 초대장 발송 (일 2회 무료 자동 차감)
- `POST /api/invites/{id}/respond` — `accept` / `adjust` / `decline` (**거절 시 무료 초대권 자동 +1 복구**, 수락 시 **양쪽 보증금 10,000원 원장 기록**)
- `POST /api/invites/{id}/complete` — 만남 완료 확인 (**양쪽 보증금 100% 환급 + 매너 온도 +0.1℃**)
- `GET /api/admin/summary` — 관리자 KPI (헤더 `X-Admin-Pin: 1234`)
- `POST /api/reset` — 데모 데이터 초기화

## 배포 팁 (GitHub + Render/Railway)
1. 이 폴더 전체를 GitHub 저장소에 올립니다.
2. **Render** 또는 **Railway**에서 해당 저장소를 연결하고 Start Command를 `uvicorn server:app --host 0.0.0.0 --port $PORT`로 설정하면 실제 HTTPS API 서버가 뜬다.
3. 실제 운영 단계에서는 `schema.sql`을 **Supabase (PostgreSQL)**에 올리고 연결 문자열만 교체하면 됩니다.
