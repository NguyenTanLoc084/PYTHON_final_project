"""Thành viên 5 — Các hàm tính toán bảng điểm, xếp hạng FIFA và thống kê (không phụ thuộc Streamlit).

Bao gồm:
- team_totals(matches): Tổng hợp P/W/D/L/GF/GA/GD/Pts (không cộng luân lưu).
- standings(matches, groups, group): BXH vòng bảng FIFA (chỉ tính Group Stage không manual,
  xử lý tie-break đối đầu trực tiếp mini-table nếu đủ cặp đấu, tự động gắn cảnh báo khi
  chưa đủ cặp hoặc thiếu dữ liệu fair-play/bốc thăm).
- goal_timeline(matches): Diễn biến tổng bàn thắng theo ngày thi đấu.
- player_goals(events): Bàn thắng cầu thủ, loại phản lưới (own_goal=1) và luân lưu (period=5).
- event_metrics(events, entity): Chỉ số sự kiện StatsBomb (shots, goals, xG, passes, completed, pass_pct).
"""
from __future__ import annotations

from itertools import combinations
import pandas as pd

IMPLEMENTED = True

TEAM_TOTALS_COLS = ["team", "P", "W", "D", "L", "GF", "GA", "GD", "Pts"]
STANDINGS_COLS = ["display_order", "team", "P", "W", "D", "L", "GF", "GA", "GD", "Pts", "note"]
GOAL_TIMELINE_COLS = ["date", "goals"]
PLAYER_GOALS_COLS = ["player", "team", "goals"]

NOTE_H2H_RESOLVED = "Tách hạng bằng đối đầu trực tiếp (mini-table)"
NOTE_H2H_INCOMPLETE = "Cảnh báo: Bằng điểm/HS/BT — chưa đủ cặp đối đầu để tách hạng"
NOTE_FAIRPLAY_MISSING = "Cảnh báo: Bằng chỉ số đối đầu — thiếu dữ liệu fair-play/bốc thăm"


def _empty_frame(columns: list[str]) -> pd.DataFrame:
    return pd.DataFrame(columns=columns)


def team_totals(matches: pd.DataFrame) -> pd.DataFrame:
    """Tổng hợp chỉ số đội tuyển: P, W, D, L, GF, GA, GD, Pts.

    Quy tắc:
    - Chỉ sử dụng tỷ số chính thức trong trận (home_score, away_score),
      KHÔNG cộng tỷ số luân lưu (home_pen, away_pen) vào GF/GA hay W/D/L.
    - Bỏ qua các dòng thiếu đội hoặc thiếu tỷ số.
    """
    if matches is None or matches.empty:
        return _empty_frame(TEAM_TOTALS_COLS)

    valid = matches.dropna(subset=["home", "away", "home_score", "away_score"])
    if valid.empty:
        return _empty_frame(TEAM_TOTALS_COLS)

    rows = []
    for r in valid.to_dict("records"):
        hs = int(r["home_score"])
        as_ = int(r["away_score"])
        home = str(r["home"])
        away = str(r["away"])
        rows.append(
            {
                "team": home,
                "P": 1,
                "W": int(hs > as_),
                "D": int(hs == as_),
                "L": int(hs < as_),
                "GF": hs,
                "GA": as_,
            }
        )
        rows.append(
            {
                "team": away,
                "P": 1,
                "W": int(as_ > hs),
                "D": int(as_ == hs),
                "L": int(as_ < hs),
                "GF": as_,
                "GA": hs,
            }
        )

    df = pd.DataFrame(rows).groupby("team", as_index=False).sum()
    df["GD"] = df["GF"] - df["GA"]
    df["Pts"] = 3 * df["W"] + df["D"]
    for col in ["P", "W", "D", "L", "GF", "GA", "GD", "Pts"]:
        df[col] = df[col].astype(int)

    df = df.sort_values(
        by=["Pts", "GD", "GF", "team"],
        ascending=[False, False, False, True],
    ).reset_index(drop=True)
    return df[TEAM_TOTALS_COLS]


def _resolve_h2h_tie(
    tied_rows: pd.DataFrame,
    group_matches: pd.DataFrame,
    allow_recursion: bool = True,
) -> list[dict]:
    """Xử lý tie-break đối đầu trực tiếp (FIFA mini-table) cho nhóm đội bằng (Pts, GD, GF).

    - Kiểm tra đủ cặp đấu giữa các đội đang đồng hạng: số cặp đã đấu phải bằng C(k, 2).
    - Nếu chưa đủ cặp đấu -> giữ thứ tự chữ cái và gắn cảnh báo chưa đủ cặp đối đầu.
    - Nếu đủ cặp đấu -> lập mini-table chỉ từ các trận giữa nhóm đội đồng hạng,
      sắp xếp theo (h2h_Pts, h2h_GD, h2h_GF).
    - Nếu tách được một phần (nhóm con nhỏ hơn k) -> đệ quy mini-table cho nhóm con theo luật FIFA.
    - Nếu sau mini-table vẫn còn bằng nhau hoàn toàn -> gắn cảnh báo thiếu dữ liệu fair-play/bốc thăm.
    """
    teams = tied_rows["team"].tolist()
    k = len(teams)
    if k <= 1:
        out = tied_rows.to_dict("records")
        for rec in out:
            rec.setdefault("note", "")
        return out

    team_set = set(teams)
    h2h_matches = group_matches[
        group_matches["home"].isin(team_set) & group_matches["away"].isin(team_set)
    ]

    expected_pairs = {tuple(sorted(pair)) for pair in combinations(teams, 2)}
    played_pairs = {
        tuple(sorted((str(r["home"]), str(r["away"]))))
        for r in h2h_matches.to_dict("records")
    }

    if not expected_pairs.issubset(played_pairs):
        ordered = tied_rows.sort_values("team", ascending=True).to_dict("records")
        for rec in ordered:
            rec["note"] = NOTE_H2H_INCOMPLETE
        return ordered

    mini = team_totals(h2h_matches)
    mini = pd.DataFrame({"team": teams}).merge(mini, on="team", how="left").fillna(0)
    for col in ["Pts", "GD", "GF"]:
        mini[col] = mini[col].astype(int)

    merged = tied_rows.merge(
        mini[["team", "Pts", "GD", "GF"]].rename(
            columns={"Pts": "_h2h_pts", "GD": "_h2h_gd", "GF": "_h2h_gf"}
        ),
        on="team",
        how="left",
    )
    merged = merged.sort_values(
        by=["_h2h_pts", "_h2h_gd", "_h2h_gf", "team"],
        ascending=[False, False, False, True],
    )

    resolved: list[dict] = []
    for _, sub_group in merged.groupby(["_h2h_pts", "_h2h_gd", "_h2h_gf"], sort=False):
        clean_sub = sub_group.drop(columns=["_h2h_pts", "_h2h_gd", "_h2h_gf"])
        if len(clean_sub) == 1:
            rec = clean_sub.to_dict("records")[0]
            rec["note"] = NOTE_H2H_RESOLVED
            resolved.append(rec)
        elif allow_recursion and len(clean_sub) < k:
            # Tách được một phần: áp dụng đệ quy mini-table cho nhóm con còn đồng hạng
            resolved.extend(_resolve_h2h_tie(clean_sub, group_matches, allow_recursion=True))
        else:
            # Không thể tách thêm bằng đối đầu trực tiếp -> cần fair-play / bốc thăm
            ordered_sub = clean_sub.sort_values("team", ascending=True).to_dict("records")
            for rec in ordered_sub:
                rec["note"] = NOTE_FAIRPLAY_MISSING
            resolved.extend(ordered_sub)

    return resolved


def standings(
    matches: pd.DataFrame,
    groups: pd.DataFrame,
    group: str,
    include_manual: bool = False,
) -> pd.DataFrame:
    """Tính bảng xếp hạng vòng bảng theo quy tắc FIFA.

    Quy tắc:
    1. Chỉ tính trận có `stage == "Group Stage"`, `group_name == group`.
       Bỏ trận `source_type == "manual"` trừ khi `include_manual=True` hoặc toàn bộ trận thuộc giải tự tạo (`manual:*`).
       Không gộp vòng knock-out và không cộng bàn luân lưu.
    2. Nếu `groups` trống (như giải tự tạo chưa gán bảng), tự động suy danh sách đội từ các trận `Group Stage`.
    3. Xếp hạng tổng theo: Điểm (Pts) -> Hiệu số (GD) -> Bàn thắng (GF).
    4. Nếu bằng cả (Pts, GD, GF), áp dụng tie-break đối đầu trực tiếp (mini-table) khi đủ cặp đấu;
       tự động gắn cảnh báo vào cột `note` nếu chưa đủ cặp hoặc thiếu dữ liệu fair-play/bốc thăm.
    """
    if matches is not None and not matches.empty:
        all_manual = (
            "source_type" in matches.columns
            and (matches["source_type"].fillna("").astype(str).str.lower() == "manual").all()
        )
        allow_manual = include_manual or all_manual
        mask = (matches["stage"] == "Group Stage") & (matches["group_name"].fillna("") == (group or ""))
        if "source_type" in matches.columns and not allow_manual:
            mask = mask & (matches["source_type"].fillna("").astype(str).str.lower() != "manual")
        group_matches = matches.loc[mask].dropna(subset=["home", "away", "home_score", "away_score"]).copy()
    else:
        group_matches = _empty_frame(["home", "away", "home_score", "away_score"])

    df = team_totals(group_matches)

    members: list[str] = []
    if groups is not None and not groups.empty and "group_name" in groups.columns and "team" in groups.columns:
        members = (
            groups.loc[groups["group_name"] == group, "team"]
            .dropna()
            .astype(str)
            .drop_duplicates()
            .tolist()
        )
    if not members and not group_matches.empty:
        members = sorted(set(group_matches["home"].astype(str)) | set(group_matches["away"].astype(str)))

    if members:
        df = pd.DataFrame({"team": members}).merge(df, on="team", how="left").fillna(0)

    if df.empty:
        return _empty_frame(STANDINGS_COLS)

    for col in ["P", "W", "D", "L", "GF", "GA", "GD", "Pts"]:
        df[col] = df[col].astype(int)

    df = df.sort_values(
        by=["Pts", "GD", "GF", "team"],
        ascending=[False, False, False, True],
    ).reset_index(drop=True)

    ordered_records: list[dict] = []
    for _, bucket in df.groupby(["Pts", "GD", "GF"], sort=False):
        if len(bucket) == 1:
            rec = bucket.to_dict("records")[0]
            rec["note"] = ""
            ordered_records.append(rec)
        else:
            ordered_records.extend(_resolve_h2h_tie(bucket, group_matches))

    out = pd.DataFrame(ordered_records)
    out.insert(0, "display_order", range(1, len(out) + 1))
    return out[STANDINGS_COLS]


def goal_timeline(matches: pd.DataFrame) -> pd.DataFrame:
    """Thống kê tổng số bàn thắng theo từng ngày thi đấu (không cộng luân lưu)."""
    if matches is None or matches.empty:
        return _empty_frame(GOAL_TIMELINE_COLS)

    valid = matches.dropna(subset=["date", "home_score", "away_score"])
    if valid.empty:
        return _empty_frame(GOAL_TIMELINE_COLS)

    out = (
        valid.assign(goals=valid["home_score"].astype(int) + valid["away_score"].astype(int))
        .groupby("date", as_index=False)["goals"]
        .sum()
        .sort_values("date", ascending=True)
        .reset_index(drop=True)
    )
    out["goals"] = out["goals"].astype(int)
    return out[GOAL_TIMELINE_COLS]


def _non_period_5_mask(events: pd.DataFrame) -> pd.Series:
    """Trả về mask loại bỏ sự kiện thuộc kỳ 5 (luân lưu 11m)."""
    if "period" not in events.columns:
        return pd.Series(True, index=events.index)
    period_num = pd.to_numeric(events["period"], errors="coerce")
    return period_num.isna() | (period_num != 5)


def _non_own_goal_mask(events: pd.DataFrame) -> pd.Series:
    """Trả về mask loại bỏ bàn phản lưới nhà (own_goal == 1)."""
    if "own_goal" not in events.columns:
        return pd.Series(True, index=events.index)
    og_num = pd.to_numeric(events["own_goal"], errors="coerce").fillna(0).astype(int)
    return og_num == 0


def player_goals(events: pd.DataFrame) -> pd.DataFrame:
    """Thống kê số bàn thắng theo cầu thủ, loại trừ phản lưới nhà và luân lưu (kỳ 5).

    Hỗ trợ cả định dạng OpenFootball (`type == 'Goal'`) và StatsBomb (`type == 'Shot'` & `outcome == 'Goal'`).
    """
    if events is None or events.empty or "type" not in events.columns or "player" not in events.columns:
        return _empty_frame(PLAYER_GOALS_COLS)

    type_s = events["type"].fillna("").astype(str)
    outcome_s = events["outcome"].fillna("").astype(str) if "outcome" in events.columns else pd.Series("", index=events.index)

    is_goal = (type_s == "Goal") | ((type_s == "Shot") & (outcome_s == "Goal"))
    valid_player = events["player"].notna() & (events["player"].astype(str).str.strip() != "")

    filtered = events.loc[is_goal & _non_own_goal_mask(events) & _non_period_5_mask(events) & valid_player].copy()
    if filtered.empty:
        return _empty_frame(PLAYER_GOALS_COLS)

    if "team" not in filtered.columns:
        filtered["team"] = ""
    else:
        filtered["team"] = filtered["team"].fillna("").astype(str)

    out = (
        filtered.groupby(["player", "team"], as_index=False)
        .size()
        .rename(columns={"size": "goals"})
        .sort_values(by=["goals", "player", "team"], ascending=[False, True, True])
        .reset_index(drop=True)
    )
    out["goals"] = out["goals"].astype(int)
    return out[PLAYER_GOALS_COLS]


def event_metrics(events: pd.DataFrame, entity: str) -> pd.DataFrame:
    """Tổng hợp chỉ số sự kiện StatsBomb theo `entity` ('player' hoặc 'team').

    Trả về các cột: [entity, 'shots', 'goals', 'xG', 'passes', 'completed', 'pass_pct'].
    Quy tắc:
    - Loại kỳ 5 (luân lưu 11m) khỏi mọi chỉ số.
    - `shots`: tổng số sự kiện `type == 'Shot'`.
    - `goals`: bàn thắng hợp lệ (không phản lưới, không kỳ 5) từ `Shot` (`outcome == 'Goal'`) hoặc `Goal`.
    - `xG`: tổng giá trị cột `xg` của các cú sút, làm tròn 2 chữ số thập phân.
    - `passes`: tổng số sự kiện `type == 'Pass'`.
    - `completed`: số đường chuyền thành công (StatsBomb: `outcome` trống/NaN hoặc `'Complete'`/`'Completed'`).
    - `pass_pct`: tỷ lệ chuyền chính xác (%) = `round(100 * completed / passes, 1)` (0.0 nếu `passes == 0`).
    """
    cols = [entity, "shots", "goals", "xG", "passes", "completed", "pass_pct"]
    if events is None or events.empty or entity not in events.columns or "type" not in events.columns:
        return _empty_frame(cols)

    valid_entity = events[entity].notna() & (events[entity].astype(str).str.strip() != "")
    df = events.loc[valid_entity & _non_period_5_mask(events)].copy()
    if df.empty:
        return _empty_frame(cols)

    type_s = df["type"].fillna("").astype(str)
    outcome_s = df["outcome"].fillna("").astype(str) if "outcome" in df.columns else pd.Series("", index=df.index)
    non_og = _non_own_goal_mask(df)

    # 1. Cú sút & xG
    shots_df = df.loc[type_s == "Shot"].copy()
    if not shots_df.empty:
        xg_vals = pd.to_numeric(shots_df["xg"], errors="coerce").fillna(0.0) if "xg" in shots_df.columns else 0.0
        shots_agg = (
            shots_df.assign(_xg=xg_vals)
            .groupby(entity, as_index=False)
            .agg(shots=("type", "size"), xG=("_xg", "sum"))
        )
    else:
        shots_agg = _empty_frame([entity, "shots", "xG"])

    # 2. Bàn thắng hợp lệ (không phản lưới, không kỳ 5)
    goals_mask = (((type_s == "Shot") & (outcome_s == "Goal")) | (type_s == "Goal")) & non_og
    goals_df = df.loc[goals_mask]
    if not goals_df.empty:
        goals_agg = goals_df.groupby(entity, as_index=False).size().rename(columns={"size": "goals"})
    else:
        goals_agg = _empty_frame([entity, "goals"])

    # 3. Đường chuyền & tỷ lệ chuyền chính xác
    passes_df = df.loc[type_s == "Pass"].copy()
    if not passes_df.empty:
        pass_outcome_norm = (
            passes_df["outcome"].fillna("").astype(str).str.strip().str.lower()
            if "outcome" in passes_df.columns
            else pd.Series("", index=passes_df.index)
        )
        is_completed = pass_outcome_norm.isin(["", "complete", "completed", "success"])
        passes_agg = (
            passes_df.assign(_completed=is_completed.astype(int))
            .groupby(entity, as_index=False)
            .agg(passes=("type", "size"), completed=("_completed", "sum"))
        )
    else:
        passes_agg = _empty_frame([entity, "passes", "completed"])

    # Hợp nhất các đối tượng có ít nhất 1 sự kiện liên quan
    entities = pd.Index(
        pd.concat([shots_agg[entity], goals_agg[entity], passes_agg[entity]], ignore_index=True).dropna().unique()
    )
    if len(entities) == 0:
        return _empty_frame(cols)

    out = pd.DataFrame({entity: entities})
    out = out.merge(shots_agg, on=entity, how="left")
    out = out.merge(goals_agg, on=entity, how="left")
    out = out.merge(passes_agg, on=entity, how="left")

    for col in ["shots", "goals", "passes", "completed"]:
        out[col] = out[col].fillna(0).astype(int)
    out["xG"] = out["xG"].fillna(0.0).astype(float).round(2)
    out["pass_pct"] = out.apply(
        lambda r: round(100.0 * r["completed"] / r["passes"], 1) if r["passes"] > 0 else 0.0,
        axis=1,
    )

    out = out.sort_values(
        by=["goals", "xG", "shots", "passes", entity],
        ascending=[False, False, False, False, True],
    ).reset_index(drop=True)
    return out[cols]
