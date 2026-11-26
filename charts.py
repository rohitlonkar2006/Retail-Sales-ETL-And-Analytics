from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


LAYOUT = {
    "template": "plotly_dark",
    "paper_bgcolor": "#111827",
    "plot_bgcolor": "#111827",
    "margin": {"l": 12, "r": 12, "t": 56, "b": 12},
    "font": {"family": "Arial, sans-serif", "color": "#e5e7eb"},
}
BLUE = "#2563eb"


def _empty_chart(title: str) -> go.Figure:
    figure = go.Figure()
    figure.update_layout(title=title, **LAYOUT)
    figure.add_annotation(
        text="No data for the selected filters",
        x=0.5,
        y=0.5,
        xref="paper",
        yref="paper",
        showarrow=False,
    )
    return figure


def monthly_revenue(data: pd.DataFrame) -> go.Figure:
    if data.empty:
        return _empty_chart("Monthly Revenue Trends")
    figure = px.line(data, x="month", y="revenue", markers=True, title="Monthly Revenue Trends")
    figure.update_traces(line_color=BLUE, hovertemplate="₹%{y:,.2f}<extra></extra>")
    figure.update_yaxes(tickprefix="₹", tickformat=",.0f", title=None)
    figure.update_xaxes(title=None)
    figure.update_layout(**LAYOUT)
    return figure


def revenue_by_category(data: pd.DataFrame) -> go.Figure:
    if data.empty:
        return _empty_chart("Revenue by Category")
    figure = px.bar(data, x="category", y="revenue", title="Revenue by Category", color_discrete_sequence=[BLUE])
    figure.update_yaxes(tickprefix="₹", tickformat=",.0f", title=None)
    figure.update_xaxes(title=None)
    figure.update_layout(**LAYOUT)
    return figure


def top_products(data: pd.DataFrame) -> go.Figure:
    if data.empty:
        return _empty_chart("Top 10 Selling Products")
    ranked = data.sort_values("units", ascending=True)
    figure = px.bar(
        ranked,
        x="units",
        y="product_name",
        orientation="h",
        title="Top 10 Selling Products",
        color_discrete_sequence=[BLUE],
    )
    figure.update_xaxes(title="Units sold")
    figure.update_yaxes(title=None)
    figure.update_layout(**LAYOUT)
    return figure


def payment_mode_share(data: pd.DataFrame) -> go.Figure:
    if data.empty:
        return _empty_chart("Sales by Payment Mode")
    figure = px.pie(data, names="payment_mode", values="revenue", title="Sales by Payment Mode", hole=0.45)
    figure.update_traces(hovertemplate="%{label}: ₹%{value:,.2f} (%{percent})<extra></extra>")
    figure.update_layout(**LAYOUT)
    return figure


def revenue_by_city(data: pd.DataFrame) -> go.Figure:
    if data.empty:
        return _empty_chart("City-wise Revenue")
    figure = px.bar(data, x="city", y="revenue", title="City-wise Revenue", color_discrete_sequence=[BLUE])
    figure.update_yaxes(tickprefix="₹", tickformat=",.0f", title=None)
    figure.update_xaxes(title=None)
    figure.update_layout(**LAYOUT)
    return figure


def revenue_by_channel(data: pd.DataFrame) -> go.Figure:
    if data.empty:
        return _empty_chart("Online vs Store Sales")
    figure = px.bar(
        data,
        x="sales_channel",
        y="revenue",
        title="Online vs Store Sales",
        color="sales_channel",
        color_discrete_sequence=[BLUE, "#14b8a6", "#94a3b8"],
    )
    figure.update_yaxes(tickprefix="₹", tickformat=",.0f", title=None)
    figure.update_xaxes(title=None)
    figure.update_layout(showlegend=False, **LAYOUT)
    return figure
