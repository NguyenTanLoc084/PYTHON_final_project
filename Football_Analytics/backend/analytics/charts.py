"""Thành viên 5 — Module vẽ biểu đồ Plotly đồng bộ bảng màu, nhãn tiếng Việt, tooltip và trạng thái rỗng.

Hỗ trợ các loại biểu đồ: `bar`, `line`, `scatter` cho toàn bộ hệ thống
(Tổng quan, Bảng xếp hạng, So sánh đội tuyển & cầu thủ, Chỉ số sự kiện StatsBomb).
"""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

IMPLEMENTED = True

# Bảng màu thể thao Đỏ - Đen - Trắng - Xanh dương đồng bộ với src/design.py
PALETTE = [
    "#1d4ed8",  # Xanh dương thể thao (Primary)
    "#dc2626",  # Đỏ nhấn (Accent)
    "#0b0f17",  # Đen carbon
    "#2563eb",  # Xanh dương sáng
    "#b91c1c",  # Đỏ trầm
    "#334155",  # Xám đen slate
    "#60a5fa",  # Xanh dương nhạt
    "#64748b",  # Xám trung tính
]

SUPPORTED_KINDS = ("bar", "line", "scatter")

LABELS_VI = {
    "team": "Đội tuyển",
    "player": "Cầu thủ",
    "date": "Ngày thi đấu",
    "stage": "Vòng đấu",
    "group_name": "Bảng đấu",
    "display_order": "Hạng",
    "P": "Số trận",
    "W": "Thắng",
    "D": "Hòa",
    "L": "Thua",
    "GF": "Bàn thắng",
    "GA": "Bàn thua",
    "GD": "Hiệu số",
    "Pts": "Điểm",
    "goals": "Bàn thắng",
    "count": "Số trận",
    "total": "Tổng bàn/trận",
    "shots": "Cú sút",
    "xG": "Bàn thắng kỳ vọng (xG)",
    "passes": "Đường chuyền",
    "completed": "Chuyền chính xác",
    "pass_pct": "Tỷ lệ chuyền đúng (%)",
}

EMPTY_MESSAGE = "Chưa có dữ liệu trong bộ lọc này"


def _label(col: str) -> str:
    return LABELS_VI.get(col, col)


def _apply_common_layout(fig: go.Figure, title: str, show_legend: bool = False) -> go.Figure:
    fig.update_layout(
        title=dict(text=title, font=dict(size=17, color="#0D436D"), x=0.01, xanchor="left"),
        font=dict(family="Inter, Segoe UI, Roboto, Arial, sans-serif", color="#0D436D", size=14),
        margin=dict(l=28, r=20, t=54, b=42),
        height=360,
        paper_bgcolor="#ffffff",
        plot_bgcolor="#ffffff",
        showlegend=show_legend,
        hoverlabel=dict(
            bgcolor="#0b0f17",
            bordercolor="#0b0f17",
            font=dict(color="#FFFFFF", size=14, family="Inter, Segoe UI, Arial, sans-serif"),
        ),
        bargap=0.36,
    )
    fig.update_xaxes(
        showgrid=False,
        zeroline=False,
        linecolor="#cbd5e1",
        title_font=dict(size=14, color="#0D436D"),
        tickfont=dict(color="#0D436D", size=13.5),
    )
    fig.update_yaxes(
        gridcolor="#e2e8f0",
        gridwidth=1,
        zeroline=False,
        title_font=dict(size=14, color="#0D436D"),
        tickfont=dict(color="#0D436D", size=13.5),
    )
    return fig


def _empty_figure(title: str, x: str, y: str, message: str = EMPTY_MESSAGE) -> go.Figure:
    fig = go.Figure()
    _apply_common_layout(fig, title=title, show_legend=False)
    fig.update_xaxes(title_text=_label(x), showticklabels=False, showgrid=False)
    fig.update_yaxes(title_text=_label(y), showticklabels=False, showgrid=False)
    fig.add_annotation(
        text=message,
        xref="paper",
        yref="paper",
        x=0.5,
        y=0.5,
        showarrow=False,
        font=dict(size=13.5, color="#64748b"),
    )
    return fig


def chart(
    df: pd.DataFrame,
    x: str,
    y: str,
    title: str,
    kind: str = "bar",
    color: str | None = None,
) -> go.Figure:
    """Vẽ biểu đồ Plotly chuẩn hóa (`bar`, `line`, `scatter`).

    - Đồng bộ bảng màu `PALETTE` và nhãn tiếng Việt `LABELS_VI`.
    - Chuẩn hóa tooltip tiếng Việt rõ ràng cho từng loại biểu đồ.
    - Tự động hiển thị trạng thái rỗng lịch sự khi `df` rỗng hoặc thiếu cột dữ liệu.
    """
    if kind not in SUPPORTED_KINDS:
        raise ValueError(
            f"Loại biểu đồ không hỗ trợ: {kind!r}. Chỉ hỗ trợ: {', '.join(SUPPORTED_KINDS)}."
        )

    if df is None or df.empty or x not in df.columns or y not in df.columns:
        return _empty_figure(title=title, x=x, y=y)

    plot_df = df.dropna(subset=[x, y]).copy()
    if plot_df.empty:
        return _empty_figure(title=title, x=x, y=y)

    color_col = color if (color and color in plot_df.columns) else None
    auto_color = color_col or (x if kind == "bar" and x in ("team", "player") else None)

    x_lbl = _label(x)
    y_lbl = _label(y)

    if kind == "bar":
        fig = px.bar(
            plot_df,
            x=x,
            y=y,
            color=auto_color,
            title=title,
            text_auto=True,
            color_discrete_sequence=PALETTE,
            template="plotly_white",
            labels=LABELS_VI,
        )
        fig.update_traces(
            marker_line_width=0,
            textposition="outside",
            textfont=dict(size=13.5, color="#0D436D"),
            cliponaxis=False,
            hovertemplate=f"<b>%{{x}}</b><br>{y_lbl}: <b>%{{y}}</b><extra></extra>",
        )
    elif kind == "line":
        fig = px.line(
            plot_df,
            x=x,
            y=y,
            color=color_col,
            title=title,
            color_discrete_sequence=PALETTE,
            template="plotly_white",
            labels=LABELS_VI,
        )
        trace_kwargs = dict(
            line_width=2.5,
            mode="lines+markers",
            marker=dict(size=6, line=dict(width=1.5, color="#ffffff")),
            hovertemplate=f"<b>{x_lbl}: %{{x}}</b><br>{y_lbl}: <b>%{{y}}</b><extra></extra>",
        )
        if not color_col:
            trace_kwargs["fill"] = "tozeroy"
            trace_kwargs["fillcolor"] = "rgba(29, 78, 216, 0.08)"
        fig.update_traces(**trace_kwargs)
    else:  # scatter
        hover_name = None
        for candidate in ("player", "team"):
            if candidate in plot_df.columns and candidate not in (x, y):
                hover_name = candidate
                break
        fig = px.scatter(
            plot_df,
            x=x,
            y=y,
            color=color_col,
            hover_name=hover_name,
            title=title,
            color_discrete_sequence=PALETTE,
            template="plotly_white",
            labels=LABELS_VI,
        )
        header = "<b>%{hovertext}</b><br>" if hover_name else ""
        fig.update_traces(
            marker=dict(size=10, opacity=0.9, line=dict(width=1.2, color="#ffffff")),
            hovertemplate=f"{header}{x_lbl}: <b>%{{x}}</b><br>{y_lbl}: <b>%{{y}}</b><extra></extra>",
        )

    _apply_common_layout(fig, title=title, show_legend=bool(color_col))
    return fig


def score_heatmap(matrix_df: pd.DataFrame, home_team: str, away_team: str) -> go.Figure:
    """Biểu đồ Heatmap ma trận xác suất tỷ số Poisson (0-0 đến 4-4) với màu chữ tương phản theo từng ô."""
    x_labels = [f"{c} bàn" for c in matrix_df.columns]
    y_labels = [f"{r} bàn" for r in matrix_df.index]
    z_vals = matrix_df.values
    z_max = float(z_vals.max()) if z_vals.size else 1.0
    threshold = z_max * 0.52

    fig = go.Figure(
        data=go.Heatmap(
            z=z_vals,
            x=x_labels,
            y=y_labels,
            colorscale=[[0.0, "#f8fafc"], [0.45, "#93c5fd"], [1.0, "#1E40AF"]],
            showscale=False,
            hovertemplate=f"<b>{home_team} %{{y}} – {away_team} %{{x}}</b><br>Xác suất: <b>%{{z:.1f}}%</b><extra></extra>",
        )
    )
    annotations = []
    for ri, y_lbl in enumerate(y_labels):
        for ci, x_lbl in enumerate(x_labels):
            val = float(z_vals[ri, ci])
            txt_color = "#FFFFFF" if val >= threshold else "#0D436D"
            annotations.append(
                dict(
                    x=x_lbl,
                    y=y_lbl,
                    text=f"<b>{val:.1f}%</b>",
                    showarrow=False,
                    font=dict(size=13.5, color=txt_color, family="Inter, Segoe UI, Arial, sans-serif"),
                )
            )
    _apply_common_layout(fig, title="", show_legend=False)
    fig.update_yaxes(
        autorange="reversed",
        showgrid=False,
        title=dict(text=f"{home_team} (Chủ nhà)", font=dict(size=13, color="#0D436D")),
    )
    fig.update_xaxes(
        side="top",
        showgrid=False,
        title=dict(text=f"{away_team} (Khách)", font=dict(size=13, color="#0D436D")),
    )
    fig.update_layout(height=360, margin=dict(l=72, r=16, t=64, b=16), annotations=annotations)
    return fig


def tactical_radar(profile_a: dict, profile_b: dict, team_a: str, team_b: str) -> go.Figure:
    """Biểu đồ mạng nhện (Radar Chart) so sánh 6 chỉ số chiến thuật của 2 đội tuyển/CLB."""
    cats = list(profile_a.keys())
    if not cats:
        return _empty_figure("So sánh chỉ số chiến thuật", "Chỉ số", "Điểm")
    cats_closed = cats + [cats[0]]
    vals_a = [profile_a[c] for c in cats] + [profile_a[cats[0]]]
    vals_b = [profile_b.get(c, 0) for c in cats] + [profile_b.get(cats[0], 0)]

    fig = go.Figure()
    fig.add_trace(
        go.Scatterpolar(
            r=vals_a,
            theta=cats_closed,
            fill="toself",
            name=team_a,
            line=dict(color="#1E40AF", width=2.5),
            fillcolor="rgba(30, 64, 175, 0.18)",
        )
    )
    fig.add_trace(
        go.Scatterpolar(
            r=vals_b,
            theta=cats_closed,
            fill="toself",
            name=team_b,
            line=dict(color="#dc2626", width=2.5),
            fillcolor="rgba(220, 38, 38, 0.16)",
        )
    )
    fig.update_layout(
        title=dict(text=f"Hồ sơ chiến thuật (thang 0–100) · {team_a} vs {team_b}", font=dict(size=17, color="#0D436D"), x=0.01),
        font=dict(family="Inter, Segoe UI, Roboto, Arial, sans-serif", color="#0D436D", size=13.5),
        polar=dict(
            bgcolor="#ffffff",
            radialaxis=dict(visible=True, range=[0, 100], tickfont=dict(size=12, color="#0D436D"), gridcolor="#cbd5e1"),
            angularaxis=dict(tickfont=dict(size=13.5, color="#0D436D"), linecolor="#cbd5e1"),
        ),
        legend=dict(orientation="h", yanchor="bottom", y=-0.16, xanchor="center", x=0.5, font=dict(size=14, color="#0D436D")),
        paper_bgcolor="#ffffff",
        height=410,
        margin=dict(l=48, r=48, t=54, b=52),
    )
    return fig
