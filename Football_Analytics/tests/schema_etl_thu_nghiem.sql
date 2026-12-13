-- SCHEMA THỬ NGHIỆM CHO KIỂM THỬ ETL (Backend 1).
-- KHÔNG phải schema chính thức của nhóm. Schema chính thức do Backend 3 viết trong
-- backend/database/schema.sql. File này chỉ mô tả tối thiểu các bảng/cột mà ETL cần
-- (khớp với BANG_CAN_THIET trong backend/etl/data_loader.py) để chạy test trên database tạm.
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS competitions (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    season TEXT,
    source_type TEXT NOT NULL,
    source_id TEXT,
    imported_at TEXT
);

CREATE TABLE IF NOT EXISTS teams (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    country TEXT DEFAULT '',
    source_type TEXT NOT NULL,
    source_id TEXT,
    edited INTEGER NOT NULL DEFAULT 0 CHECK (edited IN (0, 1))
);

CREATE TABLE IF NOT EXISTS players (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    position TEXT DEFAULT '',
    source_type TEXT NOT NULL,
    source_id TEXT,
    edited INTEGER NOT NULL DEFAULT 0 CHECK (edited IN (0, 1))
);

CREATE TABLE IF NOT EXISTS team_players (
    competition_id TEXT NOT NULL REFERENCES competitions(id),
    team_id TEXT NOT NULL REFERENCES teams(id),
    player_id TEXT NOT NULL REFERENCES players(id),
    UNIQUE (competition_id, player_id)
);

CREATE TABLE IF NOT EXISTS team_groups (
    competition_id TEXT NOT NULL REFERENCES competitions(id),
    team_id TEXT NOT NULL REFERENCES teams(id),
    group_name TEXT NOT NULL,
    UNIQUE (competition_id, team_id)
);

CREATE TABLE IF NOT EXISTS matches (
    id TEXT PRIMARY KEY,
    competition_id TEXT NOT NULL REFERENCES competitions(id),
    date TEXT NOT NULL,
    stage TEXT,
    group_name TEXT,
    home_id TEXT NOT NULL REFERENCES teams(id),
    away_id TEXT NOT NULL REFERENCES teams(id),
    home_score INTEGER NOT NULL CHECK (home_score >= 0),
    away_score INTEGER NOT NULL CHECK (away_score >= 0),
    home_pen INTEGER,
    away_pen INTEGER,
    source_type TEXT NOT NULL,
    CHECK (home_id <> away_id)
);

CREATE TABLE IF NOT EXISTS match_events (
    id TEXT PRIMARY KEY,
    match_id TEXT NOT NULL REFERENCES matches(id),
    team_id TEXT NOT NULL REFERENCES teams(id),
    player_id TEXT REFERENCES players(id),
    type TEXT NOT NULL,
    minute INTEGER,
    period INTEGER,
    outcome TEXT,
    xg REAL,
    own_goal INTEGER NOT NULL DEFAULT 0,
    source_type TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS event_coverage (
    match_id TEXT PRIMARY KEY REFERENCES matches(id),
    events_count INTEGER NOT NULL,
    imported_at TEXT
);

CREATE TABLE IF NOT EXISTS import_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL,
    source TEXT NOT NULL,
    status TEXT NOT NULL,
    rows_count INTEGER NOT NULL DEFAULT 0,
    details TEXT
);

CREATE TABLE IF NOT EXISTS data_sources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    url TEXT NOT NULL UNIQUE,
    downloaded_at TEXT,
    sha256 TEXT NOT NULL,
    cache_path TEXT
);
