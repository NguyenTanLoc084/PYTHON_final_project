"""Cầu nối trung tâm (Adapter) giữa Frontend (Thành viên 1) và 5 thư mục Backend.

Mỗi thành viên Backend phát triển độc lập trong thư mục riêng dưới `backend/`:
- backend/database/    (Thành viên 4: SQLite & CRUD)
- backend/analytics/   (Thành viên 5: Thống kê, BXH & Biểu đồ)
- backend/etl/         (Thành viên 2: Nhập nguồn OpenFootball & StatsBomb)
- backend/validation/  (Thành viên 3: Làm sạch & Nhập tệp CSV/Excel)

Khi một thành viên hoàn thành module của mình và đặt `IMPLEMENTED = True`,
Frontend sẽ tự động chuyển riêng phần đó sang Backend thật; các phần chưa xong
vẫn tiếp tục chạy mượt với `src/mock_backend.py` để cả nhóm test dần từng bước.
"""
from . import mock_backend as _mock

# 1. Database & Repositories (Thành viên 4)
try:
    from backend.database import db as _db
    from backend.database import repositories as _repo
    USE_REAL_DB = bool(getattr(_repo, "IMPLEMENTED", False))
except Exception:
    _db = _repo = None
    USE_REAL_DB = False

# 2. Analytics (Thành viên 5)
try:
    from backend.analytics import analytics as _an
    USE_REAL_ANALYTICS = bool(getattr(_an, "IMPLEMENTED", False))
except Exception:
    _an = None
    USE_REAL_ANALYTICS = False

# 3. Charts (Thành viên 5)
try:
    from backend.analytics import charts as _charts
    USE_REAL_CHARTS = bool(getattr(_charts, "IMPLEMENTED", False))
except Exception:
    _charts = None
    USE_REAL_CHARTS = False

# 4. ETL nguồn OpenFootball / StatsBomb (Thành viên 2)
try:
    from backend.etl import data_loader as _etl
    USE_REAL_ETL = bool(getattr(_etl, "IMPLEMENTED", False))
except Exception:
    _etl = None
    USE_REAL_ETL = False

# 5. Nhập tệp CSV / Excel theo lô (Thành viên 3)
try:
    from backend.validation import file_importer as _importer
    USE_REAL_IMPORTER = bool(getattr(_importer, "IMPLEMENTED", False))
except Exception:
    _importer = None
    USE_REAL_IMPORTER = False

IS_REAL_BACKEND = USE_REAL_DB


def init_db():
    return _db.init_db() if USE_REAL_DB else _mock.init_db()


def db_path():
    return _db.db_path() if USE_REAL_DB else _mock.db_path()


def get_competitions():
    if USE_REAL_DB:
        return _repo.frame("SELECT * FROM competitions ORDER BY id")
    return _mock.get_competitions()


def count_matches(comp: str) -> int:
    if USE_REAL_DB:
        return int(_repo.frame("SELECT COUNT(*) n FROM matches WHERE competition_id=?", (comp,)).iloc[0, 0])
    return _mock.count_matches(comp)


def count_event_coverage(comp: str) -> int:
    if USE_REAL_DB:
        return int(
            _repo.frame(
                "SELECT COUNT(*) n FROM event_coverage ec JOIN matches m ON ec.match_id=m.id WHERE m.competition_id=?",
                (comp,),
            ).iloc[0, 0]
        )
    return _mock.count_event_coverage(comp)


def list_teams(comp: str, query: str = ""):
    if USE_REAL_DB:
        return _repo.frame(
            """SELECT DISTINCT t.* FROM teams t
               LEFT JOIN matches m ON t.id=m.home_id OR t.id=m.away_id
               WHERE (m.competition_id=? OR t.source_type='manual') AND t.name LIKE ?
               ORDER BY t.name""",
            (comp, "%" + query + "%"),
        )
    return _mock.list_teams(comp, query)


def table(entity: str):
    return _repo.table(entity) if USE_REAL_DB else _mock.table(entity)


def eligible_teams(comp: str):
    return _repo.eligible_teams(comp) if USE_REAL_DB else _mock.eligible_teams(comp)


def roster(comp: str):
    return _repo.roster(comp) if USE_REAL_DB else _mock.roster(comp)


def list_matches(comp: str, include_manual: bool = False):
    return _repo.list_matches(comp, include_manual) if USE_REAL_DB else _mock.list_matches(comp, include_manual)


def list_match_events(match_id: str):
    if USE_REAL_DB:
        return _repo.frame(
            "SELECT e.*, p.name player FROM match_events e LEFT JOIN players p ON p.id=e.player_id WHERE e.match_id=? ORDER BY minute",
            (match_id,),
        )
    return _mock.list_match_events(match_id)


def list_competition_events(comp: str):
    if USE_REAL_DB:
        return _repo.frame(
            """SELECT e.*, p.name player, t.name team
               FROM match_events e
               JOIN matches m ON e.match_id=m.id
               LEFT JOIN players p ON p.id=e.player_id
               JOIN teams t ON t.id=e.team_id
               WHERE m.competition_id=?""",
            (comp,),
        )
    return _mock.list_competition_events(comp)


def list_groups(comp: str):
    if USE_REAL_DB:
        return _repo.frame(
            "SELECT g.*, t.name team FROM team_groups g JOIN teams t ON t.id=g.team_id WHERE competition_id=?",
            (comp,),
        )
    return _mock.list_groups(comp)


def list_import_logs():
    if USE_REAL_DB:
        return _repo.frame("SELECT * FROM import_logs ORDER BY id DESC")
    return _mock.list_import_logs()


def list_data_sources():
    if USE_REAL_DB:
        return _repo.frame("SELECT * FROM data_sources")
    return _mock.list_data_sources()


def db_health():
    if USE_REAL_DB:
        return _repo.frame("PRAGMA integrity_check"), _repo.frame("PRAGMA foreign_key_check")
    return _mock.db_health()


def create(entity: str, data: dict):
    return _repo.create(entity, data) if USE_REAL_DB else _mock.create(entity, data)


def update(entity: str, rid: str, data: dict):
    return _repo.update(entity, rid, data) if USE_REAL_DB else _mock.update(entity, rid, data)


def delete(entity: str, rid: str):
    return _repo.delete(entity, rid) if USE_REAL_DB else _mock.delete(entity, rid)


def team_totals(matches):
    return _an.team_totals(matches) if USE_REAL_ANALYTICS else _mock.team_totals(matches)


def standings(matches, groups, group: str, include_manual: bool = False):
    if USE_REAL_ANALYTICS:
        return _an.standings(matches, groups, group, include_manual=include_manual)
    return _mock.standings(matches, groups, group)


def goal_timeline(matches):
    return _an.goal_timeline(matches) if USE_REAL_ANALYTICS else _mock.goal_timeline(matches)


def player_goals(events):
    return _an.player_goals(events) if USE_REAL_ANALYTICS else _mock.player_goals(events)


def event_metrics(events, entity: str):
    return _an.event_metrics(events, entity) if USE_REAL_ANALYTICS else _mock.event_metrics(events, entity)


def chart(df, x, y, title, kind="bar", color=None):
    return _charts.chart(df, x, y, title, kind=kind, color=color) if USE_REAL_CHARTS else _mock.chart(df, x, y, title, kind=kind, color=color)


def import_openfootball(refresh: bool = False):
    return _etl.import_openfootball(refresh=refresh) if USE_REAL_ETL else _mock.import_openfootball(refresh=refresh)


def import_statsbomb(limit: int = 2, refresh: bool = False, progress=None):
    return _etl.import_statsbomb(limit=limit, refresh=refresh, progress=progress) if USE_REAL_ETL else _mock.import_statsbomb(limit=limit, refresh=refresh, progress=progress)


def import_table(frame, entity: str):
    return _importer.import_table(frame, entity) if USE_REAL_IMPORTER else _mock.import_table(frame, entity)


# 6. Đa giải đấu mùa hiện tại, tạo giải mới, Real-time API & Dự đoán / Chiến thuật
def import_openfootball_league(league_key: str, refresh: bool = False, offline: bool = False):
    if USE_REAL_ETL and hasattr(_etl, "import_openfootball_league"):
        return _etl.import_openfootball_league(league_key, refresh=refresh, offline=offline)
    raise NotImplementedError("Cần bật backend/etl/data_loader.py để nạp giải đấu.")


def import_all_top4_leagues(refresh: bool = False, offline: bool = False, api_key: str = ""):
    if USE_REAL_ETL and hasattr(_etl, "import_all_top4_leagues"):
        return _etl.import_all_top4_leagues(refresh=refresh, offline=offline, api_key=api_key)
    raise NotImplementedError("Cần bật backend/etl/data_loader.py để đồng bộ 4 giải châu Âu.")


def openfootball_leagues() -> dict:
    if USE_REAL_ETL and hasattr(_etl, "OPENFOOTBALL_LEAGUES"):
        return dict(_etl.OPENFOOTBALL_LEAGUES)
    return {}


def league_key_for_comp(comp_id: str):
    if USE_REAL_ETL and hasattr(_etl, "league_key_for_comp"):
        return _etl.league_key_for_comp(comp_id)
    return None


def fd_code_for_comp(comp_id: str):
    if USE_REAL_ETL and hasattr(_etl, "fd_code_for_comp"):
        return _etl.fd_code_for_comp(comp_id)
    return None


def current_european_season():
    if USE_REAL_ETL and hasattr(_etl, "current_european_season"):
        return _etl.current_european_season()
    return ("2026-27", "2026/27", 2026)


def get_comp_imported_at(comp_id: str) -> str:
    if not USE_REAL_DB:
        return ""
    df = _repo.frame("SELECT imported_at FROM competitions WHERE id=?", (comp_id,))
    if df.empty or not df.iloc[0]["imported_at"]:
        return ""
    return str(df.iloc[0]["imported_at"])


def is_comp_stale(comp_id: str, max_age_seconds: int = 300) -> bool:
    """Trả về True nếu dữ liệu giải đấu đã cũ hơn `max_age_seconds` (mặc định 5 phút)."""
    from datetime import datetime, timezone

    raw = get_comp_imported_at(comp_id)
    if not raw:
        return True
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        age = (datetime.now(timezone.utc) - dt).total_seconds()
        return age > max_age_seconds
    except Exception:
        return True


def sync_comp_auto(comp_id: str, api_key: str = "") -> dict:
    """Tự động đồng bộ dữ liệu mới nhất cho giải `comp_id` (ưu tiên football-data.org, fallback OpenFootball)."""
    lkey = league_key_for_comp(comp_id)
    fd_code = fd_code_for_comp(comp_id)
    if not lkey and not fd_code:
        return {"synced": False, "source": "local", "offline": False, "error": ""}

    key_clean = (api_key or "").strip()
    if key_clean and fd_code and USE_REAL_ETL:
        try:
            res = _etl.import_football_data_live(fd_code, key_clean)
            return {"synced": True, "source": "football-data.org", "offline": False, "error": "", "result": res}
        except Exception:
            pass

    if lkey and USE_REAL_ETL:
        try:
            res = _etl.import_openfootball_league(lkey, refresh=True, offline=False)
            return {"synced": True, "source": "openfootball", "offline": False, "error": "", "result": res}
        except Exception as exc:
            return {"synced": False, "source": "local", "offline": True, "error": str(exc)}
    return {"synced": False, "source": "local", "offline": True, "error": ""}


def import_football_data_live(league_code: str, api_key: str, path=None):
    if USE_REAL_ETL and hasattr(_etl, "import_football_data_live"):
        return _etl.import_football_data_live(league_code, api_key, path=path)
    raise NotImplementedError("Cần bật backend/etl/data_loader.py để đồng bộ football-data.org.")


def fetch_live_matches(api_key: str, league_code: str | None = None):
    if USE_REAL_ETL and hasattr(_etl, "fetch_live_matches"):
        return _etl.fetch_live_matches(api_key, league_code=league_code)
    import pandas as pd
    return pd.DataFrame(columns=["id", "competition", "date", "status", "minute", "home", "away", "home_score", "away_score"])


def football_data_leagues() -> dict:
    if USE_REAL_ETL and hasattr(_etl, "FOOTBALL_DATA_LEAGUES"):
        return dict(_etl.FOOTBALL_DATA_LEAGUES)
    return {}


def list_upcoming_fixtures(comp: str):
    if USE_REAL_ETL and hasattr(_etl, "list_upcoming_fixtures"):
        return _etl.list_upcoming_fixtures(comp)
    import pandas as pd
    return pd.DataFrame(columns=["date", "round", "home", "away"])


def create_competition(name: str, season: str) -> str:
    if USE_REAL_DB and hasattr(_repo, "create_competition"):
        return _repo.create_competition(name, season)
    raise NotImplementedError("Cần bật backend/database/repositories.py để tạo giải đấu mới.")


try:
    from backend.analytics import predictor as _pred  # noqa: E402
    USE_REAL_PREDICTOR = True
except ImportError:
    _pred = None
    USE_REAL_PREDICTOR = False


def predict_match(matches, home_team: str, away_team: str):
    if not USE_REAL_PREDICTOR:
        raise NotImplementedError("Chưa cài đặt module backend/analytics/predictor.py.")
    return _pred.predict_match(matches, home_team, away_team)


def backtest_model(matches, test_ratio: float = 0.25):
    if not USE_REAL_PREDICTOR:
        return {"n_train": 0, "n_test": 0, "accuracy_pct": 0.0, "brier_score": 0.0, "home_baseline_pct": 0.0}
    return _pred.backtest_model(matches, test_ratio=test_ratio)


def simulate_season(matches, upcoming=None, n_sims: int = 1000):
    if not USE_REAL_PREDICTOR:
        import pandas as pd
        return pd.DataFrame(columns=["team", "current_pts", "exp_pts", "title_pct", "top4_pct", "bottom3_pct"])
    return _pred.simulate_season(matches, upcoming=upcoming, n_sims=n_sims)


def team_tactical_profile(matches, team_name: str):
    if not USE_REAL_PREDICTOR:
        return {"scores": {}, "raw": {}}
    return _pred.team_tactical_profile(matches, team_name)


def pre_match_insights(matches, home_team: str, away_team: str, pred: dict):
    if not USE_REAL_PREDICTOR:
        return []
    return _pred.pre_match_insights(matches, home_team, away_team, pred)


def score_heatmap(matrix_df, home_team: str, away_team: str):
    if USE_REAL_CHARTS and hasattr(_charts, "score_heatmap"):
        return _charts.score_heatmap(matrix_df, home_team, away_team)
    import plotly.graph_objects as go
    return go.Figure()


def tactical_radar(profile_a: dict, profile_b: dict, team_a: str, team_b: str):
    if USE_REAL_CHARTS and hasattr(_charts, "tactical_radar"):
        return _charts.tactical_radar(profile_a, profile_b, team_a, team_b)
    import plotly.graph_objects as go
    return go.Figure()
