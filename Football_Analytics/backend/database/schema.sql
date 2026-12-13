PRAGMA foreign_keys = ON;

-- 1. Giải đấu / bộ dữ liệu (mỗi nguồn là một giải riêng: of:wc:2022, sb:43:106)
CREATE TABLE IF NOT EXISTS competitions (
    id           TEXT PRIMARY KEY,
    name         TEXT NOT NULL CHECK (length(trim(name)) BETWEEN 1 AND 150),
    season       TEXT NOT NULL,
    source_type  TEXT NOT NULL CHECK (source_type IN ('openfootball', 'statsbomb', 'manual')),
    source_id    TEXT,
    imported_at  TEXT
);

-- 2. Đội tuyển
CREATE TABLE IF NOT EXISTS teams (
    id           TEXT PRIMARY KEY,
    name         TEXT NOT NULL CHECK (length(trim(name)) BETWEEN 1 AND 150),
    country      TEXT NOT NULL DEFAULT '',
    source_type  TEXT NOT NULL CHECK (source_type IN ('openfootball', 'statsbomb', 'manual')),
    source_id    TEXT,
    edited       INTEGER NOT NULL DEFAULT 0 CHECK (edited IN (0, 1)),
    UNIQUE (source_type, source_id)
);

-- 3. Cầu thủ
CREATE TABLE IF NOT EXISTS players (
    id           TEXT PRIMARY KEY,
    name         TEXT NOT NULL CHECK (length(trim(name)) BETWEEN 1 AND 150),
    position     TEXT NOT NULL DEFAULT '',
    country      TEXT NOT NULL DEFAULT '',
    source_type  TEXT NOT NULL CHECK (source_type IN ('openfootball', 'statsbomb', 'manual')),
    source_id    TEXT,
    edited       INTEGER NOT NULL DEFAULT 0 CHECK (edited IN (0, 1))
);

-- 4. Cầu thủ thuộc đội nào trong từng giải (mỗi giải, một cầu thủ chỉ thuộc 1 đội)
CREATE TABLE IF NOT EXISTS team_players (
    competition_id TEXT NOT NULL REFERENCES competitions(id) ON DELETE CASCADE,
    team_id        TEXT NOT NULL REFERENCES teams(id),
    player_id      TEXT NOT NULL REFERENCES players(id) ON DELETE CASCADE,
    PRIMARY KEY (competition_id, player_id)
);

-- 5. Trận đấu
CREATE TABLE IF NOT EXISTS matches (
    id             TEXT PRIMARY KEY,
    competition_id TEXT NOT NULL REFERENCES competitions(id) ON DELETE CASCADE,
    -- Dạng YYYY-MM-DD. Phải có IS NOT NULL vì CHECK trả về NULL được SQLite coi là hợp lệ
    date           TEXT NOT NULL CHECK (date(date) IS NOT NULL AND date(date) = date),
    stage          TEXT NOT NULL CHECK (length(trim(stage)) > 0),
    group_name     TEXT,
    home_id        TEXT NOT NULL REFERENCES teams(id),
    away_id        TEXT NOT NULL REFERENCES teams(id),
    home_score     INTEGER NOT NULL CHECK (home_score >= 0),
    away_score     INTEGER NOT NULL CHECK (away_score >= 0),
    home_pen       INTEGER CHECK (home_pen IS NULL OR home_pen >= 0),
    away_pen       INTEGER CHECK (away_pen IS NULL OR away_pen >= 0),
    source_type    TEXT NOT NULL CHECK (source_type IN ('openfootball', 'statsbomb', 'manual')),
    source_id      TEXT,
    CHECK (home_id <> away_id),
    -- Luân lưu: nhập đủ 2 bên, chỉ khi hòa, phải có bên thắng, không có ở vòng bảng
    CHECK (
        (home_pen IS NULL AND away_pen IS NULL)
        OR (home_pen IS NOT NULL AND away_pen IS NOT NULL
            AND home_score = away_score
            AND home_pen <> away_pen
            AND stage <> 'Group Stage')
    ),
    UNIQUE (source_type, source_id)
);

-- 6. Sự kiện trong trận (bàn thắng OpenFootball, cú sút/đường chuyền StatsBomb)
CREATE TABLE IF NOT EXISTS match_events (
    id           TEXT PRIMARY KEY,
    match_id     TEXT NOT NULL REFERENCES matches(id) ON DELETE CASCADE,
    team_id      TEXT NOT NULL REFERENCES teams(id),
    player_id    TEXT REFERENCES players(id),   -- không CASCADE: chặn xóa cầu thủ đang có sự kiện
    type         TEXT NOT NULL,
    minute       INTEGER NOT NULL CHECK (minute >= 0),
    period       INTEGER CHECK (period IS NULL OR period BETWEEN 1 AND 5),
    outcome      TEXT,
    xg           REAL CHECK (xg IS NULL OR (xg >= 0 AND xg <= 1)),
    own_goal     INTEGER NOT NULL DEFAULT 0 CHECK (own_goal IN (0, 1)),
    source_type  TEXT NOT NULL CHECK (source_type IN ('openfootball', 'statsbomb', 'manual')),
    source_id    TEXT,
    UNIQUE (source_type, source_id)
);

-- 7. Đội thuộc bảng đấu nào trong giải
CREATE TABLE IF NOT EXISTS team_groups (
    competition_id TEXT NOT NULL REFERENCES competitions(id) ON DELETE CASCADE,
    team_id        TEXT NOT NULL REFERENCES teams(id),
    group_name     TEXT NOT NULL CHECK (length(trim(group_name)) > 0),
    PRIMARY KEY (competition_id, team_id)
);

-- 8. Nhật ký mỗi lần nhập dữ liệu
CREATE TABLE IF NOT EXISTS import_logs (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at   TEXT NOT NULL,
    finished_at  TEXT,
    source       TEXT NOT NULL,
    status       TEXT NOT NULL CHECK (status IN ('running', 'success', 'failed', 'partial')),
    rows_count   INTEGER NOT NULL DEFAULT 0 CHECK (rows_count >= 0),
    details      TEXT                           -- chuỗi JSON
);

-- 9. Dấu vết nguồn tải về (URL, bản quyền, SHA256, đường dẫn cache)
CREATE TABLE IF NOT EXISTS data_sources (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    url           TEXT NOT NULL UNIQUE,
    license       TEXT,
    downloaded_at TEXT,
    sha256        TEXT,
    cache_path    TEXT
);

-- 10. Trận nào đã có lineup/event chi tiết (StatsBomb)
CREATE TABLE IF NOT EXISTS event_coverage (
    match_id      TEXT PRIMARY KEY REFERENCES matches(id) ON DELETE CASCADE,
    source        TEXT NOT NULL,
    has_lineups   INTEGER NOT NULL DEFAULT 0 CHECK (has_lineups IN (0, 1)),
    has_events    INTEGER NOT NULL DEFAULT 0 CHECK (has_events IN (0, 1)),
    events_count  INTEGER NOT NULL DEFAULT 0 CHECK (events_count >= 0),
    imported_at   TEXT
);

-- Chỉ mục cho các truy vấn hay dùng ở Frontend
CREATE INDEX IF NOT EXISTS idx_matches_comp_date   ON matches(competition_id, date);
CREATE INDEX IF NOT EXISTS idx_matches_home        ON matches(home_id);
CREATE INDEX IF NOT EXISTS idx_matches_away        ON matches(away_id);
CREATE INDEX IF NOT EXISTS idx_matches_stage_group ON matches(competition_id, stage, group_name);
CREATE INDEX IF NOT EXISTS idx_events_match        ON match_events(match_id);
CREATE INDEX IF NOT EXISTS idx_events_player       ON match_events(player_id);
CREATE INDEX IF NOT EXISTS idx_events_team         ON match_events(team_id);
CREATE INDEX IF NOT EXISTS idx_team_players_team   ON team_players(team_id);
CREATE INDEX IF NOT EXISTS idx_team_groups_group   ON team_groups(competition_id, group_name);
CREATE INDEX IF NOT EXISTS idx_teams_name          ON teams(name COLLATE NOCASE);
CREATE INDEX IF NOT EXISTS idx_players_name        ON players(name COLLATE NOCASE);
