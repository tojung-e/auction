import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / 'data' / 'auction.db'

SCHEMA = """
CREATE TABLE IF NOT EXISTS auction_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_id TEXT,
    case_no TEXT UNIQUE,
    case_year TEXT,
    sale_year TEXT,
    item_no TEXT,
    court_name TEXT,
    purpose TEXT,
    region TEXT,
    sigungu TEXT,
    address TEXT,
    detail TEXT,
    note TEXT,
    appraisal_price INTEGER,
    minimum_price INTEGER,
    min_rate REAL,
    sale_date TEXT,
    result_status TEXT,
    winning_price INTEGER,
    sale_rate REAL,
    fail_count INTEGER,
    spec_wrt_date TEXT,
    spec_senior_date TEXT,
    spec_end_div_date TEXT,
    spec_opposing_power TEXT,
    spec_tenant_summary TEXT,
    spec_rights_note TEXT,
    lat REAL,
    lng REAL,
    source_file TEXT,
    source_url TEXT,
    collected_at TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_case_no ON auction_records(case_no);
CREATE INDEX IF NOT EXISTS idx_region ON auction_records(region);
CREATE INDEX IF NOT EXISTS idx_sigungu ON auction_records(sigungu);
CREATE INDEX IF NOT EXISTS idx_case_year ON auction_records(case_year);
CREATE INDEX IF NOT EXISTS idx_sale_year ON auction_records(sale_year);
CREATE INDEX IF NOT EXISTS idx_purpose ON auction_records(purpose);
CREATE INDEX IF NOT EXISTS idx_sale_date ON auction_records(sale_date);
"""

SPEC_COLUMNS = [
    ("spec_wrt_date", "TEXT"),
    ("spec_senior_date", "TEXT"),
    ("spec_end_div_date", "TEXT"),
    ("spec_opposing_power", "TEXT"),
    ("spec_tenant_summary", "TEXT"),
    ("spec_rights_note", "TEXT"),
]


def init_db(reset: bool = False):
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    if reset:
        conn.execute("DROP TABLE IF EXISTS auction_records")
    conn.executescript(SCHEMA)
    existing_cols = {
        row[1] for row in conn.execute("PRAGMA table_info(auction_records)").fetchall()
    }
    for col_name, col_type in SPEC_COLUMNS:
        if col_name not in existing_cols:
            conn.execute(f"ALTER TABLE auction_records ADD COLUMN {col_name} {col_type}")
    conn.commit()
    conn.close()
    print(f'DB initialized: {DB_PATH}')


if __name__ == '__main__':
    init_db()
