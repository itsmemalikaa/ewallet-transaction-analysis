-- Data cleaning: bikin tabel final dari tabel raw_*

-- 1. users: kota kosong diisi 'Tidak Diketahui'
DROP TABLE IF EXISTS users;
CREATE TABLE users AS
SELECT
    user_id,
    DATE(signup_date)                        AS signup_date,
    COALESCE(NULLIF(TRIM(city), ''), 'Tidak Diketahui') AS city,
    age_group,
    acquisition_channel
FROM raw_users;

-- 2. merchants: tidak ada masalah, langsung dipakai
DROP TABLE IF EXISTS merchants;
CREATE TABLE merchants AS
SELECT * FROM raw_merchants;

-- 3. transactions: ada baris duplikat (trx_id sama persis), ambil satu saja
DROP TABLE IF EXISTS transactions;
CREATE TABLE transactions AS
SELECT DISTINCT
    trx_id,
    user_id,
    merchant_id,
    trx_datetime,
    DATE(trx_datetime)                       AS trx_date,
    STRFTIME('%Y-%m', trx_datetime)          AS trx_month,
    CAST(STRFTIME('%H', trx_datetime) AS INTEGER) AS trx_hour,
    category,
    amount,
    payment_method,
    status,
    promo_used,
    cashback
FROM raw_transactions;

CREATE INDEX idx_trx_user   ON transactions(user_id);
CREATE INDEX idx_trx_month  ON transactions(trx_month);
CREATE INDEX idx_trx_status ON transactions(status);
