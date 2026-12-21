-- 코스(Koseu) SQLite / PostgreSQL(Supabase 호환) 데이터베이스 스키마
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL,
  age INTEGER NOT NULL,
  job TEXT,
  area TEXT,
  role TEXT DEFAULT 'user',
  manner_temp REAL DEFAULT 36.5,
  free_invites_left INTEGER DEFAULT 2,
  verified INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS invites (
  id TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  sender_id INTEGER NOT NULL,
  target_id INTEGER NOT NULL,
  area TEXT NOT NULL,
  scheduled_at TEXT NOT NULL,
  message TEXT DEFAULT '',
  stops_json TEXT NOT NULL,
  total_cost INTEGER DEFAULT 0,
  pay_mode TEXT DEFAULT '각자 더치페이',
  escrow_amount INTEGER DEFAULT 10000,
  status TEXT DEFAULT '대기중',
  adjust_note TEXT DEFAULT '',
  created_at TEXT DEFAULT (datetime('now', 'localtime')),
  FOREIGN KEY(sender_id) REFERENCES users(id),
  FOREIGN KEY(target_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS escrow_ledger (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  invite_id TEXT NOT NULL,
  user_id INTEGER NOT NULL,
  entry_type TEXT NOT NULL, -- DEPOSIT | REFUND | COMPENSATE
  amount INTEGER NOT NULL,
  note TEXT DEFAULT '',
  created_at TEXT DEFAULT (datetime('now', 'localtime')),
  FOREIGN KEY(invite_id) REFERENCES invites(id)
);
