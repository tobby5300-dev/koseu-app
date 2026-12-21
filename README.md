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
