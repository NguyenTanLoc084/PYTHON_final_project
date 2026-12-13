"""Tầng giao diện 8 trang chuẩn phần mềm phân tích bóng đá chuyên nghiệp.

Phục vụ 4 giải VĐQG hàng đầu châu Âu mùa giải hiện hành (Premier League, La Liga, Serie A, Bundesliga)
và giải tự tạo: Tổng quan, Đội tuyển/CLB, Cầu thủ, Trận đấu, Bảng xếp hạng, So sánh, Cập nhật dữ liệu và Dự đoán AI.
"""
import html
import io
import math
import os
import re
import sqlite3
from datetime import date, datetime
import pandas as pd
import streamlit as st
from . import services as svc
from .design import (
    STAGE_VI,
    stage_vi,
    setup,
    sidebar_brand,
    live_status_pill,
    competition_header,
    stat_strip,
    box_head,
    scoreboard_list,
    mini_standings_table,
    full_standings_table,
    top_scorers_box,
)

COLUMN_LABELS = {
    "date": "Ngày thi đấu",
    "home": "Đội nhà",
    "away": "Đội khách",
    "home_score": "Bàn đội nhà",
    "away_score": "Bàn đội khách",
    "home_pen": "Luân lưu nhà",
    "away_pen": "Luân lưu khách",
    "stage": "Vòng đấu",
    "group_name": "Bảng đấu",
    "name": "Tên",
    "country": "Quốc gia",
    "team": "Đội tuyển",
    "position": "Vị trí",
    "source_type": "Nguồn",
    "player": "Cầu thủ",
    "display_order": "Hạng",
    "P": "Trận",
    "W": "Thắng",
    "D": "Hòa",
    "L": "Thua",
    "GF": "Bàn thắng",
    "GA": "Bàn thua",
    "GD": "Hiệu số",
    "Pts": "Điểm",
    "note": "Ghi chú",
    "goals": "Bàn thắng",
    "shots": "Cú sút",
    "passes": "Đường chuyền",
    "completed": "Chuyền đúng",
    "pass_pct": "Chuyền đúng (%)",
    "minute": "Phút",
    "type": "Sự kiện",
    "outcome": "Kết quả",
    "started_at": "Thời gian",
    "source": "Nguồn",
    "status": "Trạng thái",
    "rows_count": "Số dòng",
}

SOURCE_LABELS = {
    "openfootball": "OpenFootball 2026/27",
    "football-data": "football-data.org Live",
    "manual": "Thủ công",
}


def _clean_display_df(df: pd.DataFrame, keep_cols=None) -> pd.DataFrame:
    if df.empty:
        return df
    out = df.copy()
    if keep_cols:
        out = out[[c for c in keep_cols if c in out.columns]]
    if "stage" in out.columns:
        out["stage"] = out["stage"].map(stage_vi)
    if "source_type" in out.columns:
        out["source_type"] = out["source_type"].map(lambda x: SOURCE_LABELS.get(str(x), str(x)))
    return out


def _comp_meta(comp: str) -> tuple[str, str]:
    comps = svc.get_competitions()
    if comps.empty or comp not in comps["id"].values:
        _, season_lbl, _ = svc.current_european_season()
        return f"Premier League {season_lbl}", season_lbl
    row = comps.set_index("id").loc[comp]
    src_lbl = SOURCE_LABELS.get(str(row["source_type"]).lower(), str(row["source_type"]))
    return str(row["name"]), f"{row['season']} · {src_lbl}"


def _comp_export_slug(comp: str) -> str:
    """Tạo tên file xuất Excel đẹp theo tên giải đấu đang chọn (ví dụ premier_league_2026_27)."""
    title, _ = _comp_meta(comp)
    clean = title.replace(" · OpenFootball", "").replace(" (Live)", "")
    clean = clean.replace("English ", "").replace("Italian ", "").replace("Deutsche ", "")
    clean = clean.replace("Spain Primera División", "la_liga")
    slug = re.sub(r"[^a-z0-9]+", "_", clean.lower()).strip("_")
    return slug or "du_lieu_giai_dau"


def _get_football_data_api_key() -> str:
    """Đọc API key football-data.org an toàn theo thứ tự: session_state -> env -> st.secrets."""
    key = st.session_state.get("football_data_api_key") or os.getenv("FOOTBALL_DATA_API_KEY") or ""
    if not key:
        try:
            key = st.secrets.get("FOOTBALL_DATA_API_KEY", "")
        except Exception:
            key = ""
    return str(key or "").strip()


def _infer_fd_league_code(comp: str) -> str | None:
    return svc.fd_code_for_comp(comp)


@st.cache_data(ttl=60, show_spinner=False)
def _cached_fetch_live_matches(api_key: str, league_code: str | None = None) -> pd.DataFrame:
    return svc.fetch_live_matches(api_key, league_code=league_code)


@st.cache_data(ttl=300, show_spinner=False)
def _cached_auto_sync(comp: str, api_key: str) -> dict:
    """Tự động đồng bộ ngầm nếu dữ liệu giải cũ hơn 5 phút; chống sập hoàn toàn khi mất mạng."""
    now_hhmmss = datetime.now().strftime("%H:%M:%S")
    if comp.startswith("manual:"):
        return {"online": True, "updated_at": now_hhmmss, "source": "local"}
    try:
        if svc.is_comp_stale(comp, max_age_seconds=300):
            res = svc.sync_comp_auto(comp, api_key=api_key)
            if res.get("offline"):
                return {"online": False, "updated_at": now_hhmmss, "source": "local"}
            return {"online": True, "updated_at": now_hhmmss, "source": res.get("source", "openfootball")}
        return {"online": True, "updated_at": now_hhmmss, "source": "sqlite-fresh"}
    except Exception:
        return {"online": False, "updated_at": now_hhmmss, "source": "local"}


@st.cache_data(ttl=300, show_spinner=False)
def _cached_sync_finished_live(league_code: str, api_key: str, finished_count: int) -> bool:
    """Chỉ đồng bộ lại SQLite khi có trận vừa kết thúc, tránh vượt giới hạn 10 req/phút."""
    if finished_count <= 0:
        return False
    try:
        svc.import_football_data_live(league_code, api_key)
        return True
    except Exception:
        return False


def _render_live_score_body(comp: str):
    api_key = _get_football_data_api_key()
    now_str = datetime.now().strftime("%H:%M:%S")
    auto_state = st.session_state.get("_live_sync_state") or {"online": True, "updated_at": now_str}
    league_code = _infer_fd_league_code(comp)

    if not api_key:
        live_status_pill(
            online=bool(auto_state.get("online", True)),
            updated_hhmmss=now_str,
            extra="OpenFootball 2026/27 · Nhập API key ở Trang 7 để xem tỷ số trực tiếp từng phút",
        )
        return

    try:
        live_df = _cached_fetch_live_matches(api_key, league_code=league_code)
    except Exception:
        live_status_pill(online=False, updated_hhmmss=now_str, extra="API bận hoặc mất mạng")
        return

    live_status_pill(online=True, updated_hhmmss=now_str, extra="football-data.org v4")
    if live_df.empty:
        return

    finished_cnt = int((live_df["status"] == "FINISHED").sum())
    if league_code and finished_cnt > 0:
        _cached_sync_finished_live(league_code, api_key, finished_cnt)

    st.markdown(
        f'<div class="box-head accent"><span>LIVE SCORE · Trận đang đá & Hôm nay</span>'
        f'<span class="sub">Cập nhật lúc {html.escape(now_str)} · tự làm mới 60s</span></div>',
        unsafe_allow_html=True,
    )
    rows_html = ['<div class="scoreboard">']
    for _, r in live_df.iterrows():
        st_lbl = str(r["status"])
        if st_lbl in ("IN_PLAY", "PAUSED", "HALFTIME"):
            minute_txt = f"{r['minute']}'" if r.get("minute") else st_lbl
            status_html = f'<div class="sb-status-col pen">{html.escape(str(minute_txt))}</div>'
        else:
            status_html = f'<div class="sb-status-col">{html.escape(st_lbl)}</div>'
        rows_html.append(
            '<div class="sb-match-row">'
            f'<div class="sb-stage">{html.escape(str(r["competition"]))}</div>'
            f'<div class="sb-home team-draw">{html.escape(str(r["home"]))}</div>'
            f'<div class="sb-score">{int(r["home_score"])} - {int(r["away_score"])}</div>'
            f'<div class="sb-away team-draw">{html.escape(str(r["away"]))}</div>'
            f'{status_html}'
            '</div>'
        )
    rows_html.append("</div>")
    st.markdown("".join(rows_html), unsafe_allow_html=True)


if hasattr(st, "fragment"):
    @st.fragment(run_every=60)
    def _live_score_fragment(comp: str):
        _render_live_score_body(comp)
else:
    def _live_score_fragment(comp: str):
        _render_live_score_body(comp)


def _render_live_toggle(comp: str, key_prefix: str):
    if st.session_state.get("global_auto_refresh", True):
        _live_score_fragment(comp)
    else:
        live_status_pill(online=False, extra="Đang tạm tắt tự động làm mới")


def _derive_group_names(matches_df: pd.DataFrame, groups_df: pd.DataFrame) -> list[str]:
    if groups_df is not None and not groups_df.empty and "group_name" in groups_df.columns:
        names = sorted(groups_df["group_name"].dropna().astype(str).unique().tolist())
        if names:
            return names
    if matches_df is not None and not matches_df.empty and "stage" in matches_df.columns:
        gs = matches_df[matches_df["stage"] == "Group Stage"]
        if not gs.empty and "group_name" in gs.columns:
            names = sorted(gs["group_name"].fillna("").astype(str).unique().tolist())
            return [n for n in names if n] or [""]
    return []


def boot() -> str:
    """Khởi tạo cấu hình trang, tự động cập nhật dữ liệu mới nhất (mặc định bật 60s) và chọn giải đấu."""
    st.set_page_config(
        page_title="MatchData · Top 4 European Leagues",
        page_icon=":material/sports_soccer:",
        layout="wide",
    )
    svc.init_db()
    flash_slot = st.empty()
    if st.session_state.pop("saved", False):
        flash_slot.success("Đã lưu thay đổi.")

    setup()

    comps = svc.get_competitions()
    if comps.empty:
        sidebar_brand(svc.IS_REAL_BACKEND, live_online=False)
        st.info("Chưa có dữ liệu giải đấu. Nhấn nút bên dưới để nạp bộ 4 giải VĐQG hàng đầu châu Âu 2026/27.")
        if st.button("Nạp 4 giải VĐQG châu Âu 2026/27", type="primary"):
            attempt(lambda: svc.import_all_top4_leagues(offline=True))
        st.stop()

    auto_refresh = st.sidebar.toggle("Tự động cập nhật (60s)", value=True, key="global_auto_refresh")

    comp_index = comps.set_index("id")
    comp = st.sidebar.selectbox(
        "Giải đấu / Bộ dữ liệu",
        comps["id"].tolist(),
        format_func=lambda x: str(comp_index.loc[x, "name"]).replace(" · OpenFootball", ""),
    )

    if auto_refresh:
        sync_state = _cached_auto_sync(comp, _get_football_data_api_key())
    else:
        sync_state = {"online": False, "updated_at": "", "source": "local"}
    st.session_state["_live_sync_state"] = sync_state

    sidebar_brand(
        svc.IS_REAL_BACKEND,
        live_online=bool(auto_refresh and sync_state.get("online", False)),
        updated_hhmmss=str(sync_state.get("updated_at", "")),
    )

    upcoming_cnt = len(svc.list_upcoming_fixtures(comp))
    cap_txt = f"{svc.count_matches(comp)} trận đã đá"
    if upcoming_cnt > 0:
        cap_txt += f" · {upcoming_cnt} trận sắp đá"
    st.sidebar.caption(cap_txt)
    return comp


def attempt(fn):
    try:
        result = fn()
        st.session_state["saved"] = True
        st.rerun()
        return result
    except (ValueError, sqlite3.Error, KeyError) as exc:
        st.error(f"Chưa thể lưu: {exc}")
    except Exception as exc:
        st.error(f"Lỗi xử lý: {exc}")
    return None


def data_table(df: pd.DataFrame, **kwargs):
    kwargs.setdefault(
        "column_config",
        {c: st.column_config.Column(label) for c, label in COLUMN_LABELS.items() if c in df.columns},
    )
    return st.dataframe(df, **kwargs)


def plot_chart(fig):
    return st.plotly_chart(
        fig,
        use_container_width=True,
        config={"displayModeBar": False, "displaylogo": False},
    )


def export_excel_button(df: pd.DataFrame, label: str = "du_lieu"):
    stream = io.BytesIO()
    with pd.ExcelWriter(stream, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Data")
    st.download_button(
        "Xuất Excel (.xlsx)",
        stream.getvalue(),
        f"{label}.xlsx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        key=f"{label}_xlsx",
    )


def dashboard(comp: str):
    """Trang 1: Tổng quan — Thanh giải đấu, bộ lọc ngang, Match Center, BXH & Top ghi bàn."""
    is_manual_comp = comp.startswith("manual:")
    matches_df = svc.list_matches(comp, include_manual=is_manual_comp)
    comp_title, meta = _comp_meta(comp)
    clean_title = comp_title.replace(" · OpenFootball", "")
    total_goals_all = int((matches_df["home_score"] + matches_df["away_score"]).sum()) if not matches_df.empty else 0
    avg_goals = f"{total_goals_all / len(matches_df):.2f}" if len(matches_df) > 0 else "0.00"
    competition_header(
        clean_title,
        badge="MATCH CENTER",
        meta=meta,
        kpis=[("Trận", len(matches_df)), ("Bàn", total_goals_all), ("TB/trận", avg_goals)],
    )

    f1, f2 = st.columns(2)
    raw_stages = sorted(matches_df["stage"].dropna().unique().tolist()) if not matches_df.empty else []
    stage_choice = f1.selectbox(
        "Vòng đấu",
        ["Tất cả"] + raw_stages,
        format_func=lambda s: "Tất cả các vòng" if s == "Tất cả" else stage_vi(s),
    )
    team_names = sorted(set(matches_df["home"]) | set(matches_df["away"])) if not matches_df.empty else []
    team_choice = f2.selectbox(
        "Đội tuyển",
        ["Tất cả"] + team_names,
        format_func=lambda t: "Tất cả các đội" if t == "Tất cả" else t,
    )

    filtered = matches_df.copy()
    if stage_choice != "Tất cả":
        filtered = filtered[filtered["stage"] == stage_choice]
    if team_choice != "Tất cả":
        filtered = filtered[(filtered["home"] == team_choice) | (filtered["away"] == team_choice)]

    _render_live_toggle(comp, "home")

    roster_df = svc.roster(comp)
    if not is_manual_comp and not roster_df.empty:
        roster_df = roster_df[roster_df["source_type"] != "manual"]
    selected_teams = set(filtered["home_id"]) | set(filtered["away_id"]) if not filtered.empty else set()
    filtered_goals = int((filtered["home_score"] + filtered["away_score"]).sum()) if not filtered.empty else 0
    stat_strip(
        [
            ("Đội tuyển", len(selected_teams)),
            ("Cầu thủ", len(roster_df[roster_df["team_id"].isin(selected_teams)]) if not roster_df.empty else 0),
            ("Trận đấu", len(filtered)),
            ("Tổng bàn thắng", filtered_goals),
        ]
    )

    main_col, side_col = st.columns([2.1, 1.0], gap="medium")
    with main_col:
        box_head("Kết quả trận đấu", f"{min(12, len(filtered))} / {len(filtered)} trận")
        scoreboard_list(filtered, max_rows=12)

        box_head("Thống kê bàn thắng", "Theo bộ lọc hiện tại")
        top_teams = svc.team_totals(filtered).sort_values("GF", ascending=False).head(8)
        c1, c2 = st.columns(2)
        with c1:
            plot_chart(svc.chart(top_teams, "team", "GF", "Đội ghi nhiều bàn nhất"))
        with c2:
            plot_chart(svc.chart(svc.goal_timeline(filtered), "date", "goals", "Bàn thắng theo ngày", kind="line"))

    with side_col:
        box_head("Bảng xếp hạng", "Nhanh", accent=True)
        groups = svc.list_groups(comp)
        grp_list = _derive_group_names(matches_df, groups)
        if grp_list:
            mini_grp = (
                st.selectbox("Chọn bảng", grp_list, key="home_mini_group", label_visibility="collapsed")
                if len(grp_list) > 1
                else grp_list[0]
            )
            mini_df = svc.standings(matches_df, groups, mini_grp, include_manual=is_manual_comp)
            mini_standings_table(mini_df, is_league=(mini_grp == "League Table"))
        else:
            st.info("Chưa có dữ liệu bảng đấu.")

        box_head("Vua phá lưới", "Top 6", accent=True)
        top_scorers_box(svc.player_goals(svc.list_competition_events(comp)), limit=6)


def teams(comp: str):
    """Trang 2: Quản lý Đội tuyển."""
    all_teams = svc.list_teams(comp, "")
    competition_header("Đội tuyển", badge=f"{len(all_teams)} đội", meta="Danh sách · Thêm mới · Cập nhật")
    tab_list, tab_add, tab_edit = st.tabs(["Danh sách", "Thêm đội mới", "Sửa / Xóa"])

    with tab_list:
        c_q, c_exp = st.columns([3.5, 1.0])
        query = c_q.text_input("Tìm tên đội", placeholder="Arsenal, Real Madrid, Inter, Bayern...")
        df = svc.list_teams(comp, query)
        with c_exp:
            st.markdown("<div style='height:22px'></div>", unsafe_allow_html=True)
            export_excel_button(df, "danh_sach_doi_tuyen")
        data_table(
            _clean_display_df(df, keep_cols=["name", "country", "source_type"]),
            hide_index=True,
            use_container_width=True,
        )

    with tab_add:
        with st.form("new_team"):
            c1, c2 = st.columns(2)
            team_name = c1.text_input("Tên đội *", placeholder="Ví dụ: Việt Nam")
            country = c2.text_input("Quốc gia", placeholder="Ví dụ: Việt Nam")
            if st.form_submit_button("Thêm đội"):
                attempt(lambda: svc.create("teams", {"name": team_name, "country": country}))

    with tab_edit:
        if all_teams.empty:
            st.info("Chưa có đội tuyển để chỉnh sửa.")
            return
        indexed = all_teams.set_index("id")
        rid = st.selectbox("Chọn đội", all_teams["id"].tolist(), format_func=lambda x: indexed.loc[x, "name"])
        row = indexed.loc[rid]
        with st.form(f"edit_team_{rid}"):
            c1, c2 = st.columns(2)
            new_name = c1.text_input("Tên mới", str(row["name"]))
            new_country = c2.text_input("Quốc gia mới", str(row.get("country") or ""))
            if st.form_submit_button("Lưu thay đổi"):
                attempt(lambda: svc.update("teams", rid, {"name": new_name, "country": new_country}))

        c_chk, c_del = st.columns([3, 1])
        confirm = c_chk.checkbox("Xác nhận xóa đội thủ công (chưa có dữ liệu liên kết)", key=f"delete_team_{rid}")
        if c_del.button("Xóa đội", disabled=not confirm):
            attempt(lambda: svc.delete("teams", rid))


def players(comp: str):
    """Trang 3: Quản lý Cầu thủ."""
    full_roster = svc.roster(comp)
    eligible = svc.eligible_teams(comp)
    team_ids = eligible["id"].tolist()
    team_labels = eligible.set_index("id")["name"].to_dict() if not eligible.empty else {}

    competition_header("Cầu thủ", badge=f"{len(full_roster)} cầu thủ", meta="Hồ sơ · Lọc theo đội & vị trí")
    tab_list, tab_add, tab_edit = st.tabs(["Danh sách", "Thêm cầu thủ", "Sửa / Xóa"])

    with tab_list:
        df = full_roster.copy()
        c1, c2, c3 = st.columns([2, 1.2, 1.2])
        query = c1.text_input("Tìm tên cầu thủ", placeholder="Haaland, Yamal, Lautaro, Kane...")
        if not df.empty:
            df = df[df["name"].str.contains(query, case=False, regex=False)]
            t_f = c2.selectbox("Đội tuyển", ["Tất cả"] + sorted(df["team"].dropna().unique().tolist()))
            p_f = c3.selectbox("Vị trí", ["Tất cả"] + sorted(df["position"].fillna("").unique().tolist()))
            if t_f != "Tất cả":
                df = df[df["team"] == t_f]
            if p_f != "Tất cả":
                df = df[df["position"].fillna("") == p_f]
        data_table(
            _clean_display_df(df, keep_cols=["name", "team", "position", "source_type"]),
            hide_index=True,
            use_container_width=True,
        )
        export_excel_button(df, "danh_sach_cau_thu")

    with tab_add:
        with st.form("new_player"):
            c1, c2, c3 = st.columns(3)
            p_name = c1.text_input("Họ tên cầu thủ *", placeholder="Nguyễn Quang Hải")
            position = c2.text_input("Vị trí", placeholder="Tiền vệ, Tiền đạo")
            tid = c3.selectbox("Đội tuyển", team_ids, format_func=team_labels.get)
            if st.form_submit_button("Thêm cầu thủ"):
                attempt(
                    lambda: svc.create(
                        "players",
                        {"name": p_name, "position": position, "team_id": tid, "competition_id": comp},
                    )
                )

    with tab_edit:
        if full_roster.empty:
            st.info("Chưa có cầu thủ để chỉnh sửa.")
            return
        indexed = full_roster.set_index("id")
        rid = st.selectbox(
            "Chọn cầu thủ",
            full_roster["id"].tolist(),
            format_func=lambda x: f"{indexed.loc[x, 'name']} ({indexed.loc[x, 'team']})",
        )
        row = indexed.loc[rid]
        with st.form(f"edit_player_{rid}"):
            c1, c2, c3 = st.columns(3)
            new_name = c1.text_input("Tên mới", str(row["name"]))
            new_pos = c2.text_input("Vị trí mới", str(row.get("position") or ""))
            cur_idx = team_ids.index(row["team_id"]) if row["team_id"] in team_ids else 0
            new_tid = c3.selectbox("Đội tuyển", team_ids, index=cur_idx, format_func=team_labels.get)
            if st.form_submit_button("Lưu cầu thủ"):
                attempt(
                    lambda: svc.update(
                        "players",
                        rid,
                        {"name": new_name, "position": new_pos, "team_id": new_tid, "competition_id": comp},
                    )
                )

        c_chk, c_del = st.columns([3, 1])
        confirm = c_chk.checkbox("Xác nhận xóa cầu thủ này", key=f"delete_player_{rid}")
        if c_del.button("Xóa cầu thủ", disabled=not confirm):
            attempt(lambda: svc.delete("players", rid))


def match_form(comp: str, teams_df: pd.DataFrame, record=None, key_prefix: str = "new") -> dict:
    labels = teams_df.set_index("id")["name"].to_dict()
    ids = teams_df["id"].tolist()

    c1, c2, c3 = st.columns(3)
    h_idx = ids.index(record.home_id) if record is not None and record.home_id in ids else 0
    a_idx = ids.index(record.away_id) if record is not None and record.away_id in ids else min(1, len(ids) - 1)
    home_id = c1.selectbox("Đội nhà", ids, index=h_idx, format_func=labels.get, key=f"{key_prefix}_home")
    away_id = c2.selectbox("Đội khách", ids, index=a_idx, format_func=labels.get, key=f"{key_prefix}_away")
    match_date = c3.date_input(
        "Ngày thi đấu",
        date.fromisoformat(str(record.date)) if record is not None else date.today(),
        key=f"{key_prefix}_date",
    )

    c4, c5, c6, c7 = st.columns([1.4, 1.2, 0.9, 0.9])
    stages = list(STAGE_VI.keys())
    if record is not None and record.stage not in stages:
        stages.append(record.stage)
    stage = c4.selectbox(
        "Vòng đấu",
        stages,
        index=stages.index(record.stage) if record is not None else stages.index("Friendly"),
        format_func=stage_vi,
        key=f"{key_prefix}_stage",
    )
    group = c5.text_input(
        "Bảng đấu",
        value=str(record.group_name) if record is not None and pd.notna(record.group_name) else "",
        placeholder="Group A",
        key=f"{key_prefix}_group",
    )
    home_score = c6.number_input("Bàn nhà", 0, 100, int(record.home_score) if record is not None else 0, step=1, key=f"{key_prefix}_hs")
    away_score = c7.number_input("Bàn khách", 0, 100, int(record.away_score) if record is not None else 0, step=1, key=f"{key_prefix}_as")

    has_pen = st.checkbox("Có đá luân lưu", value=record is not None and pd.notna(record.home_pen), key=f"{key_prefix}_pen")
    home_pen = away_pen = None
    if has_pen:
        c8, c9 = st.columns(2)
        home_pen = int(c8.number_input("Luân lưu đội nhà", 0, 100, int(record.home_pen) if record is not None and pd.notna(record.home_pen) else 4, step=1, key=f"{key_prefix}_hp"))
        away_pen = int(c9.number_input("Luân lưu đội khách", 0, 100, int(record.away_pen) if record is not None and pd.notna(record.away_pen) else 3, step=1, key=f"{key_prefix}_ap"))

    return {
        "competition_id": comp,
        "date": match_date.isoformat(),
        "stage": stage,
        "group_name": group.strip() or None,
        "home_id": home_id,
        "away_id": away_id,
        "home_score": int(home_score),
        "away_score": int(away_score),
        "home_pen": home_pen,
        "away_pen": away_pen,
    }


def matches(comp: str):
    """Trang 4: Lịch đấu, kết quả, diễn biến sự kiện và CRUD trận thủ công."""
    _, meta = _comp_meta(comp)
    competition_header("Lịch thi đấu & Kết quả", badge="FIXTURES", meta=meta)
    tab_view, tab_manual = st.tabs(["Lịch đấu & Diễn biến", "Trận đấu thủ công"])
    eligible = svc.eligible_teams(comp)

    with tab_view:
        _render_live_toggle(comp, "matches")
        include_manual = st.checkbox("Bao gồm trận tự tạo", value=comp.startswith("manual:"))
        m_df = svc.list_matches(comp, include_manual)

        c1, c2, c3, c4 = st.columns(4)
        t_list = sorted(set(m_df["home"]) | set(m_df["away"])) if not m_df.empty else []
        s_list = sorted(m_df["stage"].dropna().unique().tolist()) if not m_df.empty else []
        team = c1.selectbox("Đội tuyển", ["Tất cả"] + t_list)
        stage = c2.selectbox("Vòng đấu", ["Tất cả"] + s_list, format_func=lambda s: "Tất cả" if s == "Tất cả" else stage_vi(s))
        start = c3.date_input("Từ ngày", date.fromisoformat(m_df["date"].min()) if not m_df.empty else date(2026, 8, 1))
        end = c4.date_input("Đến ngày", date.fromisoformat(m_df["date"].max()) if not m_df.empty else date(2027, 5, 31))
        if start > end:
            st.warning("Ngày bắt đầu phải trước hoặc bằng ngày kết thúc.")

        filtered = m_df[(m_df["date"] >= start.isoformat()) & (m_df["date"] <= end.isoformat())] if not m_df.empty else m_df
        if team != "Tất cả":
            filtered = filtered[(filtered["home"] == team) | (filtered["away"] == team)]
        if stage != "Tất cả":
            filtered = filtered[filtered["stage"] == stage]

        page_size = 25
        total_rows = len(filtered)
        total_pages = max(1, math.ceil(total_rows / page_size))
        sorted_filtered = filtered.sort_values(["date", "id"], ascending=[False, False]) if not filtered.empty else filtered
        if total_pages > 1:
            pg_col1, pg_col2 = st.columns([3.2, 1.0])
            with pg_col1:
                box_head("Bảng tỷ số", f"{total_rows} trận · {page_size} trận/trang")
            with pg_col2:
                page_num = st.number_input("Trang", min_value=1, max_value=total_pages, value=1, step=1, key=f"matches_pg_{comp}")
            start_idx = (int(page_num) - 1) * page_size
            page_slice = sorted_filtered.iloc[start_idx : start_idx + page_size]
        else:
            box_head("Bảng tỷ số", f"{total_rows} trận")
            page_slice = sorted_filtered
        scoreboard_list(page_slice, max_rows=page_size)

        if not filtered.empty:
            indexed = filtered.set_index("id")
            rid = st.selectbox(
                "Chi tiết sự kiện trận đấu",
                filtered["id"].tolist(),
                format_func=lambda x: f"{indexed.loc[x, 'date']} · {indexed.loc[x, 'home']} {indexed.loc[x, 'home_score']}-{indexed.loc[x, 'away_score']} {indexed.loc[x, 'away']} ({stage_vi(indexed.loc[x, 'stage'])})",
            )
            ev_df = _clean_display_df(svc.list_match_events(rid), keep_cols=["minute", "player", "type", "outcome"])
            if ev_df.empty:
                st.info("Trận này chưa có sự kiện chi tiết.")
            else:
                data_table(ev_df, hide_index=True, use_container_width=True)

        export_excel_button(filtered, "lich_thi_dau_ket_qua")

    with tab_manual:
        st.caption("Trận thủ công tách riêng khỏi dữ liệu nguồn và không tính vào bảng xếp hạng chính thức.")
        payload = match_form(comp, eligible, key_prefix="new")
        if st.button("Lưu trận đấu mới", type="primary"):
            attempt(lambda: svc.create("matches", payload))

        own = svc.list_matches(comp, True)
        own = own[own["source_type"] == "manual"] if not own.empty else own
        if not own.empty:
            st.divider()
            m_idx = own.set_index("id")
            rid = st.selectbox(
                "Chọn trận thủ công cần sửa / xóa",
                own["id"].tolist(),
                format_func=lambda x: f"{m_idx.loc[x, 'date']} · {m_idx.loc[x, 'home']} {m_idx.loc[x, 'home_score']}-{m_idx.loc[x, 'away_score']} {m_idx.loc[x, 'away']}",
            )
            edit_payload = match_form(comp, eligible, m_idx.loc[rid], key_prefix=f"edit_{rid}")
            c_save, c_chk, c_del = st.columns([1.2, 2.2, 1.0])
            if c_save.button("Lưu cập nhật", type="primary"):
                attempt(lambda: svc.update("matches", rid, edit_payload))
            confirm = c_chk.checkbox("Xác nhận xóa trận này", key=f"delete_match_{rid}")
            if c_del.button("Xóa trận", disabled=not confirm):
                attempt(lambda: svc.delete("matches", rid))


def standings(comp: str):
    """Trang 5: Bảng xếp hạng đầy đủ (rộng 100%) + biểu đồ Điểm & Hiệu số bên dưới."""
    is_manual_comp = comp.startswith("manual:")
    comp_title, meta = _comp_meta(comp)
    competition_header(f"Bảng xếp hạng · {comp_title.replace(' · OpenFootball', '')}", badge="STANDINGS", meta=meta)
    _render_live_toggle(comp, "standings")
    groups = svc.list_groups(comp)
    matches_df = svc.list_matches(comp, include_manual=is_manual_comp)
    grp_names = _derive_group_names(matches_df, groups)
    if not grp_names:
        st.info("Chưa có dữ liệu bảng đấu (hãy thêm trận thuộc Vòng bảng / Group Stage để tự tính BXH).")
        return

    c_sel, c_exp = st.columns([3.5, 1.0])
    group = c_sel.selectbox("Chọn bảng đấu", grp_names, format_func=lambda g: "Bảng tổng sắp (League Table)" if g == "League Table" else (g or "Vòng bảng"))
    df = svc.standings(matches_df, groups, group, include_manual=is_manual_comp)
    with c_exp:
        st.markdown("<div style='height:26px'></div>", unsafe_allow_html=True)
        export_excel_button(df, f"bang_xep_hang_{(group or 'vong_bang').replace(' ', '_').lower()}")

    box_head(f"Thứ hạng {group or 'Vòng bảng'}", "Thắng 3đ · Hòa 1đ · Thua 0đ", accent=True)
    full_standings_table(df, matches_df=matches_df, group=group)

    ch1, ch2 = st.columns(2, gap="medium")
    with ch1:
        box_head("Biểu đồ điểm số", group or "Vòng bảng")
        plot_chart(svc.chart(df.head(10), "team", "Pts", f"Điểm số · {group or 'Vòng bảng'}"))
    with ch2:
        box_head("Biểu đồ hiệu số bàn thắng (GD)", group or "Vòng bảng", accent=True)
        plot_chart(svc.chart(df.head(10), "team", "GD", f"Hiệu số bàn thắng · {group or 'Vòng bảng'}"))


def comparison(comp: str):
    """Trang 6: So sánh đội tuyển và cầu thủ."""
    is_manual_comp = comp.startswith("manual:")
    _, meta = _comp_meta(comp)
    competition_header("So sánh Đội tuyển & Cầu thủ", badge="ANALYTICS", meta=meta)
    matches_df = svc.list_matches(comp, include_manual=is_manual_comp)
    totals = svc.team_totals(matches_df)
    events_df = svc.list_competition_events(comp)
    if not events_df.empty:
        identities = events_df[["player_id", "player"]].dropna().drop_duplicates()
        dup = set(identities.loc[identities["player"].duplicated(keep=False), "player"])
        events_df["player"] = events_df.apply(lambda r: f"{r.player} · {r.player_id}" if r.player in dup else r.player, axis=1)

    tab_team, tab_player = st.tabs(["Đội tuyển", "Cầu thủ"])

    with tab_team:
        team_labels = totals["team"].tolist()
        chosen = st.multiselect("Chọn đội tuyển (tối thiểu 2 đội)", team_labels, default=team_labels[:3])
        chosen_df = totals[totals["team"].isin(chosen)]
        if len(chosen) < 2:
            st.info("Chọn ít nhất 2 đội để đối chiếu.")
        data_table(_clean_display_df(chosen_df), hide_index=True, use_container_width=True)
        export_excel_button(chosen_df, "so_sanh_doi_tuyen")

        c1, c2 = st.columns(2)
        with c1:
            plot_chart(svc.chart(chosen_df, "team", "GF", "So sánh số bàn thắng"))
        with c2:
            hist = (
                matches_df.assign(total=matches_df["home_score"] + matches_df["away_score"])
                .groupby("total", as_index=False)
                .size()
                .rename(columns={"size": "count"})
                if not matches_df.empty
                else pd.DataFrame(columns=["total", "count"])
            )
            plot_chart(svc.chart(hist, "total", "count", "Phân bố tổng bàn mỗi trận"))

        plot_chart(svc.chart(svc.goal_timeline(matches_df), "date", "goals", "Tổng bàn thắng theo ngày", kind="line"))

    with tab_player:
        if comp.startswith("of:"):
            pg = svc.player_goals(events_df)
            p_list = pg["player"].unique().tolist()
            selected = st.multiselect("Chọn cầu thủ (tối thiểu 2 cầu thủ)", p_list, default=p_list[:3])
            chosen_p = pg[pg["player"].isin(selected)]
            if len(selected) < 2:
                st.info("Chọn ít nhất 2 cầu thủ để đối chiếu.")
            data_table(_clean_display_df(chosen_p), hide_index=True, use_container_width=True)
            plot_chart(svc.chart(chosen_p, "player", "goals", "So sánh số bàn thắng cầu thủ"))
            export_excel_button(chosen_p, "so_sanh_cau_thu")
        else:
            metrics = svc.event_metrics(events_df, "player")
            if metrics.empty:
                st.info("Chưa có dữ liệu sự kiện chi tiết. Vào mục Cập nhật dữ liệu để tải thêm.")
            else:
                p_list = metrics["player"].tolist()
                selected = st.multiselect("Chọn cầu thủ", p_list, default=p_list[:3])
                chosen_p = metrics[metrics["player"].isin(selected)]
                data_table(_clean_display_df(chosen_p), hide_index=True, use_container_width=True)
                c1, c2 = st.columns(2)
                with c1:
                    plot_chart(svc.chart(chosen_p, "player", "shots", "Số cú sút"))
                with c2:
                    plot_chart(svc.chart(chosen_p, "player", "xG", "Bàn thắng kỳ vọng (xG)"))
                export_excel_button(chosen_p, "thong_ke_cau_thu")


def exchange(comp: str):
    """Trang 7: Cập nhật dữ liệu (nhập CSV/Excel, xuất dữ liệu, đồng bộ 4 giải 2026/27 & tạo giải đấu)."""
    _, season_lbl, _ = svc.current_european_season()
    competition_header("Cập nhật dữ liệu", badge="DATA OPS", meta=f"CSV · Excel · football-data.org v4 · OpenFootball {season_lbl}")
    tab_file, tab_export, tab_src, tab_new_comp = st.tabs(
        ["Nhập file Excel / CSV", "Xuất dữ liệu", "Đồng bộ nguồn & Nhật ký", "Tạo giải đấu mới"]
    )

    with tab_file:
        entity_labels = {"teams": "Đội tuyển", "players": "Cầu thủ", "matches": "Trận đấu"}
        c1, c2 = st.columns([2.5, 1.2])
        entity = c1.selectbox("Bước 1 · Loại dữ liệu", list(entity_labels.keys()), format_func=entity_labels.get)
        cols_map = {
            "teams": ["name", "country"],
            "players": ["name", "position", "team_id", "competition_id"],
            "matches": ["competition_id", "date", "stage", "home_id", "away_id", "home_score", "away_score"],
        }
        with c2:
            st.markdown("<div style='height:22px'></div>", unsafe_allow_html=True)
            st.download_button(
                "Tải file mẫu CSV",
                pd.DataFrame(columns=cols_map[entity]).to_csv(index=False).encode("utf-8-sig"),
                f"mau_{entity}.csv",
                key="template_csv",
            )
        uploaded = st.file_uploader("Bước 2 · Chọn file CSV hoặc Excel (.xlsx)", type=["csv", "xlsx"])
        if uploaded:
            try:
                preview = pd.read_csv(uploaded) if uploaded.name.lower().endswith(".csv") else pd.read_excel(uploaded)
                data_table(preview.head(20), hide_index=True, use_container_width=True)
                if st.button("Bước 3 · Nhập toàn bộ file", type="primary"):
                    attempt(lambda: svc.import_table(preview, entity))
            except Exception as exc:
                st.error(f"Không đọc được file: {exc}")

        with st.expander("Tra cứu mã giải và mã đội"):
            data_table(svc.get_competitions()[["id", "name", "season"]], hide_index=True, use_container_width=True)
            t_df = svc.table("teams")
            if not t_df.empty:
                data_table(t_df[["id", "name"]], hide_index=True, use_container_width=True)

    with tab_export:
        export_map = {
            "teams": ("Đội tuyển", lambda: svc.list_teams(comp, "")),
            "players": ("Cầu thủ", lambda: svc.roster(comp)),
            "matches": ("Lịch đấu & Kết quả", lambda: svc.list_matches(comp, include_manual=True)),
            "events": ("Sự kiện trận đấu", lambda: svc.list_competition_events(comp)),
            "groups": ("Bảng phân nhóm", lambda: svc.list_groups(comp)),
            "import_logs": ("Nhật ký nhập dữ liệu", lambda: svc.list_import_logs()),
        }
        e1, e2, e3 = st.columns([2.2, 1.1, 1.1])
        exp_key = e1.selectbox(
            "Chọn bảng dữ liệu cần xuất",
            list(export_map.keys()),
            format_func=lambda k: export_map[k][0],
            key="export_entity_select",
        )
        exp_df = export_map[exp_key][1]()
        with e2:
            st.markdown("<div style='height:26px'></div>", unsafe_allow_html=True)
            export_excel_button(exp_df, f"xuat_{exp_key}")
        with e3:
            st.markdown("<div style='height:26px'></div>", unsafe_allow_html=True)
            st.download_button(
                "Xuất CSV (.csv)",
                exp_df.to_csv(index=False).encode("utf-8-sig"),
                f"xuat_{exp_key}.csv",
                "text/csv",
                key=f"xuat_{exp_key}_csv",
            )

        box_head(f"Xem trước: {export_map[exp_key][0]}", f"{len(exp_df)} dòng")
        data_table(_clean_display_df(exp_df).head(25), hide_index=True, use_container_width=True)

        comp_slug = _comp_export_slug(comp)
        if st.button("Tạo file Excel tổng hợp (6 sheet)", type="primary", key="build_all_sheets_xlsx"):
            full_stream = io.BytesIO()
            with pd.ExcelWriter(full_stream, engine="openpyxl") as writer:
                svc.list_teams(comp, "").to_excel(writer, index=False, sheet_name="Teams")
                svc.roster(comp).to_excel(writer, index=False, sheet_name="Players")
                svc.list_matches(comp, include_manual=True).to_excel(writer, index=False, sheet_name="Matches")
                svc.list_competition_events(comp).to_excel(writer, index=False, sheet_name="Events")
                svc.list_groups(comp).to_excel(writer, index=False, sheet_name="Groups")
                svc.list_import_logs().to_excel(writer, index=False, sheet_name="ImportLogs")
            st.session_state[f"export_bundle_{comp_slug}"] = full_stream.getvalue()

        bundle_bytes = st.session_state.get(f"export_bundle_{comp_slug}")
        if bundle_bytes:
            st.download_button(
                f"Tải về {comp_slug}.xlsx",
                bundle_bytes,
                f"{comp_slug}.xlsx",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                key=f"dl_all_sheets_{comp_slug}",
            )

    with tab_src:
        refresh = st.checkbox("Tải bản mới từ Internet (bỏ qua cache)")
        last_sync = svc.get_comp_imported_at(comp)
        box_head(f"Đồng bộ 4 giải VĐQG hàng đầu châu Âu (Mùa {season_lbl})", f"Gần nhất: {last_sync[:19].replace('T', ' ')} UTC" if last_sync else "OpenFootball CC0 + Real-time", accent=True)
        st.markdown(
            f'<div class="panel-desc">Tự động lấy dữ liệu mùa giải hiện hành <b>{season_lbl}</b> (trận đã đá & lịch thi đấu sắp tới) cho Premier League, La Liga, Serie A và Bundesliga.</div>',
            unsafe_allow_html=True,
        )
        if st.button("Đồng bộ nhanh cả 4 giải (PL, La Liga, Serie A, Bundesliga)", type="primary", key="sync_all_top4"):
            with st.spinner(f"Đang đồng bộ trọn bộ 4 giải châu Âu {season_lbl}..."):
                attempt(lambda: svc.import_all_top4_leagues(refresh=refresh, api_key=_get_football_data_api_key()))

        l1, l2, l3, l4 = st.columns(4)
        if l1.button(f"Premier League {season_lbl}", key="sync_pl"):
            with st.spinner(f"Đang đồng bộ Premier League {season_lbl}..."):
                attempt(lambda: svc.import_openfootball_league("pl", refresh=refresh))
        if l2.button(f"La Liga {season_lbl}", key="sync_laliga"):
            with st.spinner(f"Đang đồng bộ La Liga {season_lbl}..."):
                attempt(lambda: svc.import_openfootball_league("laliga", refresh=refresh))
        if l3.button(f"Serie A {season_lbl}", key="sync_seriea"):
            with st.spinner(f"Đang đồng bộ Serie A {season_lbl}..."):
                attempt(lambda: svc.import_openfootball_league("seriea", refresh=refresh))
        if l4.button(f"Bundesliga {season_lbl}", key="sync_bundesliga"):
            with st.spinner(f"Đang đồng bộ Bundesliga {season_lbl}..."):
                attempt(lambda: svc.import_openfootball_league("bundesliga", refresh=refresh))

        box_head("Kết nối dữ liệu Real-time (football-data.org v4)", f"Mùa {season_lbl} · Live Score · Auto 60s · Scorers", accent=True)
        st.markdown(
            '<div class="panel-desc">Đăng ký API key miễn phí tại <b>football-data.org</b> (gói Free 10 yêu cầu/phút), nhập key bên dưới (hoặc đặt biến môi trường <code>FOOTBALL_DATA_API_KEY</code>) để cập nhật tỷ số trực tiếp từng phút, lịch sắp đấu và Vua phá lưới thật.</div>',
            unsafe_allow_html=True,
        )
        fd_leagues = svc.football_data_leagues()
        fd1, fd2, fd3 = st.columns([1.8, 1.5, 1.2])
        cur_key = _get_football_data_api_key()
        api_key_in = fd1.text_input(
            "API Key football-data.org",
            value=cur_key,
            type="password",
            placeholder="Dán X-Auth-Token tại đây...",
            key="fd_api_key_input",
        )
        if api_key_in != cur_key:
            st.session_state["football_data_api_key"] = api_key_in.strip()
        fd_code = fd2.selectbox(
            "Giải đấu Real-time",
            list(fd_leagues.keys()) or ["PL"],
            format_func=lambda k: f"{k} · {fd_leagues.get(k, {}).get('name', k)}",
            key="fd_league_select",
        )
        with fd3:
            st.markdown("<div style='height:26px'></div>", unsafe_allow_html=True)
            if st.button("Cập nhật Live ngay", type="primary", key="sync_fd_live_btn"):
                st.session_state["football_data_api_key"] = api_key_in.strip()
                with st.spinner(f"Đang cập nhật Live {fd_code} ({season_lbl}) từ football-data.org..."):
                    attempt(lambda: svc.import_football_data_live(fd_code, api_key_in.strip()))

        box_head("Nhật ký nhập dữ liệu", "Gần nhất")
        logs = svc.list_import_logs()
        data_table(
            _clean_display_df(logs, keep_cols=["started_at", "source", "status", "rows_count"]),
            hide_index=True,
            use_container_width=True,
        )

    with tab_new_comp:
        box_head("Tạo giải đấu mới (Quản lý giải phong trào / CLB)", "Lưu trực tiếp SQLite", accent=True)
        st.markdown(
            '<div class="panel-desc">Tạo giải đấu riêng (ví dụ: Giải Bóng đá Sinh viên Khoa CNTT HCMUE 2026), sau đó chuyển sang giải mới ở thanh bên trái để thêm đội, nhập kết quả và tự động tính bảng xếp hạng.</div>',
            unsafe_allow_html=True,
        )
        with st.form("new_competition_form"):
            nc1, nc2 = st.columns([2, 1])
            c_name = nc1.text_input("Tên giải đấu *", placeholder="Ví dụ: Giải Sinh viên Khoa CNTT HCMUE")
            c_season = nc2.text_input("Mùa giải *", value="2026", placeholder="Ví dụ: 2026")
            if st.form_submit_button("Tạo giải đấu"):
                attempt(lambda: svc.create_competition(c_name, c_season))


def prediction(comp: str):
    """Trang 8: Dự đoán kết quả trận đấu (Poisson), Radar chiến thuật & Mô phỏng Monte Carlo."""
    is_manual_comp = comp.startswith("manual:")
    matches_df = svc.list_matches(comp, include_manual=is_manual_comp)
    upcoming_df = svc.list_upcoming_fixtures(comp)
    comp_title, meta = _comp_meta(comp)
    clean_title = comp_title.replace(" · OpenFootball", "")

    competition_header(
        f"Dự đoán & Phân tích chiến thuật · {clean_title}",
        badge="PREDICTIVE",
        meta=meta,
        kpis=[("Đã đá", len(matches_df)), ("Sắp đá", len(upcoming_df))],
    )

    if matches_df.empty or len(matches_df) < 4:
        st.info("Cần ít nhất 4 trận đã đấu trong giải để huấn luyện mô hình dự đoán Poisson.")
        return

    all_teams = sorted(set(matches_df["home"]) | set(matches_df["away"]))
    tab_pred, tab_scout, tab_sim = st.tabs(
        ["Dự đoán trận đấu & Heatmap", "Hồ sơ đối đầu & Radar chiến thuật", "Mô phỏng mùa giải & Backtest"]
    )

    with tab_pred:
        default_home, default_away = all_teams[0], all_teams[min(1, len(all_teams) - 1)]
        if not upcoming_df.empty:
            box_head("Lịch thi đấu sắp diễn ra", f"{len(upcoming_df)} trận chưa đá", accent=True)
            top_up = upcoming_df.head(20).reset_index(drop=True)
            fix_labels = [
                f"{r['date']} · {r['round']} · {r['home']} vs {r['away']}"
                for _, r in top_up.iterrows()
            ]

            def _sync_fixture_teams():
                idx = st.session_state.get("upcoming_fixture_pick", 0)
                if 0 <= idx < len(top_up):
                    rf = top_up.iloc[idx]
                    if rf["home"] in all_teams and rf["away"] in all_teams:
                        st.session_state["pred_home_team"] = rf["home"]
                        st.session_state["pred_away_team"] = rf["away"]

            chosen_idx = st.selectbox(
                "Chọn nhanh trận sắp đấu để dự đoán",
                range(len(fix_labels)),
                format_func=lambda i: fix_labels[i],
                key="upcoming_fixture_pick",
                on_change=_sync_fixture_teams,
            )
            row_fix = top_up.iloc[chosen_idx]
            if row_fix["home"] in all_teams and row_fix["away"] in all_teams:
                default_home, default_away = row_fix["home"], row_fix["away"]

        if st.session_state.get("pred_home_team") not in all_teams:
            st.session_state["pred_home_team"] = default_home

        p1, p2 = st.columns(2)
        home_team = p1.selectbox("Đội chủ nhà", all_teams, key="pred_home_team")
        away_opts = [t for t in all_teams if t != home_team]
        if st.session_state.get("pred_away_team") not in away_opts:
            st.session_state["pred_away_team"] = default_away if default_away in away_opts else away_opts[0]
        away_team = p2.selectbox("Đội khách", away_opts, key="pred_away_team")

        pred = svc.predict_match(matches_df, home_team, away_team)
        prob_home = float(pred["prob_home"])
        prob_draw = float(pred["prob_draw"])
        prob_away = round(max(0.0, 100.0 - prob_home - prob_draw), 1)
        top_score_str, top_score_pct = pred["top_scores"][0]
        stat_strip(
            [
                (f"{home_team} thắng", f"{prob_home}%"),
                ("Hòa", f"{prob_draw}%"),
                (f"{away_team} thắng", f"{prob_away}%"),
                ("Tỷ số khả dĩ nhất", f"{top_score_str} ({top_score_pct}%)"),
            ]
        )

        # Thanh tỷ lệ xác suất trực quan 3 màu (tổng đúng 100.0%, ẩn nhãn khi < 10% tránh tràn chữ)
        lbl_h = f"{prob_home}%" if prob_home >= 10.0 else ""
        lbl_d = f"{prob_draw}%" if prob_draw >= 10.0 else ""
        lbl_a = f"{prob_away}%" if prob_away >= 10.0 else ""
        st.markdown(
            f'<div style="display:flex;height:30px;border-radius:5px;overflow:hidden;border:1px solid #cbd5e1;margin-bottom:10px;font-weight:700;font-size:13.5px;color:#ffffff;">'
            f'<div style="width:{prob_home}%;background:#1E40AF;display:flex;align-items:center;justify-content:center;white-space:nowrap;">{lbl_h}</div>'
            f'<div style="width:{prob_draw}%;background:#1e293b;display:flex;align-items:center;justify-content:center;white-space:nowrap;">{lbl_d}</div>'
            f'<div style="width:{prob_away}%;background:#dc2626;display:flex;align-items:center;justify-content:center;white-space:nowrap;">{lbl_a}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

        c_hm, c_detail = st.columns([1.45, 1.0], gap="medium")
        with c_hm:
            box_head("Ma trận xác suất tỷ số (Poisson)", "Đơn vị: %")
            plot_chart(svc.score_heatmap(pred["score_matrix"], home_team, away_team))
        with c_detail:
            box_head("Chỉ số kỳ vọng trận đấu", "Mô hình Poisson", accent=True)
            summary_df = pd.DataFrame(
                [
                    {"Chỉ số": f"Bàn thắng kỳ vọng ({home_team})", "Giá trị": str(pred["expected_home"])},
                    {"Chỉ số": f"Bàn thắng kỳ vọng ({away_team})", "Giá trị": str(pred["expected_away"])},
                    {"Chỉ số": "Tài 2.5 bàn (>= 3 bàn)", "Giá trị": f"{pred['over_2_5']}%"},
                    {"Chỉ số": "Cả hai đội cùng ghi bàn (BTTS)", "Giá trị": f"{pred['btts']}%"},
                    {"Chỉ số": "Top 3 tỷ số dễ xảy ra", "Giá trị": ", ".join(f"{s} ({p}%)" for s, p in pred["top_scores"])},
                ]
            )
            data_table(summary_df, hide_index=True, use_container_width=True)

    with tab_scout:
        prof_h = svc.team_tactical_profile(matches_df, home_team)
        prof_a = svc.team_tactical_profile(matches_df, away_team)
        insights = svc.pre_match_insights(matches_df, home_team, away_team, pred)

        sc1, sc2 = st.columns([1.3, 1.0], gap="medium")
        with sc1:
            box_head("Biểu đồ Radar 6 chỉ số chiến thuật", f"{home_team} vs {away_team}")
            plot_chart(svc.tactical_radar(prof_h["scores"], prof_a["scores"], home_team, away_team))
        with sc2:
            box_head("Nhận định tự động trước trận", "Scouting Brief", accent=True)
            items_html = "".join(f"<li style='margin-bottom:8px;'>{html.escape(str(line))}</li>" for line in insights)
            st.markdown(
                f'<div class="panel-desc"><ul style="margin:4px 0 4px 18px;padding:0;">{items_html}</ul></div>',
                unsafe_allow_html=True,
            )
            comp_tbl = pd.DataFrame(
                [
                    {
                        "Chỉ số": k,
                        home_team: prof_h["scores"].get(k, 0),
                        away_team: prof_a["scores"].get(k, 0),
                    }
                    for k in prof_h["scores"].keys()
                ]
            )
            data_table(comp_tbl, hide_index=True, use_container_width=True)
            export_excel_button(comp_tbl, f"scouting_{home_team}_{away_team}".replace(" ", "_").lower())

    with tab_sim:
        bt = svc.backtest_model(matches_df, test_ratio=0.25)
        box_head("Kiểm chứng độ chính xác mô hình (Out-of-Sample Backtest)", "Huấn luyện 75% đầu · Kiểm tra 25% cuối")
        stat_strip(
            [
                ("Trận huấn luyện", bt["n_train"]),
                ("Trận kiểm chứng", bt["n_test"]),
                ("Độ chính xác 1X2", f"{bt['accuracy_pct']}%"),
                ("Brier Score (thấp hơn tốt hơn)", bt["brier_score"]),
            ]
        )

        n_sims = st.slider("Số lần mô phỏng Monte Carlo", min_value=500, max_value=3000, value=1000, step=500)
        sim_df = svc.simulate_season(matches_df, upcoming=upcoming_df, n_sims=n_sims)
        groups_check = svc.list_groups(comp)
        is_league_comp = (
            not groups_check.empty and "League Table" in set(groups_check["group_name"].dropna().astype(str))
        )
        sim_cols = ["team", "current_pts", "exp_pts", "title_pct", "top4_pct"] + (["bottom3_pct"] if is_league_comp else [])
        sim_display = sim_df[sim_cols].rename(
            columns={
                "team": "Đội",
                "current_pts": "Điểm",
                "exp_pts": "Kỳ vọng",
                "title_pct": "Vô địch %",
                "top4_pct": "Top 4 %",
                "bottom3_pct": "Cuối bảng %",
            }
        )
        sub_lbl = f"Mô phỏng {len(upcoming_df)} trận còn lại × {n_sims} lần" if not upcoming_df.empty else f"Mô phỏng giai đoạn cuối ({n_sims} lần)"
        box_head("Dự báo bảng xếp hạng cuối mùa (Monte Carlo)", sub_lbl, accent=True)
        data_table(sim_display, hide_index=True, use_container_width=True)
        plot_chart(svc.chart(sim_df.head(8), "team", "exp_pts", "Top 8 đội theo điểm kỳ vọng cuối mùa"))
        export_excel_button(sim_display, "mo_phong_monte_carlo")
