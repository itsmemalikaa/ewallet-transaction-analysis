-- Query analisis transaksi e-wallet 2025 (dialek SQLite)
-- Setiap query diberi penanda "-- name:" supaya bisa dipanggil dari notebook / dashboard.
-- GMV = total nominal transaksi berstatus Sukses.


-- name: q01_kpi
-- Ringkasan KPI setahun
SELECT
    COUNT(*)                                                    AS total_trx,
    SUM(status = 'Sukses')                                      AS trx_sukses,
    ROUND(100.0 * SUM(status = 'Sukses') / COUNT(*), 2)         AS success_rate_pct,
    SUM(CASE WHEN status = 'Sukses' THEN amount END)            AS gmv,
    ROUND(AVG(CASE WHEN status = 'Sukses' THEN amount END), 0)  AS aov,
    COUNT(DISTINCT user_id)                                     AS user_aktif,
    SUM(cashback)                                               AS total_cashback
FROM transactions;


-- name: q02_tren_bulanan
-- GMV, jumlah transaksi, MAU, dan AOV per bulan
SELECT
    trx_month,
    SUM(status = 'Sukses')                                      AS trx_sukses,
    SUM(CASE WHEN status = 'Sukses' THEN amount END)            AS gmv,
    COUNT(DISTINCT user_id)                                     AS mau,
    ROUND(AVG(CASE WHEN status = 'Sukses' THEN amount END), 0)  AS aov
FROM transactions
GROUP BY trx_month
ORDER BY trx_month;


-- name: q03_kategori
-- Kontribusi tiap kategori
SELECT
    category,
    COUNT(*)                                                    AS trx_sukses,
    SUM(amount)                                                 AS gmv,
    ROUND(100.0 * SUM(amount) / (SELECT SUM(amount) FROM transactions WHERE status = 'Sukses'), 1) AS share_gmv_pct,
    ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM transactions WHERE status = 'Sukses'), 1)       AS share_trx_pct,
    ROUND(AVG(amount), 0)                                       AS aov
FROM transactions
WHERE status = 'Sukses'
GROUP BY category
ORDER BY gmv DESC;


-- name: q04_efek_gajian
-- Rata-rata transaksi harian: periode gajian (tgl 25 - 2) vs hari biasa
WITH harian AS (
    SELECT
        trx_date,
        CASE WHEN CAST(STRFTIME('%d', trx_date) AS INTEGER) >= 25
               OR CAST(STRFTIME('%d', trx_date) AS INTEGER) <= 2
             THEN 'Periode gajian' ELSE 'Hari biasa' END        AS periode,
        COUNT(*)                                                AS trx,
        SUM(amount)                                             AS gmv
    FROM transactions
    WHERE status = 'Sukses'
      AND STRFTIME('%m-%d', trx_date) NOT IN ('11-11', '12-12')
    GROUP BY trx_date
)
SELECT
    periode,
    COUNT(*)                AS jumlah_hari,
    ROUND(AVG(trx), 0)      AS rata_trx_per_hari,
    ROUND(AVG(gmv), 0)      AS rata_gmv_per_hari
FROM harian
GROUP BY periode;


-- name: q05_jam_sibuk
-- Jam dengan transaksi terbanyak untuk tiap kategori
WITH per_jam AS (
    SELECT category, trx_hour, COUNT(*) AS trx,
           ROW_NUMBER() OVER (PARTITION BY category ORDER BY COUNT(*) DESC) AS rn
    FROM transactions
    WHERE status = 'Sukses'
    GROUP BY category, trx_hour
)
SELECT category, trx_hour AS jam_tersibuk, trx
FROM per_jam
WHERE rn = 1
ORDER BY trx DESC;


-- name: q06_gagal_per_metode
-- Tingkat kegagalan transaksi per metode pembayaran
SELECT
    payment_method,
    COUNT(*)                                            AS total_trx,
    SUM(status = 'Gagal')                               AS trx_gagal,
    ROUND(100.0 * SUM(status = 'Gagal') / COUNT(*), 2)  AS failure_rate_pct,
    SUM(CASE WHEN status = 'Gagal' THEN amount END)     AS nilai_gagal
FROM transactions
GROUP BY payment_method
ORDER BY failure_rate_pct DESC;


-- name: q07_cohort
-- Cohort retention: user dikelompokkan berdasarkan bulan transaksi pertama,
-- lalu dihitung berapa yang masih bertransaksi di bulan ke-n
WITH first_trx AS (
    SELECT user_id, MIN(trx_month) AS cohort
    FROM transactions
    GROUP BY user_id
),
aktivitas AS (
    SELECT DISTINCT t.user_id, f.cohort,
           (CAST(SUBSTR(t.trx_month, 1, 4) AS INTEGER) - CAST(SUBSTR(f.cohort, 1, 4) AS INTEGER)) * 12
         + (CAST(SUBSTR(t.trx_month, 6, 2) AS INTEGER) - CAST(SUBSTR(f.cohort, 6, 2) AS INTEGER)) AS bulan_ke
    FROM transactions t
    JOIN first_trx f ON f.user_id = t.user_id
)
SELECT
    cohort,
    bulan_ke,
    COUNT(DISTINCT user_id) AS user_aktif
FROM aktivitas
GROUP BY cohort, bulan_ke
ORDER BY cohort, bulan_ke;


-- name: q08_retensi_channel
-- Retensi bulan ke-3 berdasarkan channel akuisisi
-- (hanya user yang transaksi pertamanya paling lambat Sep 2025 supaya adil)
WITH first_trx AS (
    SELECT user_id, MIN(trx_month) AS cohort
    FROM transactions
    GROUP BY user_id
),
bulan_3 AS (
    SELECT DISTINCT t.user_id
    FROM transactions t
    JOIN first_trx f ON f.user_id = t.user_id
    WHERE t.trx_month = STRFTIME('%Y-%m', DATE(f.cohort || '-01', '+3 months'))
)
SELECT
    u.acquisition_channel,
    COUNT(*)                                          AS jumlah_user,
    COUNT(b.user_id)                                  AS masih_aktif_bulan_3,
    ROUND(100.0 * COUNT(b.user_id) / COUNT(*), 1)     AS retensi_pct
FROM first_trx f
JOIN users u ON u.user_id = f.user_id
LEFT JOIN bulan_3 b ON b.user_id = f.user_id
WHERE f.cohort <= '2025-09'
GROUP BY u.acquisition_channel
ORDER BY retensi_pct DESC;


-- name: q09_efektivitas_promo
-- Biaya cashback dibanding GMV yang dihasilkan, per channel akuisisi
SELECT
    u.acquisition_channel,
    COUNT(DISTINCT t.user_id)                                       AS jumlah_user,
    SUM(CASE WHEN t.status = 'Sukses' THEN t.amount END)            AS gmv,
    SUM(t.cashback)                                                 AS biaya_cashback,
    ROUND(100.0 * SUM(t.cashback) / SUM(CASE WHEN t.status = 'Sukses' THEN t.amount END), 2) AS cashback_per_gmv_pct,
    ROUND(1.0 * SUM(CASE WHEN t.status = 'Sukses' THEN t.amount END) / COUNT(DISTINCT t.user_id), 0) AS gmv_per_user
FROM transactions t
JOIN users u ON u.user_id = t.user_id
GROUP BY u.acquisition_channel
ORDER BY gmv_per_user DESC;


-- name: q10_top_merchant
-- 10 merchant dengan GMV tertinggi
SELECT
    m.merchant_name,
    m.category,
    COUNT(*)          AS trx_sukses,
    SUM(t.amount)     AS gmv
FROM transactions t
JOIN merchants m ON m.merchant_id = t.merchant_id
WHERE t.status = 'Sukses'
GROUP BY m.merchant_id, m.merchant_name, m.category
ORDER BY gmv DESC
LIMIT 10;


-- name: q11_kota
-- Performa per kota
SELECT
    u.city,
    COUNT(DISTINCT t.user_id)                                       AS user_aktif,
    SUM(CASE WHEN t.status = 'Sukses' THEN t.amount END)            AS gmv,
    ROUND(1.0 * SUM(CASE WHEN t.status = 'Sukses' THEN t.amount END) / COUNT(DISTINCT t.user_id), 0) AS gmv_per_user
FROM transactions t
JOIN users u ON u.user_id = t.user_id
GROUP BY u.city
ORDER BY gmv DESC;


-- name: q12_transaksi_mencurigakan
-- Indikasi fraud: >= 3 transaksi bernilai >= Rp1 juta antara jam 00.00-04.59
-- di hari yang sama oleh user yang sama
SELECT
    t.user_id,
    t.trx_date,
    COUNT(*)                         AS jumlah_trx,
    SUM(t.amount)                    AS total_nominal,
    SUM(t.status = 'Gagal')          AS trx_gagal,
    MIN(TIME(t.trx_datetime))        AS jam_pertama,
    MAX(TIME(t.trx_datetime))        AS jam_terakhir
FROM transactions t
WHERE t.amount >= 1000000
  AND t.trx_hour BETWEEN 0 AND 4
GROUP BY t.user_id, t.trx_date
HAVING COUNT(*) >= 3
ORDER BY total_nominal DESC;
