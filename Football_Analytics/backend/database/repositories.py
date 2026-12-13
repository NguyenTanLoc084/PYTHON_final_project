from contextlib import contextmanager
from datetime import date as _date
import sqlite3
import uuid

import pandas as pd

from .db import connect

IMPLEMENTED = True
READABLE_TABLES = {
    "competitions",
    "teams",
    "players",
    "team_players",
    "matches",
    "match_events",
    "team_groups",
    "import_logs",
    "data_sources",
    "event_coverage",
}

# Chỉ 3 bảng này được thêm/sửa/xóa từ giao diện, mỗi bảng chỉ được ghi các cột sau
WRITABLE_COLUMNS = {
    "teams": ("name", "country"),
    "players": ("name", "position", "country"),
    "matches": (
        "competition_id",
        "date",
        "stage",
        "group_name",
        "home_id",
        "away_id",
        "home_score",
        "away_score",
        "home_pen",
        "away_pen",
    ),
}

ID_PREFIX = {"teams": "manual:team:", "players": "manual:player:", "matches": "manual:match:"}
READ_ONLY_PREFIXES = ("SELECT", "WITH", "PRAGMA")
MAX_NAME_LEN = 150

# Hàm hỗ trợ nội bộ
@contextmanager
def _session(path=None, con=None):
    """Dùng lại kết nối người gọi truyền vào, hoặc tự mở kết nối mới."""
    if con is not None:
        yield con
    else:
        with connect(path) as own:
            yield own

def _check_entity(entity: str, allowed) -> str:
    if entity not in allowed:
        raise ValueError(f"Bảng không hợp lệ: {entity}")
    return entity

def _is_missing(value) -> bool:
    if value is None:
        return True
    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):
        return False

def _clean_name(value, label="Tên") -> str:
    text = "" if _is_missing(value) else " ".join(str(value).split())
    if not text:
        raise ValueError(f"{label} không được trống.")
    if len(text) > MAX_NAME_LEN:
        raise ValueError(f"{label} tối đa {MAX_NAME_LEN} ký tự.")
    return text

def _clean_text(value) -> str:
    """Ô tùy chọn (country, position): để trống thì lưu chuỗi rỗng."""
    return "" if _is_missing(value) else " ".join(str(value).split())

def _clean_score(value, label: str) -> int:
    if _is_missing(value) or isinstance(value, bool):
        raise ValueError(f"{label} phải là số nguyên không âm.")
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} phải là số nguyên không âm.") from None
    if not number.is_integer() or number < 0:
        raise ValueError(f"{label} phải là số nguyên không âm.")
    return int(number)

def _clean_optional_score(value, label: str):
    return None if _is_missing(value) else _clean_score(value, label)

def _clean_date(value) -> str:
    if _is_missing(value):
        raise ValueError("Ngày thi đấu không được trống.")
    if hasattr(value, "date") and callable(value.date):  # datetime / pandas.Timestamp
        value = value.date()
    if isinstance(value, _date):
        return value.isoformat()
    text = str(value).strip()[:10]
    try:
        return _date.fromisoformat(text).isoformat()
    except ValueError:
        raise ValueError("Ngày thi đấu phải theo dạng YYYY-MM-DD.") from None

def _new_id(entity: str) -> str:
    return ID_PREFIX[entity] + uuid.uuid4().hex

def _row(con, entity: str, rid: str):
    _check_entity(entity, READABLE_TABLES)
    return con.execute(f"SELECT * FROM {entity} WHERE id=?", (rid,)).fetchone()

def _friendly_integrity(exc: sqlite3.IntegrityError) -> ValueError:
    msg = str(exc)
    if "FOREIGN KEY" in msg:
        return ValueError("Dữ liệu đang được liên kết ở bảng khác hoặc mã liên kết không tồn tại.")
    if "UNIQUE" in msg or "PRIMARY KEY" in msg:
        return ValueError("Bản ghi bị trùng mã hoặc trùng khóa.")
    if "CHECK" in msg:
        return ValueError("Dữ liệu vi phạm ràng buộc kiểm tra của CSDL.")
    if "NOT NULL" in msg:
        return ValueError("Thiếu giá trị bắt buộc.")
    return ValueError(f"Lỗi toàn vẹn dữ liệu: {msg}")

def _execute(con, sql: str, args=()):
    try:
        return con.execute(sql, args)
    except sqlite3.IntegrityError as exc:
        raise _friendly_integrity(exc) from exc

def _ensure_competition(con, comp) -> str:
    if _is_missing(comp) or not str(comp).strip():
        raise ValueError("Thiếu mã giải đấu (competition_id).")
    comp = str(comp).strip()
    if con.execute("SELECT 1 FROM competitions WHERE id=?", (comp,)).fetchone() is None:
        raise ValueError(f"Giải đấu không tồn tại: {comp}")
    return comp

def _team_name_taken(con, name: str, exclude_id=None) -> bool:
    row = con.execute(
        "SELECT 1 FROM teams WHERE lower(name)=lower(?) AND id<>?",
        (name, exclude_id or ""),
    ).fetchone()
    return row is not None

# Truy vấn đọc
def frame(sql: str, args=(), path=None):
    """Chạy một câu truy vấn đọc (SELECT/WITH/PRAGMA) và trả về DataFrame."""
    statement = sql.strip()
    if not statement.upper().startswith(READ_ONLY_PREFIXES):
        raise ValueError("frame() chỉ dùng cho câu truy vấn đọc (SELECT/WITH/PRAGMA).")
    with connect(path) as con:
        return pd.read_sql_query(statement, con, params=tuple(args))

def table(entity: str, path=None):
    """Đọc toàn bộ một bảng nằm trong whitelist."""
    _check_entity(entity, READABLE_TABLES)
    order = "id DESC" if entity == "import_logs" else "rowid"
    return frame(f"SELECT * FROM {entity} ORDER BY {order}", path=path)

def _eligible_sql():
    return """
        SELECT t.* FROM teams t
        WHERE t.source_type = 'manual'
           OR t.id IN (SELECT home_id FROM matches WHERE competition_id = :comp)
           OR t.id IN (SELECT away_id FROM matches WHERE competition_id = :comp)
           OR t.id IN (SELECT team_id FROM team_groups WHERE competition_id = :comp)
           OR t.id IN (SELECT team_id FROM team_players WHERE competition_id = :comp)
    """

def eligible_teams(comp: str, path=None):
    """Đội được phép dùng trong giải `comp`: đội của chính nguồn đó + đội tạo thủ công.

    Đội của nguồn khác (ví dụ đội StatsBomb khi đang chọn giải OpenFootball) bị loại,
    nhờ vậy hai bộ dữ liệu không bị trộn lẫn.
    """
    with connect(path) as con:
        return pd.read_sql_query(_eligible_sql() + " ORDER BY t.name COLLATE NOCASE", con, params={"comp": comp})

def validate_team_scope(comp: str, team_id: str, con) -> None:
    """Ném ValueError nếu đội không thuộc phạm vi giải `comp`."""
    if _is_missing(team_id) or not str(team_id).strip():
        raise ValueError("Thiếu mã đội (team_id).")
    row = con.execute(
        "SELECT 1 FROM (" + _eligible_sql() + ") WHERE id = :team",
        {"comp": comp, "team": str(team_id).strip()},
    ).fetchone()
    if row is None:
        if con.execute("SELECT 1 FROM teams WHERE id=?", (team_id,)).fetchone() is None:
            raise ValueError(f"Đội không tồn tại: {team_id}")
        raise ValueError("Đội này thuộc giải/nguồn dữ liệu khác, không dùng được trong giải đang chọn.")

def validate_membership(data: dict, con) -> tuple:
    """Cầu thủ bắt buộc gắn với một giải và một đội hợp lệ trong giải đó.

    Trả về (competition_id, team_id) đã kiểm tra.
    """
    if _is_missing(data.get("team_id")) or _is_missing(data.get("competition_id")):
        raise ValueError("Cầu thủ cần team_id và competition_id hợp lệ.")
    comp = _ensure_competition(con, data.get("competition_id"))
    team_id = str(data.get("team_id")).strip()
    validate_team_scope(comp, team_id, con)
    return comp, team_id

def list_matches(comp: str, include_manual: bool = False, path=None):
    """Danh sách trận của giải, kèm tên đội nhà/khách. Mặc định bỏ trận thủ công."""
    sql = """
        SELECT m.id, m.competition_id, m.date, m.stage, m.group_name,
               m.home_id, m.away_id, h.name AS home, a.name AS away,
               m.home_score, m.away_score, m.home_pen, m.away_pen, m.source_type
        FROM matches m
        JOIN teams h ON h.id = m.home_id
        JOIN teams a ON a.id = m.away_id
        WHERE m.competition_id = ?
          AND (? = 1 OR m.source_type <> 'manual')
        ORDER BY m.date, m.id
    """
    with connect(path) as con:
        df = pd.read_sql_query(sql, con, params=(comp, 1 if include_manual else 0))
    # Cột luân lưu để kiểu số thực cho phép NaN; giữ kiểu số nguyên cho cột tỷ số
    for col in ("home_score", "away_score"):
        if not df.empty:
            df[col] = df[col].astype(int)
    return df

def roster(comp: str, path=None):
    """Danh sách cầu thủ của giải kèm tên đội."""
    sql = """
        SELECT p.id, p.name, p.position, p.country, p.source_type, p.source_id, p.edited,
               t.name AS team, tp.team_id, tp.competition_id
        FROM team_players tp
        JOIN players p ON p.id = tp.player_id
        JOIN teams t ON t.id = tp.team_id
        WHERE tp.competition_id = ?
        ORDER BY p.name COLLATE NOCASE
    """
    with connect(path) as con:
        return pd.read_sql_query(sql, con, params=(comp,))

# Kiểm tra dữ liệu trận đấu
def _match_values(con, data: dict) -> dict:
    comp = _ensure_competition(con, data.get("competition_id"))
    values = {
        "competition_id": comp,
        "date": _clean_date(data.get("date")),
        "stage": _clean_name(data.get("stage"), "Vòng đấu"),
        "group_name": None if _is_missing(data.get("group_name")) or not str(data.get("group_name")).strip()
        else str(data.get("group_name")).strip(),
        "home_id": None if _is_missing(data.get("home_id")) else str(data.get("home_id")).strip(),
        "away_id": None if _is_missing(data.get("away_id")) else str(data.get("away_id")).strip(),
        "home_score": _clean_score(data.get("home_score"), "Bàn đội nhà"),
        "away_score": _clean_score(data.get("away_score"), "Bàn đội khách"),
        "home_pen": _clean_optional_score(data.get("home_pen"), "Luân lưu đội nhà"),
        "away_pen": _clean_optional_score(data.get("away_pen"), "Luân lưu đội khách"),
    }
    if values["home_id"] == values["away_id"]:
        raise ValueError("Đội nhà phải khác đội khách.")
    validate_team_scope(comp, values["home_id"], con)
    validate_team_scope(comp, values["away_id"], con)

    hp, ap = values["home_pen"], values["away_pen"]
    if (hp is None) != (ap is None):
        raise ValueError("Cần nhập cả hai tỷ số luân lưu.")
    if hp is not None:
        if values["stage"] == "Group Stage":
            raise ValueError("Vòng bảng không có luân lưu.")
        if values["home_score"] != values["away_score"] or hp == ap:
            raise ValueError("Luân lưu chỉ dùng khi hòa và phải có bên thắng.")
    return values

# CREATE
def create(entity: str, data: dict, path=None, record_id=None, con=None) -> str:
    """Thêm bản ghi thủ công vào teams / players / matches. Trả về id mới."""
    _check_entity(entity, WRITABLE_COLUMNS)
    data = dict(data or {})
    rid = str(record_id) if record_id else _new_id(entity)

    with _session(path, con) as c:
        if entity == "teams":
            name = _clean_name(data.get("name"), "Tên đội")
            if _team_name_taken(c, name):
                raise ValueError("Tên đội đã tồn tại.")
            _execute(
                c,
                "INSERT INTO teams (id, name, country, source_type, source_id, edited) VALUES (?, ?, ?, 'manual', NULL, 0)",
                (rid, name, _clean_text(data.get("country"))),
            )

        elif entity == "players":
            name = _clean_name(data.get("name"), "Tên cầu thủ")
            comp, team_id = validate_membership(data, c)
            _execute(
                c,
                "INSERT INTO players (id, name, position, country, source_type, source_id, edited) VALUES (?, ?, ?, ?, 'manual', NULL, 0)",
                (rid, name, _clean_text(data.get("position")), _clean_text(data.get("country"))),
            )
            _execute(
                c,
                "INSERT INTO team_players (competition_id, team_id, player_id) VALUES (?, ?, ?)",
                (comp, team_id, rid),
            )

        else:  # matches
            v = _match_values(c, data)
            cols = WRITABLE_COLUMNS["matches"]
            _execute(
                c,
                f"INSERT INTO matches (id, {', '.join(cols)}, source_type) VALUES (?, {', '.join('?' * len(cols))}, 'manual')",
                (rid, *[v[k] for k in cols]),
            )
    return rid

# UPDATE
def update(entity: str, rid: str, data: dict, path=None, con=None) -> None:
    """Cập nhật bản ghi. Bản ghi nguồn được sửa sẽ đánh dấu edited=1 để ETL không ghi đè."""
    _check_entity(entity, WRITABLE_COLUMNS)
    data = dict(data or {})

    with _session(path, con) as c:
        row = _row(c, entity, rid)
        if row is None:
            raise ValueError("Không tìm thấy bản ghi.")

        if entity == "teams":
            name = _clean_name(data.get("name"), "Tên đội")
            if _team_name_taken(c, name, exclude_id=rid):
                raise ValueError("Tên đội đã tồn tại.")
            _execute(
                c,
                "UPDATE teams SET name=?, country=?, edited=1 WHERE id=?",
                (name, _clean_text(data.get("country")), rid),
            )

        elif entity == "players":
            name = _clean_name(data.get("name"), "Tên cầu thủ")
            comp, team_id = validate_membership(data, c)
            link = c.execute(
                "SELECT team_id FROM team_players WHERE player_id=? AND competition_id=?",
                (rid, comp),
            ).fetchone()
            if row["source_type"] != "manual" and (link is None or link["team_id"] != team_id):
                raise ValueError("Không chuyển đội cầu thủ nguồn; tạo cầu thủ thủ công để thử nghiệm.")
            _execute(
                c,
                "UPDATE players SET name=?, position=?, edited=1 WHERE id=?",
                (name, _clean_text(data.get("position")), rid),
            )
            if "country" in data:
                _execute(c, "UPDATE players SET country=? WHERE id=?", (_clean_text(data.get("country")), rid))
            if link is None:
                _execute(
                    c,
                    "INSERT INTO team_players (competition_id, team_id, player_id) VALUES (?, ?, ?)",
                    (comp, team_id, rid),
                )
            elif link["team_id"] != team_id:
                _execute(
                    c,
                    "UPDATE team_players SET team_id=? WHERE player_id=? AND competition_id=?",
                    (team_id, rid, comp),
                )

        else:  # matches
            if row["source_type"] != "manual":
                raise ValueError("Trận nguồn chỉ đọc; hãy tạo trận thủ công.")
            merged = {k: row[k] for k in WRITABLE_COLUMNS["matches"]}
            merged.update({k: data[k] for k in data if k in WRITABLE_COLUMNS["matches"]})
            v = _match_values(c, merged)
            cols = WRITABLE_COLUMNS["matches"]
            _execute(
                c,
                f"UPDATE matches SET {', '.join(k + '=?' for k in cols)} WHERE id=?",
                (*[v[k] for k in cols], rid),
            )

# DELETE
def delete(entity: str, rid: str, path=None, con=None) -> None:
    """Xóa bản ghi thủ công. Không xóa bản ghi nguồn và bản ghi còn dữ liệu liên kết."""
    _check_entity(entity, WRITABLE_COLUMNS)

    with _session(path, con) as c:
        row = _row(c, entity, rid)
        if row is None:
            raise ValueError("Không tìm thấy bản ghi.")
        if row["source_type"] != "manual":
            raise ValueError("Không xóa bản ghi nguồn; chỉ xóa dữ liệu thủ công.")

        if entity == "teams":
            used = c.execute(
                """SELECT
                       (SELECT COUNT(*) FROM matches WHERE home_id=:id OR away_id=:id)
                     + (SELECT COUNT(*) FROM team_players WHERE team_id=:id)
                     + (SELECT COUNT(*) FROM team_groups WHERE team_id=:id)
                     + (SELECT COUNT(*) FROM match_events WHERE team_id=:id) AS n""",
                {"id": rid},
            ).fetchone()["n"]
            if used:
                raise ValueError("Đội đang có trận đấu hoặc cầu thủ liên kết, không thể xóa.")

        elif entity == "players":
            n_events = c.execute("SELECT COUNT(*) FROM match_events WHERE player_id=?", (rid,)).fetchone()[0]
            if n_events:
                raise ValueError("Cầu thủ đang có sự kiện trong trận (match_events), không thể xóa.")
            _execute(c, "DELETE FROM team_players WHERE player_id=?", (rid,))

        _execute(c, f"DELETE FROM {entity} WHERE id=?", (rid,))


def create_competition(name: str, season: str, path=None) -> str:
    """Tạo giải đấu thủ công mới (ví dụ giải bóng đá sinh viên / CLB) trong SQLite."""
    clean_name = _clean_name(name, "Tên giải đấu")
    clean_season = _clean_name(season, "Mùa giải")
    cid = f"manual:comp:{uuid.uuid4().hex[:8]}"
    with connect(path) as c:
        _execute(
            c,
            "INSERT INTO competitions (id, name, season, source_type, source_id, imported_at) VALUES (?, ?, ?, 'manual', NULL, datetime('now'))",
            (cid, clean_name, clean_season),
        )
    return cid
