# Thành viên 3 — Làm sạch, Kiểm duyệt & Nhập tệp (`backend/validation/`)

## Nhiệm vụ chính
1. Hoàn thiện các hàm kiểm duyệt dùng chung trong `data_cleaner.py` (`name`, `score`, `validate_match`, `quality_report`).
2. Hoàn thiện hàm `import_table(frame, entity)` trong `file_importer.py` để nhập file CSV/Excel theo lô (loại dòng trùng, chuẩn hóa ô trống, rollback toàn lô khi có dòng lỗi).

## Cách kích hoạt khi làm xong
Mở `backend/validation/file_importer.py` và đổi `IMPLEMENTED = False` thành `IMPLEMENTED = True`.
