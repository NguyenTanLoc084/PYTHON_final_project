from pathlib import Path
import sqlite3
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.database import repositories as repo  # noqa: E402
from backend.database.db import EXPECTED_TABLES, connect, init_db, list_tables  # noqa: E402
from scripts.init_db import seed_demo  # noqa: E402

COMP = "of:epl:2026-27"
SB_COMP = "sb:43:106"

@pytest.fixture
def db(tmp_path):
    """CSDL tạm có dữ liệu mẫu OpenFootball + một giải StatsBomb nhỏ để thử tách nguồn."""
    path = tmp_path / "test.db"
    init_db(path)
    seed_demo(path)
    with connect(path) as con:
        con.execute(
            "INSERT INTO competitions (id, name, season, source_type, source_id) VALUES (?, ?, ?, 'statsbomb', '43/106')",
            (SB_COMP, "World Cup · StatsBomb", "2022"),
        )
        con.execute(
            "INSERT INTO teams (id, name, country, source_type, source_id) VALUES ('sb:team:779', 'Argentina (SB)', 'Argentina', 'statsbomb', '779')"
        )
        con.execute(
            "INSERT INTO teams (id, name, country, source_type, source_id) VALUES ('sb:team:771', 'France (SB)', 'France', 'statsbomb', '771')"
        )
        con.execute(
            """INSERT INTO matches (id, competition_id, date, stage, home_id, away_id, home_score, away_score,
                                    home_pen, away_pen, source_type, source_id)
               VALUES ('sb:m:3869685', ?, '2022-12-18', 'Final', 'sb:team:779', 'sb:team:771', 3, 3, 4, 2, 'statsbomb', '3869685')""",
            (SB_COMP,),
        )
    return path

def manual_match(**overrides):
    data = {
        "competition_id": COMP,
        "date": "2026-12-20",
        "stage": "Friendly",
        "group_name": None,
        "home_id": "of:team:arsenal-fc",
        "away_id": "of:team:chelsea-fc",
        "home_score": 1,
        "away_score": 0,
        "home_pen": None,
        "away_pen": None,
    }
    data.update(overrides)
    return data

# Lược đồ và kết nối
def test_schema_has_10_tables(db):
    assert set(EXPECTED_TABLES) <= set(list_tables(db))
    assert len(EXPECTED_TABLES) == 10


def test_foreign_keys_always_on(db):
    with connect(db) as con:
        assert con.execute("PRAGMA foreign_keys").fetchone()[0] == 1

def test_init_db_is_idempotent_and_keeps_data(db):
    before = len(repo.table("matches", path=db))
    init_db(db)
    init_db(db)
    assert len(repo.table("matches", path=db)) == before == 6

def test_seed_demo_does_not_duplicate(db):
    counts = seed_demo(db)
    assert sum(counts.values()) == 0
    assert len(repo.table("teams", path=db)) == 8

def test_connect_rolls_back_on_error(db):
    with pytest.raises(RuntimeError):
        with connect(db) as con:
            con.execute("UPDATE teams SET country='X' WHERE id='of:team:arsenal-fc'")
            raise RuntimeError("giả lập lỗi giữa transaction")
    assert repo.table("teams", path=db).set_index("id").loc["of:team:arsenal-fc", "country"] == "England"

def test_foreign_key_rejects_unknown_team(db):
    with pytest.raises(sqlite3.IntegrityError):
        with connect(db) as con:
            con.execute(
                """INSERT INTO matches (id, competition_id, date, stage, home_id, away_id, home_score, away_score, source_type)
                   VALUES ('x', ?, '2026-12-01', 'Friendly', 'of:team:arsenal-fc', 'khong-ton-tai', 1, 0, 'manual')""",
                (COMP,),
            )

@pytest.mark.parametrize(
    "home_score, away_score, home_pen, away_pen, stage, home_id",
    [
        (-1, 0, None, None, "Friendly", "of:team:arsenal-fc"),
        (1, 0, None, None, "Friendly", "of:team:chelsea-fc"),
        (1, 1, 4, None, "Final", "of:team:arsenal-fc"),
        (2, 1, 4, 3, "Final", "of:team:arsenal-fc"),
        (1, 1, 3, 3, "Final", "of:team:arsenal-fc"),
        (1, 1, 4, 3, "Group Stage", "of:team:arsenal-fc"),
    ],
)
def test_check_constraints_at_database_level(db, home_score, away_score, home_pen, away_pen, stage, home_id):
    with pytest.raises(sqlite3.IntegrityError):
        with connect(db) as con:
            con.execute(
                """INSERT INTO matches (id, competition_id, date, stage, home_id, away_id, home_score, away_score,
                                        home_pen, away_pen, source_type)
                   VALUES ('chk', ?, '2026-12-01', ?, ?, 'of:team:chelsea-fc', ?, ?, ?, ?, 'manual')""",
                (COMP, stage, home_id, home_score, away_score, home_pen, away_pen),
            )

def test_check_rejects_bad_date_format(db):
    with pytest.raises(sqlite3.IntegrityError):
        with connect(db) as con:
            con.execute(
                """INSERT INTO matches (id, competition_id, date, stage, home_id, away_id, home_score, away_score, source_type)
                   VALUES ('d', ?, '18/12/2026', 'Friendly', 'of:team:arsenal-fc', 'of:team:chelsea-fc', 1, 0, 'manual')""",
                (COMP,),
            )

# Chống SQL Injection
def test_table_whitelist_blocks_injection(db):
    with pytest.raises(ValueError):
        repo.table("teams; DROP TABLE teams", path=db)
    with pytest.raises(ValueError):
        repo.create("sqlite_master", {"name": "x"}, path=db)
    assert "teams" in list_tables(db)


def test_frame_is_read_only(db):
    with pytest.raises(ValueError):
        repo.frame("DELETE FROM teams", path=db)
    assert not repo.frame("SELECT * FROM teams WHERE name=?", ("Arsenal FC",), path=db).empty


def test_values_are_parameterized(db):
    evil = "Robert'); DROP TABLE teams;--"
    rid = repo.create("teams", {"name": evil, "country": ""}, path=db)
    assert repo.table("teams", path=db).set_index("id").loc[rid, "name"] == evil
    assert "teams" in list_tables(db)

# CRUD đội tuyển
def test_create_team_validation(db):
    with pytest.raises(ValueError, match="trống"):
        repo.create("teams", {"name": "   "}, path=db)
    with pytest.raises(ValueError, match="150"):
        repo.create("teams", {"name": "A" * 151}, path=db)
    with pytest.raises(ValueError, match="đã tồn tại"):
        repo.create("teams", {"name": "arsenal fc"}, path=db)


def test_create_update_delete_manual_team(db):
    rid = repo.create("teams", {"name": "  Việt   Nam ", "country": None}, path=db)
    assert rid.startswith("manual:team:")
    row = repo.table("teams", path=db).set_index("id").loc[rid]
    assert row["name"] == "Việt Nam" and row["country"] == "" and row["source_type"] == "manual"

    repo.update("teams", rid, {"name": "Viet Nam", "country": "Việt Nam"}, path=db)
    assert repo.table("teams", path=db).set_index("id").loc[rid, "name"] == "Viet Nam"

    repo.delete("teams", rid, path=db)
    assert rid not in repo.table("teams", path=db)["id"].tolist()


def test_update_source_team_marks_edited(db):
    repo.update("teams", "of:team:arsenal-fc", {"name": "Arsenal FC", "country": "ENG"}, path=db)
    row = repo.table("teams", path=db).set_index("id").loc["of:team:arsenal-fc"]
    assert row["edited"] == 1 and row["country"] == "ENG"


def test_cannot_delete_source_team(db):
    with pytest.raises(ValueError, match="nguồn"):
        repo.delete("teams", "of:team:arsenal-fc", path=db)


def test_cannot_delete_team_with_links(db):
    tid = repo.create("teams", {"name": "Đội thử"}, path=db)
    repo.create("matches", manual_match(home_id=tid), path=db)
    with pytest.raises(ValueError, match="liên kết"):
        repo.delete("teams", tid, path=db)


# CRUD cầu thủ + ràng buộc phạm vi
def test_player_requires_team_and_competition(db):
    with pytest.raises(ValueError, match="team_id"):
        repo.create("players", {"name": "A"}, path=db)
    with pytest.raises(ValueError, match="không tồn tại"):
        repo.create("players", {"name": "A", "team_id": "of:team:arsenal-fc", "competition_id": "khong-co"}, path=db)

def test_player_team_must_be_in_competition_scope(db):
    with pytest.raises(ValueError, match="giải/nguồn"):
        repo.create("players", {"name": "A", "team_id": "sb:team:779", "competition_id": COMP}, path=db)

def test_create_player_appears_in_roster(db):
    pid = repo.create(
        "players", {"name": "Nguyễn Văn A", "position": "Tiền vệ", "team_id": "of:team:arsenal-fc", "competition_id": COMP}, path=db
    )
    roster = repo.roster(COMP, path=db).set_index("id")
    assert roster.loc[pid, "team"] == "Arsenal FC"
    assert {"id", "name", "position", "team", "team_id", "competition_id"} <= set(repo.roster(COMP, path=db).columns)

def test_source_player_cannot_change_team(db):
    data = {"name": "Bukayo Saka", "position": "Tiền đạo", "team_id": "of:team:chelsea-fc", "competition_id": COMP}
    with pytest.raises(ValueError, match="cầu thủ nguồn"):
        repo.update("players", "of:player:saka", data, path=db)
    # Sửa tên/vị trí nhưng giữ nguyên đội thì được, và đánh dấu edited=1
    repo.update("players", "of:player:saka", dict(data, team_id="of:team:arsenal-fc", position="Tiền đạo cánh"), path=db)
    row = repo.table("players", path=db).set_index("id").loc["of:player:saka"]
    assert row["position"] == "Tiền đạo cánh" and row["edited"] == 1

def test_manual_player_can_change_team(db):
    pid = repo.create("players", {"name": "B", "team_id": "of:team:arsenal-fc", "competition_id": COMP}, path=db)
    repo.update("players", pid, {"name": "B", "position": "", "team_id": "of:team:chelsea-fc", "competition_id": COMP}, path=db)
    assert repo.roster(COMP, path=db).set_index("id").loc[pid, "team_id"] == "of:team:chelsea-fc"

def test_cannot_delete_player_with_events(db):
    pid = repo.create("players", {"name": "C", "team_id": "of:team:arsenal-fc", "competition_id": COMP}, path=db)
    with connect(db) as con:
        con.execute(
            """INSERT INTO match_events (id, match_id, team_id, player_id, type, minute, source_type)
               VALUES ('ev:manual:1', 'of:m:1', 'of:team:arsenal-fc', ?, 'Goal', 10, 'manual')""",
            (pid,),
        )
    with pytest.raises(ValueError, match="match_events"):
        repo.delete("players", pid, path=db)

def test_delete_manual_player_removes_membership(db):
    pid = repo.create("players", {"name": "D", "team_id": "of:team:arsenal-fc", "competition_id": COMP}, path=db)
    repo.delete("players", pid, path=db)
    assert pid not in repo.table("team_players", path=db)["player_id"].tolist()

# CRUD trận đấu
@pytest.mark.parametrize(
    "overrides, message",
    [
        ({"away_id": "of:team:arsenal-fc"}, "khác đội khách"),
        ({"home_pen": 4}, "cả hai"),
        ({"home_score": 1, "away_score": 1, "home_pen": 3, "away_pen": 3}, "bên thắng"),
        ({"home_score": 2, "away_score": 1, "home_pen": 4, "away_pen": 3}, "khi hòa"),
        ({"stage": "Group Stage", "home_score": 1, "away_score": 1, "home_pen": 4, "away_pen": 3}, "Vòng bảng"),
        ({"home_score": -1}, "không âm"),
        ({"home_score": 1.5}, "không âm"),
        ({"date": "18/12/2026"}, "YYYY-MM-DD"),
        ({"home_id": "sb:team:779"}, "giải/nguồn"),
    ],
)
def test_create_match_business_rules(db, overrides, message):
    with pytest.raises(ValueError, match=message):
        repo.create("matches", manual_match(**overrides), path=db)

def test_manual_match_crud_and_list_filter(db):
    rid = repo.create("matches", manual_match(home_score=2, away_score=2, stage="Final", home_pen=5, away_pen=4), path=db)
    assert rid not in repo.list_matches(COMP, path=db)["id"].tolist()          # mặc định bỏ trận thủ công
    assert rid in repo.list_matches(COMP, include_manual=True, path=db)["id"].tolist()

    repo.update("matches", rid, manual_match(home_score=3, away_score=1), path=db)
    row = repo.list_matches(COMP, True, path=db).set_index("id").loc[rid]
    assert (row["home_score"], row["away_score"], row["home"], row["away"]) == (3, 1, "Arsenal FC", "Chelsea FC")

    repo.delete("matches", rid, path=db)
    assert rid not in repo.list_matches(COMP, True, path=db)["id"].tolist()


def test_source_match_is_read_only(db):
    with pytest.raises(ValueError, match="chỉ đọc"):
        repo.update("matches", "of:m:1", manual_match(), path=db)
    with pytest.raises(ValueError, match="nguồn"):
        repo.delete("matches", "of:m:1", path=db)


def test_create_match_accepts_timestamp_date(db):
    import pandas as pd

    rid = repo.create("matches", manual_match(date=pd.Timestamp("2026-12-25 18:00")), path=db)
    assert repo.list_matches(COMP, True, path=db).set_index("id").loc[rid, "date"] == "2026-12-25"

# Tách nguồn dữ liệu
def test_eligible_teams_are_separated_by_source(db):
    manual = repo.create("teams", {"name": "Đội tự tạo"}, path=db)
    of_ids = set(repo.eligible_teams(COMP, path=db)["id"])
    sb_ids = set(repo.eligible_teams(SB_COMP, path=db)["id"])
    assert "of:team:arsenal-fc" in of_ids and "sb:team:779" not in of_ids
    assert "sb:team:779" in sb_ids and "of:team:arsenal-fc" not in sb_ids
    assert manual in of_ids and manual in sb_ids

def test_list_matches_by_competition(db):
    assert len(repo.list_matches(COMP, path=db)) == 5
    sb = repo.list_matches(SB_COMP, path=db)
    assert len(sb) == 1 and sb.iloc[0]["home_pen"] == 4

# Transaction dùng chung (cho Backend 2 nhập file theo lô)
def test_shared_connection_rolls_back_whole_batch(db):
    rows = [{"name": "Lô 1"}, {"name": "Lô 2"}, {"name": ""}]  # dòng thứ 3 lỗi
    with pytest.raises(ValueError):
        with connect(db) as con:
            for r in rows:
                repo.create("teams", r, con=con)
    names = repo.table("teams", path=db)["name"].tolist()
    assert "Lô 1" not in names and "Lô 2" not in names

# Tích hợp với Frontend qua src/services.py
def test_services_uses_real_database(db, monkeypatch):
    monkeypatch.setenv("FOOTBALL_DB", str(db))
    from src import services as svc

    assert svc.USE_REAL_DB is True
    assert svc.count_matches(COMP) == 5
    assert "Arsenal FC" in svc.list_teams(COMP, "arsenal")["name"].tolist()
    assert not svc.list_match_events("of:m:1").empty
    integrity, fk = svc.db_health()
    assert integrity.iloc[0, 0] == "ok" and fk.empty

    rid = svc.create("teams", {"name": "Qua services", "country": ""})
    svc.update("teams", rid, {"name": "Qua services 2", "country": "VN"})
    svc.delete("teams", rid)
    assert rid not in svc.table("teams")["id"].tolist()
