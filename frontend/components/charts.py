"""Interactive Plotly chart builders for User and Admin dashboards."""

from typing import Any, Dict, List

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


def build_scan_trend_chart(trends: List[Dict[str, Any]]) -> go.Figure:
    df = pd.DataFrame(trends) if trends else pd.DataFrame([{"date": "Today", "raw_scans": 0, "human_scans": 0}])
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=df["raw_scans"],
            mode="lines+markers",
            name="Raw Scan Requests",
            line=dict(color="#2563EB", width=3),
            fill="tozeroy",
            fillcolor="rgba(37, 99, 235, 0.12)",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=df["human_scans"],
            mode="lines+markers",
            name="Likely Human Visits",
            line=dict(color="#7C3AED", width=2.5, dash="dot"),
        )
    )
    fig.update_layout(
        margin=dict(l=10, r=10, t=28, b=10),
        height=310,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        xaxis=dict(showgrid=False),
        yaxis=dict(gridcolor="#E5E7EB", rangemode="tozero"),
        hovermode="x unified",
    )
    return fig


def build_donut_chart(items: List[Dict[str, Any]], title: str) -> go.Figure:
    if not items:
        items = [{"label": "No Data Yet", "count": 1}]
    df = pd.DataFrame(items)
    fig = px.pie(
        df,
        names="label",
        values="count",
        hole=0.58,
        color_discrete_sequence=["#2563EB", "#7C3AED", "#111827", "#0EA5E9", "#10B981"],
    )
    fig.update_layout(
        title=dict(text=title, font=dict(size=14, color="#111827")),
        margin=dict(l=10, r=10, t=40, b=10),
        height=290,
        paper_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def build_top_qr_bar_chart(items: List[Dict[str, Any]]) -> go.Figure:
    if not items:
        df = pd.DataFrame([{"name": "No QR scans yet", "scan_count": 0}])
    else:
        df = pd.DataFrame(items)
    fig = px.bar(
        df,
        x="scan_count",
        y="name",
        orientation="h",
        color_discrete_sequence=["#2563EB"],
        labels={"scan_count": "Scans", "name": "QR Code"},
    )
    fig.update_layout(
        margin=dict(l=10, r=10, t=20, b=10),
        height=290,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        yaxis=dict(autorange="reversed"),
        xaxis=dict(gridcolor="#E5E7EB"),
    )
    return fig


def build_heatmap_chart(cells: List[Dict[str, Any]]) -> go.Figure:
    weekdays = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    matrix = [[0 for _ in range(24)] for _ in range(7)]
    for c in cells:
        if c["weekday"] in weekdays and 0 <= c["hour"] < 24:
            matrix[weekdays.index(c["weekday"])][c["hour"]] = c["count"]

    fig = go.Figure(
        data=go.Heatmap(
            z=matrix,
            x=[f"{h:02d}:00" for h in range(24)],
            y=weekdays,
            colorscale=[[0, "#F3F4F6"], [0.5, "#93C5FD"], [1, "#7C3AED"]],
        )
    )
    fig.update_layout(
        margin=dict(l=10, r=10, t=20, b=10),
        height=280,
        paper_bgcolor="rgba(0,0,0,0)",
    )
    return fig
