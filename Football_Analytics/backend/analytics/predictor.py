"""Phân tích dự báo & chiến thuật bóng đá: Mô hình Poisson, Backtest, Monte Carlo và Hồ sơ đối đầu.

Hoàn toàn thuần Python + numpy + pandas, không phụ thuộc Streamlit.
"""
from __future__ import annotations

import math
import numpy as np
import pandas as pd


def _poisson_pmf(k: int, lam: float) -> float:
    return math.exp(-lam) * (lam ** k) / math.factorial(k)


def fit_poisson_strengths(matches: pd.DataFrame, prior_weight: float = 3.0) -> dict:
    """Ước lượng sức mạnh tấn công & phòng ngự sân nhà/khách theo mô hình Poisson có làm mượt Bayesian."""
    if matches is None or matches.empty:
        return {"avg_home": 1.45, "avg_away": 1.15, "teams": {}}

    df = matches.dropna(subset=["home", "away", "home_score", "away_score"]).copy()
    if df.empty:
        return {"avg_home": 1.45, "avg_away": 1.15, "teams": {}}

    df["hs"] = df["home_score"].astype(float)
    df["as"] = df["away_score"].astype(float)

    avg_home = max(float(df["hs"].mean()), 0.3)
    avg_away = max(float(df["as"].mean()), 0.3)

    all_teams = sorted(set(df["home"].astype(str)) | set(df["away"].astype(str)))
    teams_stats = {}
    for team in all_teams:
        h_df = df[df["home"] == team]
        a_df = df[df["away"] == team]
        nh, na = len(h_df), len(a_df)

        # Làm mượt về trung bình giải đấu (tránh đội ít trận bị 0 hoặc quá cực đoan)
        home_gf = (h_df["hs"].sum() + prior_weight * avg_home) / (nh + prior_weight)
        home_ga = (h_df["as"].sum() + prior_weight * avg_away) / (nh + prior_weight)
        away_gf = (a_df["as"].sum() + prior_weight * avg_away) / (na + prior_weight)
        away_ga = (a_df["hs"].sum() + prior_weight * avg_home) / (na + prior_weight)

        teams_stats[team] = {
            "home_atk": home_gf / avg_home,
            "home_def": home_ga / avg_away,
            "away_atk": away_gf / avg_away,
            "away_def": away_ga / avg_home,
            "matches_home": nh,
            "matches_away": na,
        }
    return {"avg_home": avg_home, "avg_away": avg_away, "teams": teams_stats}


def _expected_goals(model: dict, home_team: str, away_team: str) -> tuple[float, float]:
    default_t = {"home_atk": 1.0, "home_def": 1.0, "away_atk": 1.0, "away_def": 1.0}
    h = model["teams"].get(home_team, default_t)
    a = model["teams"].get(away_team, default_t)
    lam_h = model["avg_home"] * h["home_atk"] * a["away_def"]
    lam_a = model["avg_away"] * a["away_atk"] * h["home_def"]
    return max(0.15, min(5.5, lam_h)), max(0.15, min(5.5, lam_a))


def predict_match(
    matches: pd.DataFrame,
    home_team: str,
    away_team: str,
    max_goals: int = 5,
    model: dict | None = None,
) -> dict:
    """Dự đoán xác suất Thắng/Hòa/Thua, bàn thắng kỳ vọng và ma trận tỷ số Poisson."""
    if home_team == away_team:
        raise ValueError("Đội nhà và đội khách phải khác nhau.")
    mdl = model or fit_poisson_strengths(matches)
    lam_h, lam_a = _expected_goals(mdl, home_team, away_team)

    p_h = [_poisson_pmf(i, lam_h) for i in range(max_goals + 1)]
    p_a = [_poisson_pmf(j, lam_a) for j in range(max_goals + 1)]

    mat = np.outer(p_h, p_a)
    total_p = float(mat.sum())
    if total_p > 0:
        mat = mat / total_p

    prob_home = float(np.tril(mat, k=-1).sum()) * 100.0
    prob_draw = float(np.trace(mat)) * 100.0
    prob_away = float(np.triu(mat, k=1).sum()) * 100.0

    over_2_5 = 0.0
    btts = 0.0
    flat_scores = []
    for i in range(max_goals + 1):
        for j in range(max_goals + 1):
            p = float(mat[i, j]) * 100.0
            if i + j >= 3:
                over_2_5 += p
            if i >= 1 and j >= 1:
                btts += p
            flat_scores.append((f"{i} - {j}", round(p, 1)))

    flat_scores.sort(key=lambda x: x[1], reverse=True)
    # Ma trận hiển thị 0..4 x 0..4 (%)
    show_n = min(5, max_goals + 1)
    matrix_df = pd.DataFrame(
        np.round(mat[:show_n, :show_n] * 100.0, 1),
        index=[f"{i}" for i in range(show_n)],
        columns=[f"{j}" for j in range(show_n)],
    )

    return {
        "home": home_team,
        "away": away_team,
        "expected_home": round(lam_h, 2),
        "expected_away": round(lam_a, 2),
        "prob_home": round(prob_home, 1),
        "prob_draw": round(prob_draw, 1),
        "prob_away": round(prob_away, 1),
        "over_2_5": round(over_2_5, 1),
        "btts": round(btts, 1),
        "top_scores": flat_scores[:3],
        "score_matrix": matrix_df,
    }


def backtest_model(matches: pd.DataFrame, test_ratio: float = 0.25) -> dict:
    """Kiểm chứng ngược mô hình Poisson theo thời gian (train phần đầu, test phần cuối)."""
    if matches is None or len(matches) < 12:
        return {"n_train": 0, "n_test": 0, "accuracy_pct": 0.0, "brier_score": 0.0, "home_baseline_pct": 0.0}

    df = matches.dropna(subset=["date", "home", "away", "home_score", "away_score"]).sort_values(["date", "id"]).reset_index(drop=True)
    split = max(8, int(len(df) * (1.0 - test_ratio)))
    if split >= len(df):
        split = len(df) - 1
    train_df = df.iloc[:split]
    test_df = df.iloc[split:]

    mdl = fit_poisson_strengths(train_df)
    correct = 0
    home_wins = 0
    brier_sum = 0.0

    for _, r in test_df.iterrows():
        pred = predict_match(train_df, str(r["home"]), str(r["away"]), model=mdl)
        probs = [pred["prob_home"] / 100.0, pred["prob_draw"] / 100.0, pred["prob_away"] / 100.0]
        hs, as_ = int(r["home_score"]), int(r["away_score"])
        actual_idx = 0 if hs > as_ else (1 if hs == as_ else 2)
        if actual_idx == 0:
            home_wins += 1
        if int(np.argmax(probs)) == actual_idx:
            correct += 1
        onehot = [1.0 if k == actual_idx else 0.0 for k in range(3)]
        brier_sum += sum((probs[k] - onehot[k]) ** 2 for k in range(3))

    n_test = len(test_df)
    return {
        "n_train": len(train_df),
        "n_test": n_test,
        "accuracy_pct": round(100.0 * correct / n_test, 1),
        "brier_score": round(brier_sum / n_test, 3),
        "home_baseline_pct": round(100.0 * home_wins / n_test, 1),
    }


def simulate_season(
    matches: pd.DataFrame,
    upcoming: pd.DataFrame | None = None,
    n_sims: int = 1000,
    seed: int = 42,
) -> pd.DataFrame:
    """Mô phỏng Monte Carlo các vòng còn lại để tính % Vô địch, % Top 4 và điểm kỳ vọng."""
    cols = ["team", "current_pts", "exp_pts", "title_pct", "top4_pct", "bottom3_pct"]
    if matches is None or matches.empty:
        return pd.DataFrame(columns=cols)

    from backend.analytics.analytics import team_totals

    # Nếu có lịch đấu sắp tới thật -> mô phỏng chính xác các trận còn lại.
    # Nếu mùa giải đã kết thúc (không còn trận sắp đá) -> mô phỏng 15% vòng cuối (giai đoạn nước rút) từ 85% trận đầu.
    base_matches = matches
    sim_fixtures_df = upcoming
    if (upcoming is None or upcoming.empty) and len(matches) >= 20:
        ordered = matches.dropna(subset=["date", "home", "away", "home_score", "away_score"]).sort_values(["date", "id"])
        split = int(len(ordered) * 0.85)
        base_matches = ordered.iloc[:split]
        sim_fixtures_df = ordered.iloc[split:][["date", "home", "away"]]

    totals = team_totals(base_matches)
    if totals.empty:
        return pd.DataFrame(columns=cols)

    teams = totals["team"].tolist()
    n_teams = len(teams)
    idx_map = {t: i for i, t in enumerate(teams)}

    base_pts = totals["Pts"].to_numpy(dtype=np.int32)
    base_gd = totals["GD"].to_numpy(dtype=np.int32)
    base_gf = totals["GF"].to_numpy(dtype=np.int32)

    mdl = fit_poisson_strengths(base_matches)

    fixtures = []
    if sim_fixtures_df is not None and not sim_fixtures_df.empty:
        for _, r in sim_fixtures_df.iterrows():
            h, a = str(r["home"]), str(r["away"])
            if h in idx_map and a in idx_map:
                lh, la = _expected_goals(mdl, h, a)
                fixtures.append((idx_map[h], idx_map[a], lh, la))

    rng = np.random.default_rng(seed)
    pts_sim = np.tile(base_pts, (n_sims, 1))
    gd_sim = np.tile(base_gd, (n_sims, 1))
    gf_sim = np.tile(base_gf, (n_sims, 1))

    for hi, ai, lh, la in fixtures:
        hg = rng.poisson(lh, size=n_sims)
        ag = rng.poisson(la, size=n_sims)
        gf_sim[:, hi] += hg
        gf_sim[:, ai] += ag
        gd_sim[:, hi] += hg - ag
        gd_sim[:, ai] += ag - hg
        pts_sim[:, hi] += np.where(hg > ag, 3, np.where(hg == ag, 1, 0))
        pts_sim[:, ai] += np.where(ag > hg, 3, np.where(hg == ag, 1, 0))

    # Xếp hạng mỗi lần mô phỏng theo (Pts, GD, GF)
    composite = pts_sim * 1_000_000 + (gd_sim + 500) * 1_000 + gf_sim
    order = np.argsort(-composite, axis=1)
    ranks = np.empty_like(order)
    row_idx = np.arange(n_sims)[:, None]
    ranks[row_idx, order] = np.arange(1, n_teams + 1)

    top_k = min(4, n_teams)
    bot_thresh = max(1, n_teams - 2)

    out_rows = []
    for i, t in enumerate(teams):
        r_col = ranks[:, i]
        out_rows.append(
            {
                "team": t,
                "current_pts": int(base_pts[i]),
                "exp_pts": round(float(pts_sim[:, i].mean()), 1),
                "title_pct": round(float((r_col == 1).mean() * 100.0), 1),
                "top4_pct": round(float((r_col <= top_k).mean() * 100.0), 1),
                "bottom3_pct": round(float((r_col >= bot_thresh).mean() * 100.0), 1),
            }
        )

    return (
        pd.DataFrame(out_rows)
        .sort_values(["exp_pts", "title_pct", "current_pts"], ascending=[False, False, False])
        .reset_index(drop=True)[cols]
    )


def team_tactical_profile(matches: pd.DataFrame, team_name: str) -> dict:
    """Tính 6 chỉ số chiến thuật chuẩn hóa (0..100) và số liệu thô cho Radar Chart & Scouting."""
    if matches is None or matches.empty:
        return {"scores": {}, "raw": {}}

    df = matches.dropna(subset=["home", "away", "home_score", "away_score"]).sort_values(["date", "id"])
    tm = df[(df["home"] == team_name) | (df["away"] == team_name)]
    if tm.empty:
        return {"scores": {}, "raw": {}}

    n = len(tm)
    gf_list, ga_list, pts_list, cs_list = [], [], [], []
    home_pts, home_n = 0, 0
    for _, r in tm.iterrows():
        is_home = r["home"] == team_name
        gf = int(r["home_score"]) if is_home else int(r["away_score"])
        ga = int(r["away_score"]) if is_home else int(r["home_score"])
        pts = 3 if gf > ga else (1 if gf == ga else 0)
        gf_list.append(gf)
        ga_list.append(ga)
        pts_list.append(pts)
        cs_list.append(1 if ga == 0 else 0)
        if is_home:
            home_pts += pts
            home_n += 1

    gf_pg = sum(gf_list) / n
    ga_pg = sum(ga_list) / n
    pts_pg = sum(pts_list) / n
    cs_pct = 100.0 * sum(cs_list) / n
    last5 = pts_list[-5:]
    form_pct = 100.0 * sum(last5) / (3 * len(last5)) if last5 else 0.0
    home_pct = 100.0 * home_pts / (3 * home_n) if home_n > 0 else (100.0 * pts_pg / 3.0)

    def clamp(val):
        return round(max(0.0, min(100.0, val)), 1)

    scores = {
        "Tấn công": clamp(gf_pg / 2.8 * 100.0),
        "Phòng ngự": clamp((2.6 - ga_pg) / 2.6 * 100.0),
        "Phong độ (5 trận)": clamp(form_pct),
        "Sân nhà": clamp(home_pct),
        "Giữ sạch lưới": clamp(cs_pct),
        "Hiệu suất điểm": clamp(pts_pg / 3.0 * 100.0),
    }
    raw = {
        "matches": n,
        "gf_pg": round(gf_pg, 2),
        "ga_pg": round(ga_pg, 2),
        "pts_pg": round(pts_pg, 2),
        "cs_pct": round(cs_pct, 1),
        "form_str": "".join("W" if p == 3 else ("D" if p == 1 else "L") for p in last5),
    }
    return {"scores": scores, "raw": raw}


def pre_match_insights(matches: pd.DataFrame, home_team: str, away_team: str, pred: dict) -> list[str]:
    """Sinh tự động các nhận định chiến thuật dựa trên số liệu thật (không văn hoa rỗng)."""
    p_h = team_tactical_profile(matches, home_team)["raw"]
    p_a = team_tactical_profile(matches, away_team)["raw"]
    notes = []

    if pred["prob_home"] >= pred["prob_away"] + 8:
        notes.append(
            f"{home_team} được đánh giá cao hơn với xác suất thắng {pred['prob_home']}% (kỳ vọng {pred['expected_home']} bàn) so với {pred['prob_away']}% của {away_team}."
        )
    elif pred["prob_away"] >= pred["prob_home"] + 8:
        notes.append(
            f"{away_team} nhỉnh hơn dù đá sân khách với xác suất thắng {pred['prob_away']}% (kỳ vọng {pred['expected_away']} bàn) so với {pred['prob_home']}% của {home_team}."
        )
    else:
        notes.append(
            f"Cặp đấu cân bằng: {home_team} ({pred['prob_home']}%) và {away_team} ({pred['prob_away']}%), khả năng hòa đạt {pred['prob_draw']}%."
        )

    if p_h and p_a:
        notes.append(
            f"Hiệu suất ghi bàn: {home_team} đạt {p_h['gf_pg']} bàn/trận (thủng lưới {p_h['ga_pg']}), trong khi {away_team} đạt {p_a['gf_pg']} bàn/trận (thủng lưới {p_a['ga_pg']})."
        )
        notes.append(
            f"Phong độ 5 trận gần nhất: {home_team} ({p_h['form_str']}, giữ sạch lưới {p_h['cs_pct']}%) đối đầu {away_team} ({p_a['form_str']}, giữ sạch lưới {p_a['cs_pct']}%)."
        )

    top_s, top_p = pred["top_scores"][0]
    notes.append(
        f"Tỷ số có xác suất cao nhất là {top_s} ({top_p}%); xác suất trận có từ 3 bàn trở lên (Tài 2.5) là {pred['over_2_5']}% và cả hai đội cùng ghi bàn là {pred['btts']}%."
    )
    return notes
