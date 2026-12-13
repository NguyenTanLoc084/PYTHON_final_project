# Backend 1 — Nguồn dữ liệu, Cache & Pipeline ETL (`backend/etl/`)

## Các file

- `data_loader.py`: tải dữ liệu (có retry), cache trong `data/raw/`, SHA256, chuẩn hóa và nhập vào SQLite. Có hai hàm giao tiếp mà `src/services.py` gọi: `import_openfootball` và `import_statsbomb`.
- `xac_minh.py`: đối chiếu hai nguồn từ cache, tạo `reports/statsbomb_verification_v2.json` và `data/processed/player_aliases.json`.
- `scripts/import_data.py`: chạy nhập dữ liệu bằng dòng lệnh.
- `tests/test_etl.py`, `tests/schema_etl_thu_nghiem.sql`: kiểm thử trên database tạm.
- Nguồn, giấy phép và kết quả kiểm tra: `reports/NGUON_DU_LIEU.md`.

## Lệnh chạy (tại thư mục gốc dự án)

```
python scripts/import_data.py openfootball --offline      # dùng cache có sẵn
python scripts/import_data.py openfootball --refresh      # tải bản mới
python scripts/import_data.py statsbomb --limit 8         # 8 trận đầu (theo ngày), cần Internet lần đầu
python scripts/import_data.py statsbomb --limit 8 --offline
python scripts/import_data.py statsbomb --limit 0 --refresh   # 0 = cả 64 trận
python scripts/import_data.py aliases
python scripts/import_data.py xac-minh
python -m pytest tests/test_etl.py -v
```

Khi chưa có database thật của Backend 3, thêm `--db data/thu_nghiem_etl.db --schema-thu-nghiem` để nhập vào một database thử nghiệm riêng.

## Điều kiện để đổi `IMPLEMENTED = True`

`IMPLEMENTED` đang là `False` vì `backend/database/schema.sql` chưa có bảng nào. Chỉ đổi sang `True` khi:

1. `schema.sql` có đủ các bảng và cột trong `BANG_CAN_THIET` của `data_loader.py` (bản tham khảo: `tests/schema_etl_thu_nghiem.sql`).
2. `teams.name` **không** có ràng buộc UNIQUE toàn bảng, vì đội Argentina của OpenFootball và của StatsBomb là hai bản ghi khác nhau.
3. `repositories.py` của Backend 3 đã `IMPLEMENTED = True` (nếu ETL bật trước, Frontend vẫn đọc dữ liệu mẫu nên không thấy kết quả nhập).
4. Chạy thử `python scripts/import_data.py openfootball --offline` trên database thật thành công.
