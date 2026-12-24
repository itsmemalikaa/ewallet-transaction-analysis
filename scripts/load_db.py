"""
Load CSV mentah ke database SQLite (data/ewallet.db) sesuai schema di sql/schema.sql.

Jalankan:  python scripts/load_db.py
"""

import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
DB_PATH = ROOT / "data" / "ewallet.db"


def main():
    if DB_PATH.exists():
        DB_PATH.unlink()

    con = sqlite3.connect(DB_PATH)
    con.executescript((ROOT / "sql" / "schema.sql").read_text(encoding="utf-8"))

    for table in ["users", "merchants", "transactions"]:
        df = pd.read_csv(RAW / f"{table}.csv")
        df.to_sql(f"raw_{table}", con, if_exists="append", index=False)
        print(f"raw_{table:<13} {len(df):>7,} baris")

    # tabel bersih: buang duplikat transaksi, isi kota yang kosong
    con.executescript((ROOT / "sql" / "cleaning.sql").read_text(encoding="utf-8"))
    n = con.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
    print(f"transactions (bersih) {n:>7,} baris")

    con.close()
    print(f"\nDatabase tersimpan di {DB_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
