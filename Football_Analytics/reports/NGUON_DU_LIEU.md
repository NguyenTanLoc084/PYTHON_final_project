# Nguồn dữ liệu — Backend 1 (ETL · Mùa giải 2026/27)

Tài liệu ghi lại 2 tầng nguồn dữ liệu thực tế mà dự án sử dụng cho **4 giải VĐQG hàng đầu châu Âu mùa giải hiện hành 2026/27** (Premier League, La Liga, Serie A, Bundesliga), cách thu thập, giấy phép và kết quả kiểm chứng thực tế. Ngày cập nhật: **12/12/2026**.

---

## 1. Tầng 1 (Chính · Real-time): football-data.org API v4

| Mục | Nội dung |
|---|---|
| Trang chủ & tài liệu API | https://www.football-data.org/documentation/quickstart |
| Endpoint sử dụng | `/v4/competitions/{code}/matches?season=2026`, `/v4/competitions/{code}/scorers?season=2026&limit=30`, `/v4/matches` |
| Gói sử dụng | Free Tier (miễn phí, giới hạn 10 yêu cầu/phút, xác thực qua header `X-Auth-Token`) |
| Cơ chế bảo vệ giới hạn API | Cache `@st.cache_data(ttl=60)` cho Live Score và `ttl=300` (5 phút) cho đồng bộ toàn giải / scorers; tự động cập nhật mỗi 60 giây bằng `@st.fragment(run_every=60)` |
| Cách lưu API key an toàn | Đọc theo thứ tự `st.session_state` → biến môi trường `FOOTBALL_DATA_API_KEY` → `.streamlit/secrets.toml` (được loại trừ trong `.gitignore`, không hardcode vào mã nguồn) |

### Kết quả kiểm chứng đồng bộ trực tiếp (ngày 12/12/2026)

| Giải đấu | Mã API | Mã giải SQLite | Số CLB | Trận đã đá (`FINISHED`) | Trận sắp đá (`SCHEDULED`/`TIMED`) | Cầu thủ ghi bàn (`/scorers`) |
|---|---|---|---:|---:|---:|---:|
| **Premier League 2026/27** | `PL` | `fd:pl:2026-27` | 20 | **140** | **240** | **30** |
| **La Liga 2026/27** | `PD` | `fd:pd:2026-27` | 20 | **152** | **228** | **30** |
| **Serie A 2026/27** | `SA` | `fd:sa:2026-27` | 20 | **141** | **239** | **30** |
| **Bundesliga 2026/27** | `BL1` | `fd:bl1:2026-27` | 18 | **108** | **198** | **30** |
| **Tổng cộng** | **4 giải** | — | **78** | **541** | **905** | **120** |

- Lịch thi đấu sắp diễn ra (`SCHEDULED`/`TIMED`) được lưu cache tại `data/raw/football_data/upcoming_*.json` để Trang 8 (Dự đoán & Monte Carlo) mô phỏng trực tiếp phần còn lại của mùa `2026/27`.
- Toàn vẹn CSDL sau khi nạp: `PRAGMA integrity_check = ok`, `PRAGMA foreign_key_check = 0 lỗi`.

---

## 2. Tầng 2 (Dự phòng · Offline): OpenFootball `football.json` (CC0-1.0)

| Mục | Nội dung |
|---|---|
| Kho chính thức | https://github.com/openfootball/football.json |
| Nhánh & thư mục dùng | `master/2026-27/` (`en.1.json`, `es.1.json`, `it.1.json`, `de.1.json`) |
| Giấy phép | **CC0 1.0 Universal** (Public Domain — tự do sử dụng, đóng gói làm cache dự phòng offline không giới hạn) |
| Mục đích | Tự động dự phòng khi người dùng chưa nhập API key hoặc máy mất kết nối Internet |

### Danh sách tệp cache dự phòng & mã băm SHA256 (đã xác minh)

| Giải đấu | Tệp cache (`data/raw/openfootball/`) | Số trận đã đá / sắp đá | Mã băm SHA256 |
|---|---|---:|---|
| Premier League 2026/27 | `pl_2026_27.json` | 50 / 330 | `bb91f0ab3e8359df163bb9ec98549bfed85e200dd4c32f3bd606b5890d932dd2` |
| La Liga 2026/27 | `laliga_2026_27.json` | 69 / 311 | `4b1a9906e3f2b279a1f25497a38f2f58e21ec19ea726b882fa646da7c07bc0e0` |
| Serie A 2026/27 | `seriea_2026_27.json` | 50 / 330 | `721a6c220fecb8208287e41401fa2fce652cd23765ce58a39bf98cdaa3d528ad` |
| Bundesliga 2026/27 | `bundesliga_2026_27.json` | 36 / 270 | `07fab65d4a1de8ce4c8472da9ccf4d1d2b145ecd5abdc5b6d4250a5c119d7681` |

---

## 3. Dữ liệu mẫu kiểm thử nhập liệu (CSV)

Thư mục `data/sample_import/` chứa 3 tệp CSV mẫu khớp trực tiếp với mã giải `fd:pl:2026-27` và mã CLB thực tế (`fd:team:57` Arsenal, `fd:team:61` Chelsea, `fd:team:58` Aston Villa...) để demo tính năng Nhập hàng loạt & Rollback tại Trang 7:
- `test_matches_friendly.csv`: 3 trận giao hữu hợp lệ (nhập thành công 3 dòng).
- `test_matches_loi_rollback.csv`: dòng 1 hợp lệ, dòng 2 trùng đội nhà/đội khách (báo đúng lỗi `Dòng 2` và rollback toàn lô).
- `test_players_friendly.csv`: 3 cầu thủ mẫu hợp lệ.

---

## 4. Lưu vết nguồn & Nhật ký

- Mọi lần đồng bộ (từ `football-data.org`, `OpenFootball` hay nhập CSV/Excel) đều ghi lịch sử vào bảng `import_logs` (`started_at`, `source`, `status`, `rows_count`, `details`).
- Nguồn tải tệp lưu URL, thời điểm tải và mã băm SHA256 vào bảng `data_sources` và `data/raw/cache_info.json`.
