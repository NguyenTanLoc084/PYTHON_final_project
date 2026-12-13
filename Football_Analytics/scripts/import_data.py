"""Công cụ dòng lệnh nhập dữ liệu nguồn (Backend 1), không cần mở Streamlit.

Ví dụ (chạy tại thư mục gốc dự án):
    python scripts/import_data.py openfootball --offline
    python scripts/import_data.py openfootball --refresh
    python scripts/import_data.py statsbomb --limit 8
    python scripts/import_data.py statsbomb --limit 8 --offline
    python scripts/import_data.py statsbomb --limit 0 --refresh      (0 = cả 64 trận)
    python scripts/import_data.py aliases
    python scripts/import_data.py xac-minh

Database thử nghiệm khi Backend 3 chưa xong schema.sql:
    python scripts/import_data.py openfootball --offline \
        --db data/thu_nghiem_etl.db --schema-thu-nghiem
"""

from pathlib import Path
import argparse
import json
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.database import db  # noqa: E402
from backend.etl import data_loader as dl  # noqa: E402
from backend.etl import xac_minh  # noqa: E402

SCHEMA_THU_NGHIEM = ROOT / "tests" / "schema_etl_thu_nghiem.sql"
FILE_BAO_CAO = ROOT / "reports" / "statsbomb_verification_v2.json"
FILE_ALIASES = ROOT / "data" / "processed" / "player_aliases.json"


def tao_bo_doc_lenh():
    bo_doc = argparse.ArgumentParser(
        description="Nhập dữ liệu World Cup 2022 từ OpenFootball / StatsBomb."
    )
    bo_doc.add_argument(
        "viec",
        choices=["openfootball", "statsbomb", "aliases", "xac-minh"],
        help="nguồn cần nhập, hoặc tạo file aliases / báo cáo xác minh",
    )
    che_do = bo_doc.add_mutually_exclusive_group()
    che_do.add_argument(
        "--offline", action="store_true", help="chỉ dùng cache trong data/raw, không vào mạng"
    )
    che_do.add_argument(
        "--refresh", action="store_true", help="bỏ qua cache, tải bản mới từ Internet"
    )
    bo_doc.add_argument(
        "--limit", type=int, default=2, help="số trận StatsBomb tải lineup/event (0 = tất cả)"
    )
    bo_doc.add_argument("--db", help="đường dẫn file SQLite (mặc định: database của nhóm)")
    bo_doc.add_argument(
        "--schema-thu-nghiem",
        action="store_true",
        help="tạo bảng theo tests/schema_etl_thu_nghiem.sql trước khi nhập (chỉ cho --db riêng)",
    )
    return bo_doc


def tao_schema_thu_nghiem(duong_dan_db):
    if duong_dan_db is None or Path(duong_dan_db).resolve() == db.db_path().resolve():
        raise ValueError(
            "--schema-thu-nghiem chỉ dùng với --db trỏ tới file thử nghiệm, "
            "không dùng cho database chính của nhóm."
        )
    with db.connect(duong_dan_db) as con:
        con.executescript(SCHEMA_THU_NGHIEM.read_text(encoding="utf-8"))


def ghi_json(file_dich, du_lieu):
    file_dich.parent.mkdir(parents=True, exist_ok=True)
    file_dich.write_text(json.dumps(du_lieu, ensure_ascii=False, indent=2), encoding="utf-8")


def in_ket_qua(ket_qua):
    for khoa in (
        "giai",
        "so_tran",
        "so_tran_chi_tiet",
        "so_doi",
        "so_cau_thu",
        "so_ban_thang",
        "so_su_kien",
        "dung_cache",
        "so_file_tu_cache",
        "so_file_tai_moi",
        "sha256",
        "so_dong_thay_doi",
    ):
        if khoa in ket_qua:
            print(f"  {khoa}: {ket_qua[khoa]}")
    print("  Chi tiết theo bảng:")
    for bang, trang_thai in ket_qua["thong_ke"].items():
        print(f"    {bang}: {trang_thai}")


def tien_do(so_thu_tu, tong):
    print(f"  Đã lấy lineup/event {so_thu_tu}/{tong} trận", flush=True)


def main(cac_tham_so=None):
    # Cửa sổ lệnh Windows đôi khi không dùng UTF-8, in tiếng Việt sẽ lỗi nếu không đặt lại.
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    lenh = tao_bo_doc_lenh().parse_args(cac_tham_so)
    try:
        if lenh.schema_thu_nghiem:
            tao_schema_thu_nghiem(lenh.db)
        if lenh.viec == "openfootball":
            print("Đang nhập OpenFootball World Cup 2022...")
            in_ket_qua(
                dl.import_openfootball(path=lenh.db, refresh=lenh.refresh, offline=lenh.offline)
            )
        elif lenh.viec == "statsbomb":
            print(f"Đang nhập StatsBomb World Cup 2022 (limit={lenh.limit})...")
            in_ket_qua(
                dl.import_statsbomb(
                    path=lenh.db,
                    limit=lenh.limit,
                    refresh=lenh.refresh,
                    progress=tien_do,
                    offline=lenh.offline,
                )
            )
        elif lenh.viec == "aliases":
            ghi_json(FILE_ALIASES, xac_minh.tao_player_aliases())
            print(f"Đã ghi {FILE_ALIASES.relative_to(ROOT)}")
        else:
            ghi_json(FILE_BAO_CAO, xac_minh.tao_bao_cao_xac_minh())
            print(f"Đã ghi {FILE_BAO_CAO.relative_to(ROOT)}")
    except (ValueError, sqlite3.Error) as loi:
        print(f"LỖI: {loi}", file=sys.stderr)
        return 1
    print("Hoàn tất.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
