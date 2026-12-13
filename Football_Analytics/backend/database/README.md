# Thành viên 4 — Backend 3: Cơ sở dữ liệu SQLite & tầng CRUD (`backend/database/`)
 
## 1. Các file thuộc phần này
 
| File | Nội dung |
|---|---|
| `backend/database/schema.sql` | 10 bảng, khóa chính/ngoại, UNIQUE, CHECK, 11 chỉ mục |
| `backend/database/db.py` | Kết nối SQLite: luôn bật `PRAGMA foreign_keys=ON`, tự commit/rollback, `init_db()` |
| `backend/database/repositories.py` | CRUD + truy vấn; whitelist bảng/cột, SQL có tham số, bảo vệ dữ liệu nguồn, ràng buộc phạm vi đội theo giải |
| `backend/database/football.db` | CSDL đã khởi tạo sẵn kèm dữ liệu mẫu (13 trận) |
| `scripts/init_db.py` | Tạo CSDL từ `schema.sql`, tùy chọn nạp dữ liệu mẫu, in báo cáo kiểm tra |
| `tests/test_database.py` | 44 test pytest cho riêng phần Backend 3 |
 
## 2. Lệnh thường dùng
 
```bash
python scripts/init_db.py                     # tạo bảng nếu chưa có, giữ dữ liệu cũ
python scripts/init_db.py --seed-demo         # thêm dữ liệu mẫu để demo giao diện
python scripts/init_db.py --reset --seed-demo # xóa CSDL cũ, tạo lại từ đầu
python -m pytest tests/test_database.py -v    # chạy kiểm thử Backend 3
```
 
Sau khi sửa `schema.sql` phải chạy lại với `--reset`, vì SQLite không tự cập nhật bảng đã tồn tại.
 
## 3. Quy tắc nghiệp vụ đã cài đặt
 
- Chỉ đọc/ghi các bảng nằm trong whitelist; `frame()` chỉ nhận câu lệnh SELECT/WITH/PRAGMA.
- Không xóa bản ghi nguồn (openfootball/statsbomb); chỉ xóa bản ghi `manual`.
- Không sửa trận đấu nguồn. Sửa đội/cầu thủ nguồn thì đặt `edited=1` để ETL không ghi đè.
- Không chuyển đội cho cầu thủ nguồn.
- `eligible_teams(comp)` chỉ trả về đội của chính giải đó và đội tạo thủ công, nên đội StatsBomb không dùng được trong giải OpenFootball và ngược lại (`validate_team_scope`).
- Cầu thủ bắt buộc có `team_id` và `competition_id` hợp lệ (`validate_membership`).
- Không xóa đội còn trận/cầu thủ liên kết, không xóa cầu thủ đang có `match_events`.
- Trận đấu: đội nhà khác đội khách, tỷ số nguyên không âm, ngày dạng `YYYY-MM-DD`; luân lưu phải nhập đủ 2 bên, chỉ khi hòa, phải có bên thắng, không có ở `Group Stage`. Các quy tắc này được kiểm tra ở cả Python lẫn CHECK trong CSDL.
 
## 4. Thông tin cho các thành viên khác
 
**Backend 1 (ETL)** ghi dữ liệu nguồn trực tiếp bằng `connect()`:
- `source_type` chỉ nhận `openfootball`, `statsbomb`, `manual`.
- `matches.date` phải là `YYYY-MM-DD`; `match_events.period` từ 1 đến 5; `xg` từ 0 đến 1.
- `teams`, `matches`, `match_events` có `UNIQUE(source_type, source_id)`, dùng được với `INSERT ... ON CONFLICT` để nhập lặp không nhân đôi.
- Bỏ qua cập nhật các dòng `edited=1`.
 
**Backend 2 (nhập file theo lô)** dùng chung một transaction để rollback cả lô:
 
```python
from backend.database.db import connect
from backend.database import repositories as repo
 
with connect() as con:              # một dòng lỗi -> rollback toàn bộ
    for row in rows:
        repo.create(entity, row, con=con)
```
 
**Backend 5 (kiểm thử)** có thể trỏ sang CSDL tạm bằng biến môi trường `FOOTBALL_DB` hoặc tham số `path=`.
 
## 5. Kích hoạt trên giao diện
 
`repositories.py` đã đặt `IMPLEMENTED = True`, nên `src/services.py` tự chuyển các trang sang đọc/ghi SQLite. Muốn quay lại dữ liệu mẫu trong bộ nhớ thì đổi thành `False`.
 