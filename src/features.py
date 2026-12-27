"""
Feature engineering untuk model churn.

Ide dasarnya: ambil "foto" perilaku user sampai tanggal cutoff, lalu lihat apakah user itu
masih bertransaksi dalam 90 hari setelahnya. Kalau tidak ada transaksi sukses sama sekali -> churn.
"""

import pandas as pd

CHURN_WINDOW_DAYS = 90
MIN_TENURE_DAYS = 30

NUMERIC_FEATURES = [
    "recency", "frequency", "monetary", "avg_amount", "tenure_days", "active_months",
    "n_categories", "promo_share", "paylater_share", "fail_count",
    "trx_last_30d", "trx_prev_60d", "trend_ratio", "cashback_total",
]
CATEGORICAL_FEATURES = ["acquisition_channel", "age_group", "city", "top_category"]


def load_transactions(con):
    return pd.read_sql_query(
        "SELECT * FROM transactions", con, parse_dates=["trx_datetime", "trx_date"]
    )


def load_users(con):
    return pd.read_sql_query("SELECT * FROM users", con, parse_dates=["signup_date"])


def build_features(trx, users, cutoff):
    """Hitung fitur per user dari transaksi sampai `cutoff` (inklusif)."""
    cutoff = pd.Timestamp(cutoff)
    hist = trx[trx.trx_date <= cutoff]
    ok = hist[hist.status == "Sukses"]

    g = ok.groupby("user_id")
    feat = pd.DataFrame({
        "first_trx": g.trx_date.min(),
        "last_trx": g.trx_date.max(),
        "frequency": g.size(),
        "monetary": g.amount.sum(),
        "avg_amount": g.amount.mean(),
        "active_months": g.trx_month.nunique(),
        "n_categories": g.category.nunique(),
        "promo_share": g.promo_used.mean(),
        "cashback_total": g.cashback.sum(),
        "top_category": g.category.agg(lambda s: s.mode().iloc[0]),
    })
    feat["recency"] = (cutoff - feat.last_trx).dt.days
    feat["tenure_days"] = (cutoff - feat.first_trx).dt.days

    # perilaku pembayaran dihitung dari semua transaksi, termasuk yang gagal
    pay = hist.groupby("user_id")
    feat["paylater_share"] = pay.payment_method.apply(lambda s: (s == "PayLater").mean())
    feat["fail_count"] = pay.status.apply(lambda s: (s == "Gagal").sum())

    # tren aktivitas: 30 hari terakhir vs 60 hari sebelumnya
    last30 = ok[ok.trx_date > cutoff - pd.Timedelta(days=30)].groupby("user_id").size()
    prev60 = ok[(ok.trx_date <= cutoff - pd.Timedelta(days=30)) &
                (ok.trx_date > cutoff - pd.Timedelta(days=90))].groupby("user_id").size()
    feat["trx_last_30d"] = last30.reindex(feat.index, fill_value=0)
    feat["trx_prev_60d"] = prev60.reindex(feat.index, fill_value=0)
    # dinormalisasi per 30 hari biar sebanding
    feat["trend_ratio"] = (feat.trx_last_30d + 1) / (feat.trx_prev_60d / 2 + 1)

    feat = feat.join(users.set_index("user_id")[["acquisition_channel", "age_group", "city"]])
    return feat.drop(columns=["first_trx", "last_trx"])


def build_training_set(trx, users, cutoff="2025-09-30"):
    """Fitur sampai cutoff + label churn dari 90 hari sesudahnya."""
    cutoff = pd.Timestamp(cutoff)
    feat = build_features(trx, users, cutoff)
    # hanya user yang masih aktif (transaksi dalam 90 hari terakhir), sama dengan populasi saat scoring.
    # user yang sudah lama tidak aktif pasti "churn", jadi tidak ada yang perlu diprediksi
    feat = feat[(feat.tenure_days >= MIN_TENURE_DAYS) & (feat.recency < CHURN_WINDOW_DAYS)]

    window_end = cutoff + pd.Timedelta(days=CHURN_WINDOW_DAYS)
    future = trx[(trx.trx_date > cutoff) & (trx.trx_date <= window_end) & (trx.status == "Sukses")]
    still_active = set(future.user_id)

    feat["churn"] = (~feat.index.isin(still_active)).astype(int)
    return feat
