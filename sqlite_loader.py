from pathlib import Path

from auction_collector import LIVE_JSON, import_json_file
from live_court_collector import save_rows_to_db


def load_live_data():
    if not LIVE_JSON.exists():
        raise FileNotFoundError(f'실제 수집 데이터 파일이 없습니다: {LIVE_JSON}')
    rows = import_json_file(LIVE_JSON)
    save_rows_to_db(rows)
    print(f'SQLite 적재 완료: 총 {len(rows)}건')


if __name__ == '__main__':
    load_live_data()
