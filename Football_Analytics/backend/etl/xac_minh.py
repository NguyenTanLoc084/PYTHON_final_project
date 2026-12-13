"""Backend 1 — Đối chiếu hai nguồn và tạo file ánh xạ tên cầu thủ.

Chỉ đọc file cache trong data/raw/ (không tải mạng, không ghi database).
Kết quả dùng cho reports/statsbomb_verification_v2.json và
data/processed/player_aliases.json.
"""

from collections import Counter
from backend.etl import data_loader as dl

# Tên đội khác nhau giữa hai nguồn (đã thấy trực tiếp trong dữ liệu): OpenFootball -> StatsBomb.
TEN_DOI_KHAC_NHAU = {"USA": "United States"}


def doc_cache(ten_cache):
    """Đọc file JSON trong data/raw; trả về (du_lieu, sha256), hoặc (None, None) nếu chưa có."""
    file_cache = dl.RAW_DIR / ten_cache
    if not file_cache.exists():
        return None, None
    noi_dung = file_cache.read_bytes()
    return dl.doc_json(noi_dung), dl.tinh_sha256(noi_dung)


def khoa_tran(ngay, doi_1, doi_2):
    """Khóa để ghép cùng một trận giữa hai nguồn (không phụ thuộc đội nhà/khách)."""
    doi_1 = TEN_DOI_KHAC_NHAU.get(doi_1, doi_1)
    doi_2 = TEN_DOI_KHAC_NHAU.get(doi_2, doi_2)
    return (ngay, *sorted([doi_1, doi_2]))


def dem_ban_tu_su_kien(su_kien_tran, tran):
    """Đếm bàn thắng (kỳ 1–4) và luân lưu (kỳ 5) của từng đội từ event StatsBomb."""
    nha = tran["home_team"]["home_team_id"]
    ban = Counter()
    luan_luu = Counter()
    for su_kien in su_kien_tran:
        loai = su_kien["type"]["name"]
        doi = su_kien["team"]["id"]
        if loai == "Shot" and su_kien["shot"]["outcome"]["name"] == "Goal":
            if su_kien["period"] == 5:
                luan_luu["nha" if doi == nha else "khach"] += 1
            else:
                ban["nha" if doi == nha else "khach"] += 1
        elif loai == "Own Goal Against":
            # Phản lưới: đội của cầu thủ bị thủng lưới, bàn tính cho đội kia.
            ban["khach" if doi == nha else "nha"] += 1
    return ban, luan_luu


def doi_chieu_su_kien(ds_tran):
    """Với các trận đã có event trong cache: tỷ số tính từ event có khớp metadata không."""
    da_kiem_tra, lech, phan_luoi = 0, [], []
    for tran in ds_tran:
        su_kien, _ = doc_cache(f"statsbomb/events/{tran['match_id']}.json")
        if su_kien is None:
            continue
        da_kiem_tra += 1
        ban, _ = dem_ban_tu_su_kien(su_kien, tran)
        if (ban["nha"], ban["khach"]) != (tran["home_score"], tran["away_score"]):
            lech.append(
                {
                    "match_id": tran["match_id"],
                    "metadata": [tran["home_score"], tran["away_score"]],
                    "tu_event": [ban["nha"], ban["khach"]],
                }
            )
        for e in su_kien:
            if e["type"]["name"] == "Own Goal Against":
                phan_luoi.append(
                    {
                        "match_id": tran["match_id"],
                        "ngay": tran["match_date"],
                        "cau_thu": e["player"]["name"],
                        "doi_cau_thu": e["team"]["name"],
                        "phut": e["minute"],
                    }
                )
    return {
        "so_tran_co_event_trong_cache": da_kiem_tra,
        "so_tran_lech": len(lech),
        "cac_tran_lech": lech,
        "phan_luoi_statsbomb": phan_luoi,
    }


def doi_chieu_openfootball(ds_tran):
    """So tỷ số và luân lưu từng trận giữa StatsBomb (metadata + event kỳ 5) và OpenFootball."""
    du_lieu_of, _ = doc_cache("openfootball/worldcup_2022.json")
    if du_lieu_of is None:
        return {"trang_thai": "chua_kiem_tra", "ly_do": "Chưa có cache OpenFootball."}
    tran_of = {}
    for tran in du_lieu_of["matches"]:
        nha, khach, pen_nha, pen_khach = dl.ty_so_openfootball(tran["score"])
        tran_of[khoa_tran(tran["date"], tran["team1"], tran["team2"])] = {
            "doi_nha": TEN_DOI_KHAC_NHAU.get(tran["team1"], tran["team1"]),
            "nha": (nha, pen_nha),
            "khach": (khach, pen_khach),
        }
    khong_ghep, lech_ty_so, lech_luan_luu, so_ghep = [], [], [], 0
    for tran in ds_tran:
        ten_nha = tran["home_team"]["home_team_name"]
        ten_khach = tran["away_team"]["away_team_name"]
        khoa = khoa_tran(tran["match_date"], ten_nha, ten_khach)
        if khoa not in tran_of:
            khong_ghep.append(tran["match_id"])
            continue
        so_ghep += 1
        of = tran_of[khoa]
        # Hai nguồn có thể đảo đội nhà/khách: quy về thứ tự đội nhà của StatsBomb.
        if of["doi_nha"] == ten_nha:
            of_nha, of_khach = of["nha"], of["khach"]
        else:
            of_nha, of_khach = of["khach"], of["nha"]
        if (of_nha[0], of_khach[0]) != (tran["home_score"], tran["away_score"]):
            lech_ty_so.append(
                {
                    "match_id": tran["match_id"],
                    "statsbomb": [tran["home_score"], tran["away_score"]],
                    "openfootball": [of_nha[0], of_khach[0]],
                }
            )
        su_kien, _ = doc_cache(f"statsbomb/events/{tran['match_id']}.json")
        if su_kien is not None:
            _, luan_luu = dem_ban_tu_su_kien(su_kien, tran)
            sb_pen = [luan_luu["nha"], luan_luu["khach"]] if luan_luu else [None, None]
            if sb_pen != [of_nha[1], of_khach[1]]:
                lech_luan_luu.append(
                    {
                        "match_id": tran["match_id"],
                        "statsbomb_ky_5": sb_pen,
                        "openfootball": [of_nha[1], of_khach[1]],
                    }
                )
    phan_luoi_of = [
        {"ngay": t["date"], "cau_thu": b["name"], "phut": b["minute"]}
        for t in du_lieu_of["matches"]
        for k in ("goals1", "goals2")
        for b in t.get(k, [])
        if b.get("owngoal")
    ]
    return {
        "trang_thai": "da_kiem_tra",
        "so_tran_ghep_duoc": so_ghep,
        "tran_khong_ghep_duoc": khong_ghep,
        "lech_ty_so": lech_ty_so,
        "lech_luan_luu": lech_luan_luu,
        "phan_luoi_openfootball": phan_luoi_of,
        "ten_doi_khac_nhau_da_quy_doi": TEN_DOI_KHAC_NHAU,
    }


def tao_bao_cao_xac_minh():
    """Tạo nội dung reports/statsbomb_verification_v2.json từ cache hiện có."""
    ds_giai, sha_giai = doc_cache("statsbomb/competitions.json")
    ten_file_tran = f"statsbomb/matches_{dl.SB_COMPETITION_ID}_{dl.SB_SEASON_ID}.json"
    ds_tran, sha_tran = doc_cache(ten_file_tran)
    if ds_giai is None or ds_tran is None:
        raise ValueError(
            "Chưa có cache StatsBomb (competitions/matches). Hãy chạy nhập StatsBomb trước."
        )
    giai = dl.tim_giai_statsbomb(ds_giai)
    cac_doi = {t["home_team"]["home_team_name"] for t in ds_tran} | {
        t["away_team"]["away_team_name"] for t in ds_tran
    }
    thong_tin_cache = dl.doc_thong_tin_cache()
    return {
        "tao_luc": dl.bay_gio(),
        "ghi_chu": "Số liệu tính từ file cache trong data/raw tại thời điểm tạo báo cáo.",
        "giai": {
            "competition_id": giai["competition_id"],
            "season_id": giai["season_id"],
            "competition_name": giai["competition_name"],
            "season_name": giai["season_name"],
            "match_updated": giai.get("match_updated"),
        },
        "file_nguon": {
            "statsbomb/competitions.json": {
                "sha256_thuc_te": sha_giai,
                "cache_info": thong_tin_cache.get("statsbomb/competitions.json"),
            },
            ten_file_tran: {
                "sha256_thuc_te": sha_tran,
                "cache_info": thong_tin_cache.get(ten_file_tran),
            },
        },
        "metadata_tran": {
            "so_tran": len(ds_tran),
            "so_doi": len(cac_doi),
            "tong_ban_thang": sum(t["home_score"] + t["away_score"] for t in ds_tran),
            "theo_vong": dict(Counter(t["competition_stage"]["name"] for t in ds_tran)),
        },
        "doi_chieu_event_voi_ty_so": doi_chieu_su_kien(ds_tran),
        "doi_chieu_voi_openfootball": doi_chieu_openfootball(ds_tran),
    }


def tao_player_aliases():
    """Ánh xạ tên cầu thủ ghi bàn trong OpenFootball với cầu thủ StatsBomb (tên đầy đủ / tên gọi).

    File chỉ giữ các cầu thủ ghép được, không chép lại toàn bộ danh sách cầu thủ StatsBomb.
    Chỉ ghép khi cùng đội và tên OpenFootball trùng tên đầy đủ hoặc tên gọi của
    StatsBomb sau khi bỏ dấu, không viết hoa (so bằng tao_slug). Không đoán tên gần giống.
    """
    ds_tran, _ = doc_cache(f"statsbomb/matches_{dl.SB_COMPETITION_ID}_{dl.SB_SEASON_ID}.json")
    if ds_tran is None:
        raise ValueError("Chưa có cache StatsBomb. Hãy chạy nhập StatsBomb trước.")
    cau_thu_sb = {}
    for tran in ds_tran:
        doi_hinh, _ = doc_cache(f"statsbomb/lineups/{tran['match_id']}.json")
        for doi in doi_hinh or []:
            for ct in doi["lineup"]:
                cau_thu_sb[ct["player_id"]] = {
                    "statsbomb_id": ct["player_id"],
                    "doi": doi["team_name"],
                    "ten_day_du": ct["player_name"],
                    "ten_goi": ct.get("player_nickname"),
                    "ten_openfootball": [],
                }
    du_lieu_of, _ = doc_cache("openfootball/worldcup_2022.json")
    ten_of = set()
    for tran in (du_lieu_of or {}).get("matches", []):
        for ben, doi, doi_kia in (
            ("goals1", tran["team1"], tran["team2"]),
            ("goals2", tran["team2"], tran["team1"]),
        ):
            for ban in tran.get(ben, []):
                doi_that = doi_kia if ban.get("owngoal") else doi
                ten_of.add((TEN_DOI_KHAC_NHAU.get(doi_that, doi_that), ban["name"]))
    chua_ghep = []
    for doi, ten in sorted(ten_of):
        ung_vien = [
            ct
            for ct in cau_thu_sb.values()
            if ct["doi"] == doi
            and dl.tao_slug(ten)
            in (dl.tao_slug(ct["ten_day_du"]), dl.tao_slug(ct["ten_goi"] or ""))
        ]
        if len(ung_vien) == 1:
            ung_vien[0]["ten_openfootball"].append(ten)
        else:
            chua_ghep.append(
                {"doi": doi, "ten_openfootball": ten, "so_ung_vien": len(ung_vien)}
            )
    return {
        "tao_luc": dl.bay_gio(),
        "quy_tac": "Ghép khi cùng đội và tên trùng sau khi bỏ dấu, không phân biệt hoa thường.",
        "so_cau_thu_statsbomb": len(cau_thu_sb),
        "so_ten_openfootball": len(ten_of),
        "so_ghep_duoc": len(ten_of) - len(chua_ghep),
        "ten_openfootball_chua_ghep": chua_ghep,
        "cau_thu": sorted(
            (ct for ct in cau_thu_sb.values() if ct["ten_openfootball"]),
            key=lambda ct: (ct["doi"], ct["ten_day_du"]),
        ),
    }
