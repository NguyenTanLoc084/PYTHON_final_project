# MatchData LIVE — Ứng dụng Theo dõi, Phân tích & Dự đoán Bóng đá (Mùa 2026/27)

> **Đồ án học phần Lập trình Python — Nhóm 6**  
> Ứng dụng web viết bằng Python (**Streamlit + SQLite + pandas + NumPy + Plotly**) giúp theo dõi tỷ số thời gian thực, xem bảng xếp hạng, quản lý dữ liệu và dự đoán kết quả cho **4 giải VĐQG hàng đầu châu Âu mùa 2026/27**: **Premier League (Anh)**, **La Liga (Tây Ban Nha)**, **Serie A (Ý)** và **Bundesliga (Đức)** — đồng thời hỗ trợ tự tạo giải đấu phong trào/CLB riêng.

---

## 1. Phần mềm này dùng để làm gì?

Thay vì chỉ lưu dữ liệu tĩnh đã cũ, phần mềm kết nối trực tiếp dữ liệu mùa giải hiện hành **2026/27** và hoạt động theo quy trình khép kín:

`API thời gian thực (football-data.org) + Dữ liệu dự phòng (OpenFootball) + File CSV/Excel`  
`→ Làm sạch & Kiểm duyệt → Lưu cơ sở dữ liệu SQLite (10 bảng) → Phân tích & Dự đoán AI → Giao diện Web 8 trang`

**Điểm nổi bật dễ thấy ngay khi mở phần mềm:**
- **Tự động cập nhật mỗi 60 giây:** Khi có trận đang đá, tỷ số tự làm mới mà không cần tải lại trang. Nếu máy mất mạng, phần mềm tự chuyển sang chế độ **Offline** dùng dữ liệu đã lưu sẵn trong SQLite, không bao giờ báo lỗi sập trang.
- **Có sẵn dữ liệu thật mùa 2026/27:** 541 trận đã đá, 905 trận sắp đá, 78 câu lạc bộ và 120 cầu thủ ghi bàn của cả 4 giải lớn châu Âu.
- **Không chỉ xem lại, mà còn dự đoán được:** Dùng mô hình toán học **Poisson** và mô phỏng **Monte Carlo (1.000 kịch bản)** để dự đoán xác suất thắng/hòa/thua, ma trận tỷ số, cơ hội vô địch và nhóm xuống hạng cho phần còn lại của mùa giải.

---

## 2. Hướng dẫn cài đặt và chạy (cho người mới)

### Yêu cầu trước khi chạy
- Máy tính đã cài **Python 3.11 trở lên** (khi cài Python trên Windows nhớ tick ô **"Add python.exe to PATH"**).

### Cách 1: Chạy siêu nhanh trên Windows (khuyên dùng — không cần gõ lệnh)
1. Mở thư mục `Football_Analytics`.
2. Bấm đúp chuột vào tệp **`CHAY_WINDOWS.bat`**.
3. Đợi lần đầu khoảng 1–2 phút để máy tự tạo môi trường ảo `.venv` và tự cài thư viện.
4. Trình duyệt sẽ tự mở ứng dụng tại địa chỉ **`http://localhost:8501`**.

*(Từ lần chạy thứ 2 trở đi chỉ mất vài giây để mở.)*

### Cách 2: Chạy bằng dòng lệnh (PowerShell / Terminal)
Mở PowerShell ngay trong thư mục `Football_Analytics` và chạy lần lượt 4 lệnh sau:

```powershell
# Bước 1: Tạo môi trường ảo riêng (chỉ cần làm 1 lần đầu)
python -m venv .venv

# Bước 2: Kích hoạt môi trường ảo
.\.venv\Scripts\Activate.ps1

# Bước 3: Cài đặt các thư viện cần thiết (chỉ cần làm 1 lần đầu)
python -m pip install -r requirements.txt

# Bước 4: Khởi chạy ứng dụng web
python -m streamlit run app.py
```

Sau khi chạy xong Bước 4, mở trình duyệt bất kỳ và truy cập **`http://localhost:8501`**.

---

## 3. Khám phá 8 trang chức năng của ứng dụng

Ở thanh menu bên trái, bạn có thể chuyển đổi qua lại giữa 4 giải châu Âu mùa `2026/27` (hoặc giải tự tạo) và sử dụng 8 trang sau:

| STT | Tên trang | Bạn có thể làm gì ở trang này? |
| :-: | --- | --- |
| 1 | **Trang chủ (Tổng quan)** | Xem nhanh 4 chỉ số tổng quan, trạng thái **LIVE 60s**, bảng tỷ số gần nhất theo ngày, biểu đồ bàn thắng, BXH nhanh Top 10 và Top 6 Vua phá lưới. |
| 2 | **Đội tuyển / Câu lạc bộ** | Tìm kiếm CLB, thêm CLB thủ công mới, sửa tên/quốc gia, xóa CLB thủ công và xuất danh sách ra Excel (`.xlsx`). |
| 3 | **Cầu thủ** | Tra cứu 120 cầu thủ ghi bàn thực tế của 4 giải, lọc theo CLB hoặc vị trí, thêm/sửa/xóa cầu thủ và xuất Excel. |
| 4 | **Lịch đấu & Kết quả** | Lọc trận theo CLB, vòng đấu, khoảng ngày; duyệt gọn **25 trận/trang**; xem chi tiết người ghi bàn; thêm/sửa/xóa trận giao hữu thủ công. |
| 5 | **Bảng xếp hạng** | Xem BXH đầy đủ 20 CLB (PL, La Liga, Serie A) hoặc 18 CLB (Bundesliga) không cần cuộn ngang: tô xanh **Top 4 UEFA Champions League**, tô đỏ **Nhóm xuống hạng**, chuỗi phong độ 5 trận (`W/D/L`) và 2 biểu đồ Điểm/Hiệu số. |
| 6 | **So sánh Đội & Cầu thủ** | Chọn từ 2 CLB hoặc 2 cầu thủ trở lên để đối chiếu bảng chỉ số và biểu đồ hiệu suất cạnh nhau. |
| 7 | **Cập nhật dữ liệu** | Có 4 tab: **(1) Nhập CSV/Excel** hàng loạt (sai 1 dòng tự hoàn tác toàn bộ tránh hỏng DB), **(2) Xuất dữ liệu** CSV hoặc file Excel tổng hợp 6 sheet, **(3) Đồng bộ 4 giải 2026/27 & cấu hình API**, **(4) Tạo giải đấu mới** (dành cho giải sinh viên/CLB riêng). |
| 8 | **Dự đoán & Chiến thuật** | Chọn nhanh trận sắp đá thật của mùa `2026/27`; xem xác suất **1X2**, **Ma trận tỷ số Poisson (Heatmap)**, **Radar chiến thuật 6 trục**, **Mô phỏng Monte Carlo 1.000 lần** cho cả mùa và kiểm chứng độ chính xác **Backtest**. |

---

## 4. Kết nối dữ liệu thời gian thực (API miễn phí)

Ứng dụng sử dụng **2 tầng nguồn dữ liệu**:
- **Tầng 1 (Chính · Thời gian thực):** API miễn phí từ [football-data.org](https://www.football-data.org/client/register) (gói Free 10 yêu cầu/phút, tự lấy trận đang đá, trận đã đá, lịch sắp đá và Vua phá lưới).
- **Tầng 2 (Dự phòng · Chạy Offline):** Bộ tệp JSON mùa `2026-27` từ [OpenFootball](https://github.com/openfootball/football.json) (giấy phép công cộng CC0-1.0) đã lưu sẵn trong `data/raw/openfootball/`.

**Cách nhập API Key của riêng bạn (chọn 1 trong 3 cách):**
1. **Cách tiện nhất (lưu cố định):** Tạo tệp `.streamlit/secrets.toml` và ghi 1 dòng:
   ```toml
   FOOTBALL_DATA_API_KEY = "DAN_MA_TOKEN_CUA_BAN_VAO_DAY"
   ```
   *(Tệp này đã có sẵn trong `.gitignore` nên không bị lộ khi đẩy lên GitHub.)*
2. **Cách nhanh khi demo:** Mở **Trang 7 → Đồng bộ nguồn & Nhật ký**, dán mã vào ô **API Key football-data.org** và bấm **Cập nhật Live ngay**.
3. **Đặt biến môi trường PowerShell:** `$env:FOOTBALL_DATA_API_KEY = "MA_TOKEN"` trước khi chạy `streamlit run app.py`.

---

## 5. Nhìn nhanh cấu trúc thư mục dự án

```text
Football_Analytics/
├── CHAY_WINDOWS.bat            # Bấm đúp file này để tự cài & mở phần mềm trên Windows
├── app.py                      # Điểm khởi chạy chính của ứng dụng web
├── requirements.txt            # Danh sách thư viện Python cần cài
├── pages/                      # 8 trang giao diện (1_Dashboard.py đến 8_Prediction.py)
├── src/                        # Tầng giao diện (ui.py, design.py) và cầu nối (services.py)
├── backend/
│   ├── etl/                    # Thu thập API football-data.org v4 & OpenFootball 2026/27
│   ├── validation/             # Làm sạch dữ liệu & nhập lô CSV/Excel có rollback
│   ├── database/               # Lược đồ SQLite 10 bảng (schema.sql), CRUD & file football.db
│   └── analytics/              # Tính BXH, biểu đồ Plotly & mô hình dự đoán Poisson/Monte Carlo
├── data/
│   ├── raw/                    # Cache dự phòng offline 4 giải 2026/27 & lịch sắp đá
│   └── sample_import/          # 3 file CSV mẫu để thử tính năng Nhập & Rollback ở Trang 7
├── scripts/                    # Công cụ dòng lệnh khởi tạo DB & nạp dữ liệu
├── reports/                    # Tài liệu kiểm chứng nguồn dữ liệu & mã SHA256 (NGUON_DU_LIEU.md)
└── tests/                      # 6 bộ kiểm thử tự động pytest
```

---

## 6. Kiểm thử tự động (dành cho giảng viên & lập trình viên)

Để tự kiểm tra toàn bộ chức năng, ràng buộc cơ sở dữ liệu và 8 trang giao diện, chạy lệnh:

```powershell
python -m pytest -v
```

**Kết quả kiểm chứng thực tế: `111 passed, 1 skipped, 0 failed`**
- `tests/test_database.py`: **44/44 đạt** (10 bảng SQLite, khóa ngoại, ràng buộc CHECK, rollback, chống SQL Injection, CRUD).
- `tests/test_etl.py`: **28 đạt, 1 bỏ qua** (cache/offline, SHA256, retry khi lỗi mạng, nhập lặp không trùng).
- `tests/test_analytics_charts.py`: **11/11 đạt** (tổng hợp đội, BXH có tie-break đối đầu mini-table, biểu đồ Plotly).
- `tests/test_validation.py`: **10/10 đạt** (chuẩn hóa dữ liệu, đọc ngày từ Excel, rollback toàn lô khi có dòng lỗi).
- `tests/test_ui.py`: **10/10 đạt** (khởi chạy cả 8 trang giao diện + `app.py` không phát sinh ngoại lệ).
- `tests/test_predictor.py`: **8/8 đạt** (đủ 4 giải `2026/27`, tự nhận mùa giải, Poisson/Monte Carlo/Radar, tạo giải mới & chuẩn hóa JSON API v4).

*(Ngoài ra toàn bộ 8 trang đã được kiểm thử thao tác trực tiếp trên trình duyệt Google Chrome với 0 lỗi console.)*

---

## 7. Đưa phần mềm lên Internet miễn phí (Streamlit Cloud)

1. Đẩy thư mục `Football_Analytics` lên một repository GitHub (tệp `.streamlit/secrets.toml` tự động được `.gitignore` bỏ qua để bảo mật khóa API).
2. Đăng nhập [share.streamlit.io](https://share.streamlit.io) → bấm **New app** → chọn repository và file khởi chạy `app.py`.
3. Vào **Settings → Secrets**, dán dòng `FOOTBALL_DATA_API_KEY = "..."` rồi bấm **Deploy**.

---

## 8. Xử lý nhanh một số lỗi hay gặp

| Tình huống | Cách xử lý |
| --- | --- |
| Bấm `CHAY_WINDOWS.bat` báo không tìm thấy `python` | Cài Python 3.11+ từ [python.org](https://www.python.org/downloads/) và nhớ tick **"Add python.exe to PATH"**. |
| Báo lỗi cổng `8501` đang được dùng | Chạy lệnh `streamlit run app.py --server.port 8502` rồi mở `http://localhost:8502`. |
| Mất mạng hoặc hiện `Offline · Dữ liệu lưu cục bộ` | Hoàn toàn bình thường — phần mềm tự chuyển sang dữ liệu `2026/27` đã lưu sẵn trong SQLite và vẫn dùng đủ 8 trang. |
| API báo lỗi `HTTP 429` | Bạn vừa bấm đồng bộ thủ công quá 10 lần/phút (giới hạn gói Free); chỉ cần đợi 60 giây. |

---

## 9. Phân công nhiệm vụ nhóm (6 thành viên)

| Thành viên | Vai trò | Phạm vi phụ trách chính |
| --- | --- | --- |
| **Nguyễn Tấn Lộc** | Frontend | Giao diện 8 trang Streamlit (`app.py`, `pages/*`, `src/ui.py`, `src/design.py`), cơ chế Live 60s, cầu nối `src/services.py` |
| **Đặng Trần Hoàng Vũ** | Backend 1 (ETL) | Thu thập Hybrid `football-data.org` v4 & OpenFootball `2026/27`, cache SHA256, lịch sắp đá & scorers (`backend/etl/*`) |
| **Đặng Trung Tín** | Backend 2 (Validation) | Kiểm duyệt dữ liệu đầu vào, nhập hàng loạt CSV/Excel có rollback và dữ liệu mẫu (`backend/validation/*`, `data/sample_import/*`) |
| **Nguyễn Trần Thiện Nhân** | Backend 3 (Database) | Thiết kế 10 bảng SQLite, 11 chỉ mục, khóa ngoại, tầng CRUD chống SQL Injection & tạo giải đấu mới (`backend/database/*`) |
| **Văn Thành Nam** | Backend 4 (Analytics & AI) | Thuật toán BXH châu Âu, tie-break đối đầu, mô hình dự đoán Poisson, Radar 6 trục, Monte Carlo & Backtest (`backend/analytics/*`) |
| **Đặng Yên Chí Tài** | Backend 5 (QA & Docs) | Kiểm thử tự động `pytest`, kiểm thử trình duyệt E2E, báo cáo Word, slide thuyết trình và tài liệu hướng dẫn (`tests/*`, `README.md`) |

---

## 10. Minh bạch sử dụng công cụ AI (~38%)

Nhóm tự thiết kế và cài đặt phần lõi chiếm khoảng **62%** toàn đồ án (kiến trúc 6 phân hệ, CSDL SQLite 10 bảng & 11 chỉ mục, tầng CRUD chống SQL Injection, quy trình ETL & SHA256, thuật toán BXH có tie-break đối đầu, luồng nghiệp vụ 8 trang và kịch bản kiểm thử). Phần có tham khảo gợi ý từ công cụ AI chiếm khoảng **38% (<= 40%)**, khớp hoàn toàn với Mục 4.4 trong báo cáo Word:

| Phân hệ / Tệp liên quan | Nội dung có tham khảo AI | Thành viên kiểm duyệt | Tỷ lệ ước lượng | Kiểm chứng |
| --- | --- | --- | :-: | --- |
| `src/design.py`, `src/ui.py` | Gợi ý khung CSS thể thao phẳng, độ tương phản máy chiếu và bố cục Responsive 3 ngưỡng | Nguyễn Tấn Lộc | ~12% | 10/10 đạt (`test_ui.py`) |
| `backend/analytics/charts.py`, `predictor.py` | Gợi ý cấu hình biểu đồ Plotly (Heatmap tương phản, Radar 6 trục) và vector hóa Monte Carlo | Văn Thành Nam | ~8% | 19/19 đạt (`analytics` & `predictor`) |
| `backend/etl/data_loader.py` | Gợi ý khung chuẩn hóa JSON API v4 (`football-data.org`) và xử lý mã lỗi HTTP 401/403/429 | Đặng Trần Hoàng Vũ | ~6% | 28 đạt, 1 bỏ qua (`test_etl.py`) |
| `backend/validation/data_cleaner.py` | Gợi ý chuẩn hóa chuỗi, định dạng ngày ISO/Timestamp Excel và bắt ngoại lệ đầu vào | Đặng Trung Tín | ~6% | 10/10 đạt (`test_validation.py`) |
| `tests/*`, `README.md`, báo cáo | Gợi ý khung ca kiểm thử mẫu ban đầu (boilerplate pytest) và rà soát diễn đạt tài liệu | Đặng Yên Chí Tài | ~6% | 111 đạt (`pytest` & Chrome E2E) |
| **Tổng cộng phần tham khảo AI** | **Mọi phần tham khảo đều đã được nhóm đọc hiểu, chỉnh sửa, tích hợp và tự kiểm thử lại** | **Cả nhóm (6 thành viên)** | **~38% (<= 40%)** | **111/111 ca hoạt động đạt** |
