from datetime import datetime, timezone
from pathlib import Path
import argparse
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.database.db import EXPECTED_TABLES, connect, db_path, init_db 

# Thứ tự nạp tôn trọng khóa ngoại (bảng cha trước, bảng con sau)
SEED_ORDER = (
    "competitions",
    "teams",
    "players",
    "team_players",
    "team_groups",
    "matches",
    "match_events",
    "data_sources",
)

def seed_demo(path=None) -> dict:
    """Nạp dữ liệu mẫu. Dùng INSERT OR IGNORE nên chạy lại không bị nhân đôi."""
    from src.mock_backend import _initial_state

    state = _initial_state()
    counts = {}
    with connect(path) as con:
        for tbl in SEED_ORDER:
            cols_in_db = [r["name"] for r in con.execute(f"PRAGMA table_info({tbl})")]
            inserted = 0
            for record in state.get(tbl, []):
                row = {k: v for k, v in record.items() if k in cols_in_db}
                if tbl == "data_sources":
                    row.pop("id", None)  # để SQLite tự cấp id
                cols = list(row)
                cur = con.execute(
                    f"INSERT OR IGNORE INTO {tbl} ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
                    [row[c] for c in cols],
                )
                inserted += cur.rowcount
            counts[tbl] = inserted
        if not sum(counts.values()):
            return counts  # đã có đủ dữ liệu mẫu, không ghi thêm nhật ký
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        con.execute(
            "INSERT INTO import_logs (started_at, finished_at, source, status, rows_count, details) VALUES (?, ?, ?, ?, ?, ?)",
            (now, now, "seed_demo", "success", sum(counts.values()), json.dumps(counts, ensure_ascii=False)),
        )
    return counts

def main(argv=None):
    parser = argparse.ArgumentParser(description="Khởi tạo CSDL SQLite cho dự án Football Analytics.")
    parser.add_argument("--db", help="Đường dẫn file CSDL (mặc định backend/database/football.db)")
    parser.add_argument("--reset", action="store_true", help="Xóa file CSDL cũ trước khi tạo lại")
    parser.add_argument("--seed-demo", action="store_true", help="Nạp dữ liệu mẫu để demo giao diện")
    args = parser.parse_args(argv)

    target = Path(args.db) if args.db else db_path()
    if args.reset and target.exists():
        target.unlink()
        print(f"Đã xóa CSDL cũ: {target}")

    init_db(target)
    print(f"Đã khởi tạo lược đồ tại: {target}")

    if args.seed_demo:
        counts = seed_demo(target)
        print("Đã nạp dữ liệu mẫu:", ", ".join(f"{k}={v}" for k, v in counts.items()))

    with connect(target) as con:
        tables = [r["name"] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        )]
        missing = [t for t in EXPECTED_TABLES if t not in tables]
        fk_on = con.execute("PRAGMA foreign_keys").fetchone()[0]
        integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
        fk_errors = con.execute("PRAGMA foreign_key_check").fetchall()
        print(f"Số bảng: {len([t for t in EXPECTED_TABLES if t in tables])}/10"
              + (f" (thiếu: {', '.join(missing)})" if missing else ""))
        print(f"foreign_keys={fk_on} | integrity_check={integrity} | lỗi khóa ngoại={len(fk_errors)}")
        for t in EXPECTED_TABLES:
            if t in tables:
                print(f"  - {t:<15} {con.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]} dòng")
    return 0 if not missing and integrity == "ok" and not fk_errors else 1

if __name__ == "__main__":
    raise SystemExit(main())
