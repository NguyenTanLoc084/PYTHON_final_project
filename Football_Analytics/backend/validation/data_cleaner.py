"""Thành viên 3 — Kiểm duyệt và chuẩn hóa dữ liệu dùng chung cho ETL, CRUD và nhập tệp."""
from __future__ import annotations

from datetime import date as _date, datetime as _datetime
import math
import pandas as pd

MAX_NAME_LEN = 150


def is_missing(value) -> bool:
    """Trả về True nếu giá trị là None, NaN, NaT hoặc pd.NA."""
    if value is None:
        return True
    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):
        return False


def optional_text(value) -> str:
    """Chuẩn hóa chuỗi tùy chọn: ô trống/NaN thành chuỗi rỗng, gom khoảng trắng thừa."""
    if is_missing(value):
        return ""
    return " ".join(str(value).split())


def name(value, field: str = "Tên") -> str:
    """Chuẩn hóa tên: không rỗng/NaN, bỏ khoảng trắng thừa, tối đa 150 ký tự."""
    if is_missing(value):
        raise ValueError(f"{field} không được để trống.")
    cleaned = " ".join(str(value).split())
    if not cleaned:
        raise ValueError(f"{field} không được để trống.")
    if len(cleaned) > MAX_NAME_LEN:
        raise ValueError(f"{field} không được vượt quá {MAX_NAME_LEN} ký tự.")
    return cleaned


def score(value, field: str = "Tỷ số") -> int:
    """Kiểm tra tỷ số phải là số nguyên không âm (từ chối bool, NaN, số âm, số lẻ)."""
    if isinstance(value, bool) or is_missing(value):
        raise ValueError(f"{field} phải là số nguyên không âm.")
    if isinstance(value, str):
        s = value.strip()
        if not s:
            raise ValueError(f"{field} phải là số nguyên không âm.")
        try:
            num = float(s)
        except ValueError as exc:
            raise ValueError(f"{field} phải là số nguyên không âm.") from exc
    elif isinstance(value, (int, float)) or hasattr(value, "item"):
        val = value.item() if hasattr(value, "item") else value
        if isinstance(val, bool):
            raise ValueError(f"{field} phải là số nguyên không âm.")
        try:
            num = float(val)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{field} phải là số nguyên không âm.") from exc
    else:
        raise ValueError(f"{field} phải là số nguyên không âm.")

    if not math.isfinite(num) or num < 0 or not float(num).is_integer():
        raise ValueError(f"{field} phải là số nguyên không âm.")
    return int(num)


def optional_score(value, field: str = "Tỷ số luân lưu") -> int | None:
    """Trả về None nếu ô trống/NaN, ngược lại kiểm tra như score()."""
    if is_missing(value) or (isinstance(value, str) and not value.strip()):
        return None
    return score(value, field=field)


def clean_date(value) -> str:
    """Chuẩn hóa ngày sang định dạng ISO YYYY-MM-DD (hỗ trợ cả Timestamp từ Excel)."""
    if is_missing(value):
        raise ValueError("Ngày thi đấu không hợp lệ (cần dạng YYYY-MM-DD).")
    if isinstance(value, pd.Timestamp):
        if pd.isna(value):
            raise ValueError("Ngày thi đấu không hợp lệ (cần dạng YYYY-MM-DD).")
        return value.date().isoformat()
    if isinstance(value, _datetime):
        return value.date().isoformat()
    if isinstance(value, _date):
        return value.isoformat()
    text = str(value).strip()
    if len(text) >= 10 and text[4:5] == "-" and text[7:8] == "-":
        # Hỗ trợ chuỗi ISO có phần giờ đi kèm từ Excel/pandas (ví dụ '2022-12-18 00:00:00')
        date_part = text[:10]
        if len(text) == 10 or text[10] in (" ", "T"):
            try:
                return _date.fromisoformat(date_part).isoformat()
            except ValueError as exc:
                raise ValueError("Ngày thi đấu không hợp lệ (cần dạng YYYY-MM-DD).") from exc
    raise ValueError("Ngày thi đấu không hợp lệ (cần dạng YYYY-MM-DD).")


def validate_match(data: dict) -> dict:
    """Kiểm tra trận đấu: đội nhà != đội khách, ngày ISO hợp lệ, quy tắc luân lưu."""
    if not isinstance(data, dict):
        raise ValueError("Dữ liệu trận đấu phải là từ điển (dict).")

    home_id = name(data.get("home_id"), "Mã đội nhà")
    away_id = name(data.get("away_id"), "Mã đội khách")
    if home_id == away_id:
        raise ValueError("Đội nhà phải khác đội khách.")

    match_date = clean_date(data.get("date"))
    stage = name(data.get("stage"), "Vòng đấu")
    group_raw = optional_text(data.get("group_name"))
    group_name = group_raw or None

    home_score = score(data.get("home_score"), "Bàn đội nhà")
    away_score = score(data.get("away_score"), "Bàn đội khách")
    home_pen = optional_score(data.get("home_pen"), "Luân lưu đội nhà")
    away_pen = optional_score(data.get("away_pen"), "Luân lưu đội khách")

    if (home_pen is None) != (away_pen is None):
        raise ValueError("Cần nhập đủ cả hai tỷ số luân lưu.")
    if home_pen is not None:
        if stage == "Group Stage":
            raise ValueError("Vòng bảng không có luân lưu.")
        if home_score != away_score:
            raise ValueError("Luân lưu chỉ áp dụng khi tỷ số chính thức hòa.")
        if home_pen == away_pen:
            raise ValueError("Loạt luân lưu phải phân định được bên thắng.")

    out = dict(data)
    out.update(
        {
            "home_id": home_id,
            "away_id": away_id,
            "date": match_date,
            "stage": stage,
            "group_name": group_name,
            "home_score": home_score,
            "away_score": away_score,
            "home_pen": home_pen,
            "away_pen": away_pen,
        }
    )
    if "competition_id" in data and not is_missing(data.get("competition_id")):
        out["competition_id"] = name(data.get("competition_id"), "Mã giải đấu")
    return out


def quality_report(frame: pd.DataFrame) -> dict:
    """Trả về thống kê chất lượng dữ liệu: số dòng, trùng lặp, giá trị thiếu, kiểu dữ liệu."""
    if frame is None or not isinstance(frame, pd.DataFrame):
        raise ValueError("Cần truyền vào một pandas DataFrame hợp lệ.")
    return {
        "rows": int(len(frame)),
        "columns": list(frame.columns),
        "duplicates": int(frame.duplicated().sum()) if not frame.empty else 0,
        "missing": {str(col): int(frame[col].isna().sum()) for col in frame.columns},
        "dtypes": {str(col): str(dtype) for col, dtype in frame.dtypes.items()},
    }
