-- Schema tabel mentah (hasil import CSV)

DROP TABLE IF EXISTS raw_users;
CREATE TABLE raw_users (
    user_id              TEXT,
    signup_date          TEXT,
    city                 TEXT,
    age_group            TEXT,
    acquisition_channel  TEXT
);

DROP TABLE IF EXISTS raw_merchants;
CREATE TABLE raw_merchants (
    merchant_id    TEXT,
    merchant_name  TEXT,
    category       TEXT,
    city           TEXT
);

DROP TABLE IF EXISTS raw_transactions;
CREATE TABLE raw_transactions (
    trx_id          TEXT,
    user_id         TEXT,
    merchant_id     TEXT,
    trx_datetime    TEXT,
    category        TEXT,
    amount          INTEGER,
    payment_method  TEXT,
    status          TEXT,
    promo_used      INTEGER,
    cashback        INTEGER
);
