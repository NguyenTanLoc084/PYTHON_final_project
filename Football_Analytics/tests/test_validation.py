"""Kiểm thử đơn vị cho Thành viên 3: data_cleaner.py và file_importer.py (transaction rollback)."""
from datetime import date
import pandas as pd
import pytest

from backend.database.db import connect, init_db
from backend.database import repositories as repo
from backend.validation import data_cleaner as cleaner
from backend.validation import file_importer as importer
from scripts.init_db import seed_demo
from src import services as svc

COMP = "of:epl:2026-27"


@pytest.fixture
def tmp_db(tmp_path):
    path = tmp_path / "val_test.db"
    init_db(path)
    seed_demo(path)
    return path


def test_all_five_real_backend_flags_are_enabled():
    assert importer.IMPLEMENTED is True
    assert svc.USE_REAL_DB is True
    assert svc.USE_REAL_ANALYTICS is True
    assert svc.USE_REAL_CHARTS is True
    assert svc.USE_REAL_ETL is True
    assert svc.USE_REAL_IMPORTER is True


def test_cleaner_name_normalization_and_validation():
    assert cleaner.name("   Việt   Nam  ") == "Việt Nam"
    with pytest.raises(ValueError):
        cleaner.name("")
    with pytest.raises(ValueError):
        cleaner.name("   ")
    with pytest.raises(ValueError):
        cleaner.name(None)
    with pytest.raises(ValueError):
        cleaner.name(float("nan"))
    with pytest.raises(ValueError):
        cleaner.name("A" * 151)


def test_cleaner_score_validation():
    assert cleaner.score(0) == 0
    assert cleaner.score(3) == 3
    assert cleaner.score(2.0) == 2
    assert cleaner.score("4") == 4
    for bad in (True, False, -1, 1.5, float("nan"), float("inf"), None, "abc", ""):
        with pytest.raises(ValueError):
            cleaner.score(bad)


def test_cleaner_date_handles_iso_and_excel_timestamp():
    assert cleaner.clean_date("2022-12-18") == "2022-12-18"
    assert cleaner.clean_date(pd.Timestamp("2022-12-18 00:00:00")) == "2022-12-18"
    assert cleaner.clean_date(date(2022, 11, 20)) == "2022-11-20"
    for bad in ("18/12/2022", "2022-02-30", None, pd.NaT, ""):
        with pytest.raises(ValueError):
            cleaner.clean_date(bad)


def test_validate_match_rules():
    ok = cleaner.validate_match(
        {
            "competition_id": COMP,
            "date": pd.Timestamp("2022-12-18"),
            "stage": "Final",
            "group_name": "",
            "home_id": "of:team:arg",
            "away_id": "of:team:fra",
            "home_score": 3,
            "away_score": 3,
            "home_pen": 4,
            "away_pen": 2,
        }
    )
    assert ok["date"] == "2022-12-18"
    assert ok["group_name"] is None
    assert ok["home_pen"] == 4 and ok["away_pen"] == 2

    # Đội nhà == đội khách
    with pytest.raises(ValueError):
        cleaner.validate_match(
            {"date": "2022-12-18", "stage": "Friendly", "home_id": "t1", "away_id": "t1", "home_score": 1, "away_score": 0}
        )
    # Luân lưu ở vòng bảng
    with pytest.raises(ValueError):
        cleaner.validate_match(
            {"date": "2022-11-22", "stage": "Group Stage", "home_id": "t1", "away_id": "t2", "home_score": 1, "away_score": 1, "home_pen": 4, "away_pen": 3}
        )
    # Luân lưu khi không hòa
    with pytest.raises(ValueError):
        cleaner.validate_match(
            {"date": "2022-12-18", "stage": "Final", "home_id": "t1", "away_id": "t2", "home_score": 2, "away_score": 1, "home_pen": 4, "away_pen": 3}
        )
    # Luân lưu hòa nhau
    with pytest.raises(ValueError):
        cleaner.validate_match(
            {"date": "2022-12-18", "stage": "Final", "home_id": "t1", "away_id": "t2", "home_score": 1, "away_score": 1, "home_pen": 3, "away_pen": 3}
        )


def test_quality_report_counts_duplicates_and_missing():
    df = pd.DataFrame(
        [
            {"name": "Vietnam", "country": "Vietnam"},
            {"name": "Vietnam", "country": "Vietnam"},
            {"name": "Japan", "country": None},
        ]
    )
    rep = cleaner.quality_report(df)
    assert rep["rows"] == 3
    assert rep["duplicates"] == 1
    assert rep["missing"]["country"] == 1
    assert rep["missing"]["name"] == 0


def test_import_table_teams_deduplicates_and_logs(tmp_db):
    df = pd.DataFrame(
        [
            {"name": "Việt Nam", "country": "Việt Nam"},
            {"name": "Việt Nam", "country": "Việt Nam"},  # trùng hoàn toàn -> tự loại
            {"name": "Thái Lan", "country": None},  # NaN -> chuỗi rỗng
        ]
    )
    count = importer.import_table(df, "teams", path=tmp_db)
    assert count == 2
    teams = repo.table("teams", path=tmp_db)
    assert "Việt Nam" in set(teams["name"])
    assert teams.loc[teams["name"] == "Thái Lan", "country"].iloc[0] == ""

    with connect(tmp_db) as con:
        log = con.execute("SELECT source, status, rows_count FROM import_logs ORDER BY id DESC LIMIT 1").fetchone()
    assert tuple(log) == ("file:teams", "success", 2)


def test_import_table_players_and_matches_with_timestamp(tmp_db):
    p_df = pd.DataFrame(
        [
            {"name": "Nguyễn Quang Hải", "position": "Midfielder", "team_id": "of:team:arsenal-fc", "competition_id": COMP},
        ]
    )
    assert importer.import_table(p_df, "players", path=tmp_db) == 1

    m_df = pd.DataFrame(
        [
            {
                "competition_id": COMP,
                "date": pd.Timestamp("2026-12-22"),
                "stage": "Friendly",
                "home_id": "of:team:arsenal-fc",
                "away_id": "of:team:chelsea-fc",
                "home_score": 2,
                "away_score": 1,
            }
        ]
    )
    assert importer.import_table(m_df, "matches", path=tmp_db) == 1


def test_import_table_rolls_back_entire_batch_on_row_error(tmp_db):
    before = len(repo.table("teams", path=tmp_db))
    bad_df = pd.DataFrame(
        [
            {"name": "Đội Hợp Lệ Rollback", "country": "VN"},
            {"name": "   ", "country": "VN"},  # Dòng 2 lỗi -> phải rollback luôn dòng 1
        ]
    )
    with pytest.raises(ValueError, match="Dòng 2"):
        importer.import_table(bad_df, "teams", path=tmp_db)

    after = len(repo.table("teams", path=tmp_db))
    assert after == before
    with connect(tmp_db) as con:
        log = con.execute("SELECT source, status, rows_count FROM import_logs ORDER BY id DESC LIMIT 1").fetchone()
    assert tuple(log) == ("file:teams", "failed", 0)


def test_import_table_rejects_missing_columns_and_empty_frame(tmp_db):
    with pytest.raises(ValueError, match="rỗng"):
        importer.import_table(pd.DataFrame(), "teams", path=tmp_db)
    with pytest.raises(ValueError, match="Thiếu cột bắt buộc"):
        importer.import_table(pd.DataFrame([{"country": "VN"}]), "teams", path=tmp_db)
