"""
Generate dataset transaksi e-wallet (sintetis) untuk tahun 2025.

Data dibuat dengan pola yang umum terjadi di aplikasi dompet digital Indonesia:
efek gajian, Ramadan, Harbolnas 11.11 & 12.12, user dari promo yang lebih cepat churn,
transaksi gagal yang lebih tinggi di paylater, plus beberapa aktivitas mencurigakan.

Jalankan:  python scripts/generate_data.py
"""

from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
N_USERS = 2500
N_MERCHANTS = 180
YEAR = 2025

OUT_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"
rng = np.random.default_rng(SEED)

CITIES = ["Jakarta", "Surabaya", "Bandung", "Semarang", "Yogyakarta", "Medan", "Makassar", "Denpasar"]
CITY_W = [0.30, 0.15, 0.13, 0.12, 0.09, 0.09, 0.07, 0.05]

AGE_GROUPS = ["18-24", "25-34", "35-44", "45+"]
AGE_W = [0.35, 0.40, 0.17, 0.08]

CHANNELS = ["Organik", "Referral", "Promo"]
CHANNEL_W = [0.45, 0.20, 0.35]
# peluang user tetap aktif bulan berikutnya
SURVIVAL = {"Organik": 0.93, "Referral": 0.95, "Promo": 0.82}

CATEGORIES = ["Makanan & Minuman", "Transportasi", "Belanja Online", "Pulsa & Data",
              "Tagihan", "Hiburan", "Kesehatan"]
CAT_W = np.array([0.32, 0.20, 0.16, 0.12, 0.08, 0.07, 0.05])
# median nominal (rupiah) dan sebaran lognormal
AMOUNT = {
    "Makanan & Minuman": (35_000, 0.55),
    "Transportasi": (22_000, 0.50),
    "Belanja Online": (180_000, 0.80),
    "Pulsa & Data": (55_000, 0.45),
    "Tagihan": (250_000, 0.55),
    "Hiburan": (75_000, 0.60),
    "Kesehatan": (120_000, 0.65),
}

MERCHANT_NAMES = {
    "Makanan & Minuman": ["Kopi Senja", "Warung Bu Tini", "Bakmi Ayam Jaya", "Sate Pak Kumis", "Es Teh Manis Co",
                          "Roti Bakar 88", "Ayam Geprek Mantap", "Seblak Teh Rina", "Martabak Bangka Asli", "Kedai Kopi Lima"],
    "Transportasi": ["GoJalan", "OjekKu", "TransKota", "Parkir Pintar", "KeretaKu", "BisNusa"],
    "Belanja Online": ["BelanjaKita", "PasarDigital", "TokoSerba", "LapakMurah", "MallOnline", "GrosirNet"],
    "Pulsa & Data": ["PulsaKilat", "DataMurah", "IsiUlang Pro", "KuotaKu"],
    "Tagihan": ["PLN Token", "PDAM Online", "BPJS Bayar", "Internet Rumah", "TV Kabel Plus"],
    "Hiburan": ["Bioskop XXI Mitra", "StreamFlix", "GameVoucher", "KaraokeKu", "TiketKonser"],
    "Kesehatan": ["Apotek Sehat", "Klinik Pratama", "Lab Medika", "Apotek 24 Jam"],
}

RAMADAN = (pd.Timestamp("2025-03-01"), pd.Timestamp("2025-03-30"))


def make_users():
    signup_start = pd.Timestamp("2024-06-01").value // 10**9
    signup_end = pd.Timestamp("2025-11-30").value // 10**9
    # lebih banyak user daftar di 2025
    u = rng.beta(1.6, 1.0, N_USERS)
    signup = pd.to_datetime(signup_start + u * (signup_end - signup_start), unit="s").normalize()

    users = pd.DataFrame({
        "user_id": [f"U{i:05d}" for i in range(1, N_USERS + 1)],
        "signup_date": signup,
        "city": rng.choice(CITIES, N_USERS, p=CITY_W),
        "age_group": rng.choice(AGE_GROUPS, N_USERS, p=AGE_W),
        "acquisition_channel": rng.choice(CHANNELS, N_USERS, p=CHANNEL_W),
    })
    return users.sort_values("signup_date").reset_index(drop=True)


def make_merchants():
    rows = []
    used = {}
    mid = 1
    per_cat = (CAT_W / CAT_W.sum() * N_MERCHANTS).round().astype(int)
    for cat, n in zip(CATEGORIES, per_cat):
        names = MERCHANT_NAMES[cat]
        for k in range(n):
            base = names[k % len(names)]
            city = rng.choice(CITIES, p=CITY_W)
            name = f"{base} {city}" if k >= len(names) else base
            used[name] = used.get(name, 0) + 1
            if used[name] > 1:
                name = f"{name} {used[name]}"
            rows.append({
                "merchant_id": f"M{mid:04d}",
                "merchant_name": name,
                "category": cat,
                "city": city,
            })
            mid += 1
    return pd.DataFrame(rows)


def day_weights(month):
    days = pd.date_range(f"{YEAR}-{month:02d}-01", periods=31, freq="D")
    days = days[days.month == month]
    w = np.ones(len(days))
    # efek gajian: tanggal 25 sampai awal bulan
    w[(days.day >= 25) | (days.day <= 2)] *= 1.35
    # harbolnas
    w[(days.month == days.day) & np.isin(days.month, [11, 12])] *= 3.0
    return days, w / w.sum()


def pick_hour(cat, is_ramadan):
    if cat == "Makanan & Minuman":
        if is_ramadan and rng.random() < 0.7:
            return rng.choice([3, 4, 17, 18], p=[0.25, 0.15, 0.35, 0.25])
        return rng.choice(range(24), p=_hour_probs([(7, 1), (11, 3), (12, 4), (13, 2), (18, 3), (19, 3), (20, 2)]))
    if cat == "Transportasi":
        return rng.choice(range(24), p=_hour_probs([(6, 2), (7, 4), (8, 3), (16, 2), (17, 4), (18, 3)]))
    return rng.choice(range(24), p=_hour_probs([(h, 1.5) for h in range(9, 23)]))


_hour_cache = {}


def _hour_probs(peaks):
    key = tuple(peaks)
    if key not in _hour_cache:
        p = np.full(24, 0.15)
        p[0:5] = 0.04
        for h, v in peaks:
            p[h] += v
        _hour_cache[key] = p / p.sum()
    return _hour_cache[key]


def make_transactions(users, merchants):
    merch_by_cat = {c: g["merchant_id"].to_numpy() for c, g in merchants.groupby("category")}
    rows = []

    for user in users.itertuples(index=False):
        rate = rng.lognormal(np.log(5.0), 0.6)          # rata-rata trx per bulan
        pref = rng.dirichlet(CAT_W * 20)                  # preferensi kategori tiap user
        promo_share = 0.40 if user.acquisition_channel == "Promo" else 0.12
        survive = SURVIVAL[user.acquisition_channel]

        start = max(pd.Timestamp(f"{YEAR}-01-01"), user.signup_date)
        for month in range(start.month, 13):
            # user baru biasanya lebih aktif di bulan pertama
            boost = 1.3 if (user.signup_date.year == YEAR and month == user.signup_date.month) else 1.0
            season = {3: 1.15, 11: 1.10, 12: 1.20}.get(month, 1.0)
            n = rng.poisson(rate * boost * season)

            days, dw = day_weights(month)
            if month == user.signup_date.month and user.signup_date.year == YEAR:
                mask = days >= user.signup_date
                dw = np.where(mask, dw, 0)
                dw = dw / dw.sum()

            for _ in range(n):
                day = days[rng.choice(len(days), p=dw)]
                is_harbolnas = day.month == day.day and day.month in (11, 12)
                cat = "Belanja Online" if (is_harbolnas and rng.random() < 0.6) else rng.choice(CATEGORIES, p=pref)
                is_ramadan = RAMADAN[0] <= day <= RAMADAN[1]

                hour = pick_hour(cat, is_ramadan)
                ts = day + pd.Timedelta(hours=int(hour), minutes=int(rng.integers(60)), seconds=int(rng.integers(60)))

                med, sigma = AMOUNT[cat]
                amount = round(rng.lognormal(np.log(med), sigma) / 500) * 500
                amount = max(amount, 1_000)

                pm_p = [0.55, 0.30, 0.15] if cat == "Belanja Online" else [0.72, 0.13, 0.15]
                method = rng.choice(["Saldo", "PayLater", "Debit"], p=pm_p)

                fail_p = {"Saldo": 0.025, "PayLater": 0.06, "Debit": 0.035}[method]
                refund_p = 0.012 if cat == "Belanja Online" else 0.003
                r = rng.random()
                status = "Gagal" if r < fail_p else ("Refund" if r < fail_p + refund_p else "Sukses")

                promo = rng.random() < promo_share
                cashback = min(round(amount * 0.10 / 100) * 100, 15_000) if (promo and status == "Sukses") else 0

                rows.append((user.user_id, rng.choice(merch_by_cat[cat]), ts, cat, amount,
                             method, status, int(promo), cashback))

            if rng.random() > survive:
                break  # churn

    trx = pd.DataFrame(rows, columns=["user_id", "merchant_id", "trx_datetime", "category", "amount",
                                      "payment_method", "status", "promo_used", "cashback"])
    return trx


def add_suspicious(trx, users):
    """Sisipkan pola transaksi mencurigakan: banyak trx bernilai besar di dini hari dalam waktu singkat."""
    active = trx["user_id"].unique()
    targets = rng.choice(active, 20, replace=False)
    rows = []
    for uid in targets:
        day = pd.Timestamp(f"{YEAR}-01-01") + pd.Timedelta(days=int(rng.integers(30, 360)))
        t0 = day + pd.Timedelta(hours=int(rng.integers(0, 4)), minutes=int(rng.integers(60)))
        for k in range(rng.integers(4, 9)):
            ts = t0 + pd.Timedelta(minutes=int(k * rng.integers(1, 6)))
            cat = rng.choice(["Belanja Online", "Pulsa & Data"])
            amount = round(rng.uniform(1_500_000, 5_000_000) / 1000) * 1000
            status = "Gagal" if rng.random() < 0.35 else "Sukses"
            rows.append((uid, None, ts, cat, amount, rng.choice(["PayLater", "Debit"]), status, 0, 0))
    sus = pd.DataFrame(rows, columns=trx.columns)
    return sus


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    users = make_users()
    merchants = make_merchants()
    trx = make_transactions(users, merchants)

    sus = add_suspicious(trx, users)
    merch_by_cat = {c: g["merchant_id"].to_numpy() for c, g in merchants.groupby("category")}
    sus["merchant_id"] = [rng.choice(merch_by_cat[c]) for c in sus["category"]]
    trx = pd.concat([trx, sus], ignore_index=True)

    trx = trx.sort_values("trx_datetime").reset_index(drop=True)
    trx.insert(0, "trx_id", [f"T{i:07d}" for i in range(1, len(trx) + 1)])

    # sedikit "kotoran" biar ada proses data cleaning
    dup = trx.sample(frac=0.003, random_state=SEED)
    trx = pd.concat([trx, dup]).sort_values("trx_datetime").reset_index(drop=True)
    users.loc[users.sample(frac=0.01, random_state=SEED).index, "city"] = None

    users.to_csv(OUT_DIR / "users.csv", index=False)
    merchants.to_csv(OUT_DIR / "merchants.csv", index=False)
    trx.to_csv(OUT_DIR / "transactions.csv", index=False)

    print(f"users       : {len(users):,}")
    print(f"merchants   : {len(merchants):,}")
    print(f"transactions: {len(trx):,}")


if __name__ == "__main__":
    main()
