# Analisis Transaksi E-Wallet 2025

Analisis perilaku pengguna aplikasi dompet digital selama 2025: pertumbuhan transaksi, kategori, pola waktu,
kegagalan pembayaran, retensi, segmentasi pelanggan (RFM), dan deteksi transaksi mencurigakan.
Hasil akhirnya berupa rekomendasi untuk tim marketing, produk, dan risk, plus dashboard interaktif.

**Tools:** SQL (SQLite) · Python (pandas, matplotlib, seaborn, scikit-learn) · Streamlit + Plotly

![Dashboard](images/dashboard.png)

## Latar belakang

Tim bisnis sebuah e-wallet ingin tahu apa yang mendorong pertumbuhan sepanjang 2025 dan di mana anggaran
promo sebaiknya dialokasikan untuk 2026. Pertanyaan yang dijawab:

1. Bagaimana pertumbuhan transaksi dan pengguna sepanjang tahun?
2. Kategori apa yang paling berkontribusi, dan kapan pengguna paling aktif?
3. Metode pembayaran mana yang paling sering gagal?
4. Apakah pengguna dari kampanye promo bertahan selama pengguna organik?
5. Siapa pelanggan paling bernilai?
6. Adakah pola transaksi yang mencurigakan?

## Dataset

| Tabel | Baris | Isi |
|-------|------:|-----|
| `users` | 2.500 | kota, kelompok umur, tanggal daftar, channel akuisisi (Organik / Referral / Promo) |
| `merchants` | 181 | nama merchant, kategori, kota |
| `transactions` | 87.284 | waktu, nominal, kategori, metode bayar, status, promo, cashback |

Data transaksi asli e-wallet bersifat rahasia, jadi dataset ini **dibuat sendiri (sintetis)** dengan
`scripts/generate_data.py`. Polanya disusun mengikuti kebiasaan umum di Indonesia (gajian, Ramadan, Harbolnas)
dan sengaja diberi data kotor (duplikat, nilai kosong) supaya ada proses cleaning.

## Temuan utama

| Area | Temuan |
|---|---|
| Pertumbuhan | GMV tumbuh **2,7x** (Jan → Nov). AOV stabil di ~Rp105 ribu, jadi pertumbuhan datang dari **jumlah pengguna aktif**, bukan nilai transaksi |
| Kategori | **Belanja Online + Tagihan = 61% GMV** dari hanya 24% transaksi. F&B + Transportasi = 51% transaksi tapi 17% GMV |
| Waktu | Transaksi harian **+66%** di periode gajian (tgl 25-2). GMV saat **11.11 & 12.12 sekitar 7x** median harian |
| Ramadan | Saat Ramadan, 74% transaksi F&B terjadi di jam sahur (03-04) dan buka puasa (17-18) |
| Pembayaran | Failure rate **PayLater 5,7%**, lebih dari 2x lipat Saldo (2,43%) |
| Retensi | Retensi bulan ke-3 pengguna **promo hanya 53,8%** vs organik 77,9% dan referral 82,1%, dengan biaya cashback 3x lipat |
| Pelanggan | 23,8% pengguna (*Champions*) menghasilkan **47,5% GMV**; segmen *Berisiko Hilang* memegang 20% GMV |
| Risiko | 20 kasus transaksi besar beruntun di dini hari (total Rp371,9 juta), 17 di antaranya diawali percobaan gagal |

<p float="left">
  <img src="images/tren_bulanan.png" width="49%">
  <img src="images/channel.png" width="49%">
</p>
<p float="left">
  <img src="images/cohort.png" width="49%">
  <img src="images/rfm.png" width="49%">
</p>

## Rekomendasi

1. **Alihkan sebagian anggaran promo akuisisi ke program referral**: retensi lebih tinggi, GMV per user lebih besar, biaya cashback jauh lebih kecil.
2. **Kampanye win-back** untuk segmen *Berisiko Hilang* dengan voucher sesuai kategori favorit masing-masing user.
3. **Program loyalitas** untuk *Champions* daripada diskon massal.
4. **Investigasi kegagalan PayLater** bersama partner dan tampilkan opsi pembayaran alternatif saat transaksi gagal.
5. Pusatkan kampanye di **periode gajian**, dan geser promo F&B ke **jam sahur & buka puasa** selama Ramadan.
6. **Verifikasi tambahan** untuk transaksi ≥ Rp1 juta pada pukul 00.00-04.59.

Analisis lengkap ada di [`notebooks/analysis.ipynb`](notebooks/analysis.ipynb).

## Model prediksi churn

Lanjutan dari temuan retensi: model untuk menandai user aktif yang kemungkinan **berhenti bertransaksi dalam 90 hari ke depan**,
supaya kampanye win-back bisa dijalankan sebelum user benar-benar hilang.

- **Data:** perilaku user s.d. 30 Sep 2025 sebagai fitur, aktivitas 1 Okt - 29 Des 2025 sebagai label (churn rate 23,1%)
- **Fitur:** recency, frekuensi, nilai transaksi, tren aktivitas 30 hari terakhir, porsi promo & PayLater, jumlah gagal, channel akuisisi, dll.
- **Model:** Logistic Regression, Random Forest, dan Gradient Boosting dibandingkan dengan 5-fold cross validation. Random Forest terpilih.

| Metrik (data test) | Nilai |
|---|---|
| ROC-AUC | 0,914 |
| Recall churn (threshold 0,5) | 79,7% |
| Precision churn (threshold 0,5) | 92,6% |

**Hasilnya:** faktor terkuat adalah lama tidak bertransaksi, jumlah transaksi 30 hari terakhir, dan channel akuisisi.
Per 31 Des 2025, **301 user (18,2%) berisiko tinggi churn**, dan user berisiko sedang-tinggi menyumbang sekitar
**Rp387 juta GMV per bulan**. 63% user dari promo masuk kategori berisiko.

<p float="left">
  <img src="images/churn_evaluasi.png" width="100%">
</p>
<p float="left">
  <img src="images/churn_importance.png" width="49%">
  <img src="images/churn_risiko_channel.png" width="49%">
</p>

Detailnya di [`notebooks/churn_model.ipynb`](notebooks/churn_model.ipynb).

Hasil scoring juga tersedia di dashboard, di tab **Risiko Churn**: sebaran risiko, komposisi per channel, dan
daftar user prioritas win-back yang bisa diunduh sebagai CSV untuk tim CRM.

![Tab risiko churn](images/dashboard_churn.png)

## Rencana A/B test kampanye win-back

Supaya efek kampanye bisa dibuktikan (bukan diasumsikan), disusun rencana eksperimen di
[`docs/ab_test_winback.md`](docs/ab_test_winback.md): hipotesis, desain randomisasi, metrik utama & guardrail,
perhitungan jumlah sampel, cara analisis, dan kriteria keputusan.

Temuan pentingnya: tanpa kampanye hanya **9,1%** user berisiko tinggi yang bertransaksi lagi dalam 30 hari.
Untuk mendeteksi kenaikan 10 poin dibutuhkan **378 user**, sedangkan yang tersedia saat ini baru 301. Karena itu
peserta dikumpulkan bertahap dari scoring mingguan. Angka-angkanya bisa dihitung ulang dengan
`python scripts/ab_test_plan.py`.

## Struktur project

```
├── data/raw/              # CSV mentah (users, merchants, transactions)
├── sql/
│   ├── schema.sql         # struktur tabel mentah
│   ├── cleaning.sql       # hapus duplikat, isi nilai kosong
│   └── analysis.sql       # 12 query analisis bisnis
├── scripts/
│   ├── generate_data.py   # pembuat dataset sintetis
│   ├── load_db.py         # import CSV ke SQLite + cleaning
│   └── ab_test_plan.py    # baseline & jumlah sampel A/B test
├── src/
│   ├── db.py              # helper koneksi & pemanggil query
│   ├── features.py        # feature engineering untuk model churn
│   └── churn.py           # pipeline model & scoring risiko churn
├── notebooks/
│   ├── analysis.ipynb     # analisis bisnis (EDA, cohort, RFM, fraud)
│   └── churn_model.ipynb  # model prediksi churn
├── dashboard/app.py       # dashboard Streamlit (ringkasan + risiko churn)
├── docs/ab_test_winback.md
└── images/                # grafik hasil analisis
```

## Cara menjalankan

```bash
pip install -r requirements.txt

python scripts/load_db.py            # buat database data/ewallet.db
streamlit run dashboard/app.py       # buka dashboard di http://localhost:8501
jupyter notebook notebooks/          # buka notebook analisis & model churn
```

Kalau mau membuat ulang dataset dari awal: `python scripts/generate_data.py` (hasilnya sama karena memakai seed tetap).

## Pengembangan selanjutnya

- Deploy dashboard ke Streamlit Community Cloud
- Retraining model churn terjadwal dengan beberapa periode cutoff
- Versi dashboard di Power BI

---

Malika Larasati · [LinkedIn](https://linkedin.com/in/malikalarasati) · malikaldr18@gmail.com
