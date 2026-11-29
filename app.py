import http.client
import json
import re
import shutil
import socket
import sqlite3
import subprocess
import threading
import time
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from db_setup import init_db
from live_court_collector import CURST_API_URL, SPEC_DETAIL_API_URL, collect_live_results

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / 'data' / 'auction.db'
HTML_FILE_PATH = BASE_DIR / 'auction_datatable.html'
INDEX_HTML_PATH = BASE_DIR / 'index.html'
LOG_FILE_PATH = BASE_DIR / 'data' / 'crawl_schedule.log'
MOBILE_URL_FILE_PATH = BASE_DIR / 'data' / 'mobile_access_url.txt'
SERVER_PORT = 5000

# 서버 기동/리로드 시 기존 DB+JSON 캐시 데이터로 대시보드 HTML(auction_datatable.html & index.html)을 최신 템플릿으로 즉시 동기화
try:
    collect_live_results(use_cached_if_available=True, trigger_source='서버기동 캐시동기화')
except Exception:
    if HTML_FILE_PATH.exists():
        try:
            shutil.copyfile(HTML_FILE_PATH, INDEX_HTML_PATH)
        except Exception:
            pass

# 매일 새벽 자동 크롤링 시각 (04:00)
DAILY_CRAWL_HOUR = 4
DAILY_CRAWL_MINUTE = 0
_CRAWL_LOCK = threading.Lock()
_SCHEDULER_STARTED = False
_TUNNEL_STARTED = False
_PUBLIC_TUNNEL_URL = ''

init_db()


def get_local_lan_ip() -> str:
    """동일 Wi-Fi(공유기) 내 스마트폰에서 접속할 수 있는 PC의 내부 LAN IP를 반환합니다."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(0.5)
        s.connect(('8.8.8.8', 80))
        ip = s.getsockname()[0]
        s.close()
        if ip and not ip.startswith('127.'):
            return ip
    except Exception:
        pass
    try:
        hostname = socket.gethostname()
        for info in socket.getaddrinfo(hostname, None, socket.AF_INET):
            ip = info[4][0]
            if ip and not ip.startswith('127.') and not ip.startswith('169.254.'):
                return ip
    except Exception:
        pass
    return '127.0.0.1'


def _public_tunnel_worker(port: int = SERVER_PORT):
    """
    별도 설치 없이 Windows 기본 내장 OpenSSH(localhost.run) 또는 cloudflared를 사용해
    모바일(LTE/5G/외부망)에서 바로 접속 가능한 공개 HTTPS 링크를 자동 생성·유지합니다.
    """
    global _PUBLIC_TUNNEL_URL
    url_pattern = re.compile(r'https://[a-zA-Z0-9.-]+\.(?:lhr\.life|trycloudflare\.com|loca\.lt)')

    while True:
        cmd = None
        if shutil.which('cloudflared'):
            cmd = ['cloudflared', 'tunnel', '--url', f'http://127.0.0.1:{port}', '--no-autoupdate']
        elif shutil.which('ssh'):
            cmd = [
                'ssh',
                '-T',
                '-o', 'StrictHostKeyChecking=no',
                '-o', 'UserKnownHostsFile=NUL',
                '-o', 'ServerAliveInterval=30',
                '-o', 'ExitOnForwardFailure=yes',
                '-R', f'80:127.0.0.1:{port}',
                'nokey@localhost.run',
            ]

        if not cmd:
            return

        try:
            creation_flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
            proc = subprocess.Popen(
                cmd,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding='utf-8',
                errors='ignore',
                creationflags=creation_flags,
            )
            if proc.stdout:
                for line in proc.stdout:
                    m = url_pattern.search(line)
                    if m:
                        found_url = m.group(0).strip()
                        if 'admin.localhost.run' in found_url or 'localhost.run/docs' in found_url:
                            continue
                        if found_url != _PUBLIC_TUNNEL_URL:
                            _PUBLIC_TUNNEL_URL = found_url
                            lan_url = f"http://{get_local_lan_ip()}:{port}"
                            MOBILE_URL_FILE_PATH.parent.mkdir(parents=True, exist_ok=True)
                            MOBILE_URL_FILE_PATH.write_text(
                                f"외부 모바일 접속 링크 (LTE/5G): {_PUBLIC_TUNNEL_URL}\n"
                                f"동일 Wi-Fi 모바일 접속 링크: {lan_url}\n"
                                f"갱신시각: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n",
                                encoding='utf-8',
                            )
                            write_schedule_log(
                                f"📱 모바일 외부 접속 링크 생성됨: {_PUBLIC_TUNNEL_URL} (동일 Wi-Fi: {lan_url})"
                            )
            proc.wait()
        except Exception:
            pass
        time.sleep(10)


def start_public_tunnel(port: int = SERVER_PORT):
    global _TUNNEL_STARTED
    if _TUNNEL_STARTED:
        return
    _TUNNEL_STARTED = True
    t = threading.Thread(target=_public_tunnel_worker, args=(port,), daemon=True)
    t.start()


def get_access_info() -> dict:
    lan_ip = get_local_lan_ip()
    lan_url = f"http://{lan_ip}:{SERVER_PORT}"
    pub_url = _PUBLIC_TUNNEL_URL
    if not pub_url and MOBILE_URL_FILE_PATH.exists():
        try:
            txt = MOBILE_URL_FILE_PATH.read_text(encoding='utf-8')
            m = re.search(r'https://[a-zA-Z0-9.-]+\.(?:lhr\.life|trycloudflare\.com|loca\.lt)', txt)
            if m:
                pub_url = m.group(0)
        except Exception:
            pass
    return {
        'lan_ip': lan_ip,
        'lan_url': lan_url,
        'public_url': pub_url,
        'local_url': f"http://127.0.0.1:{SERVER_PORT}",
        'port': SERVER_PORT,
    }


def write_schedule_log(message: str):
    LOG_FILE_PATH.parent.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    line = f"[{ts}] {message}\n"
    print(line.strip())
    with LOG_FILE_PATH.open('a', encoding='utf-8') as f:
        f.write(line)


def get_last_crawl_date() -> str:
    """DB에 기록된 가장 최근 크롤링 일자(YYYY-MM-DD)를 반환합니다."""
    if not DB_PATH.exists():
        return ''
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        # 1) crawl_history 테이블 확인
        try:
            row = conn.execute(
                "SELECT substr(collected_at, 1, 10) AS d FROM crawl_history ORDER BY id DESC LIMIT 1"
            ).fetchone()
            if row and row['d']:
                conn.close()
                return str(row['d'])
        except Exception:
            pass
        # 2) auction_records.collected_at 확인
        row2 = conn.execute(
            "SELECT substr(MAX(collected_at), 1, 10) AS d FROM auction_records"
        ).fetchone()
        conn.close()
        if row2 and row2['d']:
            return str(row2['d'])
    except Exception:
        pass
    return ''


def daily_4am_crawler_loop():
    write_schedule_log(
        f"자동 크롤링 스케줄러 시작됨 (매일 새벽 {DAILY_CRAWL_HOUR:02d}:{DAILY_CRAWL_MINUTE:02d} 1회 실행 + 당일 미실행 시 자동 보충)"
    )
    last_logged_target = ''
    while True:
        now = datetime.now()
        today_str = now.strftime('%Y-%m-%d')
        today_target = now.replace(hour=DAILY_CRAWL_HOUR, minute=DAILY_CRAWL_MINUTE, second=0, microsecond=0)
        last_crawl_date = get_last_crawl_date()

        # 오늘 04:00이 지났는데 오늘 크롤링된 기록이 없다면 즉시 크롤링 실행 (절전모드 해제 또는 04시 이후 서버 기동 대응)
        if now >= today_target and last_crawl_date < today_str:
            if not _CRAWL_LOCK.acquire(blocking=False):
                time.sleep(10)
                continue
            is_exact_time = abs((now - today_target).total_seconds()) < 180
            trigger_label = "새벽 04:00 정기 스케줄" if is_exact_time else "새벽 04:00 스케줄 (당일 미실행 자동 보충)"
            try:
                write_schedule_log(f"[{trigger_label}] 법원경매 크롤링 시작 (마지막 수집일: {last_crawl_date or '없음'})...")
                _, summary = collect_live_results(use_cached_if_available=False, trigger_source=trigger_label)
                sc = summary.get('status_counts') or {}
                write_schedule_log(
                    f"[{trigger_label}] 완료: 총 누적 {summary.get('deduplicated_total_count')}건 "
                    f"(입찰예정 {sc.get('입찰예정', 0)}건, 매각 {sc.get('매각', 0)}건, 유찰 {sc.get('유찰', 0)}건, "
                    f"명세서신규 {summary.get('spec_fetched_count', 0)}건)"
                )
            except Exception as e:
                write_schedule_log(f"[{trigger_label}] 오류 발생: {e}")
            finally:
                _CRAWL_LOCK.release()
            time.sleep(10)
            continue

        next_target = today_target if now < today_target else (today_target + timedelta(days=1))
        target_str = next_target.strftime('%Y-%m-%d %H:%M:%S')
        if target_str != last_logged_target:
            wait_seconds = (next_target - now).total_seconds()
            write_schedule_log(
                f"다음 자동 크롤링 예정 시각: {target_str} "
                f"({int(wait_seconds // 3600)}시간 {int((wait_seconds % 3600) // 60)}분 후, 최근 수집일: {last_crawl_date or '없음'})"
            )
            last_logged_target = target_str

        # 긴 단일 sleep 대신 30초 간격으로 깨어나 절전모드 복귀 시에도 즉시 시각을 비교하도록 처리
        time.sleep(30)


def start_background_scheduler():
    global _SCHEDULER_STARTED
    if _SCHEDULER_STARTED:
        return
    _SCHEDULER_STARTED = True
    t = threading.Thread(target=daily_4am_crawler_loop, daemon=True)
    t.start()


def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def query_options() -> dict:
    conn = get_connection()
    regions = conn.execute('SELECT DISTINCT region FROM auction_records ORDER BY region').fetchall()
    purposes = conn.execute('SELECT DISTINCT purpose FROM auction_records ORDER BY purpose').fetchall()
    conn.close()
    return {
        'regions': [r['region'] for r in regions if r['region']],
        'purposes': [p['purpose'] for p in purposes if p['purpose']],
    }


def query_rows(region: str = '', purpose: str = '', result: str = '') -> list[dict]:
    query = 'SELECT * FROM auction_records WHERE 1=1'
    params = []

    if region:
        query += ' AND region = ?'
        params.append(region)
    if purpose:
        query += ' AND purpose LIKE ?'
        params.append(f'%{purpose}%')
    if result:
        query += ' AND result_status LIKE ?'
        params.append(f'{result}%')

    query += ' ORDER BY sale_date DESC, case_no DESC LIMIT 1000'
    conn = get_connection()
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def query_crawl_history() -> list[dict]:
    conn = get_connection()
    try:
        rows = conn.execute('SELECT * FROM crawl_history ORDER BY id DESC LIMIT 100').fetchall()
        return [dict(r) for r in rows]
    except Exception:
        return []
    finally:
        conn.close()


COURT_NAME_TO_CODE = {
    '의정부지방법원': 'B000214',
    '고양지원': 'B000215',
    '남양주지원': 'B000216',
    '인천지방법원': 'B000240',
    '부천지원': 'B000241',
    '수원지방법원': 'B000250',
    '성남지원': 'B000251',
    '여주지원': 'B000252',
    '평택지원': 'B000253',
    '안산지원': 'B000254',
    '안양지원': 'B000255',
    '청주지방법원': 'B000270',
    '충주지원': 'B000271',
    '제천지원': 'B000272',
    '영동지원': 'B000273',
    '대전지방법원': 'B000280',
    '홍성지원': 'B000281',
    '공주지원': 'B000282',
    '논산지원': 'B000283',
    '서산지원': 'B000284',
    '천안지원': 'B000285',
}


def resolve_court_params(doc_id: str = '', case_no: str = '', item_no: str = '1', court_name: str = '') -> tuple[str, str, str]:
    did = str(doc_id or '').strip()
    seq = str(item_no or '1').strip() or '1'
    if len(did) >= 21 and did.startswith('B') and did[7:21].isdigit():
        return did[:7], did[7:21], seq

    cort_cd = ''
    if did.startswith('B') and len(did) >= 7:
        cort_cd = did[:7]
    elif court_name in COURT_NAME_TO_CODE:
        cort_cd = COURT_NAME_TO_CODE[court_name]

    cs_no = ''
    m = re.match(r'^(\d{4})타경(\d+)$', str(case_no or '').strip())
    if m:
        cs_no = f"{m.group(1)}0130{int(m.group(2)):06d}"
    return cort_cd, cs_no, seq


def fetch_live_case_detail(doc_id: str = '', case_no: str = '', item_no: str = '1', court_name: str = '') -> dict:
    """대법원 법원경매 서버에서 실시간으로 사건상세·기일내역·매각물건명세서·현황조사서·감정평가요항을 조회합니다."""
    db_row = None
    if case_no:
        try:
            conn_db = get_connection()
            r = conn_db.execute('SELECT * FROM auction_records WHERE case_no = ? LIMIT 1', (case_no,)).fetchone()
            conn_db.close()
            if r:
                db_row = dict(r)
                if not doc_id:
                    doc_id = str(db_row.get('doc_id') or '')
                if not item_no or item_no == '1':
                    item_no = str(db_row.get('item_no') or '1')
                if not court_name:
                    court_name = str(db_row.get('court_name') or '')
        except Exception:
            pass

    cort_cd, cs_no, seq = resolve_court_params(doc_id=doc_id, case_no=case_no, item_no=item_no, court_name=court_name)
    if not cort_cd or not cs_no:
        return {'ok': False, 'error': '사건 식별코드(법원코드/사건번호)를 확인할 수 없습니다.', 'db_row': db_row}

    ua = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36'
    dtl_res: dict = {}
    curst_res: dict = {}

    try:
        conn = http.client.HTTPSConnection('www.courtauction.go.kr', timeout=15)
        conn.request('GET', '/pgj/index.on', headers={'User-Agent': ua, 'Connection': 'keep-alive'})
        resp0 = conn.getresponse()
        resp0.read()
        cookies = [v.split(';', 1)[0] for k, v in resp0.getheaders() if k.lower() == 'set-cookie']
        base_headers = {
            'User-Agent': ua,
            'Accept': 'application/json',
            'Content-Type': 'application/json;charset=UTF-8',
            'Origin': 'https://www.courtauction.go.kr',
            'X-Requested-With': 'XMLHttpRequest',
            'Connection': 'keep-alive',
            'Cookie': '; '.join(cookies),
        }

        b1 = json.dumps({
            'dma_srchGdsDtlSrch': {
                'csNo': cs_no,
                'cortOfcCd': cort_cd,
                'dspslGdsSeq': seq,
                'pgmId': 'PGJ151F01',
                'srchInfo': '',
            }
        }).encode('utf-8')
        conn.request(
            'POST',
            SPEC_DETAIL_API_URL,
            body=b1,
            headers={
                **base_headers,
                'Referer': 'https://www.courtauction.go.kr/pgj/index.on?w2xPath=/pgj/ui/pgj100/PGJ15BM01.xml',
                'submissionid': 'mf_wfm_mainFrame_sbm_selectGdsDtlSrchDtlInfo',
            },
        )
        resp1 = conn.getresponse()
        raw1 = resp1.read()
        if resp1.status == 200:
            dtl_res = json.loads(raw1.decode('utf-8')).get('data', {}).get('dma_result') or {}

        b2 = json.dumps({
            'dma_srchCurstExmn': {
                'cortOfcCd': cort_cd,
                'csNo': cs_no,
                'auctnInfOriginDvsCd': '2',
                'ordTsCnt': '',
            }
        }).encode('utf-8')
        conn.request(
            'POST',
            CURST_API_URL,
            body=b2,
            headers={
                **base_headers,
                'Referer': 'https://www.courtauction.go.kr/pgj/index.on?w2xPath=/pgj/ui/pgj100/PGJ15BP01.xml',
                'submissionid': 'mf_wfm_mainFrame_sbm_selectCurstExmn',
            },
        )
        resp2 = conn.getresponse()
        raw2 = resp2.read()
        if resp2.status == 200:
            curst_res = json.loads(raw2.decode('utf-8')).get('data') or {}

        conn.close()
    except Exception as e:
        return {
            'ok': False,
            'error': f'대법원 서버 상세조회 연결 실패: {e}',
            'cortOfcCd': cort_cd,
            'csNo': cs_no,
            'dspslGdsSeq': seq,
            'db_row': db_row,
        }

    return {
        'ok': True,
        'cortOfcCd': cort_cd,
        'csNo': cs_no,
        'dspslGdsSeq': seq,
        'csBaseInfo': dtl_res.get('csBaseInfo') or {},
        'dstrtDemnInfo': dtl_res.get('dstrtDemnInfo') or [],
        'dspslGdsDxdyInfo': dtl_res.get('dspslGdsDxdyInfo') or {},
        'gdsDspslDxdyLst': dtl_res.get('gdsDspslDxdyLst') or [],
        'gdsDspslObjctLst': dtl_res.get('gdsDspslObjctLst') or [],
        'bldSdtrDtlLstAll': dtl_res.get('bldSdtrDtlLstAll') or [],
        'aeeWevlMnpntLst': dtl_res.get('aeeWevlMnpntLst') or [],
        'curstRletLst': curst_res.get('dlt_ordTsRlet') or [],
        'curstLserLst': curst_res.get('dlt_ordTsLserLtn') or [],
        'db_row': db_row,
    }


try:
    from flask import Flask, jsonify, request, send_file

    app = Flask(__name__)

    @app.after_request
    def add_cors_headers(response):
        response.headers['Access-Control-Allow-Origin'] = '*'
        response.headers['Access-Control-Allow-Methods'] = 'GET, OPTIONS'
        response.headers['Access-Control-Allow-Headers'] = 'Content-Type'
        return response

    @app.get('/')
    def index():
        if HTML_FILE_PATH.exists():
            return send_file(HTML_FILE_PATH)
        return "auction_datatable.html 파일이 없습니다. live_court_collector.py를 먼저 실행해 주세요.", 404

    @app.get('/api/options')
    def api_options():
        return jsonify(query_options())

    @app.get('/api/rows')
    def api_rows():
        return jsonify(
            query_rows(
                region=request.args.get('region', ''),
                purpose=request.args.get('purpose', ''),
                result=request.args.get('result', ''),
            )
        )

    @app.get('/api/history')
    def api_history():
        return jsonify(query_crawl_history())

    @app.get('/api/case-detail')
    def api_case_detail():
        return jsonify(
            fetch_live_case_detail(
                doc_id=request.args.get('doc_id', ''),
                case_no=request.args.get('case_no', ''),
                item_no=request.args.get('item_no', '1'),
                court_name=request.args.get('court_name', ''),
            )
        )

    @app.get('/api/access-info')
    def api_access_info():
        return jsonify(get_access_info())

    HAS_FLASK = True
except ModuleNotFoundError:
    HAS_FLASK = False


class FallbackAuctionHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == '/':
            if HTML_FILE_PATH.exists():
                body = HTML_FILE_PATH.read_bytes()
                self.send_response(200)
                self.send_header('Content-Type', 'text/html; charset=utf-8')
                self.end_headers()
                self.wfile.write(body)
            else:
                self.send_response(404)
                self.send_header('Content-Type', 'text/plain; charset=utf-8')
                self.end_headers()
                self.wfile.write('auction_datatable.html 파일이 없습니다.'.encode('utf-8'))
        elif parsed.path == '/api/options':
            body = json.dumps(query_options(), ensure_ascii=False).encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(body)
        elif parsed.path == '/api/rows':
            qs = parse_qs(parsed.query)
            rows = query_rows(
                region=qs.get('region', [''])[0],
                purpose=qs.get('purpose', [''])[0],
                result=qs.get('result', [''])[0],
            )
            body = json.dumps(rows, ensure_ascii=False).encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(body)
        elif parsed.path == '/api/history':
            body = json.dumps(query_crawl_history(), ensure_ascii=False).encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(body)
        elif parsed.path == '/api/case-detail':
            qs = parse_qs(parsed.query)
            detail = fetch_live_case_detail(
                doc_id=qs.get('doc_id', [''])[0],
                case_no=qs.get('case_no', [''])[0],
                item_no=qs.get('item_no', ['1'])[0],
                court_name=qs.get('court_name', [''])[0],
            )
            body = json.dumps(detail, ensure_ascii=False).encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(body)
        elif parsed.path == '/api/access-info':
            body = json.dumps(get_access_info(), ensure_ascii=False).encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(404)
            self.end_headers()


if __name__ == '__main__':
    import os

    lan_ip = get_local_lan_ip()
    print(f"============================================================")
    print(f" [로컬 PC 접속]       http://127.0.0.1:{SERVER_PORT}")
    print(f" [동일 Wi-Fi 모바일]  http://{lan_ip}:{SERVER_PORT}")
    print(f" [외부 모바일 터널]   자동 생성 중... (data/mobile_access_url.txt 및 웹 상단 '📱 모바일 접속 링크' 버튼 확인)")
    print(f"============================================================")

    if HAS_FLASK:
        # Flask 디버그 리로더 사용 시 워커 프로세스에서만 스케줄러 및 터널이 1개 실행되도록 처리
        if os.environ.get('WERKZEUG_RUN_MAIN') == 'true' or not app.debug:
            start_background_scheduler()
            start_public_tunnel(SERVER_PORT)
        app.run(host='0.0.0.0', debug=True, port=SERVER_PORT)
    else:
        start_background_scheduler()
        start_public_tunnel(SERVER_PORT)
        print(f'Flask가 없는 파이썬 환경이므로 내장 웹서버로 실행합니다: http://0.0.0.0:{SERVER_PORT}')
        HTTPServer(('0.0.0.0', SERVER_PORT), FallbackAuctionHandler).serve_forever()
