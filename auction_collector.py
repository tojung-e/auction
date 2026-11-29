import csv
import hashlib
import json
from pathlib import Path

RAW_DIR = Path(__file__).resolve().parent / 'data' / 'raw'
LIVE_CSV = RAW_DIR / 'court_live_results.csv'
LIVE_JSON = RAW_DIR / 'court_live_results.json'


def generate_hash(file_path: Path) -> str:
    h = hashlib.sha256()
    with file_path.open('rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()


def import_json_file(path: Path = LIVE_JSON) -> list[dict]:
    with path.open('r', encoding='utf-8') as f:
        return json.load(f)


def import_csv_file(path: Path = LIVE_CSV) -> list[dict]:
    with path.open('r', encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


if __name__ == '__main__':
    if LIVE_JSON.exists():
        rows = import_json_file(LIVE_JSON)
        print('실제 수집 JSON 건수:', len(rows))
        print('파일 해시:', generate_hash(LIVE_JSON))
    else:
        print('수집된 파일이 없습니다. live_court_collector.py를 먼저 실행해 주세요.')
