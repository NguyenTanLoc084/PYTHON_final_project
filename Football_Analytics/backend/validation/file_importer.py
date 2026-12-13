"""Thành viên 3 — Nhập hàng loạt dữ liệu từ file CSV / Excel theo transaction SQLite.

Khi có bất kỳ dòng nào không hợp lệ, toàn bộ lô được rollback để không để lại dữ liệu dở dang.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
import sqlite3
import pandas as pd

from backend.database.db import connect
from backend.database import repositories as repo
from backend.validation import data_cleaner as cleaner

IMPLEMENTED = True

REQUIRED_COLUMNS = {
    "teams": ("name",),
    "players": ("name", "team_id", "competition_id"),
    "matches": ("competition_id", "date", "stage", "home_id", "away_id", "home_score", "away_score"),
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _log_import(path, entity: str, started_at: str, status: str, rows_count: int, details: dict) -> None:
    """Ghi nhật ký vào bảng import_logs bằng kết nối riêng để vẫn lưu khi transaction bị rollback."""
    try:
        with connect(path) as con:
            con.execute(
                "INSERT INTO import_logs (started_at, finished_at, source, status, rows_count, details) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    started_at,
                    _now_iso(),
                    f"file:{entity}",
                    status,
                    int(rows_count),
                    json.dumps(details, ensure_ascii=False),
                ),
            )
    except sqlite3.Error:
        pass


def _prepare_row(entity: str, raw: dict) -> dict:
    if entity == "teams":
        return {
            "name": cleaner.name(raw.get("name"), "Tên đội"),
            "country": cleaner.optional_text(raw.get("country")),
        }
    if entity == "players":
        return {
            "name": cleaner.name(raw.get("name"), "Họ tên cầu thủ"),
            "position": cleaner.optional_text(raw.get("position")),
            "country": cleaner.optional_text(raw.get("country")),
            "team_id": cleaner.name(raw.get("team_id"), "Mã đội tuyển"),
            "competition_id": cleaner.name(raw.get("competition_id"), "Mã giải đấu"),
        }
    if entity == "matches":
        return cleaner.validate_match(raw)
    raise ValueError(f"Đối tượng nhập không hợp lệ: {entity}")


def import_table(frame: pd.DataFrame, entity: str, path=None) -> int:
    """Nhập DataFrame vào bảng teams / players / matches (lỗi 1 dòng sẽ rollback toàn lô).

    - Kiểm tra cột bắt buộc theo loại thực thể.
    - Loại bỏ dòng trùng lặp hoàn toàn trong cùng tệp.
    - Chuẩn hóa tên, ngày Timestamp Excel, tỷ số và ô tùy chọn rỗng.
    - Ghi toàn bộ lô trong một transaction duy nhất và lưu nhật ký vào import_logs.
    """
    if entity not in REQUIRED_COLUMNS:
        raise ValueError(f"Bảng nhập không hỗ trợ: {entity}. Chỉ hỗ trợ: teams, players, matches.")
    if frame is None or not isinstance(frame, pd.DataFrame) or frame.empty:
        raise ValueError("Tệp dữ liệu đang rỗng, không có dòng nào để nhập.")

    # Chuẩn hóa tên cột (bỏ khoảng trắng thừa hai đầu)
    df = frame.copy()
    df.columns = [str(c).strip() for c in df.columns]

    missing_cols = [c for c in REQUIRED_COLUMNS[entity] if c not in df.columns]
    if missing_cols:
        raise ValueError(f"Thiếu cột bắt buộc cho {entity}: {', '.join(missing_cols)}.")

    # Loại các dòng hoàn toàn trống và dòng trùng lặp trong cùng tệp
    df = df.dropna(how="all").drop_duplicates().reset_index(drop=True)
    if df.empty:
        raise ValueError("Không còn dòng dữ liệu hợp lệ sau khi loại bỏ dòng trống.")

    started_at = _now_iso()
    imported_count = 0
    try:
        with connect(path) as con:
            for row_idx, row in df.iterrows():
                row_num = int(row_idx) + 1
                try:
                    payload = _prepare_row(entity, row.to_dict())
                    repo.create(entity, payload, con=con)
                    imported_count += 1
                except (ValueError, sqlite3.Error, KeyError) as exc:
                    raise ValueError(f"Dòng {row_num}: {exc}") from exc
    except Exception as exc:
        _log_import(path, entity, started_at, "failed", 0, {"error": str(exc)})
        raise

    _log_import(path, entity, started_at, "success", imported_count, {"rows": imported_count})
    return imported_count
