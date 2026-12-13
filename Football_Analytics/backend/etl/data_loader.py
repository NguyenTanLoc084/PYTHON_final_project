"""Backend 1 — Nguồn dữ liệu, cache và pipeline nhập OpenFootball / StatsBomb.

Hai hàm giao tiếp giữ tên tiếng Anh vì src/services.py gọi trực tiếp:
    import_openfootball(path=None, refresh=False, offline=False)
    import_statsbomb(path=None, limit=2, refresh=False, progress=None, offline=False)
Tham số path là đường dẫn file SQLite (None = database mặc định của nhóm).

Chỉ đổi IMPLEMENTED = True khi schema.sql của Backend 3 đã có đủ các bảng/cột
trong BANG_CAN_THIET (xem backend/etl/README.md).
"""

from datetime import datetime, timezone
from pathlib import Path
import hashlib
import http.client
import json
import os
import sqlite3
import time
import unicodedata
import urllib.error
import urllib.request

from backend.database.db import connect, db_path

IMPLEMENTED = True

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"
TEN_FILE_THONG_TIN_CACHE = "cache_info.json"

OPENFOOTBALL_URL = (
    "https://raw.githubusercontent.com/openfootball/worldcup.json/master/2022/worldcup.json"
)
STATSBOMB_URL = "https://raw.githubusercontent.com/statsbomb/open-data/master/data"
OF_GIAI = "of:wc:2022"
SB_GIAI = "sb:43:106"
SB_COMPETITION_ID = 43
SB_SEASON_ID = 106

SO_LAN_THU = 3
THOI_GIAN_CHO = 30
NGHI_GIUA_CAC_LAN = 2

VONG_DAU = {
    "Match for third place": "Third-place match",
    "3rd Place Final": "Third-place match",
}
SB_LOAI_SU_KIEN = ("Shot", "Pass", "Own Goal Against")

BANG_CAN_THIET = {
    "competitions": ["id", "name", "season", "source_type", "source_id", "imported_at"],
    "teams": ["id", "name", "country", "source_type", "source_id", "edited"],
    "players": ["id", "name", "position", "source_type", "source_id", "edited"],
    "team_players": ["competition_id", "team_id", "player_id"],
    "team_groups": ["competition_id", "team_id", "group_name"],
    "matches": [
        "id",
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
        "source_type",
    ],
    "match_events": [
        "id",
        "match_id",
        "team_id",
        "player_id",
        "type",
        "minute",
        "period",
        "outcome",
        "xg",
        "own_goal",
        "source_type",
    ],
    "event_coverage": ["match_id", "events_count", "imported_at"],
    "import_logs": ["started_at", "source", "status", "rows_count", "details"],
    "data_sources": ["url", "downloaded_at", "sha256", "cache_path"],
}


# ---------------------------------------------------------------------------
# 1. Tải dữ liệu, cache và SHA256
# ---------------------------------------------------------------------------


def bay_gio():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def tinh_sha256(noi_dung):
    return hashlib.sha256(noi_dung).hexdigest()


def tai_url(url):
    """Tải nội dung URL, thử lại tối đa SO_LAN_THU lần khi lỗi mạng tạm thời."""
    loi_cuoi = None
    for lan in range(1, SO_LAN_THU + 1):
        try:
            yeu_cau = urllib.request.Request(
                url, headers={"User-Agent": "Football-Analytics-ETL"}
            )
            with urllib.request.urlopen(yeu_cau, timeout=THOI_GIAN_CHO) as phan_hoi:
                return phan_hoi.read()
        except urllib.error.HTTPError as loi:
            # 404, 403... là lỗi cố định: thử lại cũng không khỏi nên dừng ngay.
            if loi.code < 500 and loi.code != 429:
                raise ValueError(f"Nguồn trả về lỗi HTTP {loi.code} cho {url}") from loi
            loi_cuoi = loi
        except (
            urllib.error.URLError,
            http.client.HTTPException,
            TimeoutError,
            ConnectionError,
        ) as loi:
            loi_cuoi = loi
        if lan < SO_LAN_THU:
            time.sleep(NGHI_GIUA_CAC_LAN * lan)
    raise ValueError(
        f"Không tải được {url} sau {SO_LAN_THU} lần thử ({loi_cuoi}). "
        "Kiểm tra Internet hoặc chạy chế độ offline với cache có sẵn."
    )


def doc_json(noi_dung):
    """Trả về dữ liệu JSON, hoặc None nếu nội dung hỏng."""
    try:
        return json.loads(noi_dung.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None


def doc_thong_tin_cache():
    file_info = RAW_DIR / TEN_FILE_THONG_TIN_CACHE
    if not file_info.exists():
        return {}
    return doc_json(file_info.read_bytes()) or {}


def ghi_file_an_toan(file_dich, noi_dung):
    """Ghi ra file tạm rồi mới đổi tên, để file cũ không bị hỏng nếu ghi dở."""
    file_dich.parent.mkdir(parents=True, exist_ok=True)
    file_tam = file_dich.with_name(file_dich.name + ".tmp")
    file_tam.write_bytes(noi_dung)
    os.replace(file_tam, file_dich)


def luu_cache(ten_cache, url, noi_dung, thoi_diem_tai):
    ghi_file_an_toan(RAW_DIR / ten_cache, noi_dung)
    thong_tin = doc_thong_tin_cache()
    thong_tin[ten_cache] = {
        "url": url,
        "downloaded_at": thoi_diem_tai,
        "sha256": tinh_sha256(noi_dung),
    }
    noi_dung_info = json.dumps(thong_tin, ensure_ascii=False, indent=2, sort_keys=True)
    ghi_file_an_toan(RAW_DIR / TEN_FILE_THONG_TIN_CACHE, noi_dung_info.encode("utf-8"))


def lay_json(url, ten_cache, refresh=False, offline=False):
    """Lấy dữ liệu JSON từ cache hoặc từ Internet.

    Trả về (du_lieu, nguon); nguon là thông tin để ghi vào bảng data_sources.
    """
    if refresh and offline:
        raise ValueError("Không thể vừa tải mới (refresh) vừa chạy offline.")
    file_cache = RAW_DIR / ten_cache
    duong_dan_cache = (
        file_cache.relative_to(ROOT).as_posix()
        if file_cache.is_relative_to(ROOT)
        else str(file_cache)
    )

    if not refresh and file_cache.exists():
        noi_dung = file_cache.read_bytes()
        du_lieu = doc_json(noi_dung)
        if du_lieu is not None:
            sha = tinh_sha256(noi_dung)
            da_ghi = doc_thong_tin_cache().get(ten_cache, {})
            # Chỉ tin thời điểm tải đã ghi nếu file cache vẫn đúng là nội dung đã tải lúc đó.
            thoi_diem_tai = da_ghi.get("downloaded_at") if da_ghi.get("sha256") == sha else None
            return du_lieu, {
                "url": url,
                "downloaded_at": thoi_diem_tai,
                "sha256": sha,
                "cache_path": duong_dan_cache,
                "tu_cache": True,
            }
        if offline:
            raise ValueError(
                f"File cache {duong_dan_cache} bị hỏng (không phải JSON hợp lệ). "
                "Hãy chạy lại khi có Internet với tùy chọn tải mới."
            )

    if offline:
        raise ValueError(
            f"Chưa có cache {duong_dan_cache}. Hãy chạy một lần khi có Internet để tải dữ liệu."
        )

    noi_dung = tai_url(url)
    thoi_diem_tai = bay_gio()
    du_lieu = doc_json(noi_dung)
    if du_lieu is None:
        raise ValueError(f"Dữ liệu tải từ {url} không phải JSON hợp lệ; giữ nguyên cache cũ.")
    luu_cache(ten_cache, url, noi_dung, thoi_diem_tai)
    return du_lieu, {
        "url": url,
        "downloaded_at": thoi_diem_tai,
        "sha256": tinh_sha256(noi_dung),
        "cache_path": duong_dan_cache,
        "tu_cache": False,
    }


# ---------------------------------------------------------------------------
# 2. Chuẩn hóa dữ liệu OpenFootball
# ---------------------------------------------------------------------------


def tao_slug(van_ban):
    """'Ángel Di María' -> 'angel-di-maria' (dùng để tạo ID ổn định)."""
    khong_dau = (
        unicodedata.normalize("NFKD", str(van_ban)).encode("ascii", "ignore").decode("ascii")
    )
    ky_tu = [c if c.isalnum() else "-" for c in khong_dau.lower()]
    return "-".join(phan for phan in "".join(ky_tu).split("-") if phan)


def tao_goi_rong(giai):
    """Gói dữ liệu đã chuẩn hóa. Dùng dict theo khóa để một đội/cầu thủ xuất hiện
    nhiều lần trong nguồn vẫn chỉ được ghi một lần."""
    return {
        "competition": giai,
        "teams": {},
        "players": {},
        "team_players": {},
        "team_groups": {},
        "matches": [],
        "events": [],
        "tran_chi_tiet": {},
    }


def kiem_tra_openfootball(du_lieu):
    if not isinstance(du_lieu, dict) or not isinstance(du_lieu.get("matches"), list):
        raise ValueError("File OpenFootball không đúng cấu trúc: thiếu danh sách 'matches'.")
    for so_thu_tu, tran in enumerate(du_lieu["matches"], start=1):
        thieu = [k for k in ("date", "team1", "team2", "score") if k not in tran]
        if thieu:
            raise ValueError(f"Trận thứ {so_thu_tu} trong OpenFootball thiếu trường {thieu}.")


def ty_so_openfootball(score):
    """Trả về (bàn nhà, bàn khách, luân lưu nhà, luân lưu khách).

    OpenFootball ghi tỷ số 2 kiểu: [0, 0] hoặc {"ft": [...], "et": [...], "p": [...]}.
    Tỷ số chính thức lấy hiệp phụ (et) nếu có, không cộng luân lưu (p).
    """
    if isinstance(score, list):
        return score[0], score[1], None, None
    chinh = score.get("et") or score.get("ft")
    luan_luu = score.get("p") or [None, None]
    return chinh[0], chinh[1], luan_luu[0], luan_luu[1]


def phut_openfootball(phut):
    """'90+9' -> (99, 2); '108' -> (108, 4). Kỳ suy ra từ phút gốc trước dấu '+'."""
    phan = str(phut).split("+")
    goc = int(phan[0])
    them = int(phan[1]) if len(phan) > 1 else 0
    if goc <= 45:
        ky = 1
    elif goc <= 90:
        ky = 2
    elif goc <= 105:
        ky = 3
    else:
        ky = 4
    return goc + them, ky


def them_doi_openfootball(goi, ten_doi):
    doi_id = "of:team:" + tao_slug(ten_doi)
    goi["teams"][doi_id] = {
        "id": doi_id,
        "name": ten_doi,
        "country": ten_doi,
        "source_type": "openfootball",
        "source_id": ten_doi,
        "edited": 0,
    }
    return doi_id


def _anh_xa_ten_ngan_openfootball(du_lieu):
    """Gom tên rút gọn 1 từ (ví dụ 'Mbappé', 'Rashford') về tên đầy đủ duy nhất trong cùng đội."""
    ten_theo_doi = {}
    for tran in du_lieu["matches"]:
        nha_id = "of:team:" + tao_slug(tran["team1"])
        khach_id = "of:team:" + tao_slug(tran["team2"])
        for ds_ban, doi_ghi, doi_kia in (
            (tran.get("goals1", []), nha_id, khach_id),
            (tran.get("goals2", []), khach_id, nha_id),
        ):
            for ban in ds_ban:
                doi_ct = doi_kia if ban.get("owngoal") else doi_ghi
                ten_theo_doi.setdefault(doi_ct, set()).add(ban["name"])

    anh_xa = {}
    for doi_ct, ds_ten in ten_theo_doi.items():
        ten_day_du = [t for t in ds_ten if len(t.split()) >= 2]
        for ten in ds_ten:
            if len(ten.split()) != 1:
                continue
            slug_ngan = tao_slug(ten)
            ung_vien = [
                t for t in ten_day_du if tao_slug(t.split()[-1]) == slug_ngan
            ]
            if len(ung_vien) == 1:
                anh_xa[(doi_ct, ten)] = ung_vien[0]
    return anh_xa


def chuan_hoa_ban_thang_openfootball(
    goi, tran_id, ma_tran, ben, ban_thang, doi_ghi, doi_kia, anh_xa_ten=None, comp_id=OF_GIAI
):
    """Tạo cầu thủ + sự kiện từ danh sách goals1/goals2 của một trận."""
    for so_thu_tu, ban in enumerate(ban_thang, start=1):
        phan_luoi = bool(ban.get("owngoal"))
        # Bàn phản lưới nằm trong danh sách của đội được hưởng,
        # nhưng cầu thủ ghi bàn thuộc đội kia; team_id luôn là đội của cầu thủ.
        doi_cau_thu = doi_kia if phan_luoi else doi_ghi
        ten_chuan = (anh_xa_ten or {}).get((doi_cau_thu, ban["name"]), ban["name"])
        slug_doi = doi_cau_thu.removeprefix("of:team:")
        cau_thu_id = f"of:player:{slug_doi}:{tao_slug(ten_chuan)}"
        goi["players"][cau_thu_id] = {
            "id": cau_thu_id,
            "name": ten_chuan,
            "position": "",
            "source_type": "openfootball",
            "source_id": f"{slug_doi}|{ten_chuan}",
            "edited": 0,
        }
        goi["team_players"][(comp_id, cau_thu_id)] = {
            "competition_id": comp_id,
            "team_id": doi_cau_thu,
            "player_id": cau_thu_id,
        }
        phut, ky = phut_openfootball(ban["minute"])
        ket_qua = (
            "Own Goal" if phan_luoi else ("Penalty Goal" if ban.get("penalty") else "Goal")
        )
        goi["events"].append(
            {
                "id": f"of:ev:{ma_tran}:{ben}:{so_thu_tu}",
                "match_id": tran_id,
                "team_id": doi_cau_thu,
                "player_id": cau_thu_id,
                "type": "Goal",
                "minute": phut,
                "period": ky,
                "outcome": ket_qua,
                "xg": None,
                "own_goal": int(phan_luoi),
                "source_type": "openfootball",
            }
        )


def chuan_hoa_openfootball(du_lieu):
    goi = tao_goi_rong(
        {
            "id": OF_GIAI,
            "name": f"{du_lieu.get('name', 'World Cup 2022')} · OpenFootball",
            "season": "2022",
            "source_type": "openfootball",
            "source_id": "worldcup.json/2022",
            "imported_at": bay_gio(),
        }
    )
    anh_xa_ten = _anh_xa_ten_ngan_openfootball(du_lieu)
    for tran in du_lieu["matches"]:
        nha_id = them_doi_openfootball(goi, tran["team1"])
        khach_id = them_doi_openfootball(goi, tran["team2"])
        ma_tran = f"{tran['date']}:{tao_slug(tran['team1'])}-{tao_slug(tran['team2'])}"
        tran_id = "of:m:" + ma_tran
        ban_nha, ban_khach, pen_nha, pen_khach = ty_so_openfootball(tran["score"])
        bang = tran.get("group")
        goi["matches"].append(
            {
                "id": tran_id,
                "competition_id": OF_GIAI,
                "date": tran["date"],
                "stage": "Group Stage"
                if bang
                else VONG_DAU.get(tran.get("round"), tran.get("round")),
                "group_name": bang,
                "home_id": nha_id,
                "away_id": khach_id,
                "home_score": ban_nha,
                "away_score": ban_khach,
                "home_pen": pen_nha,
                "away_pen": pen_khach,
                "source_type": "openfootball",
            }
        )
        if bang:
            for doi_id in (nha_id, khach_id):
                goi["team_groups"][(OF_GIAI, doi_id)] = {
                    "competition_id": OF_GIAI,
                    "team_id": doi_id,
                    "group_name": bang,
                }
        chuan_hoa_ban_thang_openfootball(
            goi, tran_id, ma_tran, 1, tran.get("goals1", []), nha_id, khach_id, anh_xa_ten, comp_id=OF_GIAI
        )
        chuan_hoa_ban_thang_openfootball(
            goi, tran_id, ma_tran, 2, tran.get("goals2", []), khach_id, nha_id, anh_xa_ten, comp_id=OF_GIAI
        )
        goi["tran_chi_tiet"][tran_id] = None
    return goi


# ---------------------------------------------------------------------------
# 3. Chuẩn hóa dữ liệu StatsBomb
# ---------------------------------------------------------------------------


def kiem_tra_danh_sach(du_lieu, ten):
    if not isinstance(du_lieu, list):
        raise ValueError(f"Dữ liệu StatsBomb '{ten}' không đúng cấu trúc (cần là danh sách).")


def tim_giai_statsbomb(ds_giai):
    kiem_tra_danh_sach(ds_giai, "competitions.json")
    for giai in ds_giai:
        if (
            giai.get("competition_id") == SB_COMPETITION_ID
            and giai.get("season_id") == SB_SEASON_ID
        ):
            return giai
    raise ValueError(
        f"Không tìm thấy giải {SB_COMPETITION_ID}/{SB_SEASON_ID} "
        "trong competitions.json của StatsBomb."
    )


def chon_tran_statsbomb(ds_tran, limit):
    """Sắp trận theo ngày, giờ, match_id rồi lấy limit trận đầu; limit None/<=0 là lấy hết."""
    if limit is not None and (isinstance(limit, bool) or not isinstance(limit, int)):
        raise ValueError("Số trận StatsBomb (limit) phải là số nguyên.")
    da_sap = sorted(
        ds_tran, key=lambda t: (t["match_date"], t.get("kick_off") or "", t["match_id"])
    )
    if limit is None or limit <= 0:
        return da_sap
    return da_sap[:limit]


def chuan_hoa_tran_statsbomb(goi, tran):
    nha, khach = tran["home_team"], tran["away_team"]
    doi_ids = []
    for doi_id, ten, quoc_gia in (
        (nha["home_team_id"], nha["home_team_name"], nha.get("country", {}).get("name")),
        (khach["away_team_id"], khach["away_team_name"], khach.get("country", {}).get("name")),
    ):
        ma = f"sb:team:{doi_id}"
        goi["teams"][ma] = {
            "id": ma,
            "name": ten,
            "country": quoc_gia or ten,
            "source_type": "statsbomb",
            "source_id": str(doi_id),
            "edited": 0,
        }
        doi_ids.append(ma)
    vong = tran["competition_stage"]["name"]
    chu_bang = nha.get("home_team_group") or khach.get("away_team_group")
    bang = f"Group {chu_bang}" if vong == "Group Stage" and chu_bang else None
    # Không có home_pen/away_pen: metadata StatsBomb không có tỷ số luân lưu,
    # luân lưu chỉ tính được từ event kỳ 5 (xem chuan_hoa_su_kien_statsbomb).
    goi["matches"].append(
        {
            "id": f"sb:m:{tran['match_id']}",
            "competition_id": SB_GIAI,
            "date": tran["match_date"],
            "stage": VONG_DAU.get(vong, vong),
            "group_name": bang,
            "home_id": doi_ids[0],
            "away_id": doi_ids[1],
            "home_score": tran["home_score"],
            "away_score": tran["away_score"],
            "source_type": "statsbomb",
        }
    )
    if bang:
        for ma in doi_ids:
            goi["team_groups"][(SB_GIAI, ma)] = {
                "competition_id": SB_GIAI,
                "team_id": ma,
                "group_name": bang,
            }


def them_cau_thu_statsbomb(goi, cau_thu_id, ten, doi_id, vi_tri=""):
    ma = f"sb:player:{cau_thu_id}"
    if ma not in goi["players"]:
        goi["players"][ma] = {
            "id": ma,
            "name": ten,
            "position": vi_tri,
            "source_type": "statsbomb",
            "source_id": str(cau_thu_id),
            "edited": 0,
        }
        goi["team_players"][(SB_GIAI, ma)] = {
            "competition_id": SB_GIAI,
            "team_id": f"sb:team:{doi_id}",
            "player_id": ma,
        }
    return ma


def chuan_hoa_doi_hinh_statsbomb(goi, doi_hinh):
    kiem_tra_danh_sach(doi_hinh, "lineups")
    for doi in doi_hinh:
        for cau_thu in doi.get("lineup", []):
            vi_tri = cau_thu["positions"][0]["position"] if cau_thu.get("positions") else ""
            ten = cau_thu.get("player_nickname") or cau_thu["player_name"]
            them_cau_thu_statsbomb(goi, cau_thu["player_id"], ten, doi["team_id"], vi_tri)


def ket_qua_su_kien_statsbomb(su_kien):
    loai = su_kien["type"]["name"]
    if loai == "Shot":
        return su_kien["shot"]["outcome"]["name"]
    if loai == "Pass":
        # StatsBomb bỏ trống pass.outcome khi đường chuyền thành công.
        return su_kien["pass"].get("outcome", {}).get("name", "Complete")
    return "Own Goal"


def chuan_hoa_su_kien_statsbomb(goi, su_kien_tran, tran):
    """Lấy event Shot / Pass / Own Goal Against của một trận và tính tỷ số luân lưu từ kỳ 5."""
    kiem_tra_danh_sach(su_kien_tran, "events")
    tran_id = f"sb:m:{tran['match_id']}"
    nha_id, khach_id = tran["home_team"]["home_team_id"], tran["away_team"]["away_team_id"]
    luan_luu = {nha_id: 0, khach_id: 0}
    co_ky_5 = False
    so_su_kien = 0
    for su_kien in su_kien_tran:
        loai = su_kien["type"]["name"]
        if loai not in SB_LOAI_SU_KIEN:
            continue
        ket_qua = ket_qua_su_kien_statsbomb(su_kien)
        doi_id = su_kien["team"]["id"]
        cau_thu_id = None
        if su_kien.get("player"):
            cau_thu_id = them_cau_thu_statsbomb(
                goi, su_kien["player"]["id"], su_kien["player"]["name"], doi_id
            )
        if su_kien["period"] == 5 and loai == "Shot":
            co_ky_5 = True
            if ket_qua == "Goal":
                luan_luu[doi_id] += 1
        goi["events"].append(
            {
                "id": f"sb:ev:{su_kien['id']}",
                "match_id": tran_id,
                "team_id": f"sb:team:{doi_id}",
                "player_id": cau_thu_id,
                "type": loai,
                "minute": su_kien["minute"],
                "period": su_kien["period"],
                "outcome": ket_qua,
                "xg": su_kien["shot"].get("statsbomb_xg") if loai == "Shot" else None,
                "own_goal": int(loai == "Own Goal Against"),
                "source_type": "statsbomb",
            }
        )
        so_su_kien += 1
    goi["tran_chi_tiet"][tran_id] = {
        "home_pen": luan_luu[nha_id] if co_ky_5 else None,
        "away_pen": luan_luu[khach_id] if co_ky_5 else None,
        "events_count": so_su_kien,
    }


# ---------------------------------------------------------------------------
# 4. Ghi vào SQLite
# ---------------------------------------------------------------------------


def kiem_tra_database(path):
    """Báo lỗi dễ hiểu nếu database chưa có hoặc thiếu bảng/cột mà ETL cần (phần của Backend 3).

    Gọi trước khi tải dữ liệu để không mất công tải rồi mới phát hiện lỗi.
    Không tự tạo file database: việc khởi tạo thuộc về Backend 3 (init_db).
    """
    file_db = Path(path or db_path())
    if not file_db.exists():
        raise ValueError(
            f"Chưa có file database {file_db}. "
            "Cần khởi tạo database (init_db của Backend 3) trước."
        )
    thieu = []
    with connect(file_db) as con:
        for bang, cac_cot in BANG_CAN_THIET.items():
            cot_co = {dong[1] for dong in con.execute(f"PRAGMA table_info({bang})")}
            if not cot_co:
                thieu.append(f"bảng {bang}")
            else:
                thieu += [f"{bang}.{cot}" for cot in cac_cot if cot not in cot_co]
    if thieu:
        raise ValueError(
            "Database chưa sẵn sàng cho ETL, còn thiếu: "
            + ", ".join(thieu)
            + ". Cần Backend 3 hoàn thiện backend/database/schema.sql."
        )


def luu_ban_ghi(con, bang, ban_ghi, giu_ban_da_sua=False):
    """Thêm mới hoặc cập nhật một bản ghi theo cột id (upsert).

    Trả về 'them', 'cap_nhat', 'khong_doi' hoặc 'giu_ban_da_sua'.
    """
    if bang not in BANG_CAN_THIET:
        raise ValueError(f"Bảng không hợp lệ: {bang}")
    cu = con.execute(f"SELECT * FROM {bang} WHERE id = ?", (ban_ghi["id"],)).fetchone()
    if cu is None:
        cac_cot = ", ".join(ban_ghi)
        dau_hoi = ", ".join("?" for _ in ban_ghi)
        con.execute(
            f"INSERT INTO {bang} ({cac_cot}) VALUES ({dau_hoi})", tuple(ban_ghi.values())
        )
        return "them"
    # Người dùng đã sửa bản ghi này trên giao diện (edited=1): không ghi đè bằng dữ liệu nguồn.
    if giu_ban_da_sua and cu["edited"] == 1:
        return "giu_ban_da_sua"
    thay_doi = {cot: gia_tri for cot, gia_tri in ban_ghi.items() if cu[cot] != gia_tri}
    if not thay_doi:
        return "khong_doi"
    cau_set = ", ".join(f"{cot} = ?" for cot in thay_doi)
    con.execute(
        f"UPDATE {bang} SET {cau_set} WHERE id = ?", (*thay_doi.values(), ban_ghi["id"])
    )
    return "cap_nhat"


def them_neu_chua_co(con, bang, ban_ghi, cot_khoa):
    """Dùng cho bảng liên kết không có cột id (team_players, team_groups)."""
    dieu_kien = " AND ".join(f"{cot} = ?" for cot in cot_khoa)
    da_co = con.execute(
        f"SELECT 1 FROM {bang} WHERE {dieu_kien}", tuple(ban_ghi[c] for c in cot_khoa)
    ).fetchone()
    if da_co:
        return "khong_doi"
    cac_cot = ", ".join(ban_ghi)
    dau_hoi = ", ".join("?" for _ in ban_ghi)
    con.execute(f"INSERT INTO {bang} ({cac_cot}) VALUES ({dau_hoi})", tuple(ban_ghi.values()))
    return "them"


def xoa_su_kien_cu(con, tran_id, nguon, id_moi):
    """Xóa event của trận này (cùng nguồn) không còn trong snapshot mới.

    Ví dụ: snapshot mới không còn kỳ 5 thì các cú sút luân lưu cũ bị xóa.
    Chỉ đụng tới đúng trận đang đồng bộ và đúng nguồn, không chạm dữ liệu thủ công.
    """
    cu = con.execute(
        "SELECT id FROM match_events WHERE match_id = ? AND source_type = ?", (tran_id, nguon)
    )
    can_xoa = [(dong["id"],) for dong in cu if dong["id"] not in id_moi]
    con.executemany("DELETE FROM match_events WHERE id = ?", can_xoa)
    return len(can_xoa)


def luu_nguon_du_lieu(con, nguon):
    """Mỗi URL giữ một dòng trong data_sources, cập nhật theo lần lấy gần nhất."""
    gia_tri = (nguon["downloaded_at"], nguon["sha256"], nguon["cache_path"])
    da_co = con.execute("SELECT 1 FROM data_sources WHERE url = ?", (nguon["url"],)).fetchone()
    if da_co:
        con.execute(
            "UPDATE data_sources SET downloaded_at = ?, sha256 = ?, cache_path = ? WHERE url = ?",
            (*gia_tri, nguon["url"]),
        )
    else:
        con.execute(
            "INSERT INTO data_sources (downloaded_at, sha256, cache_path, url) "
            "VALUES (?, ?, ?, ?)",
            (*gia_tri, nguon["url"]),
        )


def dem(thong_ke, bang, trang_thai, so_luong=1):
    thong_ke.setdefault(bang, {})
    thong_ke[bang][trang_thai] = thong_ke[bang].get(trang_thai, 0) + so_luong


def nhap_du_lieu_vao_db(con, goi):
    """Ghi gói dữ liệu đã chuẩn hóa vào SQLite theo đúng thứ tự khóa ngoại."""
    thong_ke = {}
    dem(thong_ke, "competitions", luu_ban_ghi(con, "competitions", goi["competition"]))
    for doi in goi["teams"].values():
        dem(thong_ke, "teams", luu_ban_ghi(con, "teams", doi, giu_ban_da_sua=True))
    for cau_thu in goi["players"].values():
        dem(thong_ke, "players", luu_ban_ghi(con, "players", cau_thu, giu_ban_da_sua=True))
    for lien_ket in goi["team_players"].values():
        dem(
            thong_ke,
            "team_players",
            them_neu_chua_co(con, "team_players", lien_ket, ["competition_id", "player_id"]),
        )
    for lien_ket in goi["team_groups"].values():
        dem(
            thong_ke,
            "team_groups",
            them_neu_chua_co(con, "team_groups", lien_ket, ["competition_id", "team_id"]),
        )
    for tran in goi["matches"]:
        dem(thong_ke, "matches", luu_ban_ghi(con, "matches", tran))
    for su_kien in goi["events"]:
        dem(thong_ke, "match_events", luu_ban_ghi(con, "match_events", su_kien))

    nguon = goi["competition"]["source_type"]
    id_moi = {su_kien["id"] for su_kien in goi["events"]}
    for tran_id, chi_tiet in goi["tran_chi_tiet"].items():
        so_xoa = xoa_su_kien_cu(con, tran_id, nguon, id_moi)
        if so_xoa:
            dem(thong_ke, "match_events", "xoa_cu", so_xoa)
        if chi_tiet is not None:
            con.execute(
                "UPDATE matches SET home_pen = ?, away_pen = ? WHERE id = ?",
                (chi_tiet["home_pen"], chi_tiet["away_pen"], tran_id),
            )
            con.execute("DELETE FROM event_coverage WHERE match_id = ?", (tran_id,))
            cov_cols = {row[1] for row in con.execute("PRAGMA table_info(event_coverage)")}
            if {"source", "has_lineups", "has_events"}.issubset(cov_cols):
                con.execute(
                    "INSERT INTO event_coverage (match_id, source, has_lineups, has_events, events_count, imported_at) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (tran_id, nguon, 1, 1, chi_tiet["events_count"], goi["competition"]["imported_at"]),
                )
            else:
                con.execute(
                    "INSERT INTO event_coverage (match_id, events_count, imported_at) "
                    "VALUES (?, ?, ?)",
                    (tran_id, chi_tiet["events_count"], goi["competition"]["imported_at"]),
                )
    return thong_ke


def ghi_nhat_ky(path, nguon, bat_dau, trang_thai, so_dong, chi_tiet):
    """Ghi một dòng import_logs bằng kết nối riêng, để vẫn ghi được khi lần nhập bị rollback."""
    if not Path(path or db_path()).exists():
        return
    try:
        with connect(path) as con:
            con.execute(
                "INSERT INTO import_logs (started_at, source, status, rows_count, details) "
                "VALUES (?, ?, ?, ?, ?)",
                (bat_dau, nguon, trang_thai, so_dong, json.dumps(chi_tiet, ensure_ascii=False)),
            )
    except sqlite3.Error:
        # Database chưa có bảng import_logs: không che mất lỗi gốc của lần nhập.
        pass


def tong_so_dong_thay_doi(thong_ke):
    return sum(
        so
        for bang in thong_ke.values()
        for trang_thai, so in bang.items()
        if trang_thai in ("them", "cap_nhat", "xoa_cu")
    )


def chay_co_nhat_ky(path, nguon, cong_viec):
    """Chạy hàm nhập, ghi import_logs 'success' hoặc 'failed' rồi trả kết quả / ném lại lỗi."""
    bat_dau = bay_gio()
    try:
        ket_qua = cong_viec()
    except Exception as loi:
        ghi_nhat_ky(path, nguon, bat_dau, "failed", 0, {"loi": str(loi)})
        raise
    ghi_nhat_ky(path, nguon, bat_dau, "success", ket_qua["so_dong_thay_doi"], ket_qua)
    return ket_qua


# ---------------------------------------------------------------------------
# 5. Hai quy trình nhập
# ---------------------------------------------------------------------------


def nhap_openfootball(path, refresh, offline):
    kiem_tra_database(path)
    du_lieu, nguon = lay_json(
        OPENFOOTBALL_URL, "openfootball/worldcup_2022.json", refresh, offline
    )
    kiem_tra_openfootball(du_lieu)
    goi = chuan_hoa_openfootball(du_lieu)
    with connect(path) as con:
        thong_ke = nhap_du_lieu_vao_db(con, goi)
        luu_nguon_du_lieu(con, nguon)
    return {
        "giai": OF_GIAI,
        "so_tran": len(goi["matches"]),
        "so_doi": len(goi["teams"]),
        "so_ban_thang": sum(t["home_score"] + t["away_score"] for t in goi["matches"]),
        "so_su_kien": len(goi["events"]),
        "dung_cache": nguon["tu_cache"],
        "sha256": nguon["sha256"],
        "thong_ke": thong_ke,
        "so_dong_thay_doi": tong_so_dong_thay_doi(thong_ke),
    }


def nhap_statsbomb(path, limit, refresh, offline, progress):
    kiem_tra_database(path)
    ds_giai, nguon_giai = lay_json(
        f"{STATSBOMB_URL}/competitions.json", "statsbomb/competitions.json", refresh, offline
    )
    giai = tim_giai_statsbomb(ds_giai)
    duong_dan_tran = f"matches/{SB_COMPETITION_ID}/{SB_SEASON_ID}.json"
    ds_tran, nguon_tran = lay_json(
        f"{STATSBOMB_URL}/{duong_dan_tran}",
        f"statsbomb/matches_{SB_COMPETITION_ID}_{SB_SEASON_ID}.json",
        refresh,
        offline,
    )
    kiem_tra_danh_sach(ds_tran, duong_dan_tran)

    goi = tao_goi_rong(
        {
            "id": SB_GIAI,
            "name": f"{giai['competition_name']} {giai['season_name']} · StatsBomb",
            "season": giai["season_name"],
            "source_type": "statsbomb",
            "source_id": f"{SB_COMPETITION_ID}/{SB_SEASON_ID}",
            "imported_at": bay_gio(),
        }
    )
    for tran in ds_tran:
        chuan_hoa_tran_statsbomb(goi, tran)

    cac_nguon = [nguon_giai, nguon_tran]
    tran_chon = chon_tran_statsbomb(ds_tran, limit)
    for so_thu_tu, tran in enumerate(tran_chon, start=1):
        ma = tran["match_id"]
        doi_hinh, nguon_dh = lay_json(
            f"{STATSBOMB_URL}/lineups/{ma}.json",
            f"statsbomb/lineups/{ma}.json",
            refresh,
            offline,
        )
        su_kien, nguon_sk = lay_json(
            f"{STATSBOMB_URL}/events/{ma}.json", f"statsbomb/events/{ma}.json", refresh, offline
        )
        chuan_hoa_doi_hinh_statsbomb(goi, doi_hinh)
        chuan_hoa_su_kien_statsbomb(goi, su_kien, tran)
        cac_nguon += [nguon_dh, nguon_sk]
        if progress is not None:
            progress(so_thu_tu, len(tran_chon))

    with connect(path) as con:
        thong_ke = nhap_du_lieu_vao_db(con, goi)
        for nguon in cac_nguon:
            luu_nguon_du_lieu(con, nguon)
    return {
        "giai": SB_GIAI,
        "so_tran": len(goi["matches"]),
        "so_tran_chi_tiet": len(tran_chon),
        "so_doi": len(goi["teams"]),
        "so_cau_thu": len(goi["players"]),
        "so_su_kien": len(goi["events"]),
        "so_file_tu_cache": sum(1 for n in cac_nguon if n["tu_cache"]),
        "so_file_tai_moi": sum(1 for n in cac_nguon if not n["tu_cache"]),
        "thong_ke": thong_ke,
        "so_dong_thay_doi": tong_so_dong_thay_doi(thong_ke),
    }


def import_openfootball(path=None, refresh: bool = False, offline: bool = False):
    """Tải/đọc cache OpenFootball World Cup 2022 và nạp vào SQLite (idempotent)."""
    return chay_co_nhat_ky(
        path, "openfootball", lambda: nhap_openfootball(path, refresh, offline)
    )


def import_statsbomb(
    path=None, limit: int = 2, refresh: bool = False, progress=None, offline: bool = False
):
    """Tải metadata 64 trận và lineup/event của `limit` trận StatsBomb rồi nạp vào SQLite."""
    return chay_co_nhat_ky(
        path, "statsbomb", lambda: nhap_statsbomb(path, limit, refresh, offline, progress)
    )


# ---------------------------------------------------------------------------
# 6. Hỗ trợ 4 giải VĐQG hàng đầu châu Âu (tự động nhận mùa hiện hành, mặc định 2026/27)
# ---------------------------------------------------------------------------


def current_european_season(now=None) -> tuple[str, str, int]:
    """Xác định mùa giải VĐQG châu Âu hiện hành theo thời gian thực.

    - Từ tháng 8 trở đi: mùa YYYY-(YY+1), ví dụ 2026-27 / 2026/27 (season=2026).
    - Từ tháng 1 đến tháng 7: mùa (YYYY-1)-YY.
    """
    dt = now or datetime.now(timezone.utc)
    start_year = dt.year if dt.month >= 8 else dt.year - 1
    end_short = str(start_year + 1)[2:]
    return f"{start_year}-{end_short}", f"{start_year}/{end_short}", start_year


_SEASON_SLUG, _SEASON_LABEL, _SEASON_YEAR = current_european_season()
_SEASON_FILE_SUFFIX = _SEASON_SLUG.replace("-", "_")

OPENFOOTBALL_LEAGUES = {
    "pl": {
        "comp_id": f"of:epl:{_SEASON_SLUG}",
        "fd_code": "PL",
        "label": f"Premier League {_SEASON_LABEL}",
        "season": _SEASON_LABEL,
        "season_year": _SEASON_YEAR,
        "url": f"https://raw.githubusercontent.com/openfootball/football.json/master/{_SEASON_SLUG}/en.1.json",
        "cache_rel": f"openfootball/pl_{_SEASON_FILE_SUFFIX}.json",
        "is_league": True,
        "relegation_slots": 3,
    },
    "laliga": {
        "comp_id": f"of:laliga:{_SEASON_SLUG}",
        "fd_code": "PD",
        "label": f"La Liga {_SEASON_LABEL}",
        "season": _SEASON_LABEL,
        "season_year": _SEASON_YEAR,
        "url": f"https://raw.githubusercontent.com/openfootball/football.json/master/{_SEASON_SLUG}/es.1.json",
        "cache_rel": f"openfootball/laliga_{_SEASON_FILE_SUFFIX}.json",
        "is_league": True,
        "relegation_slots": 3,
    },
    "seriea": {
        "comp_id": f"of:seriea:{_SEASON_SLUG}",
        "fd_code": "SA",
        "label": f"Serie A {_SEASON_LABEL}",
        "season": _SEASON_LABEL,
        "season_year": _SEASON_YEAR,
        "url": f"https://raw.githubusercontent.com/openfootball/football.json/master/{_SEASON_SLUG}/it.1.json",
        "cache_rel": f"openfootball/seriea_{_SEASON_FILE_SUFFIX}.json",
        "is_league": True,
        "relegation_slots": 3,
    },
    "bundesliga": {
        "comp_id": f"of:bundesliga:{_SEASON_SLUG}",
        "fd_code": "BL1",
        "label": f"Bundesliga {_SEASON_LABEL}",
        "season": _SEASON_LABEL,
        "season_year": _SEASON_YEAR,
        "url": f"https://raw.githubusercontent.com/openfootball/football.json/master/{_SEASON_SLUG}/de.1.json",
        "cache_rel": f"openfootball/bundesliga_{_SEASON_FILE_SUFFIX}.json",
        "is_league": True,
        "relegation_slots": 3,
    },
}


def league_key_for_comp(comp_id: str) -> str | None:
    """Tìm mã giải nội bộ ('pl', 'laliga', 'seriea', 'bundesliga') từ competition_id."""
    cid = str(comp_id or "").lower()
    for key, cfg in OPENFOOTBALL_LEAGUES.items():
        if cfg["comp_id"].lower() == cid or cid.startswith(f"fd:{cfg['fd_code'].lower()}:"):
            return key
    return None


def fd_code_for_comp(comp_id: str) -> str | None:
    """Tìm mã football-data.org ('PL', 'PD', 'SA', 'BL1') từ competition_id."""
    key = league_key_for_comp(comp_id)
    return OPENFOOTBALL_LEAGUES[key]["fd_code"] if key else None


def _chuan_hoa_giai_openfootball(du_lieu, cfg):
    comp_id = cfg["comp_id"]
    is_league = cfg["is_league"]
    goi = tao_goi_rong(
        {
            "id": comp_id,
            "name": f"{du_lieu.get('name', cfg['label'])} · OpenFootball",
            "season": cfg["season"],
            "source_type": "openfootball",
            "source_id": cfg["cache_rel"],
            "imported_at": bay_gio(),
        }
    )
    anh_xa_ten = _anh_xa_ten_ngan_openfootball(du_lieu)
    so_sap_da = 0
    for tran in du_lieu.get("matches", []):
        score = tran.get("score")
        has_score = (isinstance(score, list) and len(score) >= 2) or (
            isinstance(score, dict) and bool(score.get("et") or score.get("ft"))
        )
        nha_id = them_doi_openfootball(goi, tran["team1"])
        khach_id = them_doi_openfootball(goi, tran["team2"])
        if is_league:
            for doi_id in (nha_id, khach_id):
                goi["team_groups"][(comp_id, doi_id)] = {
                    "competition_id": comp_id,
                    "team_id": doi_id,
                    "group_name": "League Table",
                }
        if not has_score:
            so_sap_da += 1
            continue
        ma_tran = f"{comp_id}:{tran['date']}:{tao_slug(tran['team1'])}-{tao_slug(tran['team2'])}"
        tran_id = "of:m:" + ma_tran
        ban_nha, ban_khach, pen_nha, pen_khach = ty_so_openfootball(score)
        bang = "League Table" if is_league else tran.get("group")
        vong = "Group Stage" if (is_league or bang) else VONG_DAU.get(tran.get("round"), tran.get("round") or "Knockout")
        goi["matches"].append(
            {
                "id": tran_id,
                "competition_id": comp_id,
                "date": tran["date"],
                "stage": vong,
                "group_name": bang,
                "home_id": nha_id,
                "away_id": khach_id,
                "home_score": ban_nha,
                "away_score": ban_khach,
                "home_pen": pen_nha,
                "away_pen": pen_khach,
                "source_type": "openfootball",
            }
        )
        if bang and not is_league:
            for doi_id in (nha_id, khach_id):
                goi["team_groups"][(comp_id, doi_id)] = {
                    "competition_id": comp_id,
                    "team_id": doi_id,
                    "group_name": bang,
                }
        chuan_hoa_ban_thang_openfootball(
            goi, tran_id, ma_tran, 1, tran.get("goals1", []), nha_id, khach_id, anh_xa_ten, comp_id=comp_id
        )
        chuan_hoa_ban_thang_openfootball(
            goi, tran_id, ma_tran, 2, tran.get("goals2", []), khach_id, nha_id, anh_xa_ten, comp_id=comp_id
        )
        goi["tran_chi_tiet"][tran_id] = None
    return goi, so_sap_da


def import_openfootball_league(
    league_key: str, path=None, refresh: bool = False, offline: bool = False
):
    """Nạp một giải OpenFootball mùa mới (Premier League 2025/26, La Liga 2025/26, EURO 2024)."""
    if league_key not in OPENFOOTBALL_LEAGUES:
        raise ValueError(f"Không hỗ trợ giải đấu: {league_key}")
    cfg = OPENFOOTBALL_LEAGUES[league_key]

    def _work():
        kiem_tra_database(path)
        du_lieu, nguon = lay_json(cfg["url"], cfg["cache_rel"], refresh, offline)
        if not isinstance(du_lieu, dict) or not isinstance(du_lieu.get("matches"), list):
            raise ValueError(f"Tệp {cfg['cache_rel']} không đúng cấu trúc OpenFootball.")
        goi, so_sap_da = _chuan_hoa_giai_openfootball(du_lieu, cfg)
        with connect(path) as con:
            thong_ke = nhap_du_lieu_vao_db(con, goi)
            luu_nguon_du_lieu(con, nguon)
        return {
            "giai": cfg["comp_id"],
            "so_tran": len(goi["matches"]),
            "so_tran_sap_da": so_sap_da,
            "so_doi": len(goi["teams"]),
            "so_ban_thang": sum(t["home_score"] + t["away_score"] for t in goi["matches"]),
            "so_su_kien": len(goi["events"]),
            "dung_cache": nguon["tu_cache"],
            "sha256": nguon["sha256"],
            "thong_ke": thong_ke,
            "so_dong_thay_doi": tong_so_dong_thay_doi(thong_ke),
        }

    return chay_co_nhat_ky(path, f"openfootball:{league_key}", _work)


def list_upcoming_fixtures(comp_id: str):
    """Trả về danh sách các trận sắp diễn ra (chưa có tỷ số) từ cache OpenFootball hoặc football-data.org."""
    import pandas as pd

    # 1. Kiểm tra cache lịch sắp đá từ football-data.org trước (nếu có)
    safe_id = tao_slug(comp_id)
    fd_cache = RAW_DIR / "football_data" / f"upcoming_{safe_id}.json"
    if fd_cache.exists():
        rows = doc_json(fd_cache.read_bytes())
        if isinstance(rows, list) and rows:
            return pd.DataFrame(rows).sort_values(["date", "home"]).reset_index(drop=True)

    # 2. Kiểm tra cache OpenFootball
    cfg = next((v for v in OPENFOOTBALL_LEAGUES.values() if v["comp_id"] == comp_id), None)
    if cfg is None:
        return pd.DataFrame(columns=["date", "round", "home", "away"])
    file_cache = RAW_DIR / cfg["cache_rel"]
    if not file_cache.exists():
        return pd.DataFrame(columns=["date", "round", "home", "away"])
    du_lieu = doc_json(file_cache.read_bytes())
    if not isinstance(du_lieu, dict):
        return pd.DataFrame(columns=["date", "round", "home", "away"])

    rows = []
    for tran in du_lieu.get("matches", []):
        score = tran.get("score")
        has_score = (isinstance(score, list) and len(score) >= 2) or (
            isinstance(score, dict) and bool(score.get("et") or score.get("ft"))
        )
        if not has_score:
            rows.append(
                {
                    "date": str(tran.get("date", "")),
                    "round": str(tran.get("round", "")),
                    "home": str(tran.get("team1", "")),
                    "away": str(tran.get("team2", "")),
                }
            )
    if not rows:
        return pd.DataFrame(columns=["date", "round", "home", "away"])
    return pd.DataFrame(rows).sort_values(["date", "home"]).reset_index(drop=True)


# ---------------------------------------------------------------------------
# 7. Nguồn dữ liệu Real-time football-data.org API v4
# ---------------------------------------------------------------------------

FOOTBALL_DATA_API_URL = "https://api.football-data.org/v4"
FOOTBALL_DATA_LEAGUES = {
    "PL": {"name": "Premier League", "is_league": True},
    "PD": {"name": "La Liga (Primera División)", "is_league": True},
    "SA": {"name": "Serie A", "is_league": True},
    "BL1": {"name": "Bundesliga", "is_league": True},
}

_FD_STAGE_MAP = {
    "REGULAR_SEASON": "Group Stage",
    "LEAGUE_STAGE": "Group Stage",
    "GROUP_STAGE": "Group Stage",
    "LAST_16": "Round of 16",
    "ROUND_OF_16": "Round of 16",
    "QUARTER_FINALS": "Quarter-finals",
    "SEMI_FINALS": "Semi-finals",
    "THIRD_PLACE": "Third-place match",
    "FINAL": "Final",
}


def _tai_football_data_json(endpoint: str, api_key: str, timeout: int = 10) -> dict:
    """Gọi API football-data.org v4 có xử lý rõ các lỗi 401/403/429/timeout/mất mạng."""
    key = (api_key or "").strip()
    if not key:
        raise ValueError("Chưa nhập API key của football-data.org.")
    url = f"{FOOTBALL_DATA_API_URL}/{endpoint.lstrip('/')}"
    req = urllib.request.Request(
        url,
        headers={"X-Auth-Token": key, "User-Agent": "MatchData-Football-Analytics"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
    except urllib.error.HTTPError as err:
        if err.code in (401, 403):
            raise ValueError(
                f"API key football-data.org không hợp lệ hoặc chưa mở quyền cho giải này (HTTP {err.code})."
            ) from err
        if err.code == 429:
            raise ValueError(
                "Đã vượt giới hạn 10 yêu cầu/phút của gói miễn phí football-data.org. Vui lòng đợi 60 giây."
            ) from err
        raise ValueError(f"API football-data.org trả về lỗi HTTP {err.code}.") from err
    except (urllib.error.URLError, http.client.HTTPException, TimeoutError, ConnectionError) as err:
        raise ValueError(f"Không kết nối được tới football-data.org ({err}).") from err

    parsed = doc_json(raw)
    if not isinstance(parsed, dict):
        raise ValueError("Phản hồi JSON từ football-data.org không hợp lệ.")
    return parsed


def chuan_hoa_football_data(league_code: str, matches_payload: dict, scorers_payload: dict | None = None):
    """Chuẩn hóa JSON từ football-data.org v4 thành gói SQLite, danh sách lịch sắp đá và trận live."""
    code = league_code.upper().strip()
    cfg = FOOTBALL_DATA_LEAGUES.get(code, {"name": code, "is_league": True})
    is_league = cfg["is_league"]

    comp_meta = matches_payload.get("competition") or {}
    comp_name = comp_meta.get("name") or cfg["name"]
    matches_list = matches_payload.get("matches") or []

    # Suy mùa giải từ trận đầu tiên (ví dụ '2025-08-16' -> '2025/26')
    season_str = "Live"
    if matches_list:
        season_obj = matches_list[0].get("season") or {}
        s_start = str(season_obj.get("startDate") or "")[:4]
        s_end = str(season_obj.get("endDate") or "")[:4]
        if s_start and s_end and s_start != s_end:
            season_str = f"{s_start}/{s_end[2:]}"
        elif s_start:
            season_str = s_start

    comp_id = f"fd:{code.lower()}:{tao_slug(season_str)}"
    goi = tao_goi_rong(
        {
            "id": comp_id,
            "name": f"{comp_name} {season_str} (Live)",
            "season": season_str,
            "source_type": "openfootball",
            "source_id": f"fd:{code}:{season_str}",
            "imported_at": bay_gio(),
        }
    )

    upcoming_rows = []
    live_rows = []
    team_latest_match = {}

    for m in matches_list:
        status = str(m.get("status") or "").upper()
        ht = m.get("homeTeam") or {}
        at = m.get("awayTeam") or {}
        h_name = (ht.get("shortName") or ht.get("name") or "").strip()
        a_name = (at.get("shortName") or at.get("name") or "").strip()
        if not h_name or not a_name:
            continue

        utc_date = str(m.get("utcDate") or "")[:10]
        if len(utc_date) != 10:
            continue

        matchday = m.get("matchday")
        raw_stage = str(m.get("stage") or "REGULAR_SEASON").upper()
        stage = "Group Stage" if is_league else _FD_STAGE_MAP.get(raw_stage, raw_stage.replace("_", " ").title())
        round_lbl = f"Matchday {matchday}" if matchday else stage

        score_obj = m.get("score") or {}
        ft = score_obj.get("fullTime") or {}
        pen = score_obj.get("penalties") or {}
        hs, as_ = ft.get("home"), ft.get("away")

        if status in ("IN_PLAY", "PAUSED", "HALFTIME"):
            live_rows.append(
                {
                    "id": str(m.get("id", "")),
                    "competition": comp_name,
                    "date": utc_date,
                    "status": status,
                    "minute": m.get("minute") or "",
                    "home": h_name,
                    "away": a_name,
                    "home_score": 0 if hs is None else int(hs),
                    "away_score": 0 if as_ is None else int(as_),
                }
            )
            continue

        if status in ("SCHEDULED", "TIMED", "POSTPONED") or hs is None or as_ is None:
            upcoming_rows.append(
                {"date": utc_date, "round": round_lbl, "home": h_name, "away": a_name}
            )
            continue

        if status != "FINISHED":
            continue

        h_src_id = f"fd:{ht.get('id', tao_slug(h_name))}"
        a_src_id = f"fd:{at.get('id', tao_slug(a_name))}"
        h_id = f"fd:team:{ht.get('id', tao_slug(h_name))}"
        a_id = f"fd:team:{at.get('id', tao_slug(a_name))}"

        for tid, tname, tsrc in ((h_id, h_name, h_src_id), (a_id, a_name, a_src_id)):
            goi["teams"][tid] = {
                "id": tid,
                "name": tname,
                "country": tname,
                "source_type": "openfootball",
                "source_id": tsrc,
                "edited": 0,
            }

        raw_group = m.get("group")
        group_name = "League Table" if is_league else (str(raw_group).replace("_", " ").title() if raw_group else None)
        if group_name:
            for tid in (h_id, a_id):
                goi["team_groups"][(comp_id, tid)] = {
                    "competition_id": comp_id,
                    "team_id": tid,
                    "group_name": group_name,
                }

        hp = pen.get("home")
        ap = pen.get("away")
        if hp is not None and ap is not None and (int(hs) != int(as_) or int(hp) == int(ap) or stage == "Group Stage"):
            hp = ap = None

        tran_id = f"fd:m:{m.get('id', f'{utc_date}:{tao_slug(h_name)}-{tao_slug(a_name)}')}"
        goi["matches"].append(
            {
                "id": tran_id,
                "competition_id": comp_id,
                "date": utc_date,
                "stage": stage,
                "group_name": group_name,
                "home_id": h_id,
                "away_id": a_id,
                "home_score": int(hs),
                "away_score": int(as_),
                "home_pen": int(hp) if hp is not None else None,
                "away_pen": int(ap) if ap is not None else None,
                "source_type": "openfootball",
            }
        )
        team_latest_match[h_id] = tran_id
        team_latest_match[a_id] = tran_id
        goi["tran_chi_tiet"][tran_id] = None

    # Nạp danh sách cầu thủ & bàn thắng từ endpoint /scorers (nếu có)
    if isinstance(scorers_payload, dict):
        for sc in scorers_payload.get("scorers") or []:
            pl = sc.get("player") or {}
            tm = sc.get("team") or {}
            p_name = str(pl.get("name") or "").strip()
            t_id = f"fd:team:{tm.get('id', '')}"
            if not p_name or t_id not in goi["teams"]:
                continue
            p_id = f"fd:player:{pl.get('id', tao_slug(p_name))}"
            goi["players"][p_id] = {
                "id": p_id,
                "name": p_name,
                "position": str(pl.get("position") or pl.get("section") or ""),
                "source_type": "openfootball",
                "source_id": f"fd:{pl.get('id', tao_slug(p_name))}",
                "edited": 0,
            }
            goi["team_players"][(comp_id, p_id)] = {
                "competition_id": comp_id,
                "team_id": t_id,
                "player_id": p_id,
            }
            goals_cnt = int(sc.get("goals") or 0)
            ref_match = team_latest_match.get(t_id)
            if ref_match and goals_cnt > 0:
                for g_idx in range(1, goals_cnt + 1):
                    goi["events"].append(
                        {
                            "id": f"fd:ev:{comp_id}:{p_id}:{g_idx}",
                            "match_id": ref_match,
                            "team_id": t_id,
                            "player_id": p_id,
                            "type": "Goal",
                            "minute": 45,
                            "period": 1,
                            "outcome": "Goal",
                            "xg": None,
                            "own_goal": 0,
                            "source_type": "openfootball",
                        }
                    )

    return goi, upcoming_rows, live_rows


def import_football_data_live(league_code: str, api_key: str, path=None, season: int | None = None) -> dict:
    """Đồng bộ trực tiếp giải đấu mùa hiện hành (mặc định 2026/27) từ football-data.org v4 vào SQLite."""
    code = league_code.upper().strip()
    if code not in FOOTBALL_DATA_LEAGUES:
        raise ValueError(f"Mã giải không hỗ trợ: {code}. Hỗ trợ: {', '.join(FOOTBALL_DATA_LEAGUES)}.")
    season_year = int(season) if season is not None else _SEASON_YEAR

    def _work():
        kiem_tra_database(path)
        matches_payload = _tai_football_data_json(f"competitions/{code}/matches?season={season_year}", api_key)
        scorers_payload = None
        try:
            scorers_payload = _tai_football_data_json(
                f"competitions/{code}/scorers?season={season_year}&limit=30", api_key
            )
        except ValueError:
            scorers_payload = None

        goi, upcoming_rows, live_rows = chuan_hoa_football_data(code, matches_payload, scorers_payload)
        with connect(path) as con:
            thong_ke = nhap_du_lieu_vao_db(con, goi)

        safe_id = tao_slug(goi["competition"]["id"])
        ghi_file_an_toan(
            RAW_DIR / "football_data" / f"upcoming_{safe_id}.json",
            json.dumps(upcoming_rows, ensure_ascii=False, indent=2).encode("utf-8"),
        )
        return {
            "giai": goi["competition"]["id"],
            "so_tran": len(goi["matches"]),
            "so_tran_sap_da": len(upcoming_rows),
            "so_tran_live": len(live_rows),
            "so_doi": len(goi["teams"]),
            "so_cau_thu": len(goi["players"]),
            "so_dong_thay_doi": tong_so_dong_thay_doi(thong_ke),
            "thong_ke": thong_ke,
        }

    return chay_co_nhat_ky(path, f"football-data:{code}:{season_year}", _work)


def import_all_top4_leagues(path=None, refresh: bool = False, offline: bool = False, api_key: str = "") -> dict:
    """Đồng bộ trọn bộ 4 giải VĐQG châu Âu mùa hiện hành (PL, La Liga, Serie A, Bundesliga).

    Ưu tiên football-data.org v4 nếu có api_key; tự động dự phòng sang OpenFootball 2026-27 nếu lỗi hoặc không có key.
    """
    summary = {}
    key_clean = (api_key or "").strip()
    for lkey, cfg in OPENFOOTBALL_LEAGUES.items():
        if key_clean and not offline:
            try:
                summary[lkey] = import_football_data_live(cfg["fd_code"], key_clean, path=path)
                continue
            except Exception:
                pass
        summary[lkey] = import_openfootball_league(lkey, path=path, refresh=refresh, offline=offline)
    return summary


def fetch_live_matches(api_key: str, league_code: str | None = None):
    """Lấy danh sách trận đang diễn ra (IN_PLAY/PAUSED/HALFTIME) và trận trong ngày từ football-data.org."""
    import pandas as pd

    cols = ["id", "competition", "date", "status", "minute", "home", "away", "home_score", "away_score"]
    endpoint = f"competitions/{league_code.upper()}/matches" if league_code else "matches"
    payload = _tai_football_data_json(endpoint, api_key, timeout=10)
    today_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    rows = []
    for m in payload.get("matches") or []:
        status = str(m.get("status") or "").upper()
        utc_date = str(m.get("utcDate") or "")[:10]
        if status not in ("IN_PLAY", "PAUSED", "HALFTIME") and utc_date != today_iso:
            continue
        ht = m.get("homeTeam") or {}
        at = m.get("awayTeam") or {}
        ft = (m.get("score") or {}).get("fullTime") or {}
        comp = (m.get("competition") or {}).get("name") or (league_code or "")
        rows.append(
            {
                "id": str(m.get("id", "")),
                "competition": str(comp),
                "date": utc_date,
                "status": status,
                "minute": m.get("minute") or "",
                "home": str(ht.get("shortName") or ht.get("name") or ""),
                "away": str(at.get("shortName") or at.get("name") or ""),
                "home_score": 0 if ft.get("home") is None else int(ft.get("home")),
                "away_score": 0 if ft.get("away") is None else int(ft.get("away")),
            }
        )
    return pd.DataFrame(rows, columns=cols) if rows else pd.DataFrame(columns=cols)
