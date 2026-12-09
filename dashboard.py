"""
Purchases and sales dashboard (Streamlit + Plotly).

Reads the SQL views in PostgreSQL. When the database is not reachable, for
example in the public demo on Streamlit Community Cloud, it falls back to the
CSV snapshot in dashboard_data/ written by export_snapshot.py.

Run:  uv run streamlit run dashboard.py
"""

import json
import os
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

# Paleta: pevné poradie farieb (overené pre farbosleposť), farba patrí entite, nie poradiu
BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN = "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17"
CATEGORY_COLORS = {
    "Materiál": BLUE, "Spojovací materiál": ORANGE, "Maziva a chémia": AQUA,
    "Náradie": YELLOW, "Obaly a logistika": MAGENTA, "Služby": GREEN,
}
VIEWS = ["v_monthly_margin", "v_supplier_ranking", "v_category_spend"]
SNAPSHOT = Path("dashboard_data")

st.set_page_config(page_title="Nákup a predaj – modelová výrobná firma", layout="wide")


@st.cache_data(ttl=300)
def load() -> tuple[dict[str, pd.DataFrame], str]:
    try:
        from sqlalchemy import create_engine
        url = (
            f"postgresql+psycopg://{os.getenv('POSTGRES_USER')}:{os.getenv('POSTGRES_PASSWORD')}"
            f"@{os.getenv('POSTGRES_HOST', 'localhost')}:{os.getenv('POSTGRES_PORT', '5432')}/{os.getenv('POSTGRES_DB')}"
        )
        engine = create_engine(url, connect_args={"connect_timeout": 3})
        return {v: pd.read_sql(f"SELECT * FROM {v}", engine) for v in VIEWS}, "Postgres (živé dáta)"
    except Exception:
        return {v: pd.read_csv(SNAPSHOT / f"{v}.csv") for v in VIEWS}, "snapshot CSV"


def eur(x: float) -> str:
    return f"{x:,.0f} €".replace(",", " ")


def style(fig: go.Figure, height=340) -> go.Figure:
    fig.update_layout(
        height=height, margin=dict(l=10, r=10, t=10, b=10),
        plot_bgcolor="white", paper_bgcolor="white", hovermode="x unified",
        legend=dict(orientation="h", y=1.08, x=0),
        font=dict(color="#191919"),
    )
    fig.update_xaxes(showgrid=False, linecolor="#d0d0d0", tickformat="%m/%Y")
    fig.update_yaxes(gridcolor="#eeeeee", zerolinecolor="#999999", ticksuffix=" €")
    return fig


data, source = load()
margin = data["v_monthly_margin"]
margin["month"] = pd.to_datetime(margin["month"])
suppliers = data["v_supplier_ranking"]
categories = data["v_category_spend"]
categories["month"] = pd.to_datetime(categories["month"])

# ---------- hlavička a filter ----------
st.title("Nákup a predaj – modelová výrobná firma")
st.caption(f"Ukážkový projekt na modelových dátach · zdroj: {source}")

months = sorted(margin["month"].dt.strftime("%Y-%m").unique())
start, end = st.select_slider("Obdobie", options=months, value=(months[0], months[-1]))
m = margin[(margin["month"] >= pd.to_datetime(start)) & (margin["month"] <= pd.to_datetime(end))]
c = categories[(categories["month"] >= pd.to_datetime(start)) & (categories["month"] <= pd.to_datetime(end))]

# ---------- KPI ----------
revenue, purchases = m["revenue"].sum(), m["purchases_net"].sum()
k1, k2, k3, k4 = st.columns(4)
k1.metric("Predaj", eur(revenue))
k2.metric("Nákup (bez DPH)", eur(purchases))
k3.metric("Rozdiel predaj − nákup", eur(revenue - purchases))
k4.metric("Mesiace so zápornou maržou", int((m["margin"] < 0).sum()))

# ---------- predaj vs. nákup ----------
left, right = st.columns(2)
with left:
    st.subheader("Predaj a nákup po mesiacoch")
    fig = go.Figure()
    fig.add_bar(x=m["month"], y=m["revenue"], name="Predaj", marker_color=BLUE,
                hovertemplate="%{y:,.0f} €")
    fig.add_bar(x=m["month"], y=m["purchases_net"], name="Nákup", marker_color=ORANGE,
                hovertemplate="%{y:,.0f} €")
    fig.update_layout(barmode="group", bargap=0.3, bargroupgap=0.08)
    st.plotly_chart(style(fig), width="stretch")

with right:
    st.subheader("Kumulatívny rozdiel predaj − nákup")
    fig = go.Figure()
    fig.add_scatter(x=m["month"], y=m["margin"].cumsum(), mode="lines+markers", name="Kumulatívne",
                    line=dict(color=BLUE, width=2), marker=dict(size=8),
                    hovertemplate="%{y:,.0f} €", showlegend=False)
    st.plotly_chart(style(fig), width="stretch")

# ---------- dodávatelia a kategórie ----------
left, right = st.columns(2)
with left:
    st.subheader("Dodávatelia podľa objemu nákupu")
    s = suppliers.sort_values("spend_net")
    fig = go.Figure(go.Bar(
        x=s["spend_net"], y=s["supplier"], orientation="h", marker_color=BLUE,
        text=[f"{p:.1f} %" for p in s["share_pct"]], textposition="outside",
        hovertemplate="%{y}: %{x:,.0f} €<extra></extra>",
    ))
    fig = style(fig)
    fig.update_traces(cliponaxis=False)
    fig.update_xaxes(ticksuffix=" €", gridcolor="#eeeeee", range=[0, s["spend_net"].max() * 1.15], tickformat=",.0f")
    fig.update_yaxes(ticksuffix="", gridcolor="rgba(0,0,0,0)")
    fig.update_layout(hovermode="closest")
    st.plotly_chart(fig, width="stretch")

with right:
    st.subheader("Nákup podľa kategórií")
    pivot = c.pivot_table(index="month", columns="category", values="spend_net", aggfunc="sum").fillna(0)
    fig = go.Figure()
    for cat, color in CATEGORY_COLORS.items():
        if cat in pivot:
            fig.add_bar(x=pivot.index, y=pivot[cat], name=cat, marker_color=color,
                        marker_line=dict(color="white", width=2), hovertemplate="%{y:,.0f} €")
    fig.update_layout(barmode="stack", bargap=0.3)
    st.plotly_chart(style(fig, 360), width="stretch")

# ---------- kvalita extrakcie ----------
st.subheader("Kvalita automatického spracovania faktúr")
review_file = Path("output/review.json")
review = json.loads(review_file.read_text(encoding="utf-8")) if review_file.exists() else []
q1, q2 = st.columns(2)
q1.metric("Faktúry na ručnú kontrolu", len(review))
q2.metric("Spracovaných faktúr", int(suppliers["invoices"].sum()))
if review:
    st.dataframe(pd.DataFrame(review), width="stretch")

with st.expander("Tabuľka: mesačné údaje"):
    st.dataframe(m.assign(month=m["month"].dt.strftime("%Y-%m")), width="stretch", hide_index=True)
