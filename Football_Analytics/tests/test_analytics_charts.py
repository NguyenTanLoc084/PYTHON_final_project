"""Kiểm thử đơn vị cho Thành viên 5: analytics.py (công thức, tie-break FIFA) và charts.py (Plotly)."""
import pandas as pd
import pytest

from src import analytics as src_analytics
from src import charts as src_charts
from src import mock_backend
from src import services as svc
from backend.analytics import analytics as be_analytics
from backend.analytics import charts as be_charts


def test_services_uses_real_analytics_and_charts():
    assert be_analytics.IMPLEMENTED is True
    assert be_charts.IMPLEMENTED is True
    assert svc.USE_REAL_ANALYTICS is True
    assert svc.USE_REAL_CHARTS is True
    assert src_analytics.team_totals is be_analytics.team_totals
    assert src_charts.chart is be_charts.chart


def test_team_totals_ignores_penalties_and_computes_exact_values():
    matches = pd.DataFrame(
        [
            {"home": "Argentina", "away": "France", "home_score": 3, "away_score": 3, "home_pen": 4, "away_pen": 2},
            {"home": "Argentina", "away": "Croatia", "home_score": 3, "away_score": 0, "home_pen": None, "away_pen": None},
        ]
    )
    totals = src_analytics.team_totals(matches).set_index("team")
    # Argentina: 1 thắng (3-0), 1 hòa (3-3, KHÔNG cộng luân lưu 4-2)
    assert totals.loc["Argentina"].to_dict() == {"P": 2, "W": 1, "D": 1, "L": 0, "GF": 6, "GA": 3, "GD": 3, "Pts": 4}
    assert totals.loc["France"].to_dict() == {"P": 1, "W": 0, "D": 1, "L": 0, "GF": 3, "GA": 3, "GD": 0, "Pts": 1}
    assert totals.loc["Croatia"].to_dict() == {"P": 1, "W": 0, "D": 0, "L": 1, "GF": 0, "GA": 3, "GD": -3, "Pts": 0}


def test_standings_group_c_matches_manual_verification_and_excludes_knockout_and_manual():
    matches = mock_backend.list_matches("of:epl:2026-27", include_manual=True)
    # Chèn thêm 1 trận manual vào League Table để xác nhận bị loại mặc định
    manual_row = pd.DataFrame(
        [
            {
                "id": "manual:1",
                "competition_id": "of:epl:2026-27",
                "date": "2026-09-01",
                "stage": "Group Stage",
                "group_name": "League Table",
                "home_id": "of:team:everton-fc",
                "away_id": "of:team:arsenal-fc",
                "home": "Everton FC",
                "away": "Arsenal FC",
                "home_score": 9,
                "away_score": 0,
                "home_pen": None,
                "away_pen": None,
                "source_type": "manual",
            }
        ]
    )
    matches_with_manual = pd.concat([matches, manual_row], ignore_index=True)
    groups = mock_backend.list_groups("of:epl:2026-27")

    st_df = src_analytics.standings(matches_with_manual, groups, "League Table")
    assert st_df.iloc[0]["team"] == "Arsenal FC"
    assert int(st_df.iloc[0]["Pts"]) == 6
    assert int(st_df.iloc[0]["GF"]) == 4
    assert int(st_df.iloc[0]["GA"]) == 1
    assert len(st_df) == 6


def test_standings_h2h_two_team_tie_resolved_by_mini_table():
    groups = pd.DataFrame(
        [
            {"group_name": "Group X", "team": "Alpha"},
            {"group_name": "Group X", "team": "Beta"},
            {"group_name": "Group X", "team": "Gamma"},
            {"group_name": "Group X", "team": "Delta"},
        ]
    )
    # Alpha và Beta đều 4đ, GD +1, GF 2; nhưng Beta thắng Alpha 1-0!
    matches = pd.DataFrame(
        [
            {"stage": "Group Stage", "group_name": "Group X", "source_type": "openfootball", "home": "Beta", "away": "Alpha", "home_score": 1, "away_score": 0},
            {"stage": "Group Stage", "group_name": "Group X", "source_type": "openfootball", "home": "Alpha", "away": "Gamma", "home_score": 2, "away_score": 0},
            {"stage": "Group Stage", "group_name": "Group X", "source_type": "openfootball", "home": "Alpha", "away": "Delta", "home_score": 0, "away_score": 0},
            {"stage": "Group Stage", "group_name": "Group X", "source_type": "openfootball", "home": "Beta", "away": "Gamma", "home_score": 1, "away_score": 1},
            {"stage": "Group Stage", "group_name": "Group X", "source_type": "openfootball", "home": "Beta", "away": "Delta", "home_score": 0, "away_score": 0},
            {"stage": "Group Stage", "group_name": "Group X", "source_type": "openfootball", "home": "Gamma", "away": "Delta", "home_score": 0, "away_score": 0},
        ]
    )
    # Alpha: W1 D1 L1, GF=2, GA=1, GD=+1, Pts=4
    # Beta:  W1 D2 L0 -> wait: Beta has 5 pts? Let's check: Beta W(1-0), D(1-1), D(0-0) = 5 pts!
    # Đổi Beta vs Delta thành thua 0-1 -> Beta: W1 D1 L1, GF=2, GA=2 -> đổi Beta vs Gamma thành 1-0? No, let's make exact equal (Pts=4, GD=+1, GF=2):
    # Beta: W(1-0 Alpha), D(1-1 Gamma -> GF 2 GA 1), L(0-1 Delta -> GF 2 GA 2). Better: Beta beat Alpha 1-0, drew Gamma 0-0, beat Delta 1-1?
    matches.loc[4, "home_score"] = 1
    matches.loc[4, "away_score"] = 1
    # Check Alpha: L(0-1 Beta), W(2-0 Gamma), D(0-0 Delta) => P3 W1 D1 L1 GF2 GA1 GD+1 Pts4
    # Make Beta: W(1-0 Alpha), L(0-1 Gamma), D(1-1 Delta) => P3 W1 D1 L1 GF2 GA2 GD0 Pts4 (not same GD)
    # Make Alpha & Beta both (Pts=4, GD=0, GF=2):
    matches = pd.DataFrame(
        [
            {"stage": "Group Stage", "group_name": "Group X", "source_type": "openfootball", "home": "Beta", "away": "Alpha", "home_score": 1, "away_score": 0},
            {"stage": "Group Stage", "group_name": "Group X", "source_type": "openfootball", "home": "Alpha", "away": "Gamma", "home_score": 2, "away_score": 1},
            {"stage": "Group Stage", "group_name": "Group X", "source_type": "openfootball", "home": "Alpha", "away": "Delta", "home_score": 0, "away_score": 0},
            {"stage": "Group Stage", "group_name": "Group X", "source_type": "openfootball", "home": "Beta", "away": "Gamma", "home_score": 0, "away_score": 1},
            {"stage": "Group Stage", "group_name": "Group X", "source_type": "openfootball", "home": "Beta", "away": "Delta", "home_score": 1, "away_score": 1},
            {"stage": "Group Stage", "group_name": "Group X", "source_type": "openfootball", "home": "Gamma", "away": "Delta", "home_score": 0, "away_score": 0},
        ]
    )
    # Alpha: L0-1, W2-1, D0-0 => Pts 4, GF 2, GA 2, GD 0
    # Beta:  W1-0, L0-1, D1-1 => Pts 4, GF 2, GA 2, GD 0
    # Gamma: L1-2, W1-0, D0-0 => Pts 4, GF 2, GA 2, GD 0 -> 3-way tie!
    # Let's make Gamma lose to Delta 0-2 so only Alpha & Beta tie at 4 pts, GD 0, GF 2!
    matches.loc[5, "away_score"] = 2

    st_df = src_analytics.standings(matches, groups, "Group X")
    # Delta: 5đ (hạng 1); Beta & Alpha đều 4đ, GD 0, GF 2 -> Beta thắng đối đầu 1-0 nên hạng 2, Alpha hạng 3
    assert list(st_df["team"]) == ["Delta", "Beta", "Alpha", "Gamma"]
    assert st_df.loc[st_df["team"] == "Beta", "note"].iloc[0] == src_analytics.NOTE_H2H_RESOLVED
    assert st_df.loc[st_df["team"] == "Alpha", "note"].iloc[0] == src_analytics.NOTE_H2H_RESOLVED


def test_standings_h2h_still_tied_triggers_fairplay_warning():
    groups = pd.DataFrame([{"group_name": "Group Y", "team": "Team A"}, {"group_name": "Group Y", "team": "Team B"}])
    matches = pd.DataFrame(
        [
            {"stage": "Group Stage", "group_name": "Group Y", "source_type": "openfootball", "home": "Team A", "away": "Team B", "home_score": 1, "away_score": 1},
        ]
    )
    st_df = src_analytics.standings(matches, groups, "Group Y")
    assert list(st_df["team"]) == ["Team A", "Team B"]
    assert all(n == src_analytics.NOTE_FAIRPLAY_MISSING for n in st_df["note"])


def test_standings_h2h_incomplete_pairs_triggers_incomplete_warning():
    groups = pd.DataFrame(
        [
            {"group_name": "Group Z", "team": "Team A"},
            {"group_name": "Group Z", "team": "Team B"},
            {"group_name": "Group Z", "team": "Team C"},
            {"group_name": "Group Z", "team": "Team D"},
        ]
    )
    # Team A và Team B đều thắng 1-0 ở lượt 1 nhưng chưa gặp nhau
    matches = pd.DataFrame(
        [
            {"stage": "Group Stage", "group_name": "Group Z", "source_type": "openfootball", "home": "Team A", "away": "Team C", "home_score": 1, "away_score": 0},
            {"stage": "Group Stage", "group_name": "Group Z", "source_type": "openfootball", "home": "Team B", "away": "Team D", "home_score": 1, "away_score": 0},
        ]
    )
    st_df = src_analytics.standings(matches, groups, "Group Z")
    top2 = st_df[st_df["team"].isin(["Team A", "Team B"])]
    assert all(n == src_analytics.NOTE_H2H_INCOMPLETE for n in top2["note"])


def test_standings_three_team_mini_table_tiebreak():
    groups = pd.DataFrame([{"group_name": "Group T", "team": t} for t in ["A", "B", "C", "D"]])
    # A, B, C đều 6đ, GD +2, GF 4; đối đầu: A 2-0 B, B 2-1 C, C 1-0 A
    # Mini-table: A (3đ, +1, 2), C (3đ, 0, 2), B (3đ, -1, 2) -> A > C > B
    matches = pd.DataFrame(
        [
            {"stage": "Group Stage", "group_name": "Group T", "source_type": "openfootball", "home": "A", "away": "B", "home_score": 2, "away_score": 0},
            {"stage": "Group Stage", "group_name": "Group T", "source_type": "openfootball", "home": "B", "away": "C", "home_score": 2, "away_score": 1},
            {"stage": "Group Stage", "group_name": "Group T", "source_type": "openfootball", "home": "C", "away": "A", "home_score": 1, "away_score": 0},
            {"stage": "Group Stage", "group_name": "Group T", "source_type": "openfootball", "home": "A", "away": "D", "home_score": 2, "away_score": 1},
            {"stage": "Group Stage", "group_name": "Group T", "source_type": "openfootball", "home": "B", "away": "D", "home_score": 2, "away_score": 0},
            {"stage": "Group Stage", "group_name": "Group T", "source_type": "openfootball", "home": "C", "away": "D", "home_score": 2, "away_score": 0},
        ]
    )
    # Check overall:
    # A: W2-0, L0-1, W2-1 => Pts 6, GF 4, GA 2, GD +2
    # B: L0-2, W2-1, W2-0 => Pts 6, GF 4, GA 3 -> make B vs D 2-0 and C vs B 1-2 => GA=3; adjust A vs D 2-1 (GA 2), B vs D 3-0? Wait:
    # To make A, B, C all GF=4, GA=2 (GD=+2):
    # Against each other: A(GF 2, GA 1), B(GF 2, GA 3), C(GF 2, GA 2).
    # Need vs D: A(GF 2, GA 1 -> total 4-2), B(GF 2, GA -1 impossible -> shift all to GA=3: A vs D 2-2? No, must win!).
    # Shift target to GF=5, GA=3 (GD=+2):
    # A vs D: 3-2 (total 5-3), B vs D: 3-0 (total 5-3), C vs D: 3-1 (total 5-3). All win vs D!
    matches.loc[3, ["home_score", "away_score"]] = [3, 2]
    matches.loc[4, ["home_score", "away_score"]] = [3, 0]
    matches.loc[5, ["home_score", "away_score"]] = [3, 1]

    st_df = src_analytics.standings(matches, groups, "Group T")
    assert list(st_df["team"]) == ["A", "C", "B", "D"]
    assert all(
        st_df.loc[st_df["team"] == t, "note"].iloc[0] == src_analytics.NOTE_H2H_RESOLVED
        for t in ["A", "C", "B"]
    )


def test_goal_timeline_sums_by_date_without_penalties():
    matches = mock_backend.list_matches("of:epl:2026-27")
    tl = src_analytics.goal_timeline(matches)
    assert list(tl.columns) == ["date", "goals"]
    assert int(tl["goals"].sum()) == 14
    assert int(tl.loc[tl["date"] == "2026-08-29", "goals"].iloc[0]) == 4


def test_player_goals_excludes_own_goals_and_period_5():
    events = pd.DataFrame(
        [
            {"player": "Lionel Messi", "team": "Argentina", "type": "Goal", "period": 1, "outcome": "Goal", "own_goal": 0},
            {"player": "Lionel Messi", "team": "Argentina", "type": "Goal", "period": 5, "outcome": "Goal", "own_goal": 0},  # Luân lưu -> loại
            {"player": "Enzo Fernández", "team": "Argentina", "type": "Goal", "period": 2, "outcome": "Goal", "own_goal": 1},  # Phản lưới -> loại
            {"player": "Kylian Mbappé", "team": "France", "type": "Shot", "period": 2, "outcome": "Goal", "own_goal": 0},
            {"player": "Kylian Mbappé", "team": "France", "type": "Shot", "period": 4, "outcome": "Goal", "own_goal": 0},
        ]
    )
    pg = src_analytics.player_goals(events)
    assert list(pg["player"]) == ["Kylian Mbappé", "Lionel Messi"]
    assert list(pg["goals"]) == [2, 1]


def test_event_metrics_statsbomb_calculation():
    events = pd.DataFrame(
        [
            {"player": "Messi", "team": "Argentina", "type": "Shot", "period": 1, "outcome": "Goal", "xg": 0.76, "own_goal": 0},
            {"player": "Messi", "team": "Argentina", "type": "Shot", "period": 2, "outcome": "Saved", "xg": 0.14, "own_goal": 0},
            {"player": "Messi", "team": "Argentina", "type": "Shot", "period": 2, "outcome": "Off T", "xg": 0.30, "own_goal": 0},
            {"player": "Messi", "team": "Argentina", "type": "Shot", "period": 5, "outcome": "Goal", "xg": 0.78, "own_goal": 0},  # Kỳ 5 -> loại
            {"player": "Messi", "team": "Argentina", "type": "Pass", "period": 1, "outcome": None, "xg": None, "own_goal": 0},
            {"player": "Messi", "team": "Argentina", "type": "Pass", "period": 1, "outcome": None, "xg": None, "own_goal": 0},
            {"player": "Messi", "team": "Argentina", "type": "Pass", "period": 2, "outcome": "", "xg": None, "own_goal": 0},
            {"player": "Messi", "team": "Argentina", "type": "Pass", "period": 2, "outcome": "Incomplete", "xg": None, "own_goal": 0},
            {"player": "Mbappé", "team": "France", "type": "Shot", "period": 2, "outcome": "Goal", "xg": 0.78, "own_goal": 0},
            {"player": "Mbappé", "team": "France", "type": "Shot", "period": 2, "outcome": "Goal", "xg": 0.22, "own_goal": 0},
            {"player": "Mbappé", "team": "France", "type": "Pass", "period": 2, "outcome": "Complete", "xg": None, "own_goal": 0},
            {"player": "Mbappé", "team": "France", "type": "Pass", "period": 2, "outcome": "Completed", "xg": None, "own_goal": 0},
        ]
    )
    m = src_analytics.event_metrics(events, "player").set_index("player")
    assert m.loc["Mbappé"].to_dict() == {"shots": 2, "goals": 2, "xG": 1.0, "passes": 2, "completed": 2, "pass_pct": 100.0}
    assert m.loc["Messi"].to_dict() == {"shots": 3, "goals": 1, "xG": 1.2, "passes": 4, "completed": 3, "pass_pct": 75.0}


def test_charts_supports_bar_line_scatter_vietnamese_labels_and_empty_state():
    df = pd.DataFrame(
        [
            {"team": "Argentina", "GF": 15, "GA": 8, "Pts": 6, "date": "2022-11-22", "goals": 8},
            {"team": "France", "GF": 16, "GA": 8, "Pts": 6, "date": "2022-11-26", "goals": 7},
        ]
    )
    fig_bar = src_charts.chart(df, "team", "GF", "Đội ghi nhiều bàn nhất", kind="bar")
    fig_line = src_charts.chart(df, "date", "goals", "Bàn thắng theo ngày", kind="line")
    fig_scatter = src_charts.chart(df, "GF", "GA", "Tương quan bàn thắng - bàn thua", kind="scatter")

    assert fig_bar.layout.title.text == "Đội ghi nhiều bàn nhất"
    assert fig_bar.layout.yaxis.title.text == "Bàn thắng"
    assert fig_line.layout.xaxis.title.text == "Ngày thi đấu"
    assert fig_scatter.layout.xaxis.title.text == "Bàn thắng"
    assert fig_scatter.layout.yaxis.title.text == "Bàn thua"

    # Trạng thái rỗng
    empty_fig = src_charts.chart(pd.DataFrame(columns=["team", "GF"]), "team", "GF", "Biểu đồ rỗng", kind="bar")
    assert any(src_charts.EMPTY_MESSAGE in a.text for a in empty_fig.layout.annotations)

    # Loại không hợp lệ
    with pytest.raises(ValueError):
        src_charts.chart(df, "team", "GF", "Sai loại", kind="pie")
