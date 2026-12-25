import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT))
from src.db import DB_PATH, get_connection, run  # noqa: E402

UNGU = "#3b3fb6"
ABU = "#b9b7c4"
HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]

st.set_page_config(page_title="Dashboard Transaksi E-Wallet 2025", layout="wide")


def rupiah(x):
    if abs(x) >= 1e9:
        return f"Rp{x/1e9:,.2f} M"
    if abs(x) >= 1e6:
        return f"Rp{x/1e6:,.1f} jt"
    return f"Rp{x:,.0f}"


@st.cache_data
def load_data():
    if not DB_PATH.exists():
        import subprocess
        subprocess.run([sys.executable, str(ROOT / "scripts" / "load_db.py")], check=True)
    con = get_connection()
    trx = pd.read_sql_query("""
        SELECT t.*, u.city, u.acquisition_channel, u.age_group
        FROM transactions t
        JOIN users u ON u.user_id = t.user_id
    """, con, parse_dates=["trx_datetime", "trx_date"])
    curiga = run("q12_transaksi_mencurigakan", con)
    retensi = run("q08_retensi_channel", con)
    con.close()
    trx["hari"] = pd.Categorical(trx.trx_date.dt.dayofweek.map(dict(enumerate(HARI))), HARI, ordered=True)
    return trx, curiga, retensi


trx, curiga, retensi = load_data()

# ---------- sidebar ----------
st.sidebar.header("Filter")
bulan = sorted(trx.trx_month.unique())
dari, sampai = st.sidebar.select_slider("Periode", options=bulan, value=(bulan[0], bulan[-1]))
kategori = st.sidebar.multiselect("Kategori", sorted(trx.category.unique()))
metode = st.sidebar.multiselect("Metode pembayaran", sorted(trx.payment_method.unique()))
kota = st.sidebar.multiselect("Kota", sorted(trx.city.unique()))
channel = st.sidebar.multiselect("Channel akuisisi", sorted(trx.acquisition_channel.unique()))
st.sidebar.caption("Kosongkan filter untuk melihat semua data.")

df = trx[trx.trx_month.between(dari, sampai)]
for kolom, pilihan in [("category", kategori), ("payment_method", metode),
                       ("city", kota), ("acquisition_channel", channel)]:
    if pilihan:
        df = df[df[kolom].isin(pilihan)]

if df.empty:
    st.warning("Tidak ada data untuk kombinasi filter ini.")
    st.stop()

sukses = df[df.status == "Sukses"]

# ---------- header & KPI ----------
st.title("Dashboard Transaksi E-Wallet 2025")
st.caption(f"Periode {dari} s.d. {sampai} · {len(df):,} transaksi · data sintetis untuk keperluan portofolio")

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("GMV", rupiah(sukses.amount.sum()))
k2.metric("Transaksi sukses", f"{len(sukses):,}")
k3.metric("User aktif", f"{df.user_id.nunique():,}")
k4.metric("AOV", rupiah(sukses.amount.mean()))
k5.metric("Success rate", f"{len(sukses) / len(df) * 100:.2f}%")

st.divider()

# ---------- tren ----------
c1, c2 = st.columns([3, 2])
with c1:
    tren = (sukses.groupby("trx_month")
                  .agg(gmv=("amount", "sum"))
                  .join(df.groupby("trx_month").user_id.nunique().rename("mau"))
                  .reset_index())
    fig = go.Figure()
    fig.add_bar(x=tren.trx_month, y=tren.gmv, name="GMV", marker_color=UNGU)
    fig.add_scatter(x=tren.trx_month, y=tren.mau, name="MAU", yaxis="y2",
                    mode="lines+markers", line=dict(color="#e0703c", width=2.5))
    fig.update_layout(title="GMV & Monthly Active Users", height=380,
                      yaxis=dict(title="GMV (Rp)"),
                      yaxis2=dict(title="MAU", overlaying="y", side="right", showgrid=False),
                      legend=dict(orientation="h", y=1.12), margin=dict(t=70, b=10))
    st.plotly_chart(fig, width="stretch")

with c2:
    kat = sukses.groupby("category").amount.sum().sort_values().reset_index()
    fig = px.bar(kat, x="amount", y="category", orientation="h", title="GMV per Kategori",
                 labels={"amount": "GMV (Rp)", "category": ""}, color_discrete_sequence=[UNGU])
    fig.update_layout(height=380, margin=dict(t=70, b=10))
    st.plotly_chart(fig, width="stretch")

# ---------- waktu ----------
c1, c2 = st.columns([3, 2])
with c1:
    pola = sukses.pivot_table(index="hari", columns="trx_hour", values="trx_id",
                              aggfunc="count", fill_value=0, observed=False)
    fig = px.imshow(pola, aspect="auto", color_continuous_scale="Purples",
                    labels=dict(x="Jam", y="", color="Transaksi"), title="Jumlah Transaksi per Hari & Jam")
    fig.update_layout(height=360, margin=dict(t=60, b=10))
    st.plotly_chart(fig, width="stretch")

with c2:
    gagal = (df.groupby("payment_method")
               .apply(lambda g: (g.status == "Gagal").mean() * 100, include_groups=False)
               .rename("failure_rate").sort_values().reset_index())
    fig = px.bar(gagal, x="failure_rate", y="payment_method", orientation="h",
                 title="Failure Rate per Metode Pembayaran (%)", text_auto=".2f",
                 labels={"failure_rate": "%", "payment_method": ""}, color_discrete_sequence=[UNGU])
    fig.update_layout(height=360, margin=dict(t=60, b=10))
    st.plotly_chart(fig, width="stretch")

# ---------- pengguna ----------
c1, c2 = st.columns(2)
with c1:
    per_kota = (sukses.groupby("city")
                      .agg(gmv=("amount", "sum"), user=("user_id", "nunique"))
                      .assign(gmv_per_user=lambda d: d.gmv / d.user)
                      .sort_values("gmv", ascending=False).reset_index())
    fig = px.bar(per_kota, x="city", y="gmv", title="GMV per Kota",
                 labels={"city": "", "gmv": "GMV (Rp)"}, color_discrete_sequence=[UNGU],
                 hover_data={"gmv_per_user": ":,.0f", "user": True})
    fig.update_layout(height=360, margin=dict(t=60, b=10))
    st.plotly_chart(fig, width="stretch")

with c2:
    fig = px.bar(retensi, x="acquisition_channel", y="retensi_pct", text="retensi_pct",
                 title="Retensi Bulan ke-3 per Channel Akuisisi (%) · setahun penuh",
                 labels={"acquisition_channel": "", "retensi_pct": "%"},
                 color="acquisition_channel",
                 color_discrete_map={"Promo": UNGU, "Organik": ABU, "Referral": ABU})
    fig.update_layout(height=360, showlegend=False, margin=dict(t=60, b=10))
    st.plotly_chart(fig, width="stretch")

# ---------- fraud ----------
st.subheader("Transaksi Mencurigakan")
st.caption("Minimal 3 transaksi bernilai Rp1 juta ke atas pada pukul 00.00-04.59 di hari yang sama oleh user yang sama (setahun penuh).")
tampil = curiga.copy()
tampil["total_nominal"] = tampil.total_nominal.map(rupiah)
st.dataframe(tampil, width="stretch", hide_index=True)
