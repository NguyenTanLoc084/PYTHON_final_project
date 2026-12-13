"""Kiểm thử Backend 1 (ETL) trên database SQLite tạm và thư mục cache tạm.

Dữ liệu StatsBomb trong file này là dữ liệu GIẢ LẬP nhỏ, chỉ để kiểm tra logic
(không phải số liệu thật). Riêng test_openfootball_cache_that dùng file cache
OpenFootball thật trong data/raw nếu có.
"""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import shutil
import sqlite3
import sys
import threading

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.etl import data_loader as dl  # noqa: E402

SCHEMA = ROOT / "tests" / "schema_etl_thu_nghiem.sql"
CACHE_OF_THAT = ROOT / "data" / "raw" / "openfootball" / "worldcup_2022.json"


# ---------------------------------------------------------------- fixture


@pytest.fixture
def db(tmp_path):
    duong_dan = tmp_path / "etl_test.db"
    con = sqlite3.connect(duong_dan)
    con.executescript(SCHEMA.read_text(encoding="utf-8"))
    con.close()
    return str(duong_dan)


@pytest.fixture
def raw(tmp_path, monkeypatch):
    thu_muc = tmp_path / "raw"
    thu_muc.mkdir()
    monkeypatch.setattr(dl, "RAW_DIR", thu_muc)
    monkeypatch.setattr(dl, "NGHI_GIUA_CAC_LAN", 0)
    return thu_muc


def ghi(raw, ten, du_lieu):
    file_dich = raw / ten
    file_dich.parent.mkdir(parents=True, exist_ok=True)
    file_dich.write_text(json.dumps(du_lieu), encoding="utf-8")


def truy_van(db, sql, tham_so=()):
    con = sqlite3.connect(db)
    try:
        return con.execute(sql, tham_so).fetchall()
    finally:
        con.close()


def of_nho():
    return {
        "name": "World Cup 2022",
        "matches": [
            {
                "round": "Matchday 1",
                "date": "2022-11-20",
                "team1": "Qatar",
                "team2": "Ecuador",
                "score": {"ft": [0, 2]},
                "goals1": [],
                "goals2": [
                    {"name": "Enner Valencia", "minute": "16", "penalty": True},
                    {"name": "Enner Valencia", "minute": "31"},
                ],
                "group": "Group A",
            },
            {
                "round": "Matchday 2",
                "date": "2022-11-21",
                "team1": "Senegal",
                "team2": "Qatar",
                "score": [0, 0],
                "group": "Group A",
            },
            {
                "round": "Final",
                "date": "2022-12-18",
                "team1": "Ecuador",
                "team2": "Senegal",
                "score": {"p": [4, 2], "et": [1, 1], "ft": [1, 1]},
                "goals1": [{"name": "Moises Caicedo", "minute": "90+2"}],
                "goals2": [{"name": "Pervis Estupinan", "minute": "50", "owngoal": True}],
            },
        ],
    }


def sb_tran(ma, ngay, nha, khach, ban_nha, ban_khach, vong="Group Stage"):
    return {
        "match_id": ma,
        "match_date": ngay,
        "kick_off": "16:00:00.000",
        "home_team": {
            "home_team_id": nha[0],
            "home_team_name": nha[1],
            "home_team_group": "A",
            "country": {"name": nha[1]},
        },
        "away_team": {
            "away_team_id": khach[0],
            "away_team_name": khach[1],
            "away_team_group": None,
            "country": {"name": khach[1]},
        },
        "home_score": ban_nha,
        "away_score": ban_khach,
        "competition_stage": {"name": vong},
    }


def sb_su_kien(ma, loai, doi, cau_thu, ky=1, phut=10, ket_qua="Goal"):
    su_kien = {
        "id": ma,
        "type": {"name": loai},
        "team": {"id": doi},
        "player": {"id": cau_thu, "name": f"P{cau_thu}"},
        "period": ky,
        "minute": phut,
    }
    if loai == "Shot":
        su_kien["shot"] = {"outcome": {"name": ket_qua}, "statsbomb_xg": 0.5}
    if loai == "Pass":
        su_kien["pass"] = {}
    return su_kien


def tao_cache_statsbomb(raw, co_ky_5=True):
    """Giải giả lập 3 trận: trận 2 là chung kết có luân lưu (kỳ 5)."""
    ghi(
        raw,
        "statsbomb/competitions.json",
        [
            {
                "competition_id": 43,
                "season_id": 106,
                "competition_name": "FIFA World Cup",
                "season_name": "2022",
            }
        ],
    )
    ghi(
        raw,
        "statsbomb/matches_43_106.json",
        [
            sb_tran(3, "2022-11-22", (1, "Alpha"), (2, "Beta"), 0, 0),
            sb_tran(1, "2022-11-20", (1, "Alpha"), (2, "Beta"), 1, 0),
            sb_tran(2, "2022-12-18", (2, "Beta"), (1, "Alpha"), 1, 1, vong="Final"),
        ],
    )
    for ma in (1, 2, 3):
        ghi(
            raw,
            f"statsbomb/lineups/{ma}.json",
            [
                {
                    "team_id": 1,
                    "team_name": "Alpha",
                    "lineup": [
                        {
                            "player_id": 10,
                            "player_name": "Ten Day Du",
                            "player_nickname": "Ten Goi",
                            "positions": [{"position": "Center Forward"}],
                        }
                    ],
                },
                {
                    "team_id": 2,
                    "team_name": "Beta",
                    "lineup": [
                        {
                            "player_id": 20,
                            "player_name": "Hai Muoi",
                            "player_nickname": None,
                            "positions": [],
                        }
                    ],
                },
            ],
        )
    ghi(
        raw,
        "statsbomb/events/1.json",
        [
            sb_su_kien("e1", "Shot", 1, 10),
            sb_su_kien("e2", "Pass", 2, 20),
            sb_su_kien("e3", "Carry", 2, 20),
        ],
    )
    su_kien_2 = [
        sb_su_kien("f1", "Shot", 2, 20, phut=30),
        sb_su_kien("f2", "Own Goal Against", 2, 20, phut=60),
    ]
    if co_ky_5:
        su_kien_2 += [
            sb_su_kien("p1", "Shot", 2, 20, ky=5, phut=121),
            sb_su_kien("p2", "Shot", 1, 10, ky=5, phut=121, ket_qua="Saved"),
            sb_su_kien("p3", "Shot", 2, 20, ky=5, phut=122),
        ]
    ghi(raw, "statsbomb/events/2.json", su_kien_2)
    ghi(raw, "statsbomb/events/3.json", [sb_su_kien("g1", "Pass", 1, 10)])


class MayChuThu:
    """Máy chủ HTTP cục bộ: mỗi đường dẫn có một danh sách phản hồi (mã, nội dung) trả lần lượt."""

    def __init__(self, phan_hoi):
        self.phan_hoi = phan_hoi
        self.so_lan_goi = {}
        may_chu = self

        class XuLy(BaseHTTPRequestHandler):
            def do_GET(self):
                may_chu.so_lan_goi[self.path] = may_chu.so_lan_goi.get(self.path, 0) + 1
                danh_sach = may_chu.phan_hoi.get(self.path, [(404, b"")])
                ma, noi_dung = danh_sach.pop(0) if len(danh_sach) > 1 else danh_sach[0]
                self.send_response(ma)
                self.end_headers()
                self.wfile.write(noi_dung)

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), XuLy)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def dong(self):
        self.server.shutdown()


@pytest.fixture
def khong_proxy(monkeypatch):
    for bien in (
        "HTTP_PROXY",
        "http_proxy",
        "HTTPS_PROXY",
        "https_proxy",
        "ALL_PROXY",
        "all_proxy",
    ):
        monkeypatch.delenv(bien, raising=False)
    monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")


# ---------------------------------------------------------------- cache, tải, SHA256


def test_tinh_sha256_dung_gia_tri_chuan():
    assert (
        dl.tinh_sha256(b"abc")
        == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    )


def test_doc_cache_hop_le_khong_can_mang(raw):
    ghi(raw, "openfootball/worldcup_2022.json", of_nho())
    du_lieu, nguon = dl.lay_json(
        "http://khong-dung-toi", "openfootball/worldcup_2022.json", offline=True
    )
    assert len(du_lieu["matches"]) == 3
    assert nguon["tu_cache"] is True
    assert nguon["sha256"] == dl.tinh_sha256(
        (raw / "openfootball/worldcup_2022.json").read_bytes()
    )
    assert nguon["downloaded_at"] is None  # chưa có cache_info thì không bịa thời điểm tải


def test_offline_khong_co_cache_bao_loi(raw):
    with pytest.raises(ValueError, match="Chưa có cache"):
        dl.lay_json("http://x", "statsbomb/competitions.json", offline=True)


def test_cache_hong_offline_bao_loi(raw):
    (raw / "hong.json").write_bytes(b"{khong phai json")
    with pytest.raises(ValueError, match="bị hỏng"):
        dl.lay_json("http://x", "hong.json", offline=True)


def test_refresh_va_offline_cung_luc_bi_tu_choi(raw):
    with pytest.raises(ValueError):
        dl.lay_json("http://x", "a.json", refresh=True, offline=True)


def test_tai_moi_luu_cache_va_cache_info(raw, khong_proxy):
    may_chu = MayChuThu({"/a.json": [(200, b'{"matches": []}')]})
    try:
        du_lieu, nguon = dl.lay_json(may_chu.url + "/a.json", "nguon/a.json", refresh=True)
    finally:
        may_chu.dong()
    assert du_lieu == {"matches": []}
    assert nguon["tu_cache"] is False and nguon["downloaded_at"]
    assert (raw / "nguon/a.json").read_bytes() == b'{"matches": []}'
    info = json.loads((raw / dl.TEN_FILE_THONG_TIN_CACHE).read_text(encoding="utf-8"))
    assert info["nguon/a.json"]["sha256"] == dl.tinh_sha256(b'{"matches": []}')
    # Lần đọc sau từ cache lấy lại đúng thời điểm tải đã ghi.
    _, nguon_2 = dl.lay_json(may_chu.url + "/a.json", "nguon/a.json", offline=True)
    assert nguon_2["downloaded_at"] == nguon["downloaded_at"]


def test_cache_hong_che_do_thuong_tu_tai_lai(raw, khong_proxy):
    (raw / "b.json").write_bytes(b"hong")
    may_chu = MayChuThu({"/b.json": [(200, b"[1, 2]")]})
    try:
        du_lieu, nguon = dl.lay_json(may_chu.url + "/b.json", "b.json")
    finally:
        may_chu.dong()
    assert du_lieu == [1, 2] and nguon["tu_cache"] is False


def test_retry_khi_loi_503_roi_thanh_cong(raw, khong_proxy):
    may_chu = MayChuThu({"/c.json": [(503, b""), (503, b""), (200, b"[]")]})
    try:
        assert dl.tai_url(may_chu.url + "/c.json") == b"[]"
    finally:
        may_chu.dong()
    assert may_chu.so_lan_goi["/c.json"] == 3


def test_loi_404_khong_retry(raw, khong_proxy):
    may_chu = MayChuThu({})
    try:
        with pytest.raises(ValueError, match="HTTP 404"):
            dl.tai_url(may_chu.url + "/khong-co.json")
    finally:
        may_chu.dong()
    assert may_chu.so_lan_goi["/khong-co.json"] == 1


def test_loi_ket_noi_thu_dung_so_lan_roi_dung(raw, khong_proxy, monkeypatch):
    so_lan = []

    def gia_lap_loi(*args, **kwargs):
        so_lan.append(1)
        raise ConnectionError("mất mạng")

    monkeypatch.setattr(dl.urllib.request, "urlopen", gia_lap_loi)
    with pytest.raises(ValueError, match="sau 3 lần thử"):
        dl.tai_url("http://x/y.json")
    assert len(so_lan) == dl.SO_LAN_THU


def test_tai_ve_json_hong_khong_ghi_de_cache(raw, khong_proxy):
    ghi(raw, "d.json", {"cu": True})
    may_chu = MayChuThu({"/d.json": [(200, b"<html>loi</html>")]})
    try:
        with pytest.raises(ValueError, match="không phải JSON"):
            dl.lay_json(may_chu.url + "/d.json", "d.json", refresh=True)
    finally:
        may_chu.dong()
    assert json.loads((raw / "d.json").read_text()) == {"cu": True}


# ---------------------------------------------------------------- OpenFootball


def test_openfootball_nhap_lan_dau_va_nhap_lai_khong_trung(db, raw):
    ghi(raw, "openfootball/worldcup_2022.json", of_nho())
    lan_1 = dl.import_openfootball(path=db, offline=True)
    assert (lan_1["so_tran"], lan_1["so_doi"], lan_1["so_ban_thang"]) == (3, 3, 4)
    lan_2 = dl.import_openfootball(path=db, offline=True)
    assert lan_2["thong_ke"]["matches"] == {"khong_doi": 3}
    assert truy_van(db, "SELECT COUNT(*) FROM matches")[0][0] == 3
    assert truy_van(db, "SELECT COUNT(*) FROM match_events")[0][0] == 4
    assert truy_van(db, "SELECT COUNT(*) FROM data_sources")[0][0] == 1


def test_openfootball_ty_so_luan_luu_phan_luoi_va_phut_bu_gio(db, raw):
    ghi(raw, "openfootball/worldcup_2022.json", of_nho())
    dl.import_openfootball(path=db, offline=True)
    chung_ket = truy_van(
        db,
        "SELECT stage, home_score, away_score, home_pen, away_pen FROM matches "
        "WHERE id = 'of:m:2022-12-18:ecuador-senegal'",
    )[0]
    assert chung_ket == ("Final", 1, 1, 4, 2)
    # Bàn phản lưới nằm trong goals2 (Senegal hưởng) nhưng cầu thủ thuộc Ecuador.
    phan_luoi = truy_van(
        db, "SELECT team_id, own_goal, outcome FROM match_events WHERE own_goal = 1"
    )[0]
    assert phan_luoi == ("of:team:ecuador", 1, "Own Goal")
    assert truy_van(
        db, "SELECT minute, period FROM match_events WHERE player_id LIKE '%moises-caicedo'"
    )[0] == (92, 2)


def test_giu_ban_ghi_da_sua_edited_1(db, raw):
    ghi(raw, "openfootball/worldcup_2022.json", of_nho())
    dl.import_openfootball(path=db, offline=True)
    con = sqlite3.connect(db)
    con.execute(
        "UPDATE teams SET name = 'Qatar (đã sửa)', edited = 1 WHERE id = 'of:team:qatar'"
    )
    con.commit()
    con.close()
    du_lieu = of_nho()
    du_lieu["matches"][0]["team1"] = "Qatar"  # nguồn giữ nguyên tên
    ghi(raw, "openfootball/worldcup_2022.json", du_lieu)
    ket_qua = dl.import_openfootball(path=db, offline=True)
    assert ket_qua["thong_ke"]["teams"]["giu_ban_da_sua"] == 1
    assert (
        truy_van(db, "SELECT name FROM teams WHERE id = 'of:team:qatar'")[0][0]
        == "Qatar (đã sửa)"
    )


def test_nguon_thay_doi_thi_cap_nhat_ban_ghi_chua_sua(db, raw):
    ghi(raw, "openfootball/worldcup_2022.json", of_nho())
    dl.import_openfootball(path=db, offline=True)
    du_lieu = of_nho()
    du_lieu["matches"][0]["goals2"][1]["minute"] = "33"
    ghi(raw, "openfootball/worldcup_2022.json", du_lieu)
    ket_qua = dl.import_openfootball(path=db, offline=True)
    assert ket_qua["thong_ke"]["match_events"]["cap_nhat"] == 1
    assert (
        truy_van(
            db,
            "SELECT minute FROM match_events WHERE id = 'of:ev:2022-11-20:qatar-ecuador:2:2'",
        )[0][0]
        == 33
    )


def test_openfootball_cau_truc_sai_khong_ghi_gi_va_ghi_log_failed(db, raw):
    ghi(raw, "openfootball/worldcup_2022.json", {"name": "x"})
    with pytest.raises(ValueError, match="matches"):
        dl.import_openfootball(path=db, offline=True)
    assert truy_van(db, "SELECT COUNT(*) FROM matches")[0][0] == 0
    assert truy_van(db, "SELECT source, status FROM import_logs") == [
        ("openfootball", "failed")
    ]


def test_ghi_nhat_ky_thanh_cong(db, raw):
    ghi(raw, "openfootball/worldcup_2022.json", of_nho())
    dl.import_openfootball(path=db, offline=True)
    nguon, trang_thai, so_dong, chi_tiet = truy_van(
        db, "SELECT source, status, rows_count, details FROM import_logs"
    )[0]
    assert (nguon, trang_thai) == ("openfootball", "success")
    assert so_dong > 0 and json.loads(chi_tiet)["so_tran"] == 3


def test_database_chua_co_bang_bao_loi_ro_rang(tmp_path, raw):
    db_rong = tmp_path / "rong.db"
    sqlite3.connect(db_rong).close()
    ghi(raw, "openfootball/worldcup_2022.json", of_nho())
    with pytest.raises(ValueError, match="Backend 3"):
        dl.import_openfootball(path=str(db_rong), offline=True)


def test_khong_tu_tao_file_database(tmp_path, raw):
    khong_co = tmp_path / "chua_co.db"
    with pytest.raises(ValueError, match="Chưa có file database"):
        dl.import_openfootball(path=str(khong_co), offline=True)
    assert not khong_co.exists()


@pytest.mark.skipif(not CACHE_OF_THAT.exists(), reason="Chưa có cache OpenFootball thật")
def test_openfootball_cache_that_64_tran_32_doi_172_ban(db, raw):
    shutil.copy(CACHE_OF_THAT, raw / "worldcup_2022.json")
    (raw / "openfootball").mkdir()
    shutil.move(raw / "worldcup_2022.json", raw / "openfootball" / "worldcup_2022.json")
    ket_qua = dl.import_openfootball(path=db, offline=True)
    assert (ket_qua["so_tran"], ket_qua["so_doi"], ket_qua["so_ban_thang"]) == (64, 32, 172)
    assert truy_van(db, "SELECT COUNT(*) FROM matches WHERE home_pen IS NOT NULL")[0][0] == 5
    assert truy_van(db, "SELECT COUNT(DISTINCT group_name) FROM team_groups")[0][0] == 8


# ---------------------------------------------------------------- StatsBomb


def test_statsbomb_limit_va_tien_do(db, raw):
    tao_cache_statsbomb(raw)
    # Trận được sắp theo ngày: 1 (20/11), 3 (22/11), 2 (18/12). limit=2 lấy trận 1 và 3,
    # nên trận 2 nằm ngoài phạm vi và không cần có cache.
    (raw / "statsbomb/events/2.json").unlink()
    goi_tien_do = []
    ket_qua = dl.import_statsbomb(
        path=db, limit=2, offline=True, progress=lambda i, n: goi_tien_do.append((i, n))
    )
    assert goi_tien_do == [(1, 2), (2, 2)]
    assert ket_qua["so_tran"] == 3 and ket_qua["so_tran_chi_tiet"] == 2
    assert truy_van(db, "SELECT match_id FROM event_coverage ORDER BY match_id") == [
        ("sb:m:1",),
        ("sb:m:3",),
    ]


def test_statsbomb_progress_none_khong_loi_va_limit_am_lay_het(db, raw):
    tao_cache_statsbomb(raw)
    ket_qua = dl.import_statsbomb(path=db, limit=-1, offline=True, progress=None)
    assert ket_qua["so_tran_chi_tiet"] == 3


def test_statsbomb_chuan_hoa_su_kien_va_luan_luu(db, raw):
    tao_cache_statsbomb(raw)
    dl.import_statsbomb(path=db, limit=0, offline=True)
    assert truy_van(db, "SELECT home_pen, away_pen FROM matches WHERE id = 'sb:m:2'")[0] == (
        2,
        0,
    )
    assert truy_van(db, "SELECT COUNT(*) FROM match_events WHERE type = 'Carry'")[0][0] == 0
    assert (
        truy_van(db, "SELECT outcome FROM match_events WHERE id = 'sb:ev:e2'")[0][0]
        == "Complete"
    )
    assert truy_van(db, "SELECT name, position FROM players WHERE id = 'sb:player:10'")[0] == (
        "Ten Goi",
        "Center Forward",
    )
    assert truy_van(db, "SELECT group_name FROM matches WHERE id = 'sb:m:1'")[0][0] == "Group A"


def test_snapshot_moi_khong_co_ky_5_xoa_luan_luu_cu(db, raw):
    tao_cache_statsbomb(raw, co_ky_5=True)
    dl.import_statsbomb(path=db, limit=0, offline=True)
    con = sqlite3.connect(db)
    con.execute(
        "INSERT INTO match_events (id, match_id, team_id, type, period, own_goal, source_type) "
        "VALUES ('manual:1', 'sb:m:2', 'sb:team:1', 'Goal', 5, 0, 'manual')"
    )
    con.commit()
    con.close()
    assert (
        truy_van(
            db,
            "SELECT COUNT(*) FROM match_events WHERE period = 5 AND source_type = 'statsbomb'",
        )[0][0]
        == 3
    )

    tao_cache_statsbomb(raw, co_ky_5=False)
    ket_qua = dl.import_statsbomb(path=db, limit=0, offline=True)
    assert ket_qua["thong_ke"]["match_events"]["xoa_cu"] == 3
    assert (
        truy_van(
            db,
            "SELECT COUNT(*) FROM match_events WHERE period = 5 AND source_type = 'statsbomb'",
        )[0][0]
        == 0
    )
    assert truy_van(db, "SELECT home_pen, away_pen FROM matches WHERE id = 'sb:m:2'")[0] == (
        None,
        None,
    )
    # Không xóa dữ liệu thủ công và event của trận khác.
    assert truy_van(db, "SELECT COUNT(*) FROM match_events WHERE id = 'manual:1'")[0][0] == 1
    assert (
        truy_van(db, "SELECT COUNT(*) FROM match_events WHERE match_id = 'sb:m:1'")[0][0] == 2
    )


def test_nhap_lai_statsbomb_voi_limit_nho_hon_khong_xoa_tran_khac(db, raw):
    tao_cache_statsbomb(raw)
    dl.import_statsbomb(path=db, limit=0, offline=True)
    tong = truy_van(db, "SELECT COUNT(*) FROM match_events")[0][0]
    ket_qua = dl.import_statsbomb(path=db, limit=1, offline=True)
    assert truy_van(db, "SELECT COUNT(*) FROM match_events")[0][0] == tong
    assert "them" not in ket_qua["thong_ke"]["match_events"]


def test_hai_nguon_tach_rieng(db, raw):
    ghi(raw, "openfootball/worldcup_2022.json", of_nho())
    tao_cache_statsbomb(raw)
    dl.import_openfootball(path=db, offline=True)
    dl.import_statsbomb(path=db, limit=0, offline=True)
    assert truy_van(db, "SELECT id FROM competitions ORDER BY id") == [
        ("of:wc:2022",),
        ("sb:43:106",),
    ]
    assert (
        truy_van(db, "SELECT COUNT(*) FROM matches WHERE competition_id = 'of:wc:2022'")[0][0]
        == 3
    )
    assert (
        truy_van(db, "SELECT COUNT(*) FROM matches WHERE competition_id = 'sb:43:106'")[0][0]
        == 3
    )
    assert (
        truy_van(
            db,
            "SELECT COUNT(*) FROM matches "
            "WHERE competition_id = 'sb:43:106' AND id NOT LIKE 'sb:%'",
        )[0][0]
        == 0
    )
    # Nhập lại OpenFootball không đụng vào event StatsBomb.
    truoc = truy_van(db, "SELECT COUNT(*) FROM match_events WHERE source_type = 'statsbomb'")[
        0
    ][0]
    dl.import_openfootball(path=db, offline=True)
    assert (
        truy_van(db, "SELECT COUNT(*) FROM match_events WHERE source_type = 'statsbomb'")[0][0]
        == truoc
    )


def test_loi_giua_chung_khong_de_lai_du_lieu_do_dang(db, raw):
    tao_cache_statsbomb(raw)
    (raw / "statsbomb/events/2.json").write_bytes(b"hong")
    with pytest.raises(ValueError):
        dl.import_statsbomb(path=db, limit=0, offline=True)
    assert truy_van(db, "SELECT COUNT(*) FROM matches")[0][0] == 0
    assert truy_van(db, "SELECT COUNT(*) FROM match_events")[0][0] == 0
    assert truy_van(db, "SELECT status FROM import_logs") == [("failed",)]


def test_loi_khi_ghi_database_thi_rollback(db, raw, monkeypatch):
    tao_cache_statsbomb(raw)
    goc = dl.luu_nguon_du_lieu

    def loi_o_buoc_cuoi(con, nguon):
        goc(con, nguon)
        raise sqlite3.OperationalError("giả lập lỗi khi đang ghi")

    monkeypatch.setattr(dl, "luu_nguon_du_lieu", loi_o_buoc_cuoi)
    with pytest.raises(sqlite3.OperationalError):
        dl.import_statsbomb(path=db, limit=0, offline=True)
    assert truy_van(db, "SELECT COUNT(*) FROM matches")[0][0] == 0
    assert truy_van(db, "SELECT COUNT(*) FROM data_sources")[0][0] == 0


def test_limit_khong_phai_so_nguyen_bi_tu_choi(db, raw):
    tao_cache_statsbomb(raw)
    with pytest.raises(ValueError, match="số nguyên"):
        dl.import_statsbomb(path=db, limit="8", offline=True)
