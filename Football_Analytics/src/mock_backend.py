"""Mock Backend độc lập giúp chạy và demo trọn vẹn 7 trang Frontend.

Khi 5 thành viên Backend ghép các tệp thật (database.py, repositories.py,
analytics.py, charts.py, data_loader.py) vào thư mục src/, tệp src/services.py
sẽ tự động chuyển sang dùng Backend thật mà không cần sửa code giao diện.
"""
from datetime import datetime, timezone
from pathlib import Path
import uuid
import pandas as pd

try:
    import streamlit as st
except Exception:  # Cho phép chạy kiểm thử unit không cần Streamlit runtime
    st = None

ROOT = Path(__file__).resolve().parents[1]
PALETTE = ["#1d4ed8", "#dc2626", "#0b0f17", "#2563eb", "#b91c1c", "#334155", "#60a5fa", "#64748b"]
_FALLBACK_STORE = {}


def _now_iso():
    return datetime.now(timezone.utc).isoformat()


def _initial_state():
    competitions = [
        {
            "id": "of:epl:2026-27",
            "name": "English Premier League 2026/27 (Demo)",
            "season": "2026/27",
            "source_type": "openfootball",
            "source_id": "openfootball/pl_2026_27.json",
            "imported_at": "2026-12-12T09:00:00Z",
        }
    ]
    teams = [
        {"id": "of:team:arsenal-fc", "name": "Arsenal FC", "country": "England", "source_type": "openfootball", "source_id": "Arsenal FC", "edited": 0},
        {"id": "of:team:chelsea-fc", "name": "Chelsea FC", "country": "England", "source_type": "openfootball", "source_id": "Chelsea FC", "edited": 0},
        {"id": "of:team:aston-villa-fc", "name": "Aston Villa FC", "country": "England", "source_type": "openfootball", "source_id": "Aston Villa FC", "edited": 0},
        {"id": "of:team:everton-fc", "name": "Everton FC", "country": "England", "source_type": "openfootball", "source_id": "Everton FC", "edited": 0},
        {"id": "of:team:brentford-fc", "name": "Brentford FC", "country": "England", "source_type": "openfootball", "source_id": "Brentford FC", "edited": 0},
        {"id": "of:team:fulham-fc", "name": "Fulham FC", "country": "England", "source_type": "openfootball", "source_id": "Fulham FC", "edited": 0},
    ]
    players = [
        {"id": "of:player:saka", "name": "Bukayo Saka", "position": "Tiền đạo", "source_type": "openfootball", "source_id": "Saka", "edited": 0},
        {"id": "of:player:palmer", "name": "Cole Palmer", "position": "Tiền vệ", "source_type": "openfootball", "source_id": "Palmer", "edited": 0},
        {"id": "of:player:watkins", "name": "Ollie Watkins", "position": "Tiền đạo", "source_type": "openfootball", "source_id": "Watkins", "edited": 0},
    ]
    team_players = [
        {"competition_id": "of:epl:2026-27", "team_id": "of:team:arsenal-fc", "player_id": "of:player:saka"},
        {"competition_id": "of:epl:2026-27", "team_id": "of:team:chelsea-fc", "player_id": "of:player:palmer"},
        {"competition_id": "of:epl:2026-27", "team_id": "of:team:aston-villa-fc", "player_id": "of:player:watkins"},
    ]
    team_groups = [
        {"competition_id": "of:epl:2026-27", "team_id": t["id"], "group_name": "League Table"}
        for t in teams
    ]
    matches = [
        {"id": "of:m:1", "competition_id": "of:epl:2026-27", "date": "2026-08-21", "stage": "Group Stage", "group_name": "League Table", "home_id": "of:team:arsenal-fc", "away_id": "of:team:chelsea-fc", "home_score": 2, "away_score": 1, "home_pen": None, "away_pen": None, "source_type": "openfootball"},
        {"id": "of:m:2", "competition_id": "of:epl:2026-27", "date": "2026-08-22", "stage": "Group Stage", "group_name": "League Table", "home_id": "of:team:aston-villa-fc", "away_id": "of:team:everton-fc", "home_score": 3, "away_score": 0, "home_pen": None, "away_pen": None, "source_type": "openfootball"},
        {"id": "of:m:3", "competition_id": "of:epl:2026-27", "date": "2026-08-23", "stage": "Group Stage", "group_name": "League Table", "home_id": "of:team:brentford-fc", "away_id": "of:team:fulham-fc", "home_score": 1, "away_score": 1, "home_pen": None, "away_pen": None, "source_type": "openfootball"},
        {"id": "of:m:4", "competition_id": "of:epl:2026-27", "date": "2026-08-29", "stage": "Group Stage", "group_name": "League Table", "home_id": "of:team:chelsea-fc", "away_id": "of:team:aston-villa-fc", "home_score": 2, "away_score": 2, "home_pen": None, "away_pen": None, "source_type": "openfootball"},
        {"id": "of:m:5", "competition_id": "of:epl:2026-27", "date": "2026-08-30", "stage": "Group Stage", "group_name": "League Table", "home_id": "of:team:everton-fc", "away_id": "of:team:arsenal-fc", "home_score": 0, "away_score": 2, "home_pen": None, "away_pen": None, "source_type": "openfootball"},
    ]
    match_events = [
        {"id": "ev:1", "match_id": "of:m:1", "team_id": "of:team:arsenal-fc", "player_id": "of:player:saka", "type": "Goal", "minute": 28, "period": 1, "outcome": "Goal", "xg": None, "own_goal": 0, "source_type": "openfootball"},
        {"id": "ev:2", "match_id": "of:m:1", "team_id": "of:team:chelsea-fc", "player_id": "of:player:palmer", "type": "Goal", "minute": 64, "period": 2, "outcome": "Goal", "xg": None, "own_goal": 0, "source_type": "openfootball"},
        {"id": "ev:3", "match_id": "of:m:2", "team_id": "of:team:aston-villa-fc", "player_id": "of:player:watkins", "type": "Goal", "minute": 41, "period": 1, "outcome": "Goal", "xg": None, "own_goal": 0, "source_type": "openfootball"},
    ]
    import_logs = [
        {"id": 1, "started_at": "2026-12-12T09:00:00Z", "source": "mock_demo", "status": "success", "rows_count": len(matches), "details": '{"note": "Dữ liệu mẫu Premier League 2026/27"}'}
    ]
    data_sources = [
        {"id": 1, "url": "https://raw.githubusercontent.com/openfootball/football.json/master/2026-27/en.1.json", "downloaded_at": "2026-12-12T09:00:00Z", "sha256": "demo-mock-checksum", "cache_path": "data/raw/openfootball/pl_2026_27.json"}
    ]
    return {
        "competitions": competitions,
        "teams": teams,
        "players": players,
        "team_players": team_players,
        "team_groups": team_groups,
        "matches": matches,
        "match_events": match_events,
        "import_logs": import_logs,
        "data_sources": data_sources,
    }


def _store():
    if st is not None:
        try:
            if "_mock_db" not in st.session_state:
                st.session_state["_mock_db"] = _initial_state()
            return st.session_state["_mock_db"]
        except Exception:
            pass
    if not _FALLBACK_STORE:
        _FALLBACK_STORE.update(_initial_state())
    return _FALLBACK_STORE


def db_path():
    return Path("memory://mock_frontend_demo")


def init_db():
    _store()


def get_competitions():
    return pd.DataFrame(_store()["competitions"])


def count_matches(comp):
    return sum(1 for m in _store()["matches"] if m["competition_id"] == comp)


def count_event_coverage(comp):
    return 0


def list_teams(comp, query=""):
    s = _store()
    comp_team_ids = set()
    for m in s["matches"]:
        if m["competition_id"] == comp:
            comp_team_ids.add(m["home_id"])
            comp_team_ids.add(m["away_id"])
    rows = [
        t for t in s["teams"]
        if (t["id"] in comp_team_ids or t["source_type"] == "manual")
        and query.lower() in t["name"].lower()
    ]
    rows.sort(key=lambda r: r["name"])
    return pd.DataFrame(rows) if rows else pd.DataFrame(columns=["id", "name", "country", "source_type", "edited"])


def table(entity):
    rows = _store().get(entity, [])
    return pd.DataFrame(rows)


def eligible_teams(comp):
    return list_teams(comp, "")


def roster(comp):
    s = _store()
    team_map = {t["id"]: t["name"] for t in s["teams"]}
    player_map = {p["id"]: p for p in s["players"]}
    rows = []
    for tp in s["team_players"]:
        if tp["competition_id"] == comp and tp["player_id"] in player_map:
            p = dict(player_map[tp["player_id"]])
            p["team"] = team_map.get(tp["team_id"], "")
            p["team_id"] = tp["team_id"]
            p["competition_id"] = comp
            rows.append(p)
    rows.sort(key=lambda r: r["name"])
    return pd.DataFrame(rows) if rows else pd.DataFrame(columns=["id", "name", "position", "source_type", "team", "team_id", "competition_id"])


def list_matches(comp, include_manual=False):
    s = _store()
    team_map = {t["id"]: t["name"] for t in s["teams"]}
    rows = []
    for m in s["matches"]:
        if m["competition_id"] != comp:
            continue
        if not include_manual and m["source_type"] == "manual":
            continue
        item = dict(m)
        item["home"] = team_map.get(m["home_id"], m["home_id"])
        item["away"] = team_map.get(m["away_id"], m["away_id"])
        rows.append(item)
    rows.sort(key=lambda r: (r["date"], r["id"]))
    cols = ["id", "competition_id", "date", "stage", "group_name", "home_id", "away_id", "home", "away", "home_score", "away_score", "home_pen", "away_pen", "source_type"]
    return pd.DataFrame(rows) if rows else pd.DataFrame(columns=cols)


def list_match_events(match_id):
    s = _store()
    player_map = {p["id"]: p["name"] for p in s["players"]}
    rows = []
    for e in s["match_events"]:
        if e["match_id"] == match_id:
            item = dict(e)
            item["player"] = player_map.get(e["player_id"], "")
            rows.append(item)
    rows.sort(key=lambda r: r["minute"])
    return pd.DataFrame(rows) if rows else pd.DataFrame(columns=["id", "match_id", "type", "minute", "outcome", "player"])


def list_competition_events(comp):
    s = _store()
    comp_match_ids = {m["id"] for m in s["matches"] if m["competition_id"] == comp}
    player_map = {p["id"]: p["name"] for p in s["players"]}
    team_map = {t["id"]: t["name"] for t in s["teams"]}
    rows = []
    for e in s["match_events"]:
        if e["match_id"] in comp_match_ids:
            item = dict(e)
            item["player"] = player_map.get(e["player_id"], "")
            item["team"] = team_map.get(e["team_id"], "")
            rows.append(item)
    return pd.DataFrame(rows)


def list_groups(comp):
    s = _store()
    team_map = {t["id"]: t["name"] for t in s["teams"]}
    rows = [
        {**g, "team": team_map.get(g["team_id"], "")}
        for g in s["team_groups"]
        if g["competition_id"] == comp
    ]
    return pd.DataFrame(rows)


def list_import_logs():
    return pd.DataFrame(list(reversed(_store()["import_logs"])))


def list_data_sources():
    return pd.DataFrame(_store()["data_sources"])


def db_health():
    return pd.DataFrame([{"integrity_check": "ok (mock mode)"}]), pd.DataFrame()


def create(entity, data):
    s = _store()
    rid = "manual:" + str(uuid.uuid4())
    if entity == "teams":
        nm = str(data.get("name", "")).strip()
        if not nm:
            raise ValueError("Tên không được trống.")
        if any(t["name"].lower() == nm.lower() for t in s["teams"]):
            raise ValueError("Tên đội đã tồn tại.")
        s["teams"].append({"id": rid, "name": nm, "country": str(data.get("country") or "").strip(), "source_type": "manual", "source_id": None, "edited": 0})
        return rid
    if entity == "players":
        nm = str(data.get("name", "")).strip()
        if not nm:
            raise ValueError("Tên không được trống.")
        if not data.get("team_id") or not data.get("competition_id"):
            raise ValueError("Cầu thủ cần team_id và competition_id hợp lệ.")
        s["players"].append({"id": rid, "name": nm, "position": str(data.get("position") or "").strip(), "source_type": "manual", "source_id": None, "edited": 0})
        s["team_players"].append({"competition_id": data["competition_id"], "team_id": data["team_id"], "player_id": rid})
        return rid
    if entity == "matches":
        if data["home_id"] == data["away_id"]:
            raise ValueError("Đội nhà phải khác đội khách.")
        hp, ap = data.get("home_pen"), data.get("away_pen")
        if (hp is None) != (ap is None):
            raise ValueError("Cần nhập cả hai tỷ số luân lưu.")
        if hp is not None:
            if data["home_score"] != data["away_score"] or hp == ap:
                raise ValueError("Luân lưu chỉ dùng khi hòa và phải có bên thắng.")
            if data["stage"] == "Group Stage":
                raise ValueError("Vòng bảng không có luân lưu.")
        item = dict(data)
        item["id"] = rid
        item["source_type"] = "manual"
        s["matches"].append(item)
        return rid
    raise ValueError("Bảng không hợp lệ.")


def update(entity, rid, data):
    s = _store()
    items = s.get(entity, [])
    row = next((x for x in items if x["id"] == rid), None)
    if row is None:
        raise ValueError("Không tìm thấy bản ghi.")
    if entity == "teams":
        nm = str(data.get("name", "")).strip()
        if not nm:
            raise ValueError("Tên không được trống.")
        row["name"] = nm
        row["country"] = str(data.get("country") or "").strip()
        row["edited"] = 1
        return
    if entity == "players":
        nm = str(data.get("name", "")).strip()
        if not nm:
            raise ValueError("Tên không được trống.")
        tp = next((x for x in s["team_players"] if x["player_id"] == rid and x["competition_id"] == data["competition_id"]), None)
        if row["source_type"] != "manual" and (tp is None or tp["team_id"] != data["team_id"]):
            raise ValueError("Không chuyển đội cầu thủ nguồn; tạo cầu thủ thủ công để thử nghiệm.")
        row["name"] = nm
        row["position"] = str(data.get("position") or "").strip()
        row["edited"] = 1
        if tp:
            tp["team_id"] = data["team_id"]
        return
    if entity == "matches":
        if row["source_type"] != "manual":
            raise ValueError("Trận nguồn chỉ đọc; hãy tạo trận thủ công.")
        if data["home_id"] == data["away_id"]:
            raise ValueError("Đội nhà phải khác đội khách.")
        row.update(data)
        return
    raise ValueError("Bảng không hợp lệ.")


def delete(entity, rid):
    s = _store()
    items = s.get(entity, [])
    row = next((x for x in items if x["id"] == rid), None)
    if row is None:
        raise ValueError("Không tìm thấy bản ghi.")
    if row["source_type"] != "manual":
        raise ValueError("Không xóa bản ghi nguồn; chỉ xóa dữ liệu thủ công.")
    if entity == "players":
        s["team_players"] = [x for x in s["team_players"] if x["player_id"] != rid]
    s[entity] = [x for x in items if x["id"] != rid]


def team_totals(matches: pd.DataFrame):
    rows = []
    for r in matches.to_dict("records"):
        for team, gf, ga in [(r["home"], r["home_score"], r["away_score"]), (r["away"], r["away_score"], r["home_score"])]:
            rows.append(dict(team=team, P=1, W=int(gf > ga), D=int(gf == ga), L=int(gf < ga), GF=gf, GA=ga))
    if not rows:
        return pd.DataFrame(columns=["team", "P", "W", "D", "L", "GF", "GA", "GD", "Pts"])
    df = pd.DataFrame(rows).groupby("team", as_index=False).sum()
    df["GD"] = df["GF"] - df["GA"]
    df["Pts"] = 3 * df["W"] + df["D"]
    return df


def standings(matches: pd.DataFrame, groups: pd.DataFrame, group: str):
    f = matches[(matches.stage == "Group Stage") & (matches.group_name == group) & (matches.source_type != "manual")]
    df = team_totals(f)
    members = groups[groups.group_name == group]["team"].tolist() if not groups.empty else []
    if members:
        df = pd.DataFrame({"team": members}).merge(df, on="team", how="left").fillna(0)
    if df.empty:
        return df
    for c in ["P", "W", "D", "L", "GF", "GA", "GD", "Pts"]:
        df[c] = df[c].astype(int)
    df = df.sort_values(["Pts", "GD", "GF", "team"], ascending=[False, False, False, True]).reset_index(drop=True)
    df["note"] = ""
    df.insert(0, "display_order", range(1, len(df) + 1))
    return df


def goal_timeline(matches: pd.DataFrame):
    if matches.empty:
        return pd.DataFrame(columns=["date", "goals"])
    return matches.assign(goals=matches.home_score + matches.away_score).groupby("date", as_index=False)["goals"].sum()


def player_goals(events: pd.DataFrame):
    if events.empty:
        return pd.DataFrame(columns=["player", "team", "goals"])
    goals = events[(events.type == "Goal") & (events.own_goal == 0)]
    return goals.groupby(["player", "team"], as_index=False).size().rename(columns={"size": "goals"}).sort_values("goals", ascending=False)


def event_metrics(events: pd.DataFrame, entity: str):
    return pd.DataFrame(columns=[entity, "shots", "goals", "xG", "passes", "completed", "pass_pct"])


def chart(df, x, y, title, kind="bar", color=None):
    import plotly.express as px

    labels = {
        "GF": "Bàn thắng",
        "GA": "Bàn thua",
        "Pts": "Điểm",
        "goals": "Bàn thắng",
        "team": "Đội",
        "player": "Cầu thủ",
        "date": "Ngày",
        "count": "Số trận",
        "total": "Tổng bàn/trận",
        "xG": "Bàn kỳ vọng (xG)",
        "shots": "Cú sút",
        "passes": "Đường chuyền",
        "pass_pct": "Chuyền chính xác (%)",
    }
    auto_color = color or (x if kind == "bar" and x in ("team", "player") else None)
    fig = {"bar": px.bar, "line": px.line, "scatter": px.scatter}[kind](
        df,
        x=x,
        y=y,
        color=auto_color,
        title=title,
        color_discrete_sequence=PALETTE,
        template="plotly_white",
        labels=labels,
    )
    fig.update_layout(
        font=dict(family="Inter, Segoe UI, Arial", color="#0D436D", size=14),
        title=dict(font=dict(size=17, color="#0D436D")),
        margin=dict(l=28, r=20, t=54, b=42),
        height=360,
        paper_bgcolor="white",
        plot_bgcolor="white",
        showlegend=bool(color),
        hoverlabel=dict(bgcolor="#0b0f17", font_color="#FFFFFF"),
        bargap=0.36,
    )
    fig.update_xaxes(showgrid=False, zeroline=False, title_font=dict(size=14, color="#0D436D"), tickfont=dict(size=13.5, color="#0D436D"))
    fig.update_yaxes(gridcolor="#e2e8f0", zeroline=False, title_font=dict(size=14, color="#0D436D"), tickfont=dict(size=13.5, color="#0D436D"))
    if kind == "line":
        fig.update_traces(line_width=2.5, mode="lines+markers", marker_size=6, fill="tozeroy", fillcolor="rgba(29,78,216,0.08)")
    if df.empty:
        fig.add_annotation(text="Chưa có dữ liệu trong bộ lọc này", xref="paper", yref="paper", x=0.5, y=0.5, showarrow=False)
    return fig


def import_openfootball(refresh=False):
    s = _store()
    s["import_logs"].append(
        {"id": len(s["import_logs"]) + 1, "started_at": _now_iso(), "source": "openfootball (mock)", "status": "success", "rows_count": len(s["matches"]), "details": '{"mode": "mock_demo"}'}
    )
    return {"matches": len(s["matches"])}


def import_statsbomb(limit=2, refresh=False, progress=None):
    if progress:
        for i in range(1, limit + 1):
            progress(i, limit)
    raise ValueError("Đang chạy chế độ Mock Frontend. Hãy ghép module Backend 1 (data_loader.py) để tải StatsBomb thật.")


def import_table(frame: pd.DataFrame, entity: str):
    count = 0
    for _, row in frame.drop_duplicates().iterrows():
        create(entity, row.to_dict())
        count += 1
    s = _store()
    s["import_logs"].append(
        {"id": len(s["import_logs"]) + 1, "started_at": _now_iso(), "source": f"file:{entity} (mock)", "status": "success", "rows_count": count, "details": f'{{"rows": {count}}}'}
    )
    return count
