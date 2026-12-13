"""Hệ thống giao diện thể thao chuyên nghiệp — Tối ưu trình chiếu máy chiếu độ tương phản cao.

- Cỡ chữ lớn, rõ ràng cho trình chiếu lớp học (tiêu đề 27px, nội dung/bảng 15-16px, KPI 30px).
- Nền sáng dùng chữ xanh dương đậm (#0D436D / #1E40AF); nền tối dùng chữ và icon trắng (#FFFFFF / #E2E8F0).
- Căn thẳng mọi cột số bằng font-variant-numeric: tabular-nums và chống XSS qua html.escape().
"""
from html import escape
import pandas as pd
import streamlit as st

STAGE_VI = {
    "Group Stage": "Vòng bảng",
    "Round of 16": "Vòng 1/8",
    "Quarter-finals": "Tứ kết",
    "Semi-finals": "Bán kết",
    "Third-place match": "Tranh hạng 3",
    "Final": "Chung kết",
    "Friendly": "Giao hữu",
}


def stage_vi(stage_name) -> str:
    return STAGE_VI.get(str(stage_name), str(stage_name))


CSS = """<style>
:root {
    --bg: #f1f5f9;
    --surface: #ffffff;
    --surface-alt: #f8fafc;
    --line: #cbd5e1;
    --line-soft: #e2e8f0;
    --ink: #0D436D;
    --ink-2: #1E40AF;
    --muted: #24537A;
    --black: #0b0f17;
    --black-soft: #1e293b;
    --blue: #1E40AF;
    --blue-hover: #1d4ed8;
    --blue-soft: #eff6ff;
    --blue-border: #bfdbfe;
    --red: #dc2626;
    --red-hover: #b91c1c;
    --red-soft: #fef2f2;
    --red-border: #fecaca;
    --radius: 5px;
}
html, body, [class*="css"] {
    font-family: "Inter", "Segoe UI", Roboto, -apple-system, BlinkMacSystemFont, sans-serif;
    color: var(--ink);
    font-size: 15.5px;
    -webkit-font-smoothing: antialiased;
}
.stApp { background-color: var(--bg) !important; color: var(--ink) !important; }
header[data-testid="stHeader"] { background: transparent !important; height: 2.3rem; }
.stDeployButton, [data-testid="stToolbarActions"], [data-testid="stAppDeployButton"], #MainMenu, footer {
    display: none !important;
}
.block-container { max-width: 1380px; padding: 0.75rem 1.4rem 2rem !important; }
h1 { color: var(--ink) !important; font-size: 28px !important; font-weight: 800 !important; letter-spacing: -0.015em; }
h2 { color: var(--ink) !important; font-size: 21px !important; font-weight: 700 !important; }
h3, h4 { color: var(--ink) !important; font-size: 18.5px !important; font-weight: 700 !important; margin: 0.5rem 0 0.4rem !important; }
p, li, span, div { line-height: 1.42; }
[data-testid="stVerticalBlock"] { gap: 0.65rem; }
/* Sidebar nền tối (#0b0f17): toàn bộ chữ & icon trắng (#FFFFFF / #E2E8F0), cỡ 15-16px thoáng */
section[data-testid="stSidebar"] {
    background-color: var(--black) !important;
    border-right: 2px solid var(--blue);
}
section[data-testid="stSidebar"] > div:first-child { padding-top: 0.9rem; }
section[data-testid="stSidebar"] * { color: #FFFFFF; }
section[data-testid="stSidebar"] svg { fill: #FFFFFF !important; color: #FFFFFF !important; }
section[data-testid="stSidebar"] [data-testid="stSidebarNavSeparator"] { margin: 0.45rem 0; }
section[data-testid="stSidebar"] [data-testid="stSidebarNavHeader"],
section[data-testid="stSidebar"] [data-testid="stSidebarNavSeparator"] * {
    color: #E2E8F0 !important;
    font-size: 13px !important;
    font-weight: 700 !important;
    letter-spacing: 0.05em;
}
section[data-testid="stSidebar"] [data-testid="stSidebarNavItems"] span {
    font-size: 15.5px !important;
    font-weight: 600 !important;
    color: #FFFFFF !important;
    line-height: 1.45 !important;
}
section[data-testid="stSidebar"] a {
    border-radius: 5px;
    padding: 8px 12px !important;
    font-size: 15.5px !important;
    font-weight: 600 !important;
    color: #FFFFFF !important;
    transition: background-color 0.12s ease;
}
section[data-testid="stSidebar"] a:hover { background-color: rgba(255, 255, 255, 0.12); }
section[data-testid="stSidebar"] a[aria-current="page"] {
    background-color: var(--blue) !important;
    color: #FFFFFF !important;
    font-weight: 700 !important;
    border-left: 4px solid var(--red);
}
section[data-testid="stSidebar"] a[aria-current="page"] * { color: #FFFFFF !important; }
section[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] button * { color: #FFFFFF !important; }
section[data-testid="stSidebar"] hr { border-color: rgba(255, 255, 255, 0.16); margin: 0.75rem 0; }
section[data-testid="stSidebar"] label {
    font-size: 13px !important;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: #E2E8F0 !important;
    font-weight: 700 !important;
}
section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] * {
    color: #E2E8F0 !important;
    font-size: 14px !important;
}
/* Ô chọn & ô nhập liệu nền trắng -> chữ xanh dương đậm #0D436D, cỡ 15.5px */
[data-baseweb="select"] > div,
[data-baseweb="input"] > div,
[data-baseweb="base-input"],
div[data-testid="stDateInput"] input,
div[data-testid="stNumberInput"] input,
div[data-testid="stTextInput"] input {
    background-color: #ffffff !important;
    color: var(--ink) !important;
    border-color: var(--line) !important;
    border-radius: 4px !important;
    font-size: 15.5px !important;
}
[data-baseweb="select"] span,
[data-baseweb="select"] input,
[data-baseweb="select"] svg,
section[data-testid="stSidebar"] [data-baseweb="select"] *,
section[data-testid="stSidebar"] [data-baseweb="select"] span,
section[data-testid="stSidebar"] [data-baseweb="select"] svg {
    color: var(--ink) !important;
    fill: var(--ink) !important;
    font-size: 15px !important;
}
[data-baseweb="popover"] ul,
[data-baseweb="popover"] li,
[role="listbox"] {
    background-color: #ffffff !important;
    color: var(--ink) !important;
    font-size: 15.5px !important;
}
[role="option"]:hover, [aria-selected="true"][role="option"] {
    background-color: var(--blue-soft) !important;
    color: var(--blue) !important;
}
/* Brand block trong sidebar nền tối */
.sb-brand { padding: 4px 2px 6px; }
.sb-title {
    font-size: 19px;
    font-weight: 800;
    letter-spacing: -0.02em;
    color: #FFFFFF !important;
    display: flex;
    align-items: center;
    gap: 8px;
}
.sb-title-tag {
    background: var(--red);
    color: #FFFFFF !important;
    font-size: 12px;
    font-weight: 800;
    padding: 2px 7px;
    border-radius: 3px;
    letter-spacing: 0.04em;
}
.sb-sub { font-size: 13.5px; color: #E2E8F0 !important; margin-top: 3px; }
.sb-status {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    margin-top: 9px;
    padding: 4px 10px;
    border-radius: 4px;
    font-size: 13px;
    font-weight: 600;
    background: rgba(30, 64, 175, 0.35);
    border: 1px solid rgba(147, 197, 253, 0.55);
    color: #FFFFFF !important;
}
.sb-dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; }
.sb-dot.real { background: #60a5fa; }
.sb-dot.mock { background: var(--red); }
/* Competition Header: nền trắng, tiêu đề chính 28px màu #0D436D */
.comp-bar {
    background: var(--surface);
    border: 1px solid var(--line);
    border-left: 5px solid var(--blue);
    border-top: 2px solid var(--black);
    border-radius: var(--radius);
    padding: 12px 16px;
    margin-bottom: 10px;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 10px 18px;
}
.comp-bar-left { display: flex; align-items: baseline; flex-wrap: wrap; gap: 10px 14px; }
.comp-title {
    font-size: 28px !important;
    font-weight: 800 !important;
    color: var(--ink) !important;
    margin: 0 !important;
    padding: 0 !important;
    line-height: 1.2 !important;
}
.comp-meta { font-size: 15px; font-weight: 600; color: var(--ink-2) !important; font-variant-numeric: tabular-nums; }
.comp-badge {
    font-size: 12px;
    font-weight: 800;
    color: #FFFFFF !important;
    background: var(--red);
    padding: 3px 9px;
    border-radius: 4px;
    letter-spacing: 0.04em;
}
.comp-bar-right { display: flex; align-items: center; gap: 18px; font-variant-numeric: tabular-nums; }
.comp-kpi-inline { display: flex; align-items: baseline; gap: 6px; font-size: 15px; color: var(--muted) !important; font-weight: 600; }
.comp-kpi-inline strong { font-size: 18px; font-weight: 800; color: var(--ink) !important; }
/* Dải 4 chỉ số KPI: số lớn 30px màu #0D436D, nhãn 14px */
.stat-strip {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: var(--radius);
    margin: 4px 0 10px;
    overflow: hidden;
}
.stat-cell { padding: 12px 16px; border-right: 1px solid var(--line-soft); display: flex; flex-direction: column; gap: 3px; }
.stat-cell:last-child { border-right: none; }
.stat-label { font-size: 14px; text-transform: uppercase; letter-spacing: 0.03em; color: var(--ink-2) !important; font-weight: 700; }
.stat-value { font-size: 30px; font-weight: 800; color: var(--ink) !important; font-variant-numeric: tabular-nums; line-height: 1.15; }
/* Tiêu đề khối nền đen: chữ trắng #FFFFFF cỡ 18px */
.box-head {
    background: var(--black);
    color: #FFFFFF !important;
    padding: 9px 14px;
    border: 1px solid var(--black);
    border-left: 5px solid var(--blue);
    border-radius: var(--radius) var(--radius) 0 0;
    font-size: 18px;
    font-weight: 700;
    letter-spacing: 0.01em;
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
}
.box-head.accent { border-left: 5px solid var(--red); }
.box-head span { color: #FFFFFF !important; }
.box-head span.sub {
    font-size: 14px;
    font-weight: 500;
    color: #E2E8F0 !important;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
}
/* Bảng tỷ số Match Center: cỡ chữ 15.5px, tương phản cao */
.scoreboard {
    background: var(--surface);
    border: 1px solid var(--line);
    border-top: none;
    border-radius: 0 0 var(--radius) var(--radius);
    margin-bottom: 12px;
}
.sb-group-date {
    background: var(--surface-alt);
    color: var(--ink) !important;
    font-size: 14px;
    font-weight: 700;
    letter-spacing: 0.03em;
    padding: 7px 14px;
    border-top: 1px solid var(--line-soft);
    border-bottom: 1px solid var(--line-soft);
    font-variant-numeric: tabular-nums;
}
.sb-group-date:first-child { border-top: none; }
.sb-match-row {
    display: grid;
    grid-template-columns: 118px 1fr 80px 1fr 100px;
    align-items: center;
    gap: 10px;
    padding: 9px 14px;
    border-bottom: 1px solid var(--line-soft);
    font-size: 15.5px;
    transition: background-color 0.1s ease;
}
.sb-match-row:last-child { border-bottom: none; }
.sb-match-row:hover { background: var(--blue-soft); }
.sb-stage { font-size: 14px; color: var(--muted) !important; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.sb-home { text-align: right; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.sb-away { text-align: left; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.team-win { font-weight: 800; color: var(--ink) !important; }
.team-loss { font-weight: 500; color: var(--muted) !important; }
.team-draw { font-weight: 700; color: var(--ink) !important; }
.sb-score {
    text-align: center;
    font-weight: 800;
    font-variant-numeric: tabular-nums;
    background: var(--black);
    color: #FFFFFF !important;
    border-radius: 4px;
    padding: 3px 8px;
    font-size: 16px;
    letter-spacing: 0.02em;
}
.sb-status-col { text-align: right; font-size: 14px; font-weight: 700; font-variant-numeric: tabular-nums; color: var(--ink-2) !important; white-space: nowrap; }
.sb-status-col.pen { color: var(--red) !important; font-weight: 800; }
/* Bảng xếp hạng FIFA: chữ 15px xanh dương đậm #0D436D */
.st-table-wrap {
    background: var(--surface);
    border: 1px solid var(--line);
    border-top: none;
    border-radius: 0 0 var(--radius) var(--radius);
    margin-bottom: 12px;
    overflow-x: auto;
}
.fifa-table { width: 100%; border-collapse: collapse; font-size: 15px; font-variant-numeric: tabular-nums; }
.fifa-table th {
    background: var(--surface-alt);
    color: var(--ink) !important;
    font-size: 13.5px;
    text-transform: uppercase;
    letter-spacing: 0.03em;
    font-weight: 800;
    padding: 8px 8px;
    border-bottom: 1px solid var(--line);
    text-align: center;
    white-space: nowrap;
}
.fifa-table th.col-team, .fifa-table td.col-team { text-align: left; padding-left: 12px; }
.fifa-table td { padding: 9px 8px; border-bottom: 1px solid var(--line-soft); text-align: center; color: var(--ink) !important; white-space: nowrap; font-weight: 500; }
.fifa-table tbody tr:hover { background: var(--blue-soft); }
.fifa-table tr:last-child td { border-bottom: none; }
.fifa-table td.col-rank { width: 34px; font-weight: 800; color: var(--muted) !important; border-left: 4px solid transparent; }
.fifa-table tr.qualify td.col-rank { border-left: 4px solid var(--blue); color: var(--blue) !important; }
.fifa-table tr.relegate { background: #fff5f5; }
.fifa-table tr.relegate td.col-rank { border-left: 4px solid var(--red); color: var(--red) !important; }
@keyframes mdPulse {
    0%, 100% { opacity: 1; transform: scale(1); }
    50% { opacity: 0.45; transform: scale(0.82); }
}
.live-pill {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    padding: 4px 10px;
    border-radius: 999px;
    font-size: 13px;
    font-weight: 700;
    margin-bottom: 6px;
}
.live-pill.online { background: #ecfdf5; color: #065f46 !important; border: 1px solid #a7f3d0; }
.live-pill.offline { background: #f1f5f9; color: #475569 !important; border: 1px solid #cbd5e1; }
.live-dot {
    width: 8px; height: 8px; border-radius: 50%; display: inline-block;
}
.live-dot.online { background: #10b981; animation: mdPulse 1.5s infinite ease-in-out; }
.live-dot.offline { background: #94a3b8; }
.fifa-table td.col-team { font-weight: 700; color: var(--ink) !important; }
.fifa-table td.col-team-mini {
    text-align: left;
    padding-left: 10px;
    font-weight: 700;
    color: var(--ink) !important;
    max-width: 135px;
    overflow: hidden;
    text-overflow: ellipsis;
}
.fifa-table td.gd-pos { color: var(--blue) !important; font-weight: 800; }
.fifa-table td.gd-neg { color: var(--red) !important; font-weight: 800; }
.fifa-table td.gd-zero { color: var(--muted) !important; font-weight: 600; }
.fifa-table td.col-pts { font-weight: 800; color: var(--ink) !important; background: #f8fafc; font-size: 16px; }
.form-strip { display: inline-flex; align-items: center; gap: 4px; }
.form-pill {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 22px;
    height: 22px;
    border-radius: 3px;
    font-size: 12px;
    font-weight: 800;
    color: #FFFFFF !important;
}
.form-pill.W { background: var(--blue); }
.form-pill.D { background: var(--black-soft); }
.form-pill.L { background: var(--red); }
.table-foot {
    font-size: 13.5px;
    color: var(--muted) !important;
    font-weight: 600;
    padding: 8px 12px;
    background: var(--surface-alt);
    border-top: 1px solid var(--line-soft);
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
}
.legend-item { display: inline-flex; align-items: center; gap: 6px; }
.legend-bar { width: 4px; height: 13px; background: var(--blue); display: inline-block; border-radius: 1px; }
.legend-bar.rel { background: var(--red); }
.live-pill {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    background: var(--red);
    color: #FFFFFF !important;
    font-size: 11.5px;
    font-weight: 800;
    padding: 2px 8px;
    border-radius: 3px;
    letter-spacing: 0.04em;
}
.table-notes { font-size: 14px; color: var(--red) !important; font-weight: 600; background: var(--red-soft); border-top: 1px solid var(--red-border); padding: 8px 12px; }
/* Top ghi bàn: chữ 15.5px */
.scorer-row { display: flex; justify-content: space-between; align-items: center; padding: 9px 14px; border-bottom: 1px solid var(--line-soft); font-size: 15.5px; }
.scorer-row:last-child { border-bottom: none; }
.scorer-row:hover { background: var(--blue-soft); }
.scorer-rank { width: 26px; font-weight: 800; color: var(--muted) !important; font-variant-numeric: tabular-nums; }
.scorer-rank.top1 { color: var(--red) !important; }
.scorer-info { flex: 1; min-width: 0; }
.scorer-name { font-weight: 700; color: var(--ink) !important; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.scorer-team { font-size: 13.5px; color: var(--ink-2) !important; font-weight: 500; }
.scorer-goals {
    font-weight: 800;
    color: #FFFFFF !important;
    background: var(--blue);
    padding: 2px 10px;
    border-radius: 4px;
    font-size: 15px;
    font-variant-numeric: tabular-nums;
}
/* Tab ngang phẳng: tab thường #0D436D, tab đang chọn nền đen chữ trắng #FFFFFF */
.stTabs [data-baseweb="tab-list"] {
    gap: 4px;
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: var(--radius);
    padding: 4px;
    margin-bottom: 10px;
}
.stTabs [data-baseweb="tab"] {
    border-radius: 4px;
    padding: 8px 16px;
    font-weight: 700;
    font-size: 15.5px !important;
    color: var(--ink) !important;
    height: auto;
}
.stTabs [data-baseweb="tab"] p { font-size: 15.5px !important; color: var(--ink) !important; font-weight: 700 !important; }
.stTabs [data-baseweb="tab"][aria-selected="true"] { background: var(--black) !important; color: #FFFFFF !important; }
.stTabs [data-baseweb="tab"][aria-selected="true"] *,
.stTabs [data-baseweb="tab"][aria-selected="true"] p { color: #FFFFFF !important; }
.stTabs [data-baseweb="tab-highlight"] { display: none; }
/* Khung Form, DataFrame, Chart & mô tả nguồn */
[data-testid="stForm"], [data-testid="stExpander"], [data-testid="stDataFrame"], [data-testid="stPlotlyChart"] {
    background: var(--surface);
    border: 1px solid var(--line) !important;
    border-radius: var(--radius) !important;
    box-shadow: none !important;
}
[data-testid="stDataFrame"] * { font-size: 13.5px !important; color: var(--ink); }
.panel-desc {
    background: var(--surface);
    border: 1px solid var(--line);
    border-top: none;
    border-radius: 0 0 var(--radius) var(--radius);
    padding: 10px 14px;
    margin-bottom: 10px;
    font-size: 15px;
    color: var(--ink) !important;
    font-weight: 500;
    line-height: 1.45;
}
[data-testid="stCheckbox"] [role="checkbox"],
[data-testid="stCheckbox"] span[data-baseweb="checkbox"] > span:first-child {
    border-color: var(--ink) !important;
    background-color: #ffffff !important;
}
[data-testid="stCheckbox"] input:checked + div,
[data-testid="stCheckbox"] span[aria-checked="true"] {
    background-color: var(--blue) !important;
    border-color: var(--blue) !important;
}
section[data-testid="stSidebar"] [data-testid="stCheckbox"] label,
section[data-testid="stSidebar"] [data-testid="stCheckbox"] label p,
section[data-testid="stSidebar"] [data-testid="stCheckbox"] div[data-testid="stMarkdownContainer"] {
    color: #FFFFFF !important;
    background: transparent !important;
    font-size: 13.5px !important;
    font-weight: 700 !important;
}
[data-testid="stForm"] { padding: 16px 18px; }
[data-testid="stPlotlyChart"] { padding: 6px; }
.stSelectbox label, .stTextInput label, .stDateInput label, .stNumberInput label, .stMultiSelect label, .stCheckbox label, .stFileUploader label {
    font-size: 15px !important;
    font-weight: 700 !important;
    color: var(--ink) !important;
    margin-bottom: 4px !important;
}
.stCheckbox label p, [data-testid="stExpander"] summary p {
    font-size: 15px !important;
    color: var(--ink) !important;
    font-weight: 600 !important;
}
/* Nút bấm phẳng cỡ 15px */
.stButton > button, .stDownloadButton > button {
    border-radius: 4px;
    font-weight: 700;
    font-size: 15px !important;
    border: 1.5px solid var(--line);
    background: var(--surface) !important;
    color: var(--ink) !important;
    min-height: 40px;
    padding: 0 16px;
    box-shadow: none !important;
}
.stButton > button:hover, .stDownloadButton > button:hover { border-color: var(--blue); color: var(--blue) !important; background: var(--blue-soft) !important; }
.stButton > button[kind="primary"], .stFormSubmitButton > button {
    background-color: var(--red) !important;
    color: #FFFFFF !important;
    border: 1.5px solid var(--red) !important;
}
.stButton > button[kind="primary"] *, .stFormSubmitButton > button * { color: #FFFFFF !important; }
.stButton > button[kind="primary"]:hover, .stFormSubmitButton > button:hover {
    background-color: var(--red-hover) !important;
    border-color: var(--red-hover) !important;
    color: #FFFFFF !important;
}
/* Responsive cho laptop 13-14 inch (1366x768) */
@media (max-width: 1150px) {
    .block-container { padding: 0.65rem 1rem 1.5rem !important; }
    .comp-title { font-size: 24px !important; }
    .stat-strip { grid-template-columns: repeat(2, 1fr); }
    .stat-cell { border-bottom: 1px solid var(--line-soft); padding: 10px 12px; }
    .stat-value { font-size: 24px; }
    .box-head { flex-wrap: wrap; font-size: 16px; }
    .sb-match-row { grid-template-columns: 96px 1fr 72px 1fr 84px; gap: 8px; font-size: 14.5px; }
    .mini-table th:nth-child(4), .mini-table td:nth-child(4) { display: none; }
}
/* Responsive cho màn hình hẹp (mobile ~390px) */
@media (max-width: 768px) {
    .block-container { padding: 2.3rem 0.65rem 1.25rem !important; }
    .comp-bar { padding: 10px 12px; }
    .comp-title { font-size: 20px !important; }
    .comp-bar-right { width: 100%; justify-content: flex-start; gap: 12px; }
    .stat-strip { grid-template-columns: repeat(2, 1fr); }
    .stat-cell { border-bottom: 1px solid var(--line-soft); padding: 9px 10px; }
    .stat-value { font-size: 24px; }
    .sb-match-row { grid-template-columns: 1fr 66px 1fr; gap: 6px; padding: 8px 8px; font-size: 14px; }
    .sb-stage, .sb-status-col { display: none; }
    .sb-score { font-size: 14px; padding: 2px 6px; }
    .fifa-table { font-size: 13.5px; }
    .fifa-table th, .fifa-table td { padding: 6px 5px; }
}
</style>"""


def setup():
    st.html(CSS)


def sidebar_brand(is_real_backend: bool, live_online: bool = True, updated_hhmmss: str = ""):
    dot_cls = "real" if (is_real_backend and live_online) else "mock"
    if not is_real_backend:
        label = "Mock Data"
    elif live_online and updated_hhmmss:
        label = f"LIVE · {updated_hhmmss} (60s)"
    elif live_online:
        label = "LIVE · Tự động 60s"
    else:
        label = "Offline · SQLite cục bộ"
    st.sidebar.markdown(
        '<div class="sb-brand">'
        '<div class="sb-title">MATCHDATA <span class="sb-title-tag">LIVE</span></div>'
        '<div class="sb-sub">Top 4 European Leagues · 2026/27</div>'
        f'<div class="sb-status"><span class="sb-dot {dot_cls}"></span>{escape(label)}</div>'
        '</div>',
        unsafe_allow_html=True,
    )
    st.sidebar.divider()


def live_status_pill(online: bool, updated_hhmmss: str = "", extra: str = ""):
    """Hiển thị trạng thái cập nhật trực tuyến với chấm xanh nhấp nháy hoặc chế độ Offline."""
    cls = "online" if online else "offline"
    if online:
        txt = f"LIVE · Cập nhật lúc {updated_hhmmss} (tự động 60s)" if updated_hhmmss else "LIVE · Tự động cập nhật mỗi 60s"
    else:
        txt = "Offline · Dữ liệu lưu cục bộ"
    if extra:
        txt += f" · {extra}"
    st.markdown(
        f'<div class="live-pill {cls}"><span class="live-dot {cls}"></span>{escape(txt)}</div>',
        unsafe_allow_html=True,
    )


def competition_header(title: str, badge: str = "", meta: str = "", kpis=None):
    """Thanh tiêu đề giải đấu / trang phẳng trong 1 hàng."""
    badge_html = f'<span class="comp-badge">{escape(badge)}</span>' if badge else ""
    meta_html = f'<span class="comp-meta">{escape(meta)}</span>' if meta else ""
    right_html = ""
    if kpis:
        items = "".join(
            f'<div class="comp-kpi-inline"><span>{escape(str(lbl))}</span><strong>{escape(str(val))}</strong></div>'
            for lbl, val in kpis
        )
        right_html = f'<div class="comp-bar-right">{items}</div>'
    st.markdown(
        '<div class="comp-bar">'
        f'<div class="comp-bar-left"><div class="comp-title">{escape(title)}</div>{badge_html}{meta_html}</div>'
        f'{right_html}'
        '</div>',
        unsafe_allow_html=True,
    )


def page_header(title: str, guide: str = ""):
    """Giữ tương thích chữ ký hàm; hiển thị dạng thanh tiêu đề 1 hàng gọn."""
    competition_header(title, meta=guide)


def stat_strip(items):
    cells = "".join(
        f'<div class="stat-cell"><div class="stat-label">{escape(str(lbl))}</div>'
        f'<div class="stat-value">{escape(str(val))}</div></div>'
        for lbl, val in items
    )
    st.markdown(f'<div class="stat-strip">{cells}</div>', unsafe_allow_html=True)


def box_head(title: str, sub: str = "", accent: bool = False):
    cls = "box-head accent" if accent else "box-head"
    sub_html = f'<span class="sub">{escape(sub)}</span>' if sub else ""
    st.markdown(f'<div class="{cls}"><span>{escape(title)}</span>{sub_html}</div>', unsafe_allow_html=True)


def _team_result_classes(hs: int, as_: int, hp, ap):
    if hs > as_:
        return "team-win", "team-loss"
    if as_ > hs:
        return "team-loss", "team-win"
    if pd.notna(hp) and pd.notna(ap):
        if int(hp) > int(ap):
            return "team-win", "team-loss"
        if int(ap) > int(hp):
            return "team-loss", "team-win"
    return "team-draw", "team-draw"


def scoreboard_list(matches: pd.DataFrame, max_rows: int = 12):
    if matches.empty:
        st.info("Không có trận đấu trong bộ lọc hiện tại.")
        return

    df = matches.sort_values(["date", "id"], ascending=[False, False]).head(max_rows)
    chunks = ['<div class="scoreboard">']
    for dt, group in df.groupby("date", sort=False):
        parts = str(dt).split("-")
        vn_date = f"{parts[2]}/{parts[1]}/{parts[0]}" if len(parts) == 3 else str(dt)
        chunks.append(f'<div class="sb-group-date">{escape(vn_date)}</div>')
        for _, r in group.iterrows():
            hs, as_ = int(r.home_score), int(r.away_score)
            has_pen = pd.notna(r.home_pen) and pd.notna(r.away_pen)
            h_cls, a_cls = _team_result_classes(hs, as_, r.home_pen, r.away_pen)
            status_txt = f"Pen {int(r.home_pen)}-{int(r.away_pen)}" if has_pen else "FT"
            status_cls = "sb-status-col pen" if has_pen else "sb-status-col"
            chunks.append(
                '<div class="sb-match-row">'
                f'<div class="sb-stage">{escape(stage_vi(r.stage))}</div>'
                f'<div class="sb-home {h_cls}">{escape(str(r.home))}</div>'
                f'<div class="sb-score">{hs} - {as_}</div>'
                f'<div class="sb-away {a_cls}">{escape(str(r.away))}</div>'
                f'<div class="{status_cls}">{escape(status_txt)}</div>'
                '</div>'
            )
    chunks.append("</div>")
    st.markdown("".join(chunks), unsafe_allow_html=True)


def _gd_cell(gd: int) -> str:
    if gd > 0:
        return f'<td class="gd-pos">+{gd}</td>'
    if gd < 0:
        return f'<td class="gd-neg">{gd}</td>'
    return '<td class="gd-zero">0</td>'


def mini_standings_table(df: pd.DataFrame, is_league: bool = False):
    if df.empty:
        st.info("Chưa có dữ liệu bảng đấu.")
        return
    total_teams = len(df)
    league_mode = is_league or total_teams >= 8
    display_df = df.head(10) if (league_mode and total_teams > 10) else df
    qualify_cut = 4 if league_mode else 2

    rows_html = []
    for idx, (_, r) in enumerate(display_df.iterrows(), start=1):
        cls = ' class="qualify"' if idx <= qualify_cut else ""
        wdl = f"{int(r['W'])}-{int(r['D'])}-{int(r['L'])}"
        team_str = str(r["team"])
        rows_html.append(
            f"<tr{cls}>"
            f'<td class="col-rank">{idx}</td>'
            f'<td class="col-team-mini" title="{escape(team_str)}">{escape(team_str)}</td>'
            f"<td>{int(r['P'])}</td>"
            f"<td>{wdl}</td>"
            f"{_gd_cell(int(r['GD']))}"
            f'<td class="col-pts">{int(r["Pts"])}</td>'
            "</tr>"
        )
    if league_mode:
        leg = '<span class="legend-item"><span class="legend-bar"></span>Top 4 dự UEFA Champions League</span>'
        if total_teams > 10:
            leg += f'<span>Top 10 / {total_teams} CLB · Xem đủ ở BXH</span>'
    else:
        leg = '<span class="legend-item"><span class="legend-bar"></span>Nhóm dẫn đầu bảng</span>'
    html = (
        '<div class="st-table-wrap">'
        '<table class="fifa-table">'
        '<thead><tr><th>#</th><th class="col-team">Đội</th><th>Tr</th><th>T-H-B</th><th>HS</th><th>Đ</th></tr></thead>'
        f'<tbody>{"".join(rows_html)}</tbody>'
        '</table>'
        f'<div class="table-foot">{leg}</div>'
        '</div>'
    )
    st.markdown(html, unsafe_allow_html=True)


def _compute_group_form(matches_df: pd.DataFrame, group: str) -> dict[str, list[str]]:
    if matches_df is None or matches_df.empty:
        return {}
    gm = matches_df[
        (matches_df["stage"] == "Group Stage")
        & (matches_df["group_name"] == group)
    ].copy()
    if "source_type" in gm.columns:
        gm = gm[gm["source_type"].fillna("").astype(str).str.lower() != "manual"]
    gm = gm.sort_values(["date", "id"], ascending=[True, True])
    form: dict[str, list[str]] = {}
    for _, r in gm.iterrows():
        hs, as_ = int(r["home_score"]), int(r["away_score"])
        h, a = str(r["home"]), str(r["away"])
        if hs > as_:
            hr, ar = "W", "L"
        elif hs < as_:
            hr, ar = "L", "W"
        else:
            hr, ar = "D", "D"
        form.setdefault(h, []).append(hr)
        form.setdefault(a, []).append(ar)
    return form


def full_standings_table(df: pd.DataFrame, matches_df: pd.DataFrame = None, group: str = ""):
    """Bảng xếp hạng đầy đủ chuẩn 4 giải VĐQG hàng đầu châu Âu (Top 4 UCL & Nhóm xuống hạng)."""
    if df.empty:
        st.info("Chưa có dữ liệu bảng xếp hạng.")
        return

    form_map = _compute_group_form(matches_df, group) if (matches_df is not None and group) else {}
    has_form = bool(form_map)
    notes = []

    total_teams = len(df)
    is_league = (group == "League Table") or (total_teams >= 8)
    qualify_cut = 4 if is_league else 2
    relegate_start = (total_teams - 2) if (is_league and total_teams >= 10) else (total_teams + 1)

    rows_html = []
    for idx, (_, r) in enumerate(df.iterrows(), start=1):
        if idx <= qualify_cut:
            cls = ' class="qualify"'
        elif idx >= relegate_start:
            cls = ' class="relegate"'
        else:
            cls = ""
        team_name = str(r["team"])
        note = str(r.get("note", "") or "").strip()
        if note:
            notes.append(f"{team_name}: {note}")

        form_td = ""
        if has_form:
            pills = "".join(
                f'<span class="form-pill {res}">{res}</span>'
                for res in form_map.get(team_name, [])[-5:]
            )
            form_td = f'<td><span class="form-strip">{pills}</span></td>'

        rows_html.append(
            f"<tr{cls}>"
            f'<td class="col-rank">{int(r.get("display_order", idx))}</td>'
            f'<td class="col-team">{escape(team_name)}</td>'
            f"<td>{int(r['P'])}</td>"
            f"<td>{int(r['W'])}</td>"
            f"<td>{int(r['D'])}</td>"
            f"<td>{int(r['L'])}</td>"
            f"<td>{int(r['GF'])}</td>"
            f"<td>{int(r['GA'])}</td>"
            f"{_gd_cell(int(r['GD']))}"
            f'<td class="col-pts">{int(r["Pts"])}</td>'
            f"{form_td}"
            "</tr>"
        )

    form_th = "<th>Phong độ</th>" if has_form else ""
    notes_html = (
        f'<div class="table-notes">{" · ".join(escape(n) for n in notes)}</div>'
        if notes
        else ""
    )
    if is_league:
        foot_left = (
            '<span class="legend-item"><span class="legend-bar"></span>Top 4 dự UEFA Champions League</span>'
            ' &nbsp;·&nbsp; '
            '<span class="legend-item"><span class="legend-bar rel"></span>Nhóm xuống hạng</span>'
        )
        foot_right = "Xếp hạng: Điểm · Hiệu số · Bàn thắng · Đối đầu"
    else:
        foot_left = '<span class="legend-item"><span class="legend-bar"></span>Nhóm dẫn đầu</span>'
        foot_right = "Xếp hạng: Điểm · Hiệu số · Bàn thắng · Đối đầu"
    html = (
        '<div class="st-table-wrap">'
        '<table class="fifa-table">'
        f'<thead><tr><th>#</th><th class="col-team">Câu lạc bộ</th><th>Tr</th><th>T</th><th>H</th><th>B</th><th>BT</th><th>BB</th><th>HS</th><th>Điểm</th>{form_th}</tr></thead>'
        f'<tbody>{"".join(rows_html)}</tbody>'
        '</table>'
        f'{notes_html}'
        '<div class="table-foot">'
        f'<span>{foot_left}</span>'
        f'<span>{foot_right}</span>'
        '</div>'
        '</div>'
    )
    st.markdown(html, unsafe_allow_html=True)


def top_scorers_box(pg: pd.DataFrame, limit: int = 6):
    if pg.empty:
        st.info("Chưa có thống kê bàn thắng cầu thủ.")
        return
    rows = ['<div class="st-table-wrap">']
    for idx, (_, r) in enumerate(pg.head(limit).iterrows(), start=1):
        rank_cls = "scorer-rank top1" if idx == 1 else "scorer-rank"
        rows.append(
            '<div class="scorer-row">'
            f'<div class="{rank_cls}">{idx}</div>'
            f'<div class="scorer-info"><div class="scorer-name">{escape(str(r["player"]))}</div>'
            f'<div class="scorer-team">{escape(str(r["team"]))}</div></div>'
            f'<div class="scorer-goals">{int(r["goals"])}</div>'
            '</div>'
        )
    rows.append("</div>")
    st.markdown("".join(rows), unsafe_allow_html=True)
