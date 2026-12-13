"""Kiểm thử đơn vị cho phân hệ Dự đoán Poisson, Monte Carlo, Backtest, Radar, 4 giải châu Âu 2026/27 và Tạo giải mới."""
from datetime import datetime, timezone
import pandas as pd
import pytest

from backend.analytics import charts, predictor
from backend.database.db import init_db
from backend.database import repositories as repo
from backend.etl import data_loader as dl


@pytest.fixture
def epl_db(tmp_path):
    path = tmp_path / "epl_test.db"
    init_db(path)
    dl.import_openfootball_league("pl", path=path, offline=True)
    return path


def test_import_pl_2026_27_and_upcoming_fixtures_idempotent(epl_db):
    matches = repo.list_matches("of:epl:2026-27", path=epl_db)
    assert len(matches) >= 30
    upcoming = dl.list_upcoming_fixtures("of:epl:2026-27")
    assert len(upcoming) > 0
    # Nạp lặp lần 2 không nhân đôi
    r2 = dl.import_openfootball_league("pl", path=epl_db, offline=True)
    assert r2["so_dong_thay_doi"] == 0


def test_all_4_european_leagues_2026_27_and_season_helper():
    slug, lbl, yr = dl.current_european_season(datetime(2026, 12, 12, tzinfo=timezone.utc))
    assert (slug, lbl, yr) == ("2026-27", "2026/27", 2026)
    slug2, lbl2, yr2 = dl.current_european_season(datetime(2027, 3, 15, tzinfo=timezone.utc))
    assert (slug2, lbl2, yr2) == ("2026-27", "2026/27", 2026)

    comps = repo.table("competitions")
    comp_ids = set(comps["id"])
    expected_of = {"of:epl:2026-27", "of:laliga:2026-27", "of:seriea:2026-27", "of:bundesliga:2026-27"}
    expected_fd = {"fd:pl:2026-27", "fd:pd:2026-27", "fd:sa:2026-27", "fd:bl1:2026-27"}
    assert comp_ids == expected_of or comp_ids == expected_fd


def test_predict_match_probabilities_and_heatmap(epl_db):
    matches = repo.list_matches("of:epl:2026-27", path=epl_db)
    teams = sorted(set(matches["home"]))
    pred = predictor.predict_match(matches, teams[0], teams[1])
    total = pred["prob_home"] + pred["prob_draw"] + pred["prob_away"]
    assert 99.5 <= total <= 100.5
    assert pred["score_matrix"].shape == (5, 5)
    assert len(pred["top_scores"]) == 3
    fig = charts.score_heatmap(pred["score_matrix"], teams[0], teams[1])
    assert fig.data and fig.data[0].type == "heatmap"

    with pytest.raises(ValueError):
        predictor.predict_match(matches, teams[0], teams[0])


def test_backtest_model_returns_valid_metrics(epl_db):
    matches = repo.list_matches("of:epl:2026-27", path=epl_db)
    bt = predictor.backtest_model(matches, test_ratio=0.25)
    assert bt["n_train"] >= 20
    assert bt["n_test"] >= 5
    assert 0.0 <= bt["accuracy_pct"] <= 100.0
    assert 0.0 < bt["brier_score"] < 1.5


def test_monte_carlo_simulation_and_radar_insights(epl_db):
    matches = repo.list_matches("of:epl:2026-27", path=epl_db)
    upcoming = dl.list_upcoming_fixtures("of:epl:2026-27")
    sim = predictor.simulate_season(matches, upcoming=upcoming, n_sims=500, seed=7)
    assert len(sim) == 20
    assert 99.0 <= sim["title_pct"].sum() <= 101.0

    t1, t2 = sim["team"].iloc[0], sim["team"].iloc[1]
    p1 = predictor.team_tactical_profile(matches, t1)
    p2 = predictor.team_tactical_profile(matches, t2)
    assert len(p1["scores"]) == 6
    assert all(0.0 <= v <= 100.0 for v in p1["scores"].values())

    pred = predictor.predict_match(matches, t1, t2)
    insights = predictor.pre_match_insights(matches, t1, t2, pred)
    assert len(insights) >= 3
    radar = charts.tactical_radar(p1["scores"], p2["scores"], t1, t2)
    assert len(radar.data) == 2


def test_create_manual_competition(tmp_path):
    path = tmp_path / "manual_comp.db"
    init_db(path)
    cid = repo.create_competition("Giải Sinh viên CNTT HCMUE", "2026", path=path)
    assert cid.startswith("manual:comp:")
    comps = repo.table("competitions", path=path)
    assert cid in set(comps["id"])


def test_manual_competition_standings_without_team_groups(tmp_path):
    """Giải tự tạo (manual:*) chưa có bảng team_groups vẫn phải tự tính được BXH vòng bảng."""
    from backend.analytics import analytics as an

    path = tmp_path / "manual_st.db"
    init_db(path)
    cid = repo.create_competition("Giải Khoa CNTT", "2026", path=path)
    t1 = repo.create("teams", {"name": "CNTT K49", "country": "VN"}, path=path)
    t2 = repo.create("teams", {"name": "CNTT K50", "country": "VN"}, path=path)
    repo.create(
        "matches",
        {
            "competition_id": cid,
            "date": "2026-05-10",
            "stage": "Group Stage",
            "group_name": "Bảng A",
            "home_id": t1,
            "away_id": t2,
            "home_score": 3,
            "away_score": 1,
        },
        path=path,
    )
    m_df = repo.list_matches(cid, include_manual=True, path=path)
    empty_groups = pd.DataFrame(columns=["competition_id", "team_id", "group_name", "team"])
    st_df = an.standings(m_df, empty_groups, "Bảng A", include_manual=True)
    assert list(st_df["team"]) == ["CNTT K49", "CNTT K50"]
    assert list(st_df["Pts"]) == [3, 0]
    assert list(st_df["GD"]) == [2, -2]


def test_football_data_live_normalization_and_import(tmp_path, monkeypatch):
    """Kiểm thử chuẩn hóa JSON giả lập từ football-data.org (FINISHED, IN_PLAY, SCHEDULED, scorers)."""
    path = tmp_path / "fd_live.db"
    init_db(path)
    monkeypatch.setattr(dl, "RAW_DIR", tmp_path / "raw")

    mock_matches = {
        "competition": {"name": "Premier League", "code": "PL"},
        "matches": [
            {
                "id": 9001,
                "utcDate": "2026-05-01T14:00:00Z",
                "status": "FINISHED",
                "matchday": 35,
                "stage": "REGULAR_SEASON",
                "season": {"startDate": "2025-08-15", "endDate": "2026-05-25"},
                "homeTeam": {"id": 57, "shortName": "Arsenal"},
                "awayTeam": {"id": 64, "shortName": "Liverpool"},
                "score": {"fullTime": {"home": 2, "away": 1}, "penalties": {"home": None, "away": None}},
            },
            {
                "id": 9002,
                "utcDate": "2026-05-09T14:00:00Z",
                "status": "IN_PLAY",
                "minute": 67,
                "matchday": 36,
                "stage": "REGULAR_SEASON",
                "season": {"startDate": "2025-08-15", "endDate": "2026-05-25"},
                "homeTeam": {"id": 65, "shortName": "Man City"},
                "awayTeam": {"id": 61, "shortName": "Chelsea"},
                "score": {"fullTime": {"home": 1, "away": 1}},
            },
            {
                "id": 9003,
                "utcDate": "2026-05-16T14:00:00Z",
                "status": "SCHEDULED",
                "matchday": 37,
                "stage": "REGULAR_SEASON",
                "season": {"startDate": "2025-08-15", "endDate": "2026-05-25"},
                "homeTeam": {"id": 57, "shortName": "Arsenal"},
                "awayTeam": {"id": 65, "shortName": "Man City"},
                "score": {"fullTime": {"home": None, "away": None}},
            },
        ],
    }
    mock_scorers = {
        "scorers": [
            {
                "player": {"id": 777, "name": "Bukayo Saka", "position": "Offence"},
                "team": {"id": 57, "shortName": "Arsenal"},
                "goals": 2,
            }
        ]
    }

    def fake_fetch(endpoint, api_key, timeout=10):
        return mock_scorers if "scorers" in endpoint else mock_matches

    monkeypatch.setattr(dl, "_tai_football_data_json", fake_fetch)

    res = dl.import_football_data_live("PL", "test-api-key", path=path)
    assert res["so_tran"] == 1
    assert res["so_tran_sap_da"] == 1
    assert res["so_tran_live"] == 1
    assert res["so_cau_thu"] == 1

    # Kiểm tra lịch sắp đá đã được lưu cache cho Trang 8
    up = dl.list_upcoming_fixtures(res["giai"])
    assert len(up) == 1
    assert up.iloc[0]["home"] == "Arsenal" and up.iloc[0]["away"] == "Man City"

    # Kiểm tra fetch_live_matches trả về trận IN_PLAY
    live_df = dl.fetch_live_matches("test-api-key", league_code="PL")
    assert len(live_df) == 1
    assert live_df.iloc[0]["status"] == "IN_PLAY"
    assert int(live_df.iloc[0]["minute"]) == 67
