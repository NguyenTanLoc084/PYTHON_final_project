"""Điểm khởi chạy chính của ứng dụng Phân tích & Dự đoán 4 Giải VĐQG Hàng đầu Châu Âu (2026/27)."""
import streamlit as st
from src.ui import boot, dashboard


def home():
    """Trang chủ."""
    dashboard(boot())


page = st.navigation(
    {
        "XEM THÔNG TIN": [
            st.Page(home, title="Trang chủ", icon=":material/home:", default=True),
            st.Page("pages/4_Matches.py", title="Lịch đấu & Kết quả", icon=":material/sports_soccer:"),
            st.Page("pages/5_Standings.py", title="Bảng xếp hạng", icon=":material/leaderboard:"),
            st.Page("pages/6_Comparison.py", title="So sánh Đội & Cầu thủ", icon=":material/bar_chart:"),
            st.Page("pages/8_Prediction.py", title="Dự đoán & Chiến thuật", icon=":material/analytics:"),
        ],
        "QUẢN LÝ DỮ LIỆU": [
            st.Page("pages/2_Teams.py", title="Đội tuyển", icon=":material/groups:"),
            st.Page("pages/3_Players.py", title="Cầu thủ", icon=":material/person:"),
            st.Page("pages/7_Import_Export.py", title="Cập nhật dữ liệu", icon=":material/sync:"),
        ],
    }
)
page.run()
