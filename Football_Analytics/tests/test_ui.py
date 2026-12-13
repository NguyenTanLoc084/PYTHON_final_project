"""Kiểm thử giao diện (UI) cho cả 7 trang Frontend bằng Streamlit AppTest (cách ly CSDL tạm)."""
from pathlib import Path
import shutil
import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
REAL_DB = ROOT / "backend" / "database" / "football.db"


@pytest.fixture(autouse=True)
def isolated_ui_db(tmp_path, monkeypatch):
    """Chạy toàn bộ test UI trên bản sao CSDL tạm để không ghi rác vào football.db thật."""
    tmp_db = tmp_path / "ui_test.db"
    if REAL_DB.exists():
        shutil.copy2(REAL_DB, tmp_db)
    monkeypatch.setenv("FOOTBALL_DB", str(tmp_db))
    return tmp_db


@pytest.mark.parametrize(
    "page",
    [
        "app.py",
        "pages/1_Dashboard.py",
        "pages/2_Teams.py",
        "pages/3_Players.py",
        "pages/4_Matches.py",
        "pages/5_Standings.py",
        "pages/6_Comparison.py",
        "pages/7_Import_Export.py",
        "pages/8_Prediction.py",
    ],
)
def test_all_pages_render_without_exception(page):
    at = AppTest.from_file(str(ROOT / page), default_timeout=30).run()
    assert not at.exception


def test_teams_page_create_and_validation():
    at = AppTest.from_file(str(ROOT / "pages/2_Teams.py"), default_timeout=30).run()
    # Bấm thêm khi để trống tên phải hiện cảnh báo lỗi
    next(b for b in at.button if b.label == "Thêm đội").click()
    at.run()
    assert any("trống" in err.value.lower() for err in at.error)

    # Thêm đội hợp lệ (chỉ ghi vào CSDL tạm của pytest, không ảnh hưởng football.db thật)
    next(t for t in at.text_input if t.label == "Tên đội *").input("Việt Nam Test")
    next(t for t in at.text_input if t.label == "Quốc gia").input("Việt Nam")
    next(b for b in at.button if b.label == "Thêm đội").click()
    at.run()
    assert not at.exception
