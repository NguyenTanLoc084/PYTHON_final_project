from contextlib import contextmanager
from pathlib import Path
import os
import sqlite3

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DB = ROOT / "backend" / "database" / "football.db"
SCHEMA_FILE = Path(__file__).with_name("schema.sql")

EXPECTED_TABLES = (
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
)

def db_path() -> Path:
    """Trả về đường dẫn file CSDL đang dùng (ưu tiên biến môi trường FOOTBALL_DB)."""
    return Path(os.getenv("FOOTBALL_DB", str(DEFAULT_DB)))


@contextmanager
def connect(path=None):
    """Mở kết nối SQLite trong một transaction.
    - Luôn bật PRAGMA foreign_keys=ON (SQLite mặc định tắt khóa ngoại).
    - Thoát khối `with` bình thường thì commit; gặp lỗi thì rollback rồi ném lỗi tiếp.
    - Dòng trả về là sqlite3.Row nên truy cập được theo tên cột: row["name"].
    """
    target = Path(path or db_path())
    target.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(target, timeout=30)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()

def init_db(path=None):
    """Tạo các bảng và chỉ mục theo schema.sql. Gọi lại nhiều lần không làm mất dữ liệu."""
    schema = SCHEMA_FILE.read_text(encoding="utf-8")
    with connect(path) as con:
        con.executescript(schema)
        # executescript có thể làm mất thiết lập PRAGMA, bật lại cho chắc chắn
        con.execute("PRAGMA foreign_keys=ON")

def list_tables(path=None) -> list:
    with connect(path) as con:
        rows = con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ).fetchall()
    return [r["name"] for r in rows]
