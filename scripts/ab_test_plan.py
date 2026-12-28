"""
Hitung angka-angka untuk rencana A/B test kampanye win-back (lihat docs/ab_test_winback.md):
baseline retensi user berisiko tinggi tanpa kampanye, jumlah sampel minimum, dan berapa user yang tersedia sekarang.

Jalankan:  python scripts/ab_test_plan.py
"""

import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm
from sklearn.model_selection import StratifiedKFold, cross_val_predict

ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT))
from src.churn import make_model, score_users  # noqa: E402
from src.db import get_connection  # noqa: E402
from src.features import CATEGORICAL_FEATURES, NUMERIC_FEATURES, build_training_set, load_transactions, load_users  # noqa: E402

warnings.filterwarnings("ignore", category=UserWarning)

CUTOFF = pd.Timestamp("2025-09-30")
HIGH_RISK = 0.6
ALPHA = 0.05
POWER = 0.80


def sample_size_per_group(p1, p2, alpha=ALPHA, power=POWER):
    """Jumlah sampel per grup untuk uji dua proporsi (two-sided)."""
    z_a = norm.ppf(1 - alpha / 2)
    z_b = norm.ppf(power)
    p_bar = (p1 + p2) / 2
    n = (z_a * np.sqrt(2 * p_bar * (1 - p_bar)) + z_b * np.sqrt(p1 * (1 - p1) + p2 * (1 - p2))) ** 2 / (p2 - p1) ** 2
    return int(np.ceil(n))


def main():
    con = get_connection()
    trx = load_transactions(con)
    users = load_users(con)
    con.close()

    # 1. baseline: user berisiko tinggi (prediksi out-of-fold) yang tetap bertransaksi TANPA kampanye
    data = build_training_set(trx, users, CUTOFF)
    X = data[NUMERIC_FEATURES + CATEGORICAL_FEATURES]
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    data["prob"] = cross_val_predict(make_model("random_forest"), X, data.churn, cv=cv, method="predict_proba")[:, 1]
    hi = data[data.prob >= HIGH_RISK]

    sukses = trx[trx.status == "Sukses"]
    after30 = sukses[(sukses.trx_date > CUTOFF) & (sukses.trx_date <= CUTOFF + pd.Timedelta(days=30))]
    base_30 = hi.index.isin(set(after30.user_id)).mean()
    base_90 = 1 - hi.churn.mean()

    print("BASELINE (user risiko tinggi, tanpa kampanye)")
    print(f"  jumlah user risiko tinggi per {CUTOFF.date()} : {len(hi)}")
    print(f"  bertransaksi lagi dalam 30 hari          : {base_30:.1%}")
    print(f"  bertransaksi lagi dalam 90 hari          : {base_90:.1%}")

    # 2. sampel minimum untuk beberapa target kenaikan (metrik utama: transaksi dalam 30 hari)
    print(f"\nSAMPEL MINIMUM PER GRUP (alpha={ALPHA}, power={POWER:.0%}, metrik: transaksi dalam 30 hari)")
    rows = []
    for uplift in [0.05, 0.08, 0.10, 0.15]:
        n = sample_size_per_group(base_30, base_30 + uplift)
        rows.append({"target_kenaikan": f"+{uplift*100:.0f} poin", "dari": f"{base_30:.1%}",
                     "menjadi": f"{base_30 + uplift:.1%}", "n_per_grup": n, "total_user": 2 * n})
    print(pd.DataFrame(rows).to_string(index=False))

    # 3. ketersediaan user sekarang
    model = make_model("random_forest").fit(X, data.churn)
    skor = score_users(model, trx, users, as_of="2025-12-31")
    tersedia = (skor.churn_prob >= HIGH_RISK).sum()
    print(f"\nUser risiko tinggi per 31 Des 2025 yang bisa diikutkan: {tersedia}")
    for r in rows:
        status = "cukup" if tersedia >= r["total_user"] else "belum cukup"
        print(f"  {r['target_kenaikan']:>10}: butuh {r['total_user']:>5} -> {status}")


if __name__ == "__main__":
    main()
