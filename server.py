import json
import os
import random
import sqlite3
from contextlib import contextmanager
from typing import List, Optional

from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

DB_PATH = os.environ.get("KOSEU_DB_PATH", "koseu.db")
ADMIN_PIN = os.environ.get("KOSEU_ADMIN_PIN", "1234")
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PUBLIC_DIR = os.path.join(BASE_DIR, "public")
SCHEMA_PATH = os.path.join(BASE_DIR, "schema.sql")

app = FastAPI(title="코스(Koseu) 백엔드 API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@contextmanager
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db(force_reset: bool = False):
    with get_db() as conn:
        if force_reset:
            conn.execute("DROP TABLE IF EXISTS escrow_ledger")
            conn.execute("DROP TABLE IF EXISTS invites")
            conn.execute("DROP TABLE IF EXISTS users")
        with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
            conn.executescript(f.read())

        count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if count == 0:
            seed_users = [
                (100, "이민준", 30, "IT 프로덕트 매니저", "성수동", "sender", 38.7, 2, 1),
                (1, "김서연", 29, "브랜드 디자이너", "성수동", "candidate", 39.1, 2, 1),
                (2, "최하윤", 28, "전시 기획자", "연남동", "candidate", 38.8, 2, 1),
                (3, "정민서", 27, "마케터", "잠실·송파", "candidate", 38.5, 2, 1),
            ]
            conn.executemany(
                "INSERT INTO users (id, name, age, job, area, role, manner_temp, free_invites_left, verified) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                seed_users,
            )
            seed_invites = [
                (
                    "INV-3012",
                    "성수역 → 서울숲 → 조용한 파스타",
                    100,
                    1,
                    "성수·연남",
                    "오늘 14:00",
                    "프로필 보고 분위기가 너무 좋으셔서 좋아하는 라떼와 산책으로 초대장 보냅니다!",
                    json.dumps(["☕ 라떼 카페", "🌳 서울숲 산책", "🍝 파스타"], ensure_ascii=False),
                    45000,
                    "1차 초대자 부담",
                    10000,
                    "수락됨",
                    "",
                ),
                (
                    "INV-3013",
                    "연남 기획 전시 + 디저트 토크",
                    100,
                    2,
                    "홍대·합정",
                    "이번 주 토 15:00",
                    "전시 좋아하신다길래 조용한 갤러리와 디저트 카페로 코스를 짜봤어요.",
                    json.dumps(["🖼️ 기획 전시", "🍰 디저트 카페", "🎵 LP바"], ensure_ascii=False),
                    38000,
                    "각자 더치페이",
                    10000,
                    "대기중",
                    "",
                ),
            ]
            conn.executemany(
                "INSERT INTO invites (id, title, sender_id, target_id, area, scheduled_at, message, stops_json, total_cost, pay_mode, escrow_amount, status, adjust_note) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                seed_invites,
            )
            conn.execute(
                "INSERT INTO escrow_ledger (invite_id, user_id, entry_type, amount, note) VALUES (?, ?, ?, ?, ?)",
                ("INV-3012", 100, "DEPOSIT", 10000, "초대자 매너 보증금 예치"),
            )
            conn.execute(
                "INSERT INTO escrow_ledger (invite_id, user_id, entry_type, amount, note) VALUES (?, ?, ?, ?, ?)",
                ("INV-3012", 1, "DEPOSIT", 10000, "상대방 매너 보증금 예치"),
            )


@app.on_event("startup")
def on_startup():
    init_db()


class CreateInviteRequest(BaseModel):
    sender_id: int = 100
    target_id: int
    title: str = Field(..., min_length=1, max_length=100)
    area: str
    scheduled_at: str
    message: str = ""
    stops: List[str] = Field(default_factory=list)
    total_cost: int = Field(0, ge=0)
    pay_mode: str = "각자 더치페이"


class RespondInviteRequest(BaseModel):
    action: str = Field(..., pattern="^(accept|adjust|decline)$")
    adjust_note: Optional[str] = ""


def format_invite(row):
    d = dict(row)
    d["stops"] = json.loads(d.pop("stops_json") or "[]")
    return d


@app.get("/api/health")
def health():
    return {"ok": True, "service": "koseu-api", "db": DB_PATH}


@app.get("/api/profiles")
def list_profiles():
    with get_db() as conn:
        rows = conn.execute(
            "SELECT id, name, age, job, area, manner_temp, verified, free_invites_left "
            "FROM users WHERE role = 'candidate' ORDER BY id"
        ).fetchall()
    return {"profiles": [dict(r) for r in rows]}


@app.get("/api/users/{user_id}")
def get_user(user_id: int):
    with get_db() as conn:
        row = conn.execute(
            "SELECT id, name, age, job, area, role, manner_temp, verified, free_invites_left "
            "FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="사용자를 찾을 수 없습니다.")
    return dict(row)


@app.get("/api/invites")
def list_invites(status: Optional[str] = Query(None)):
    with get_db() as conn:
        query = (
            "SELECT i.*, s.name AS sender_name, s.age AS sender_age, s.job AS sender_job, "
            "t.name AS target_name, t.age AS target_age, t.job AS target_job "
            "FROM invites i "
            "JOIN users s ON s.id = i.sender_id "
            "JOIN users t ON t.id = i.target_id "
        )
        params = []
        if status and status != "전체":
            query += "WHERE i.status = ? "
            params.append(status)
        query += "ORDER BY i.created_at DESC, i.id DESC"
        rows = conn.execute(query, params).fetchall()
    return {"invites": [format_invite(r) for r in rows]}


@app.post("/api/invites", status_code=201)
def create_invite(payload: CreateInviteRequest):
    with get_db() as conn:
        sender = conn.execute("SELECT * FROM users WHERE id = ?", (payload.sender_id,)).fetchone()
        target = conn.execute("SELECT * FROM users WHERE id = ?", (payload.target_id,)).fetchone()
        if not sender or not target:
            raise HTTPException(status_code=404, detail="초대자 또는 상대방 정보를 찾을 수 없습니다.")

        free_left = int(sender["free_invites_left"])
        invite_id = f"INV-{random.randint(3100, 9999)}"
        conn.execute(
            "INSERT INTO invites (id, title, sender_id, target_id, area, scheduled_at, message, stops_json, total_cost, pay_mode, escrow_amount, status) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                invite_id,
                payload.title.strip(),
                payload.sender_id,
                payload.target_id,
                payload.area,
                payload.scheduled_at,
                payload.message.strip(),
                json.dumps(payload.stops, ensure_ascii=False),
                payload.total_cost,
                payload.pay_mode,
                10000,
                "대기중",
            ),
        )
        if free_left > 0:
            conn.execute(
                "UPDATE users SET free_invites_left = free_invites_left - 1 WHERE id = ?",
                (payload.sender_id,),
            )
        row = conn.execute(
            "SELECT i.*, s.name AS sender_name, s.age AS sender_age, t.name AS target_name, t.age AS target_age "
            "FROM invites i JOIN users s ON s.id = i.sender_id JOIN users t ON t.id = i.target_id WHERE i.id = ?",
            (invite_id,),
        ).fetchone()
    return {"invite": format_invite(row), "charged_paid_ticket": free_left <= 0}


@app.post("/api/invites/{invite_id}/respond")
def respond_invite(invite_id: str, payload: RespondInviteRequest):
    with get_db() as conn:
        inv = conn.execute("SELECT * FROM invites WHERE id = ?", (invite_id,)).fetchone()
        if not inv:
            raise HTTPException(status_code=404, detail="초대장을 찾을 수 없습니다.")

        if payload.action == "accept":
            conn.execute("UPDATE invites SET status = '수락됨' WHERE id = ?", (invite_id,))
            conn.execute(
                "INSERT INTO escrow_ledger (invite_id, user_id, entry_type, amount, note) VALUES (?, ?, 'DEPOSIT', ?, ?)",
                (invite_id, inv["sender_id"], inv["escrow_amount"], "수락 확정 — 초대자 보증금 예치"),
            )
            conn.execute(
                "INSERT INTO escrow_ledger (invite_id, user_id, entry_type, amount, note) VALUES (?, ?, 'DEPOSIT', ?, ?)",
                (invite_id, inv["target_id"], inv["escrow_amount"], "수락 확정 — 상대방 보증금 예치"),
            )
        elif payload.action == "adjust":
            conn.execute(
                "UPDATE invites SET status = '조율요청', adjust_note = ? WHERE id = ?",
                ((payload.adjust_note or "일정 조율 요청").strip(), invite_id),
            )
        elif payload.action == "decline":
            conn.execute("UPDATE invites SET status = '거절' WHERE id = ?", (invite_id,))
            # 거절 시 초대자 무료 초대 횟수 자동 복구 (최대 2회)
            conn.execute(
                "UPDATE users SET free_invites_left = MIN(2, free_invites_left + 1) WHERE id = ?",
                (inv["sender_id"],),
            )

        updated = conn.execute("SELECT * FROM invites WHERE id = ?", (invite_id,)).fetchone()
    return {"invite": format_invite(updated)}


@app.post("/api/invites/{invite_id}/complete")
def complete_date(invite_id: str):
    with get_db() as conn:
        inv = conn.execute("SELECT * FROM invites WHERE id = ?", (invite_id,)).fetchone()
        if not inv:
            raise HTTPException(status_code=404, detail="초대장을 찾을 수 없습니다.")
        if inv["status"] != "수락됨":
            raise HTTPException(status_code=400, detail="수락된 만남만 완료 처리할 수 있습니다.")

        conn.execute("UPDATE invites SET status = '완료' WHERE id = ?", (invite_id,))
        conn.execute(
            "INSERT INTO escrow_ledger (invite_id, user_id, entry_type, amount, note) VALUES (?, ?, 'REFUND', ?, ?)",
            (invite_id, inv["sender_id"], inv["escrow_amount"], "정상 만남 완료 — 100% 환급"),
        )
        conn.execute(
            "INSERT INTO escrow_ledger (invite_id, user_id, entry_type, amount, note) VALUES (?, ?, 'REFUND', ?, ?)",
            (invite_id, inv["target_id"], inv["escrow_amount"], "정상 만남 완료 — 100% 환급"),
        )
        conn.execute("UPDATE users SET manner_temp = ROUND(manner_temp + 0.1, 1) WHERE id IN (?, ?)", (inv["sender_id"], inv["target_id"]))
    return {"ok": True, "invite_id": invite_id, "refund_per_person": inv["escrow_amount"]}


@app.get("/api/admin/summary")
def admin_summary(x_admin_pin: Optional[str] = Header(None)):
    if x_admin_pin != ADMIN_PIN:
        raise HTTPException(status_code=401, detail="관리자 PIN이 올바르지 않습니다.")
    with get_db() as conn:
        total_invites = conn.execute("SELECT COUNT(*) FROM invites").fetchone()[0]
        accepted = conn.execute("SELECT COUNT(*) FROM invites WHERE status IN ('수락됨','완료')").fetchone()[0]
        deposits = conn.execute("SELECT COALESCE(SUM(amount),0) FROM escrow_ledger WHERE entry_type='DEPOSIT'").fetchone()[0]
        refunds = conn.execute("SELECT COALESCE(SUM(amount),0) FROM escrow_ledger WHERE entry_type='REFUND'").fetchone()[0]
        pending = conn.execute("SELECT COUNT(*) FROM invites WHERE status IN ('대기중','조율요청')").fetchone()[0]
    return {
        "total_invites": total_invites,
        "acceptance_rate_pct": round((accepted / total_invites) * 100) if total_invites else 0,
        "escrow_holding_krw": max(0, deposits - refunds),
        "escrow_refunded_krw": refunds,
        "pending_or_adjust": pending,
    }


@app.post("/api/reset")
def reset_demo(x_admin_pin: Optional[str] = Header(None)):
    if x_admin_pin and x_admin_pin != ADMIN_PIN:
        raise HTTPException(status_code=401, detail="관리자 PIN이 올바르지 않습니다.")
    init_db(force_reset=True)
    return {"ok": True, "message": "데모 데이터가 초기화되었습니다."}


if os.path.isdir(PUBLIC_DIR):
    app.mount("/static", StaticFiles(directory=PUBLIC_DIR), name="static")


@app.get("/")
def serve_frontend():
    idx = os.path.join(PUBLIC_DIR, "index.html")
    if os.path.exists(idx):
        return FileResponse(idx)
    return {"message": "코스 API 서버가 실행 중입니다. /docs 에서 API 명세를 확인하세요."}
