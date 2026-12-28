import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT))
from src.churn import make_model, score_users  # noqa: E402
from src.db import DB_PATH, get_connection, run  # noqa: E402
from src.features import (CATEGORICAL_FEATURES, NUMERIC_FEATURES, build_training_set,  # noqa: E402
                          load_transactions, load_users)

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


def tab_ringkasan(df):
    if df.empty:
        st.warning("Tidak ada data untuk kombinasi filter ini.")
        return

    sukses = df[df.status == "Sukses"]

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


@st.cache_resource
def load_churn_scores():
    con = get_connection()
    trx_all = load_transactions(con)
    users_all = load_users(con)
    con.close()
    data = build_training_set(trx_all, users_all, cutoff="2025-09-30")
    model = make_model("random_forest").fit(data[NUMERIC_FEATURES + CATEGORICAL_FEATURES], data.churn)
    skor = score_users(model, trx_all, users_all, as_of="2025-12-31")
    skor["gmv_per_bulan"] = skor.monetary / skor.active_months
    return skor


def tab_churn(kota, channel):
    st.caption("Skor risiko churn 90 hari ke depan untuk user yang aktif per 31 Des 2025. "
               "Model: Random Forest (lihat notebooks/churn_model.ipynb). Filter kota & channel ikut berlaku.")

    skor = load_churn_scores()
    if kota:
        skor = skor[skor.city.isin(kota)]
    if channel:
        skor = skor[skor.acquisition_channel.isin(channel)]
    if skor.empty:
        st.warning("Tidak ada user untuk kombinasi filter ini.")
        return

    tinggi = skor[skor.risiko == "Tinggi"]
    berisiko = skor[skor.risiko.isin(["Tinggi", "Sedang"])]
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("User aktif", f"{len(skor):,}")
    k2.metric("Risiko tinggi", f"{len(tinggi):,} ({len(tinggi) / len(skor):.0%})")
    k3.metric("Risiko sedang", f"{(skor.risiko == 'Sedang').sum():,}")
    k4.metric("GMV/bulan risiko sedang-tinggi", rupiah(berisiko.gmv_per_bulan.sum()),
              help="Rata-rata GMV per bulan aktif dari user berisiko sedang dan tinggi")

    warna = {"Tinggi": UNGU, "Sedang": "#8f91d9", "Rendah": ABU}
    c1, c2 = st.columns(2)
    with c1:
        fig = px.histogram(skor, x="churn_prob", nbins=20, color="risiko", color_discrete_map=warna,
                           category_orders={"risiko": ["Tinggi", "Sedang", "Rendah"]},
                           title="Sebaran Probabilitas Churn", labels={"churn_prob": "Probabilitas churn", "risiko": "Risiko"})
        fig.update_layout(height=360, margin=dict(t=60, b=10), yaxis_title="Jumlah user")
        st.plotly_chart(fig, width="stretch")
    with c2:
        komposisi = (skor.groupby(["acquisition_channel", "risiko"], observed=True).size()
                         .rename("user").reset_index())
        fig = px.bar(komposisi, x="user", y="acquisition_channel", color="risiko", orientation="h",
                     color_discrete_map=warna, category_orders={"risiko": ["Tinggi", "Sedang", "Rendah"]},
                     title="Risiko Churn per Channel Akuisisi", labels={"acquisition_channel": "", "user": "Jumlah user", "risiko": "Risiko"})
        fig.update_layout(height=360, margin=dict(t=60, b=10), barmode="stack")
        st.plotly_chart(fig, width="stretch")

    st.subheader("Daftar User Prioritas Win-Back")
    pilihan = st.radio("Tampilkan", ["Tinggi", "Tinggi + Sedang"], horizontal=True)
    target = tinggi if pilihan == "Tinggi" else berisiko
    tabel = (target.reset_index()[["user_id", "churn_prob", "risiko", "recency", "frequency", "trx_last_30d",
                                   "gmv_per_bulan", "top_category", "acquisition_channel", "city"]]
                   .rename(columns={"churn_prob": "prob_churn", "recency": "hari_tidak_transaksi",
                                    "frequency": "total_trx", "trx_last_30d": "trx_30_hari",
                                    "top_category": "kategori_favorit", "acquisition_channel": "channel",
                                    "city": "kota"}))
    tabel["prob_churn"] = tabel.prob_churn.round(3)
    tabel["gmv_per_bulan"] = tabel.gmv_per_bulan.round(0)
    st.dataframe(tabel, width="stretch", hide_index=True)
    st.download_button("Unduh CSV untuk tim CRM", tabel.to_csv(index=False).encode("utf-8"),
                       file_name="user_prioritas_winback.csv", mime="text/csv")


st.title("Dashboard Transaksi E-Wallet 2025")
st.caption(f"Periode {dari} s.d. {sampai} · {len(df):,} transaksi · data sintetis untuk keperluan portofolio")

ringkasan, risiko = st.tabs(["Ringkasan Transaksi", "Risiko Churn"])
with ringkasan:
    tab_ringkasan(df)
with risiko:
    tab_churn(kota, channel)
