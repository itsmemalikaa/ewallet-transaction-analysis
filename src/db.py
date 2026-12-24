import re
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "ewallet.db"
SQL_FILE = ROOT / "sql" / "analysis.sql"


def load_queries(path=SQL_FILE):
    """Baca file .sql dan pecah per query berdasarkan penanda '-- name: xxx'."""
    text = Path(path).read_text(encoding="utf-8")
    parts = re.split(r"^-- name:\s*(\w+)\s*$", text, flags=re.M)
    return {name: body.strip() for name, body in zip(parts[1::2], parts[2::2])}


def get_connection():
    if not DB_PATH.exists():
        raise FileNotFoundError("Database belum ada. Jalankan dulu: python scripts/load_db.py")
    return sqlite3.connect(DB_PATH)


def run(name, con=None):
    queries = load_queries()
    own = con is None
    con = con or get_connection()
    try:
        return pd.read_sql_query(queries[name], con)
    finally:
        if own:
            con.close()
