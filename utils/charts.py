"""
charts.py
---------
Interactive Plotly chart builders for FinTrack.
All charts share a cohesive light-mode SaaS palette (dark navy text,
indigo/purple & emerald/rose accents) and clear INR tooltips.
"""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

# Consistent SaaS Color Palette
COLOR_INCOME = "#10B981"      # Emerald Green
COLOR_EXPENSE = "#6366F1"     # Indigo Purple
COLOR_TREND = "#4F46E5"       # Deep Indigo
COLOR_DANGER = "#F43F5E"      # Rose Red
COLOR_GRID = "#E2E8F0"        # Subtle Slate Grid
COLOR_TEXT = "#1E293B"        # Dark Navy

CATEGORY_PALETTE = [
    "#4F46E5",
    "#6366F1",
    "#3B82F6",
    "#06B6D4",
    "#10B981",
    "#F59E0B",
    "#EC4899",
    "#8B5CF6",
    "#64748B",
]


def _apply_base_layout(fig: go.Figure, height: int = 360) -> go.Figure:
    """Apply consistent SaaS styling to every Plotly figure."""
    fig.update_layout(
        height=height,
        margin=dict(l=16, r=16, t=28, b=16),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(
            family="Inter, -apple-system, BlinkMacSystemFont, sans-serif",
            size=12,
            color=COLOR_TEXT,
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1,
            bgcolor="rgba(0,0,0,0)",
        ),
        hoverlabel=dict(
            bgcolor="#0F172A",
            font_size=12,
            font_color="#FFFFFF",
        ),
    )
    fig.update_xaxes(
        showgrid=False,
        linecolor=COLOR_GRID,
        tickfont=dict(color="#475569"),
    )
    fig.update_yaxes(
        showgrid=True,
        gridcolor=COLOR_GRID,
        zeroline=False,
        tickprefix="₹",
        tickformat=",.0f",
        tickfont=dict(color="#475569"),
    )
    return fig


def create_monthly_income_vs_expense_chart(monthly_df: pd.DataFrame) -> go.Figure:
    """Create a grouped bar chart comparing monthly Income vs Expenses."""
    fig = go.Figure()
    if monthly_df is None or monthly_df.empty:
        return _apply_base_layout(fig)

    fig.add_trace(
        go.Bar(
            name="Income",
            x=monthly_df["month_label"],
            y=monthly_df["income"],
            marker_color=COLOR_INCOME,
            marker_line_width=0,
            hovertemplate="<b>%{x}</b><br>Income: ₹%{y:,.2f}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            name="Expenses",
            x=monthly_df["month_label"],
            y=monthly_df["expenses"],
            marker_color=COLOR_EXPENSE,
            marker_line_width=0,
            hovertemplate="<b>%{x}</b><br>Expenses: ₹%{y:,.2f}<extra></extra>",
        )
    )

    fig.update_layout(barmode="group", bargap=0.28, bargroupgap=0.1)
    return _apply_base_layout(fig, height=350)


def create_expense_donut_chart(category_df: pd.DataFrame) -> go.Figure:
    """Create a donut chart showing expense breakdown by category."""
    if category_df is None or category_df.empty:
        return _apply_base_layout(go.Figure(), height=350)

    fig = px.pie(
        category_df,
        values="amount",
        names="category",
        hole=0.58,
        color_discrete_sequence=CATEGORY_PALETTE,
    )
    fig.update_traces(
        textposition="inside",
        textinfo="percent",
        hovertemplate="<b>%{label}</b><br>Spent: ₹%{value:,.2f}<br>Share: %{percent}<extra></extra>",
        marker=dict(line=dict(color="#FFFFFF", width=2)),
    )
    fig.update_layout(
        height=350,
        margin=dict(l=12, r=12, t=24, b=12),
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(
            family="Inter, -apple-system, BlinkMacSystemFont, sans-serif",
            size=12,
            color=COLOR_TEXT,
        ),
        legend=dict(
            orientation="v",
            yanchor="middle",
            y=0.5,
            xanchor="left",
            x=1.02,
        ),
        hoverlabel=dict(bgcolor="#0F172A", font_color="#FFFFFF"),
    )
    return fig


def create_monthly_spending_trend_chart(monthly_df: pd.DataFrame) -> go.Figure:
    """Create a smooth area-line chart illustrating monthly spending trend."""
    fig = go.Figure()
    if monthly_df is None or monthly_df.empty:
        return _apply_base_layout(fig, height=320)

    fig.add_trace(
        go.Scatter(
            x=monthly_df["month_label"],
            y=monthly_df["expenses"],
            mode="lines+markers",
            name="Monthly Expenses",
            line=dict(color=COLOR_TREND, width=3, shape="spline"),
            marker=dict(size=8, color=COLOR_TREND, line=dict(color="#FFFFFF", width=2)),
            fill="tozeroy",
            fillcolor="rgba(99, 102, 241, 0.12)",
            hovertemplate="<b>%{x}</b><br>Expenses: ₹%{y:,.2f}<extra></extra>",
        )
    )
    return _apply_base_layout(fig, height=320)


def create_daily_spending_chart(daily_df: pd.DataFrame) -> go.Figure:
    """Create an interactive bar chart of daily spending amounts."""
    fig = go.Figure()
    if daily_df is None or daily_df.empty:
        return _apply_base_layout(fig, height=340)

    fig.add_trace(
        go.Bar(
            x=daily_df["date"],
            y=daily_df["amount"],
            name="Daily Spend",
            marker_color="#3B82F6",
            hovertemplate="<b>%{x}</b><br>Spent: ₹%{y:,.2f}<extra></extra>",
        )
    )
    fig.update_xaxes(type="category", tickangle=-35)
    return _apply_base_layout(fig, height=340)


def create_monthly_savings_trend_chart(monthly_df: pd.DataFrame) -> go.Figure:
    """Create a bar chart showing net monthly savings (positive vs negative)."""
    fig = go.Figure()
    if monthly_df is None or monthly_df.empty:
        return _apply_base_layout(fig, height=340)

    colors = [
        COLOR_INCOME if val >= 0 else COLOR_DANGER
        for val in monthly_df["savings"]
    ]
    fig.add_trace(
        go.Bar(
            x=monthly_df["month_label"],
            y=monthly_df["savings"],
            name="Net Savings",
            marker_color=colors,
            hovertemplate="<b>%{x}</b><br>Net Savings: ₹%{y:,.2f}<extra></extra>",
        )
    )
    fig.add_hline(y=0, line_dash="dot", line_color="#94A3B8", line_width=1)
    return _apply_base_layout(fig, height=340)


def create_top_categories_bar_chart(top_df: pd.DataFrame) -> go.Figure:
    """Create a horizontal bar chart of top expense categories."""
    fig = go.Figure()
    if top_df is None or top_df.empty:
        return _apply_base_layout(fig, height=340)

    sorted_df = top_df.sort_values("amount", ascending=True)
    fig.add_trace(
        go.Bar(
            x=sorted_df["amount"],
            y=sorted_df["category"],
            orientation="h",
            marker_color=COLOR_EXPENSE,
            text=[f"₹{val:,.0f}" for val in sorted_df["amount"]],
            textposition="outside",
            hovertemplate="<b>%{y}</b><br>Total: ₹%{x:,.2f}<extra></extra>",
        )
    )
    fig = _apply_base_layout(fig, height=340)
    # Swap axes formatting because horizontal bars have currency on X-axis
    fig.update_xaxes(
        showgrid=True,
        gridcolor=COLOR_GRID,
        tickprefix="₹",
        tickformat=",.0f",
    )
    fig.update_yaxes(showgrid=False, tickprefix="", tickformat="")
    return fig
