from __future__ import annotations

import concurrent.futures
import csv
import http.client
import http.cookiejar
import json
import math
import re
import sqlite3
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

from db_setup import init_db

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / 'data'
RAW_DIR = DATA_DIR / 'raw'
RAW_JSON_PATH = RAW_DIR / 'court_live_results.json'
RAW_CSV_PATH = RAW_DIR / 'court_live_results.csv'
PROVINCES_GEO_PATH = DATA_DIR / 'provinces_geo.json'
HTML_OUTPUT_PATH = BASE_DIR / 'auction_datatable.html'
INDEX_HTML_PATH = BASE_DIR / 'index.html'
DB_PATH = DATA_DIR / 'auction.db'

INDEX_URL = 'https://www.courtauction.go.kr/pgj/index.on'
PAGE_URL = 'https://www.courtauction.go.kr/pgj/index.on?w2xPath=/pgj/ui/pgj100/PGJ158M00.xml'
API_URL = 'https://www.courtauction.go.kr/pgj/pgjsearch/selectDspslSchdRsltSrch.on'
DETAIL_PAGE_URL = 'https://www.courtauction.go.kr/pgj/index.on?w2xPath=/pgj/ui/pgj100/PGJ151F00.xml'
DETAIL_API_URL = 'https://www.courtauction.go.kr/pgj/pgjsearch/searchControllerMain.on'
SPEC_DETAIL_API_URL = '/pgj/pgj15B/selectAuctnCsSrchRslt.on'
CURST_API_URL = '/pgj/pgj15B/selectCurstExmndc.on'
PROVINCES_GEO_URL = 'https://raw.githubusercontent.com/southkorea/southkorea-maps/master/kostat/2018/json/skorea-provinces-2018-geo.json'

TARGET_REGIONS = [
    ('41', '경기도'),
    ('43', '충청북도'),
    ('44', '충청남도'),
]
TARGET_CATEGORY = '건물'
TARGET_CATEGORY_CD = '20000'
TARGET_MIDDLE = '주거용건물'
TARGET_MIDDLE_CD = '20100'
TARGET_SUB = '아파트'
TARGET_SUB_CD = '20104'

# 경기도·충청북도·충청남도 시/군/구 중심 좌표 (위도, 경도)
SIGUNGU_COORDS: dict[str, tuple[float, float]] = {
    # 경기도
    '수원시': (37.2636, 127.0286),
    '수원시 장안구': (37.3034, 127.0104),
    '수원시 권선구': (37.2576, 126.9719),
    '수원시 팔달구': (37.2825, 127.0199),
    '수원시 영통구': (37.2596, 127.0465),
    '성남시': (37.4200, 127.1267),
    '성남시 수정구': (37.4504, 127.1456),
    '성남시 중원구': (37.4305, 127.1372),
    '성남시 분당구': (37.3827, 127.1189),
    '의정부시': (37.7381, 127.0337),
    '안양시': (37.3943, 126.9568),
    '안양시 만안구': (37.3867, 126.9222),
    '안양시 동안구': (37.3943, 126.9568),
    '부천시': (37.5034, 126.7660),
    '부천시 원미구': (37.5034, 126.7660),
    '부천시 소사구': (37.4795, 126.7958),
    '부천시 오정구': (37.5284, 126.7956),
    '광명시': (37.4785, 126.8646),
    '평택시': (36.9921, 127.1129),
    '동두천시': (37.9035, 127.0605),
    '안산시': (37.3219, 126.8309),
    '안산시 상록구': (37.3010, 126.8464),
    '안산시 단원구': (37.3188, 126.8124),
    '고양시': (37.6584, 126.8320),
    '고양시 덕양구': (37.6375, 126.8326),
    '고양시 일산동구': (37.6585, 126.7749),
    '고양시 일산서구': (37.6752, 126.7457),
    '과천시': (37.4292, 126.9876),
    '구리시': (37.5943, 127.1296),
    '남양주시': (37.6360, 127.2165),
    '오산시': (37.1499, 127.0771),
    '시흥시': (37.3800, 126.8030),
    '군포시': (37.3617, 126.9352),
    '의왕시': (37.3448, 126.9683),
    '하남시': (37.5393, 127.2149),
    '용인시': (37.2411, 127.1776),
    '용인시 처인구': (37.2343, 127.2014),
    '용인시 기흥구': (37.2804, 127.1147),
    '용인시 수지구': (37.3221, 127.0977),
    '파주시': (37.7599, 126.7802),
    '이천시': (37.2720, 127.4350),
    '안성시': (37.0080, 127.2797),
    '김포시': (37.6152, 126.7156),
    '화성시': (37.1995, 126.8313),
    '화성시 동탄구': (37.2006, 127.0975),
    '화성시 병점구': (37.2065, 127.0360),
    '화성시 효행구': (37.2155, 126.9480),
    '화성시 만세구': (37.1325, 126.9120),
    '광주시': (37.4294, 127.2551),
    '양주시': (37.7853, 127.0458),
    '포천시': (37.8949, 127.2003),
    '여주시': (37.2983, 127.6374),
    '연천군': (38.0966, 127.0750),
    '가평군': (37.8315, 127.5096),
    '양평군': (37.4918, 127.4876),
    # 충청북도
    '청주시': (36.6424, 127.4890),
    '청주시 상당구': (36.5786, 127.5256),
    '청주시 서원구': (36.6057, 127.4608),
    '청주시 흥덕구': (36.6335, 127.4275),
    '청주시 청원구': (36.7118, 127.5262),
    '충주시': (36.9910, 127.9259),
    '제천시': (37.1326, 128.1910),
    '보은군': (36.4894, 127.7295),
    '옥천군': (36.3064, 127.5714),
    '영동군': (36.1750, 127.7834),
    '증평군': (36.7853, 127.5815),
    '진천군': (36.8554, 127.4355),
    '괴산군': (36.8153, 127.7867),
    '음성군': (36.9403, 127.6905),
    '단양군': (36.9846, 128.3655),
    # 충청남도
    '천안시': (36.8151, 127.1139),
    '천안시 동남구': (36.8065, 127.1522),
    '천안시 서북구': (36.8794, 127.1361),
    '공주시': (36.4466, 127.1190),
    '보령시': (36.3334, 126.6129),
    '아산시': (36.7898, 127.0018),
    '서산시': (36.7845, 126.4503),
    '논산시': (36.1872, 127.0989),
    '계룡시': (36.2745, 127.2486),
    '당진시': (36.8898, 126.6459),
    '금산군': (36.1088, 127.4882),
    '부여군': (36.2757, 126.9098),
    '서천군': (36.0803, 126.6914),
    '청양군': (36.4591, 126.8023),
    '홍성군': (36.6013, 126.6608),
    '예산군': (36.6826, 126.8484),
    '태안군': (36.7456, 126.2980),
}

REGION_CENTER_COORDS: dict[str, tuple[float, float]] = {
    '경기도': (37.4800, 127.1500),
    '충청북도': (36.7200, 127.7800),
    '충청남도': (36.5200, 126.8000),
}


def _perp_dist(pt, line_start, line_end) -> float:
    dx = line_end[0] - line_start[0]
    dy = line_end[1] - line_start[1]
    if dx == 0 and dy == 0:
        return math.hypot(pt[0] - line_start[0], pt[1] - line_start[1])
    t = ((pt[0] - line_start[0]) * dx + (pt[1] - line_start[1]) * dy) / (dx * dx + dy * dy)
    t = max(0.0, min(1.0, t))
    proj_x = line_start[0] + t * dx
    proj_y = line_start[1] + t * dy
    return math.hypot(pt[0] - proj_x, pt[1] - proj_y)


def rdp_simplify(points: list[list[float]], epsilon: float = 0.008) -> list[list[float]]:
    if len(points) < 5:
        return points
    dmax = 0.0
    index = 0
    end = len(points) - 1
    for i in range(1, end):
        d = _perp_dist(points[i], points[0], points[end])
        if d > dmax:
            index = i
            dmax = d
    if dmax > epsilon:
        rec1 = rdp_simplify(points[: index + 1], epsilon)
        rec2 = rdp_simplify(points[index:], epsilon)
        return rec1[:-1] + rec2
    return [points[0], points[end]]


def load_detailed_province_polygons() -> dict:
    if not PROVINCES_GEO_PATH.exists():
        req = urllib.request.Request(PROVINCES_GEO_URL, headers={'User-Agent': 'Mozilla/5.0'})
        raw = urllib.request.urlopen(req, timeout=20).read().decode('utf-8')
        PROVINCES_GEO_PATH.write_text(raw, encoding='utf-8')
    geo = json.loads(PROVINCES_GEO_PATH.read_text(encoding='utf-8'))

    wanted = {
        '경기도': {'role': 'target', 'label': '경기도', 'labelLatLng': [37.45, 127.35], 'epsilon': 0.0055},
        '충청북도': {'role': 'target', 'label': '충청북도', 'labelLatLng': [36.78, 127.78], 'epsilon': 0.0055},
        '충청남도': {'role': 'target', 'label': '충청남도', 'labelLatLng': [36.50, 126.78], 'epsilon': 0.0055},
        '서울특별시': {'role': 'context', 'label': '서울', 'labelLatLng': [37.56, 126.98], 'epsilon': 0.005},
        '인천광역시': {'role': 'context', 'label': '인천', 'labelLatLng': [37.46, 126.65], 'epsilon': 0.006},
        '강원도': {'role': 'context', 'label': '강원', 'labelLatLng': [37.75, 128.20], 'epsilon': 0.009},
        '세종특별자치시': {'role': 'context', 'label': '세종', 'labelLatLng': [36.52, 127.26], 'epsilon': 0.005},
        '대전광역시': {'role': 'context', 'label': '대전', 'labelLatLng': [36.34, 127.39], 'epsilon': 0.005},
        '전라북도': {'role': 'context', 'label': '전북', 'labelLatLng': [35.82, 127.15], 'epsilon': 0.009},
        '경상북도': {'role': 'context', 'label': '경북', 'labelLatLng': [36.45, 128.55], 'epsilon': 0.009},
    }

    result = {}
    for feat in geo.get('features', []):
        name = feat.get('properties', {}).get('name', '')
        if name not in wanted:
            continue
        cfg = wanted[name]
        geom = feat.get('geometry', {})
        gtype = geom.get('type')
        coords = geom.get('coordinates', [])
        rings_out = []

        if gtype == 'Polygon':
            polys = [coords]
        elif gtype == 'MultiPolygon':
            polys = coords
        else:
            polys = []

        for poly in polys:
            if not poly:
                continue
            outer = poly[0]
            if len(outer) < 12 and cfg['role'] == 'context':
                continue
            simp = rdp_simplify(outer, cfg['epsilon'])
            if len(simp) >= 4:
                # 저장 형식: [[lat, lng], ...]
                latlng_ring = [[round(pt[1], 4), round(pt[0], 4)] for pt in simp]
                rings_out.append(latlng_ring)

        result[name] = {
            'role': cfg['role'],
            'label': cfg['label'],
            'labelLatLng': cfg['labelLatLng'],
            'rings': rings_out,
        }
    return result


# 수도권·충청권 주요 지하철/광역전철 노선 및 주요 역 위·경도 데이터
SUBWAY_LINES: list[dict] = [
    {
        'id': 'line1_gyeongbu',
        'name': '1호선 (경부·장항선)',
        'color': '#0052A4',
        'stations': [
            {'name': '서울역', 'lat': 37.5546, 'lng': 126.9706, 'major': True},
            {'name': '용산역', 'lat': 37.5298, 'lng': 126.9648, 'major': False},
            {'name': '영등포역', 'lat': 37.5155, 'lng': 126.9076, 'major': False},
            {'name': '구로역', 'lat': 37.5030, 'lng': 126.8820, 'major': False},
            {'name': '금천구청역', 'lat': 37.4556, 'lng': 126.8939, 'major': False},
            {'name': '안양역', 'lat': 37.4016, 'lng': 126.9228, 'major': True},
            {'name': '금정역', 'lat': 37.3722, 'lng': 126.9434, 'major': True},
            {'name': '의왕역', 'lat': 37.3208, 'lng': 126.9482, 'major': False},
            {'name': '수원역', 'lat': 37.2660, 'lng': 127.0000, 'major': True},
            {'name': '병점역', 'lat': 37.2068, 'lng': 127.0332, 'major': True},
            {'name': '오산역', 'lat': 37.1458, 'lng': 127.0667, 'major': True},
            {'name': '송탄역', 'lat': 37.0757, 'lng': 127.0543, 'major': False},
            {'name': '평택지제역', 'lat': 37.0188, 'lng': 127.0704, 'major': True},
            {'name': '평택역', 'lat': 36.9907, 'lng': 127.0851, 'major': True},
            {'name': '성환역', 'lat': 36.9161, 'lng': 127.1269, 'major': False},
            {'name': '두정역', 'lat': 36.8337, 'lng': 127.1489, 'major': False},
            {'name': '천안역', 'lat': 36.8101, 'lng': 127.1463, 'major': True},
            {'name': '천안아산역(배방)', 'lat': 36.7921, 'lng': 127.1044, 'major': True},
            {'name': '온양온천역', 'lat': 36.7805, 'lng': 127.0034, 'major': True},
            {'name': '신창역', 'lat': 36.7695, 'lng': 126.9511, 'major': False},
        ],
    },
    {
        'id': 'line1_gyeongwon',
        'name': '1호선 (경원선·북부)',
        'color': '#0052A4',
        'stations': [
            {'name': '연천역', 'lat': 38.0961, 'lng': 127.0749, 'major': False},
            {'name': '동두천역', 'lat': 37.9278, 'lng': 127.0548, 'major': True},
            {'name': '양주역', 'lat': 37.7734, 'lng': 127.0447, 'major': True},
            {'name': '의정부역', 'lat': 37.7381, 'lng': 127.0459, 'major': True},
            {'name': '회룡역', 'lat': 37.7244, 'lng': 127.0472, 'major': False},
            {'name': '창동역', 'lat': 37.6531, 'lng': 127.0477, 'major': False},
            {'name': '청량리역', 'lat': 37.5802, 'lng': 127.0468, 'major': True},
            {'name': '서울역', 'lat': 37.5546, 'lng': 126.9706, 'major': True},
        ],
    },
    {
        'id': 'line1_gyeongin',
        'name': '1호선 (경인선)',
        'color': '#0052A4',
        'stations': [
            {'name': '구로역', 'lat': 37.5030, 'lng': 126.8820, 'major': False},
            {'name': '역곡역', 'lat': 37.4851, 'lng': 126.8115, 'major': False},
            {'name': '부천역', 'lat': 37.4841, 'lng': 126.7827, 'major': True},
            {'name': '송내역', 'lat': 37.4876, 'lng': 126.7536, 'major': False},
            {'name': '부평역', 'lat': 37.4895, 'lng': 126.7235, 'major': True},
            {'name': '인천역', 'lat': 37.4764, 'lng': 126.6169, 'major': True},
        ],
    },
    {
        'id': 'line3_ilsan',
        'name': '3호선 (일산선)',
        'color': '#EF7C1C',
        'stations': [
            {'name': '대화역', 'lat': 37.6761, 'lng': 126.7475, 'major': True},
            {'name': '주엽역', 'lat': 37.6701, 'lng': 126.7613, 'major': False},
            {'name': '정발산역', 'lat': 37.6595, 'lng': 126.7733, 'major': True},
            {'name': '백석역', 'lat': 37.6430, 'lng': 126.7879, 'major': False},
            {'name': '대곡역', 'lat': 37.6316, 'lng': 126.8110, 'major': True},
            {'name': '화정역', 'lat': 37.6346, 'lng': 126.8326, 'major': True},
            {'name': '삼송역', 'lat': 37.6531, 'lng': 126.8955, 'major': False},
            {'name': '연신내역', 'lat': 37.6190, 'lng': 126.9210, 'major': False},
            {'name': '종로3가역', 'lat': 37.5716, 'lng': 126.9919, 'major': False},
            {'name': '고속터미널역', 'lat': 37.5049, 'lng': 127.0049, 'major': False},
            {'name': '수서역', 'lat': 37.4873, 'lng': 127.1019, 'major': True},
            {'name': '오금역', 'lat': 37.5022, 'lng': 127.1281, 'major': False},
        ],
    },
    {
        'id': 'line4_ansan',
        'name': '4호선 (진접·과천·안산선)',
        'color': '#00A5DE',
        'stations': [
            {'name': '진접역', 'lat': 37.7196, 'lng': 127.1846, 'major': True},
            {'name': '별내별가람역', 'lat': 37.6680, 'lng': 127.1165, 'major': False},
            {'name': '창동역', 'lat': 37.6531, 'lng': 127.0477, 'major': False},
            {'name': '사당역', 'lat': 37.4765, 'lng': 126.9816, 'major': True},
            {'name': '과천청사역', 'lat': 37.4264, 'lng': 126.9897, 'major': True},
            {'name': '인덕원역', 'lat': 37.4015, 'lng': 126.9767, 'major': True},
            {'name': '평촌역', 'lat': 37.3943, 'lng': 126.9639, 'major': False},
            {'name': '범계역', 'lat': 37.3898, 'lng': 126.9508, 'major': True},
            {'name': '금정역', 'lat': 37.3722, 'lng': 126.9434, 'major': True},
            {'name': '산본역', 'lat': 37.3582, 'lng': 126.9333, 'major': True},
            {'name': '중앙역(안산)', 'lat': 37.3159, 'lng': 126.8386, 'major': True},
            {'name': '초지역', 'lat': 37.3204, 'lng': 126.8058, 'major': True},
            {'name': '오이도역', 'lat': 37.3624, 'lng': 126.7387, 'major': True},
        ],
    },
    {
        'id': 'line5_hanam',
        'name': '5호선 (하남선)',
        'color': '#996CAC',
        'stations': [
            {'name': '김포공항역', 'lat': 37.5624, 'lng': 126.8013, 'major': True},
            {'name': '여의도역', 'lat': 37.5216, 'lng': 126.9242, 'major': False},
            {'name': '왕십리역', 'lat': 37.5615, 'lng': 127.0377, 'major': False},
            {'name': '강동역', 'lat': 37.5358, 'lng': 127.1325, 'major': False},
            {'name': '미사역', 'lat': 37.5609, 'lng': 127.1939, 'major': True},
            {'name': '하남시청역', 'lat': 37.5420, 'lng': 127.2060, 'major': True},
            {'name': '하남검단산역', 'lat': 37.5398, 'lng': 127.2233, 'major': False},
        ],
    },
    {
        'id': 'line7',
        'name': '7호선 (포천·의정부·부천)',
        'color': '#747F00',
        'stations': [
            {'name': '장암역', 'lat': 37.7001, 'lng': 127.0528, 'major': False},
            {'name': '노원역', 'lat': 37.6552, 'lng': 127.0614, 'major': False},
            {'name': '건대입구역', 'lat': 37.5404, 'lng': 127.0692, 'major': False},
            {'name': '고속터미널역', 'lat': 37.5049, 'lng': 127.0049, 'major': False},
            {'name': '가산디지털단지역', 'lat': 37.4811, 'lng': 126.8826, 'major': False},
            {'name': '광명사거리역', 'lat': 37.4793, 'lng': 126.8549, 'major': True},
            {'name': '부천시청역', 'lat': 37.5046, 'lng': 126.7635, 'major': True},
            {'name': '부평구청역', 'lat': 37.5083, 'lng': 126.7205, 'major': False},
            {'name': '석남역', 'lat': 37.5066, 'lng': 126.6762, 'major': False},
        ],
    },
    {
        'id': 'line8_byeollae',
        'name': '8호선 (별내·성남선)',
        'color': '#E6186C',
        'stations': [
            {'name': '별내역', 'lat': 37.6422, 'lng': 127.1268, 'major': True},
            {'name': '다산역', 'lat': 37.6247, 'lng': 127.1494, 'major': True},
            {'name': '구리역', 'lat': 37.6034, 'lng': 127.1436, 'major': True},
            {'name': '잠실역', 'lat': 37.5133, 'lng': 127.1001, 'major': True},
            {'name': '가락시장역', 'lat': 37.4925, 'lng': 127.1182, 'major': False},
            {'name': '복정역', 'lat': 37.4700, 'lng': 127.1267, 'major': False},
            {'name': '단대오거리역', 'lat': 37.4452, 'lng': 127.1567, 'major': True},
            {'name': '모란역', 'lat': 37.4321, 'lng': 127.1291, 'major': True},
        ],
    },
    {
        'id': 'suin_bundang',
        'name': '수인분당선',
        'color': '#F5A200',
        'stations': [
            {'name': '왕십리역', 'lat': 37.5615, 'lng': 127.0377, 'major': False},
            {'name': '선릉역', 'lat': 37.5045, 'lng': 127.0490, 'major': False},
            {'name': '수서역', 'lat': 37.4873, 'lng': 127.1019, 'major': True},
            {'name': '모란역', 'lat': 37.4321, 'lng': 127.1291, 'major': True},
            {'name': '야탑역', 'lat': 37.4112, 'lng': 127.1287, 'major': False},
            {'name': '서현역', 'lat': 37.3852, 'lng': 127.1236, 'major': True},
            {'name': '정자역', 'lat': 37.3672, 'lng': 127.1082, 'major': True},
            {'name': '미금역', 'lat': 37.3501, 'lng': 127.1089, 'major': False},
            {'name': '죽전역', 'lat': 37.3248, 'lng': 127.1074, 'major': True},
            {'name': '기흥역', 'lat': 37.2756, 'lng': 127.1159, 'major': True},
            {'name': '영통역', 'lat': 37.2515, 'lng': 127.0713, 'major': True},
            {'name': '망포역', 'lat': 37.2457, 'lng': 127.0574, 'major': False},
            {'name': '수원시청역', 'lat': 37.2619, 'lng': 127.0307, 'major': True},
            {'name': '수원역', 'lat': 37.2660, 'lng': 127.0000, 'major': True},
            {'name': '어천역', 'lat': 37.2496, 'lng': 126.9085, 'major': False},
            {'name': '중앙역(안산)', 'lat': 37.3159, 'lng': 126.8386, 'major': False},
            {'name': '오이도역', 'lat': 37.3624, 'lng': 126.7387, 'major': False},
            {'name': '송도역', 'lat': 37.4285, 'lng': 126.6568, 'major': False},
            {'name': '인천역', 'lat': 37.4764, 'lng': 126.6169, 'major': False},
        ],
    },
    {
        'id': 'shinbundang',
        'name': '신분당선',
        'color': '#D4003B',
        'stations': [
            {'name': '신사역', 'lat': 37.5163, 'lng': 127.0203, 'major': False},
            {'name': '강남역', 'lat': 37.4979, 'lng': 127.0276, 'major': True},
            {'name': '양재역', 'lat': 37.4841, 'lng': 127.0346, 'major': False},
            {'name': '판교역', 'lat': 37.3948, 'lng': 127.1112, 'major': True},
            {'name': '정자역', 'lat': 37.3672, 'lng': 127.1082, 'major': True},
            {'name': '동천역', 'lat': 37.3379, 'lng': 127.1029, 'major': False},
            {'name': '수지구청역', 'lat': 37.3227, 'lng': 127.0950, 'major': True},
            {'name': '성복역', 'lat': 37.3133, 'lng': 127.0801, 'major': False},
            {'name': '상현역', 'lat': 37.2977, 'lng': 127.0693, 'major': False},
            {'name': '광교중앙역', 'lat': 37.2886, 'lng': 127.0518, 'major': True},
            {'name': '광교역', 'lat': 37.3021, 'lng': 127.0445, 'major': False},
        ],
    },
    {
        'id': 'gtx_a',
        'name': 'GTX-A (운정~서울, 수서~동탄)',
        'color': '#9A6292',
        'stations': [
            {'name': '운정중앙역(GTX)', 'lat': 37.7125, 'lng': 126.7435, 'major': True},
            {'name': '킨텍스역(GTX)', 'lat': 37.6695, 'lng': 126.7458, 'major': True},
            {'name': '대곡역(GTX)', 'lat': 37.6316, 'lng': 126.8110, 'major': False},
            {'name': '서울역(GTX)', 'lat': 37.5546, 'lng': 126.9706, 'major': False},
            {'name': '수서역(GTX)', 'lat': 37.4873, 'lng': 127.1019, 'major': True},
            {'name': '성남역(GTX)', 'lat': 37.3992, 'lng': 127.1180, 'major': True},
            {'name': '구성역(GTX)', 'lat': 37.2989, 'lng': 127.1056, 'major': True},
            {'name': '동탄역(GTX/SRT)', 'lat': 37.2003, 'lng': 127.0956, 'major': True},
        ],
    },
    {
        'id': 'gyeonggang',
        'name': '경강선 (판교~여주)',
        'color': '#003DA5',
        'stations': [
            {'name': '판교역', 'lat': 37.3948, 'lng': 127.1112, 'major': True},
            {'name': '이매역', 'lat': 37.3961, 'lng': 127.1282, 'major': False},
            {'name': '경기광주역', 'lat': 37.3999, 'lng': 127.2422, 'major': True},
            {'name': '초월역', 'lat': 37.3742, 'lng': 127.2990, 'major': False},
            {'name': '곤지암역', 'lat': 37.3514, 'lng': 127.3467, 'major': False},
            {'name': '이천역', 'lat': 37.2654, 'lng': 127.4422, 'major': True},
            {'name': '부발역', 'lat': 37.2603, 'lng': 127.4908, 'major': False},
            {'name': '여주역', 'lat': 37.2825, 'lng': 127.6286, 'major': True},
        ],
    },
    {
        'id': 'gyeongui_jungang',
        'name': '경의중앙선',
        'color': '#77C4A3',
        'stations': [
            {'name': '문산역', 'lat': 37.8546, 'lng': 126.7880, 'major': True},
            {'name': '금촌역', 'lat': 37.7662, 'lng': 126.7746, 'major': True},
            {'name': '운정역', 'lat': 37.7258, 'lng': 126.7673, 'major': True},
            {'name': '일산역', 'lat': 37.6820, 'lng': 126.7697, 'major': True},
            {'name': '행신역', 'lat': 37.6122, 'lng': 126.8341, 'major': False},
            {'name': '용산역', 'lat': 37.5298, 'lng': 126.9648, 'major': False},
            {'name': '왕십리역', 'lat': 37.5615, 'lng': 127.0377, 'major': False},
            {'name': '구리역', 'lat': 37.6034, 'lng': 127.1436, 'major': True},
            {'name': '도농역', 'lat': 37.6088, 'lng': 127.1611, 'major': False},
            {'name': '덕소역', 'lat': 37.5867, 'lng': 127.2090, 'major': True},
            {'name': '양평역', 'lat': 37.4928, 'lng': 127.4916, 'major': True},
        ],
    },
    {
        'id': 'seohae',
        'name': '서해선 (일산~김포~부천~시흥~안산)',
        'color': '#8FC31F',
        'stations': [
            {'name': '일산역', 'lat': 37.6820, 'lng': 126.7697, 'major': False},
            {'name': '김포공항역', 'lat': 37.5624, 'lng': 126.8013, 'major': True},
            {'name': '소사역', 'lat': 37.4828, 'lng': 126.7954, 'major': True},
            {'name': '시흥시청역', 'lat': 37.3818, 'lng': 126.8035, 'major': True},
            {'name': '초지역', 'lat': 37.3204, 'lng': 126.8058, 'major': False},
            {'name': '원시역', 'lat': 37.3029, 'lng': 126.7871, 'major': False},
        ],
    },
    {
        'id': 'gimpo_gold',
        'name': '김포골드라인',
        'color': '#AD8605',
        'stations': [
            {'name': '양촌역', 'lat': 37.6418, 'lng': 126.6152, 'major': False},
            {'name': '구래역', 'lat': 37.6454, 'lng': 126.6285, 'major': True},
            {'name': '장기역', 'lat': 37.6438, 'lng': 126.6690, 'major': True},
            {'name': '사우(김포시청)역', 'lat': 37.6203, 'lng': 126.7198, 'major': True},
            {'name': '고촌역', 'lat': 37.6012, 'lng': 126.7703, 'major': False},
            {'name': '김포공항역', 'lat': 37.5624, 'lng': 126.8013, 'major': False},
        ],
    },
    {
        'id': 'everline',
        'name': '용인에버라인',
        'color': '#509F22',
        'stations': [
            {'name': '기흥역', 'lat': 37.2756, 'lng': 127.1159, 'major': False},
            {'name': '어정역', 'lat': 37.2747, 'lng': 127.1436, 'major': False},
            {'name': '시청·용인대역', 'lat': 37.2392, 'lng': 127.1783, 'major': True},
            {'name': '운동장·송담대역', 'lat': 37.2378, 'lng': 127.2091, 'major': True},
            {'name': '전대·에버랜드역', 'lat': 37.2852, 'lng': 127.2195, 'major': False},
        ],
    },
    {
        'id': 'ktx_chungbuk',
        'name': 'KTX·충북선 주요철도역',
        'color': '#1E3A8A',
        'stations': [
            {'name': '광명역(KTX)', 'lat': 37.4165, 'lng': 126.8848, 'major': True},
            {'name': '동탄역(SRT/GTX)', 'lat': 37.2003, 'lng': 127.0956, 'major': False},
            {'name': '평택지제역(SRT)', 'lat': 37.0188, 'lng': 127.0704, 'major': False},
            {'name': '천안아산역(KTX)', 'lat': 36.7921, 'lng': 127.1044, 'major': False},
            {'name': '오송역(KTX)', 'lat': 36.6203, 'lng': 127.3274, 'major': True},
            {'name': '청주역', 'lat': 36.6378, 'lng': 127.4055, 'major': True},
            {'name': '오근장역(청주공항)', 'lat': 36.7096, 'lng': 127.4772, 'major': False},
            {'name': '증평역', 'lat': 36.7824, 'lng': 127.5877, 'major': True},
            {'name': '음성역', 'lat': 36.9248, 'lng': 127.7073, 'major': True},
            {'name': '충주역(KTX)', 'lat': 36.9791, 'lng': 127.9022, 'major': True},
            {'name': '제천역(KTX)', 'lat': 37.1282, 'lng': 128.2055, 'major': True},
        ],
    },
]

# 주요 고속도로 노선 및 나들목(IC)·분기점(JC) 위·경도 데이터
HIGHWAY_LINES: list[dict] = [
    {
        'id': 'hw_1',
        'no': '1',
        'name': '경부고속도로 (1번)',
        'color': '#dc2626',
        'ics': [
            {'name': '양재IC', 'lat': 37.4631, 'lng': 127.0422, 'major': True},
            {'name': '판교IC', 'lat': 37.4018, 'lng': 127.0972, 'major': True},
            {'name': '서울TG', 'lat': 37.3652, 'lng': 127.1030, 'major': False},
            {'name': '수원신갈IC', 'lat': 37.2695, 'lng': 127.1066, 'major': True},
            {'name': '기흥동탄IC', 'lat': 37.2131, 'lng': 127.0958, 'major': True},
            {'name': '오산IC', 'lat': 37.1436, 'lng': 127.0870, 'major': True},
            {'name': '안성JC', 'lat': 37.0268, 'lng': 127.1292, 'major': False},
            {'name': '안성IC', 'lat': 36.9942, 'lng': 127.1528, 'major': True},
            {'name': '북천안IC', 'lat': 36.8935, 'lng': 127.1636, 'major': False},
            {'name': '천안IC', 'lat': 36.8286, 'lng': 127.1714, 'major': True},
            {'name': '목천IC', 'lat': 36.7702, 'lng': 127.2248, 'major': False},
            {'name': '청주IC', 'lat': 36.6339, 'lng': 127.3822, 'major': True},
            {'name': '남청주IC', 'lat': 36.5332, 'lng': 127.4192, 'major': True},
            {'name': '신탄진IC', 'lat': 36.4375, 'lng': 127.4300, 'major': False},
            {'name': '대전IC', 'lat': 36.3511, 'lng': 127.4547, 'major': True},
            {'name': '옥천IC', 'lat': 36.2981, 'lng': 127.5681, 'major': True},
            {'name': '영동IC', 'lat': 36.2242, 'lng': 127.7950, 'major': True},
        ],
    },
    {
        'id': 'hw_15',
        'no': '15',
        'name': '서해안고속도로 (15번)',
        'color': '#0284c7',
        'ics': [
            {'name': '금천IC', 'lat': 37.4567, 'lng': 126.8897, 'major': False},
            {'name': '일직JC(광명)', 'lat': 37.4161, 'lng': 126.8825, 'major': True},
            {'name': '목감IC', 'lat': 37.3767, 'lng': 126.8594, 'major': False},
            {'name': '매송IC', 'lat': 37.2692, 'lng': 126.8925, 'major': False},
            {'name': '비봉IC', 'lat': 37.2328, 'lng': 126.8744, 'major': True},
            {'name': '발안IC', 'lat': 37.1319, 'lng': 126.9044, 'major': True},
            {'name': '서평택IC', 'lat': 36.9881, 'lng': 126.8842, 'major': True},
            {'name': '송악IC', 'lat': 36.9125, 'lng': 126.7831, 'major': False},
            {'name': '당진IC', 'lat': 36.8969, 'lng': 126.6789, 'major': True},
            {'name': '서산IC', 'lat': 36.7989, 'lng': 126.5644, 'major': True},
            {'name': '해미IC', 'lat': 36.7064, 'lng': 126.5486, 'major': False},
            {'name': '홍성IC', 'lat': 36.5625, 'lng': 126.5067, 'major': True},
            {'name': '대천IC', 'lat': 36.3556, 'lng': 126.5567, 'major': True},
            {'name': '서천IC', 'lat': 36.0914, 'lng': 126.6956, 'major': True},
        ],
    },
    {
        'id': 'hw_35',
        'no': '35',
        'name': '중부고속도로 (35번)',
        'color': '#059669',
        'ics': [
            {'name': '하남JC', 'lat': 37.5308, 'lng': 127.1972, 'major': True},
            {'name': '경기광주IC', 'lat': 37.4208, 'lng': 127.2917, 'major': True},
            {'name': '곤지암IC', 'lat': 37.3506, 'lng': 127.3469, 'major': False},
            {'name': '서이천IC', 'lat': 37.2564, 'lng': 127.4050, 'major': True},
            {'name': '호법JC', 'lat': 37.2117, 'lng': 127.4286, 'major': False},
            {'name': '일죽IC', 'lat': 37.0906, 'lng': 127.4758, 'major': True},
            {'name': '대소IC', 'lat': 36.9767, 'lng': 127.4761, 'major': True},
            {'name': '진천IC', 'lat': 36.8858, 'lng': 127.4694, 'major': True},
            {'name': '증평IC', 'lat': 36.7697, 'lng': 127.5036, 'major': True},
            {'name': '오창IC', 'lat': 36.7117, 'lng': 127.4419, 'major': True},
            {'name': '서청주IC', 'lat': 36.6478, 'lng': 127.4219, 'major': True},
            {'name': '남이JC', 'lat': 36.5789, 'lng': 127.3911, 'major': False},
        ],
    },
    {
        'id': 'hw_45',
        'no': '45',
        'name': '중부내륙고속도로 (45번)',
        'color': '#7c3aed',
        'ics': [
            {'name': '양평IC', 'lat': 37.4936, 'lng': 127.4567, 'major': True},
            {'name': '북여주IC', 'lat': 37.3672, 'lng': 127.5625, 'major': False},
            {'name': '여주JC', 'lat': 37.2464, 'lng': 127.5897, 'major': True},
            {'name': '감곡IC', 'lat': 37.1169, 'lng': 127.6489, 'major': True},
            {'name': '충주IC', 'lat': 37.0019, 'lng': 127.8136, 'major': True},
            {'name': '괴산IC', 'lat': 36.8267, 'lng': 127.9436, 'major': True},
            {'name': '문경새재IC', 'lat': 36.6881, 'lng': 128.0811, 'major': False},
        ],
    },
    {
        'id': 'hw_50',
        'no': '50',
        'name': '영동고속도로 (50번)',
        'color': '#d97706',
        'ics': [
            {'name': '서창JC', 'lat': 37.4342, 'lng': 126.7381, 'major': False},
            {'name': '월곶JC', 'lat': 37.3886, 'lng': 126.7536, 'major': False},
            {'name': '안산IC', 'lat': 37.3381, 'lng': 126.8350, 'major': True},
            {'name': '군포IC', 'lat': 37.3328, 'lng': 126.9178, 'major': True},
            {'name': '북수원IC', 'lat': 37.3189, 'lng': 126.9936, 'major': True},
            {'name': '동수원IC', 'lat': 37.2872, 'lng': 127.0586, 'major': True},
            {'name': '신갈JC', 'lat': 37.2797, 'lng': 127.1050, 'major': False},
            {'name': '마성IC', 'lat': 37.2869, 'lng': 127.1778, 'major': False},
            {'name': '용인IC', 'lat': 37.2556, 'lng': 127.2219, 'major': True},
            {'name': '양지IC', 'lat': 37.2325, 'lng': 127.2889, 'major': False},
            {'name': '덕평IC', 'lat': 37.2211, 'lng': 127.3867, 'major': False},
            {'name': '이천IC', 'lat': 37.2486, 'lng': 127.4792, 'major': True},
            {'name': '여주IC', 'lat': 37.2439, 'lng': 127.6283, 'major': True},
            {'name': '문막IC', 'lat': 37.3056, 'lng': 127.8056, 'major': False},
        ],
    },
    {
        'id': 'hw_100',
        'no': '100',
        'name': '수도권제1순환고속도로 (100번)',
        'color': '#db2777',
        'ics': [
            {'name': '판교JC', 'lat': 37.4064, 'lng': 127.0956, 'major': True},
            {'name': '성남IC', 'lat': 37.4342, 'lng': 127.1244, 'major': True},
            {'name': '송파IC', 'lat': 37.4789, 'lng': 127.1336, 'major': False},
            {'name': '하남JC', 'lat': 37.5308, 'lng': 127.1972, 'major': True},
            {'name': '구리IC', 'lat': 37.6011, 'lng': 127.1517, 'major': True},
            {'name': '별내IC', 'lat': 37.6481, 'lng': 127.1228, 'major': False},
            {'name': '의정부IC', 'lat': 37.7172, 'lng': 127.0539, 'major': True},
            {'name': '양주TG', 'lat': 37.7031, 'lng': 126.9522, 'major': False},
            {'name': '통일로IC', 'lat': 37.6611, 'lng': 126.8794, 'major': False},
            {'name': '일산IC', 'lat': 37.6386, 'lng': 126.7931, 'major': True},
            {'name': '김포IC', 'lat': 37.5964, 'lng': 126.7656, 'major': True},
            {'name': '계양IC', 'lat': 37.5378, 'lng': 126.7517, 'major': False},
            {'name': '중동IC(부천)', 'lat': 37.4981, 'lng': 126.7525, 'major': True},
            {'name': '송내IC', 'lat': 37.4828, 'lng': 126.7531, 'major': False},
            {'name': '시흥IC', 'lat': 37.4414, 'lng': 126.7911, 'major': True},
            {'name': '조남JC', 'lat': 37.3769, 'lng': 126.8628, 'major': False},
            {'name': '산본IC', 'lat': 37.3678, 'lng': 126.9256, 'major': False},
            {'name': '평촌IC', 'lat': 37.3822, 'lng': 126.9689, 'major': True},
            {'name': '청계TG(의왕)', 'lat': 37.3986, 'lng': 127.0222, 'major': False},
            {'name': '판교JC', 'lat': 37.4064, 'lng': 127.0956, 'major': False},
        ],
    },
    {
        'id': 'hw_40',
        'no': '40',
        'name': '평택제천고속도로 (40번)',
        'color': '#0d9488',
        'ics': [
            {'name': '서평택JC', 'lat': 37.0056, 'lng': 126.8906, 'major': True},
            {'name': '청북IC', 'lat': 37.0278, 'lng': 126.9350, 'major': False},
            {'name': '송탄IC', 'lat': 37.0439, 'lng': 127.1056, 'major': True},
            {'name': '안성JC', 'lat': 37.0268, 'lng': 127.1292, 'major': False},
            {'name': '남안성IC', 'lat': 36.9936, 'lng': 127.2450, 'major': True},
            {'name': '북진천IC', 'lat': 36.9531, 'lng': 127.4342, 'major': False},
            {'name': '금왕꽃동네IC', 'lat': 36.9986, 'lng': 127.5811, 'major': True},
            {'name': '음성IC', 'lat': 37.0261, 'lng': 127.6744, 'major': True},
            {'name': '동충주IC', 'lat': 37.0589, 'lng': 127.9511, 'major': True},
            {'name': '제천JC', 'lat': 37.1436, 'lng': 128.1456, 'major': True},
        ],
    },
    {
        'id': 'hw_25',
        'no': '25',
        'name': '천안논산·당진대전고속도로 (25·30번)',
        'color': '#4f46e5',
        'ics': [
            {'name': '천안JC', 'lat': 36.7756, 'lng': 127.1750, 'major': True},
            {'name': '남천안IC', 'lat': 36.7364, 'lng': 127.1525, 'major': False},
            {'name': '정안IC', 'lat': 36.5789, 'lng': 127.1156, 'major': True},
            {'name': '공주JC', 'lat': 36.4944, 'lng': 127.0922, 'major': True},
            {'name': '탄천IC', 'lat': 36.3450, 'lng': 127.0550, 'major': False},
            {'name': '연무IC(논산)', 'lat': 36.1536, 'lng': 127.1056, 'major': True},
        ],
    },
    {
        'id': 'hw_30',
        'no': '30',
        'name': '당진영덕고속도로 (30번·충남구간)',
        'color': '#2563eb',
        'ics': [
            {'name': '당진JC', 'lat': 36.8542, 'lng': 126.6850, 'major': True},
            {'name': '면천IC', 'lat': 36.8147, 'lng': 126.6978, 'major': False},
            {'name': '고덕IC', 'lat': 36.7458, 'lng': 126.7347, 'major': False},
            {'name': '예산수덕사IC', 'lat': 36.6836, 'lng': 126.7844, 'major': True},
            {'name': '신양IC', 'lat': 36.6056, 'lng': 126.9069, 'major': False},
            {'name': '유구IC', 'lat': 36.5550, 'lng': 126.9850, 'major': False},
            {'name': '공주IC', 'lat': 36.4964, 'lng': 127.1319, 'major': True},
            {'name': '서세종IC', 'lat': 36.4847, 'lng': 127.2261, 'major': True},
            {'name': '남세종IC', 'lat': 36.4342, 'lng': 127.3025, 'major': True},
            {'name': '유성JC(대전)', 'lat': 36.3925, 'lng': 127.3450, 'major': True},
        ],
    },
    {
        'id': 'hw_171',
        'no': '171',
        'name': '용인서울고속도로 (171번)',
        'color': '#ca8a04',
        'ics': [
            {'name': '헌릉IC', 'lat': 37.4622, 'lng': 127.0942, 'major': False},
            {'name': '서판교IC', 'lat': 37.3886, 'lng': 127.0789, 'major': True},
            {'name': '서분당IC', 'lat': 37.3622, 'lng': 127.0689, 'major': False},
            {'name': '서수지IC', 'lat': 37.3186, 'lng': 127.0586, 'major': True},
            {'name': '광교상현IC', 'lat': 37.2950, 'lng': 127.0644, 'major': True},
            {'name': '흥덕IC', 'lat': 37.2742, 'lng': 127.0789, 'major': True},
        ],
    },
]


def resolve_coords(region: str, sigungu: str) -> tuple[float, float]:
    sgg = (sigungu or '').strip()
    if sgg in SIGUNGU_COORDS:
        return SIGUNGU_COORDS[sgg]
    if sgg:
        base_city = sgg.split()[0]
        if base_city in SIGUNGU_COORDS:
            return SIGUNGU_COORDS[base_city]
        for k, v in SIGUNGU_COORDS.items():
            if k.startswith(base_city) or base_city in k:
                return v
    return REGION_CENTER_COORDS.get(region, (37.0, 127.2))


def parse_money(value: str | int | None) -> int | None:
    if value is None:
        return None
    cleaned = re.sub(r'[^0-9]', '', str(value))
    if not cleaned:
        return None
    num = int(cleaned)
    return num if num > 0 else None


def normalize_date(value: str | None) -> str | None:
    if not value:
        return None
    text = str(value).strip().replace(' ', '')
    for fmt in ('%Y%m%d', '%Y.%m.%d', '%Y-%m-%d', '%Y/%m/%d'):
        try:
            return datetime.strptime(text, fmt).strftime('%Y-%m-%d')
        except ValueError:
            pass
    return text or None


def clean_multiline(value: str | None) -> str:
    if not value:
        return ''
    return re.sub(r'\s+', ' ', str(value).replace('\r', ' ').replace('\n', ' ')).strip()


DONGTAN_GU_DONGS = {
    '능동', '반송동', '석우동', '여울동', '오산동', '청계동', '영천동',
    '중동', '신동', '목동', '산척동', '장지동', '송동', '방교동', '금곡동',
    '동탄1동', '동탄2동', '동탄3동', '동탄4동', '동탄5동', '동탄6동', '동탄7동', '동탄8동', '동탄9동',
}


def extract_sigungu_from_address(address: str, region: str) -> str:
    tokens = address.split()
    if len(tokens) >= 2 and tokens[0] == region:
        if len(tokens) >= 3 and tokens[1].endswith('시') and tokens[2].endswith('구'):
            return f"{tokens[1]} {tokens[2]}"
        if tokens[1] == '화성시' and len(tokens) >= 3:
            third = tokens[2]
            if third in DONGTAN_GU_DONGS or third.startswith('동탄'):
                return '화성시 동탄구'
            m_paren = re.search(r'\(([^,)\s]+)', address)
            if m_paren and (m_paren.group(1) in DONGTAN_GU_DONGS or m_paren.group(1).startswith('동탄')):
                return '화성시 동탄구'
        return tokens[1]
    return ''


def enrich_row(row: dict) -> dict:
    # SQLite 내부 전용 컬럼 제거 (JSON/메모리 스키마 일관성 유지)
    for transient_key in ('id', 'source_file', 'created_at'):
        row.pop(transient_key, None)

    raw_case = row.get('raw_case_no') or row.get('case_no') or ''
    m_year = re.match(r'^(\d{4})타경', str(raw_case))
    case_year = m_year.group(1) if m_year else ''

    sale_date = row.get('sale_date') or ''
    sale_year = sale_date[:4] if len(sale_date) >= 4 else ''

    region = (row.get('region') or '').strip()
    address = (row.get('address') or '').strip()
    sigungu = (row.get('sigungu') or '').strip()
    detailed_sgg = extract_sigungu_from_address(address, region)
    if detailed_sgg and detailed_sgg in SIGUNGU_COORDS:
        sigungu = detailed_sgg
    elif not sigungu and detailed_sgg:
        sigungu = detailed_sgg

    appraisal = parse_money(row.get('appraisal_price'))
    minimum = parse_money(row.get('minimum_price'))
    winning = parse_money(row.get('winning_price'))
    result_status = row.get('result_status') or '유찰'

    # 물건상세검색(PGJ151) 출처이거나 매각기일이 오늘 이후(미래 기일)인 물건은
    # 재매각 이전 미납 낙찰가(maeAmt)가 남아있더라도 현재 진행중인 '입찰예정' 물건으로 보정
    today_ymd = datetime.now().strftime('%Y-%m-%d')
    if str(row.get('source_url') or '') == DETAIL_PAGE_URL or (sale_date and sale_date > today_ymd):
        result_status = '입찰예정'
        winning = None

    min_rate = round(minimum / appraisal * 100, 1) if (appraisal and minimum) else None
    sale_rate = round(winning / appraisal * 100, 1) if (appraisal and winning) else None

    if result_status == '매각' and not winning:
        result_status = '매각(병합)'

    lat, lng = resolve_coords(region, sigungu)

    purpose_str = str(row.get('purpose') or f"{TARGET_CATEGORY}/{TARGET_MIDDLE}/{TARGET_SUB}")
    p_parts = [p.strip() for p in purpose_str.split('/') if p.strip()]
    row['case_no'] = str(raw_case).strip()
    row['raw_case_no'] = str(raw_case).strip()
    row['case_year'] = case_year
    row['sale_year'] = sale_year
    row['dept_name'] = str(row.get('dept_name') or '').strip()
    row['purpose'] = purpose_str
    row['purpose_lcl'] = p_parts[0] if len(p_parts) >= 1 else (row.get('purpose_lcl') or TARGET_CATEGORY)
    row['purpose_mcl'] = p_parts[1] if len(p_parts) >= 2 else (row.get('purpose_mcl') or TARGET_MIDDLE)
    row['purpose_scl'] = p_parts[2] if len(p_parts) >= 3 else (row.get('purpose_scl') or TARGET_SUB)
    row['sigungu'] = sigungu
    row['appraisal_price'] = appraisal
    row['minimum_price'] = minimum
    row['winning_price'] = winning
    row['min_rate'] = min_rate
    row['sale_rate'] = sale_rate
    row['result_status'] = result_status
    row['spec_wrt_date'] = str(row.get('spec_wrt_date') or '').strip()
    row['spec_senior_date'] = str(row.get('spec_senior_date') or '').strip()
    row['spec_end_div_date'] = str(row.get('spec_end_div_date') or '').strip()
    row['spec_opposing_power'] = str(row.get('spec_opposing_power') or '').strip()
    row['spec_tenant_summary'] = str(row.get('spec_tenant_summary') or '').strip()
    row['spec_rights_note'] = str(row.get('spec_rights_note') or '').strip()
    row['lat'] = lat
    row['lng'] = lng
    return row


def create_session_opener() -> urllib.request.OpenerDirector:
    cj = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    req = urllib.request.Request(
        INDEX_URL,
        headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
            'Accept-Language': 'ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7',
        },
    )
    opener.open(req, timeout=20).read()
    return opener


def fetch_court_items_for_region(
    opener: urllib.request.OpenerDirector,
    sd_cd: str,
    lcl_cd: str = TARGET_CATEGORY_CD,
    mcl_cd: str = TARGET_MIDDLE_CD,
    scl_cd: str = TARGET_SUB_CD,
    page_size: int = 40,
    bid_bgng_ymd: str = '',
    bid_end_ymd: str = '',
) -> list[dict]:
    all_items: list[dict] = []
    page_no = 1
    total_cnt: int | None = None

    while True:
        srch_info = {
            'statNum': '3',
            'pgmId': 'PGJ158M01',
            'cortStDvs': '2',
            'cortOfcCd': '',
            'jdbnCd': '',
            'csNo': '',
            'rprsAdongSdCd': sd_cd,
            'rprsAdongSggCd': '',
            'rprsAdongEmdCd': '',
            'rdnmSdCd': '',
            'rdnmSggCd': '',
            'rdnmNo': '',
            'auctnGdsStatCd': '',
            'lclDspslGdsLstUsgCd': lcl_cd,
            'mclDspslGdsLstUsgCd': mcl_cd,
            'sclDspslGdsLstUsgCd': scl_cd,
            'dspslAmtMin': '',
            'dspslAmtMax': '',
            'aeeEvlAmtMin': '',
            'aeeEvlAmtMax': '',
            'flbdNcntMin': '',
            'flbdNcntMax': '',
            'lafjOrderBy': '',
        }
        if bid_bgng_ymd:
            srch_info['bidBgngYmd'] = bid_bgng_ymd
        if bid_end_ymd:
            srch_info['bidEndYmd'] = bid_end_ymd

        payload = {
            'dma_pageInfo': {
                'pageNo': page_no,
                'pageSize': page_size,
                'bfPageNo': '' if page_no == 1 else page_no - 1,
                'startRowNo': '',
                'totalCnt': '' if page_no == 1 else str(total_cnt),
                'totalYn': 'Y' if page_no == 1 else 'N',
                'groupTotalCount': '',
            },
            'dma_srchGdsDtlSrchInfo': srch_info,
        }
        req = urllib.request.Request(
            API_URL,
            data=json.dumps(payload).encode('utf-8'),
            headers={
                'Content-Type': 'application/json;charset=UTF-8',
                'Accept': 'application/json',
                'Accept-Language': 'ko-KR,ko;q=0.9',
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36',
                'Referer': PAGE_URL,
                'Origin': 'https://www.courtauction.go.kr',
                'submissionid': 'mf_wfm_mainFrame_sbm_selectDspslRsltSrch',
                'X-Requested-With': 'XMLHttpRequest',
            },
        )
        resp = opener.open(req, timeout=20)
        body = json.loads(resp.read().decode('utf-8'))
        data = body.get('data') or {}
        if total_cnt is None:
            total_cnt = int(data.get('dma_pageInfo', {}).get('totalCnt', 0))
        batch = data.get('dlt_srchResult') or []
        if not batch:
            break
        all_items.extend(batch)
        if len(all_items) >= total_cnt:
            break
        page_no += 1
        time.sleep(0.15)

    return all_items


def fetch_detail_search_items_for_region(
    opener: urllib.request.OpenerDirector,
    sd_cd: str,
    lcl_cd: str = TARGET_CATEGORY_CD,
    mcl_cd: str = TARGET_MIDDLE_CD,
    scl_cd: str = TARGET_SUB_CD,
    page_size: int = 40,
) -> list[dict]:
    """대법원 경매정보 [물건상세검색] API 조회 (입찰 예정/진행중인 물건 선행 수집)"""
    all_items: list[dict] = []
    page_no = 1
    total_cnt: int | None = None

    while True:
        srch_info = {
            'rletDspslSpcCondCd': '',
            'bidDvsCd': '000331',
            'mvprpRletDvsCd': '00031R',
            'cortAuctnSrchCondCd': '0004601',
            'rprsAdongSdCd': sd_cd,
            'rprsAdongSggCd': '',
            'rprsAdongEmdCd': '',
            'rdnmSdCd': '',
            'rdnmSggCd': '',
            'rdnmNo': '',
            'cortOfcCd': '',
            'jdbnCd': '',
            'execrOfcDvsCd': '',
            'lclDspslGdsLstUsgCd': lcl_cd,
            'mclDspslGdsLstUsgCd': mcl_cd,
            'sclDspslGdsLstUsgCd': scl_cd,
            'cortAuctnMbrsId': '',
            'aeeEvlAmtMin': '',
            'aeeEvlAmtMax': '',
            'lwsDspslPrcRateMin': '',
            'lwsDspslPrcRateMax': '',
            'flbdNcntMin': '',
            'flbdNcntMax': '',
            'objctArDtsMin': '',
            'objctArDtsMax': '',
            'mvprpArtclKndCd': '',
            'mvprpArtclNm': '',
            'mvprpAtchmPlcTypCd': '',
            'notifyLoc': 'off',
            'lafjOrderBy': '',
            'pgmId': 'PGJ151F01',
            'csNo': '',
            'cortStDvs': '2',
            'statNum': 1,
            'bidBgngYmd': '',
            'bidEndYmd': '',
            'dspslDxdyYmd': '',
            'fstDspslYn': '',
            'scndDspslYn': '',
            'thrdDspslYn': '',
            'fothDspslYn': '',
            'dspslGdsSpcCondCd': '',
            'lwsDspslPrcMin': '',
            'lwsDspslPrcMax': '',
            'grbxTypCd': '',
            'gdsSpcfcWrd': '',
            'sideDvsCd': '',
            'hwyRoNm': '',
            'hwyIcNm': '',
            'railRoadNm': '',
            'stnNm': '',
            'cstrtSubwayNm': '',
            'cstrtStnNm': '',
        }
        payload = {
            'dma_pageInfo': {
                'pageNo': page_no,
                'pageSize': page_size,
                'bfPageNo': '' if page_no == 1 else page_no - 1,
                'startRowNo': '',
                'totalCnt': '' if page_no == 1 else str(total_cnt),
                'totalYn': 'Y' if page_no == 1 else 'N',
                'groupTotalCount': '',
            },
            'dma_srchGdsDtlSrchInfo': srch_info,
        }
        req = urllib.request.Request(
            DETAIL_API_URL,
            data=json.dumps(payload).encode('utf-8'),
            headers={
                'Content-Type': 'application/json;charset=UTF-8',
                'Accept': 'application/json',
                'Accept-Language': 'ko-KR,ko;q=0.9',
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36',
                'Referer': DETAIL_PAGE_URL,
                'Origin': 'https://www.courtauction.go.kr',
                'submissionid': 'mf_wfm_mainFrame_sbm_selectGdsDtlSrch',
                'X-Requested-With': 'XMLHttpRequest',
            },
        )
        try:
            resp = opener.open(req, timeout=20)
            body = json.loads(resp.read().decode('utf-8'))
        except Exception:
            break
        data = body.get('data') or {}
        if data.get('ipcheck') is False:
            break
        if total_cnt is None:
            total_cnt = int(data.get('dma_pageInfo', {}).get('totalCnt', 0))
        batch = data.get('dlt_srchResult') or []
        if not batch:
            break
        all_items.extend(batch)
        if len(all_items) >= total_cnt:
            break
        page_no += 1
        time.sleep(0.35)

    return all_items


def transform_item(item: dict, default_region: str, collected_at: str, source_type: str = 'result') -> dict:
    srn_sa_no = (item.get('srnSaNo') or item.get('printCsNo') or item.get('saNo') or '').strip()
    maemul_ser = str(item.get('maemulSer') or item.get('mokmulSer') or '1').strip()
    jiwon_nm = (item.get('jiwonNm') or item.get('cortOfcNm') or '').strip()
    case_display = srn_sa_no

    usg_nm = (item.get('dspslUsgNm') or TARGET_SUB).strip()
    purpose_full = f"{TARGET_CATEGORY}/{TARGET_MIDDLE}/{usg_nm}"

    region = (item.get('hjguSido') or default_region).strip()
    sigungu = (item.get('hjguSigu') or '').strip()
    address = clean_multiline(item.get('printSt') or item.get('userPrintSt')) or f"{region} {sigungu}".strip()

    conv_addr = clean_multiline(item.get('convAddr'))
    pjb_buld = clean_multiline(item.get('pjbBuldList'))
    detail = conv_addr or pjb_buld or '-'

    note = clean_multiline(item.get('mulBigo')) or '-'

    appraisal_price = parse_money(item.get('gamevalAmt'))
    minimum_price = parse_money(item.get('minmaePrice')) or parse_money(item.get('notifyMinmaePrice1'))
    sale_date = normalize_date(item.get('maeGiil') or item.get('dspslDxdyYmd'))

    winning_price = parse_money(item.get('maeAmt'))
    fail_count = int(item.get('yuchalCnt') or item.get('flbdNcnt') or 0)
    mul_stat = str(item.get('mulStatcd') or '').strip()

    # 물건상세검색(source_type == 'detail')이거나 상태코드가 '01'(진행/입찰예정)인 경우:
    # 재매각 물건에 과거 미납 낙찰가(maeAmt)가 남아있더라도 현재는 입찰예정 상태이므로 낙찰가를 비움
    if source_type == 'detail' or mul_stat == '01':
        result_status = '입찰예정'
        winning_price = None
    else:
        result_status = '유찰' if mul_stat == '03' else '매각'

    base = {
        'doc_id': item.get('docid') or f"{item.get('boCd', '')}_{srn_sa_no}_{maemul_ser}",
        'case_no': case_display,
        'raw_case_no': srn_sa_no,
        'item_no': maemul_ser,
        'court_name': jiwon_nm,
        'dept_name': (item.get('jpDeptNm') or '').strip(),
        'purpose': purpose_full,
        'purpose_lcl': TARGET_CATEGORY,
        'purpose_mcl': TARGET_MIDDLE,
        'purpose_scl': usg_nm,
        'region': region,
        'sigungu': sigungu,
        'address': address,
        'detail': detail,
        'note': note,
        'appraisal_price': appraisal_price,
        'minimum_price': minimum_price,
        'sale_date': sale_date,
        'result_status': result_status,
        'winning_price': winning_price,
        'fail_count': fail_count,
        'source_url': DETAIL_PAGE_URL if source_type == 'detail' else PAGE_URL,
        'collected_at': collected_at,
    }
    return enrich_row(base)


POSS_RLTN_MAP: dict[str, str] = {
    '01': '채무자(소유자)점유',
    '02': '임차인점유',
    '03': '채무자·임차인점유',
    '04': '제3자점유',
    '05': '공실/미사용',
    '06': '채무자·제3자점유',
    '07': '임차인·제3자점유',
    '08': '채무자·임차인·제3자점유',
    '09': '점유미상(폐문부재)',
    '10': '기타점유',
    '11': '채무자·임차인·기타점유',
    '12': '채무자·기타점유',
    '13': '임차인·기타점유',
}


def parse_date_from_text(text: str | None) -> str | None:
    if not text:
        return None
    s = str(text).strip()
    m = re.search(r'(\d{4})\s*[.\-/년]\s*(\d{1,2})\s*[.\-/월]\s*(\d{1,2})', s)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if 1970 <= y <= 2099 and 1 <= mo <= 12 and 1 <= d <= 31:
            return f"{y:04d}-{mo:02d}-{d:02d}"
    m8 = re.search(r'(\d{4})(\d{2})(\d{2})', s)
    if m8:
        y, mo, d = int(m8.group(1)), int(m8.group(2)), int(m8.group(3))
        if 1970 <= y <= 2099 and 1 <= mo <= 12 and 1 <= d <= 31:
            return f"{y:04d}-{mo:02d}-{d:02d}"
    return None


def parse_spec_and_curst_data(
    dxdy: dict,
    dstrt: list[dict],
    rlet_lst: list[dict],
    lser_lst: list[dict],
    item_seq: str = '1',
    item_note: str = '',
) -> dict[str, str]:
    wrt_ymd = normalize_date(dxdy.get('gdsSpcfcWrtYmd')) or ''
    senior_raw = clean_multiline(dxdy.get('tprtyRnkHypthcStngDts'))
    senior_ymd = parse_date_from_text(senior_raw)
    end_div_ymd = normalize_date(dstrt[0].get('dstrtDemnLstprdYmd')) if dstrt else ''
    end_div_ymd = end_div_ymd or ''

    # 비고 및 소멸되지 않는 권리 조합
    rights_parts: list[str] = []
    empty_tokens = {'', '-', '없음', '해당사항 없음', '해당사항없음', '해당없음', 'null', 'None'}
    ndstrc = clean_multiline(dxdy.get('ndstrcRghCtt'))
    sprfc = clean_multiline(dxdy.get('sprfcExstcDts'))
    spcfc_rmk = clean_multiline(dxdy.get('gdsSpcfcRmk'))
    gds_rmk = clean_multiline(dxdy.get('dspslGdsRmk'))

    has_surviving_right = False
    if ndstrc and ndstrc not in empty_tokens:
        rights_parts.append(f"[인수권리] {ndstrc}")
        has_surviving_right = True
    if sprfc and sprfc not in empty_tokens:
        rights_parts.append(f"[지상권] {sprfc}")
        has_surviving_right = True
    if spcfc_rmk and spcfc_rmk not in empty_tokens:
        rights_parts.append(spcfc_rmk)
    if gds_rmk and gds_rmk not in empty_tokens and gds_rmk != spcfc_rmk:
        rights_parts.append(gds_rmk)

    spec_rights_note = ' / '.join(rights_parts) if rights_parts else '-'

    # 해당 물건번호(objctSeq) 기준 필터링
    seq_matched_rlet = [x for x in rlet_lst if str(x.get('objctSeq') or x.get('dspslObjctSeq') or '') == str(item_seq)]
    active_rlet = seq_matched_rlet if seq_matched_rlet else rlet_lst

    seq_matched_lser = [x for x in lser_lst if str(x.get('objctSeq') or '') == str(item_seq)]
    active_lser = seq_matched_lser if seq_matched_lser else lser_lst

    # 임차인 목록에서 채무자/소유자 본인 제외하고 실제 임차인/점유자 정리
    tenants: list[dict] = []
    for t in active_lser:
        nm = clean_multiline(t.get('intrpsNm'))
        mvin = clean_multiline(t.get('mvinDtlCtt'))
        dpos = clean_multiline(t.get('lesDposDts'))
        mmrnt = clean_multiline(t.get('mmrntAmtDts'))
        cfm = clean_multiline(t.get('rgstryCrtcpCfmtnCtt'))
        part = clean_multiline(t.get('lesPartCtt'))
        if not nm and not mvin and not dpos:
            continue
        tenants.append({
            'name': nm or '임차인',
            'mvin': mvin,
            'mvin_ymd': parse_date_from_text(mvin),
            'dpos': dpos,
            'mmrnt': mmrnt,
            'cfm': cfm,
            'part': part,
        })

    has_senior_tenant = False
    has_unknown_tenant = False
    tenant_desc_list: list[str] = []

    for t in tenants:
        t_ymd = t['mvin_ymd']
        if t_ymd and senior_ymd:
            if t_ymd <= senior_ymd:
                rank_tag = '[선순위전입]'
                has_senior_tenant = True
            else:
                rank_tag = '[후순위]'
        else:
            rank_tag = '[전입확인]'
            has_unknown_tenant = True

        info_bits = []
        if t['mvin']:
            info_bits.append(f"전입 {t['mvin'].rstrip('.')}")
        else:
            info_bits.append("전입 미상")
        if t['dpos'] and t['dpos'] not in empty_tokens:
            info_bits.append(f"보증 {t['dpos']}")
        if t['mmrnt'] and t['mmrnt'] not in empty_tokens:
            info_bits.append(f"차임 {t['mmrnt']}")
        tenant_desc_list.append(f"{t['name']}{rank_tag}({' · '.join(info_bits)})")

    poss_cd = str(active_rlet[0].get('auctnPossRltnCd') or '') if active_rlet else ''
    poss_label = POSS_RLTN_MAP.get(poss_cd, '')
    raw_poss_ctt = str(active_rlet[0].get('gdsPossCtt') or '') if active_rlet else ''
    poss_ctt = clean_multiline(re.sub(r'<[^>]+>', ' ', raw_poss_ctt))

    if tenants:
        shown = ' / '.join(tenant_desc_list[:2])
        if len(tenant_desc_list) > 2:
            shown += f" 외 {len(tenant_desc_list) - 2}명"
        spec_tenant_summary = f"임차인 {len(tenants)}명 | {shown}"
    else:
        if '임차인이 없는' in poss_ctt or '채무자' in poss_ctt or '소유자' in poss_ctt:
            spec_tenant_summary = f"{poss_label or '채무자(소유자)점유'} · 전입세대 임차인 없음"
        elif '등재된 내역이 없음' in poss_ctt or '전입세대 없음' in poss_ctt:
            spec_tenant_summary = f"{poss_label or '점유미상(폐문부재)'} · 전입세대 내역 없음"
        elif poss_label or poss_ctt:
            short_ctt = poss_ctt[:48] + ('...' if len(poss_ctt) > 48 else '')
            spec_tenant_summary = f"{poss_label} · {short_ctt}" if (poss_label and short_ctt) else (poss_label or short_ctt)
        elif senior_raw or wrt_ymd:
            spec_tenant_summary = '등재 임차인 없음 (매각물건명세서 기준)'
        else:
            spec_tenant_summary = '-'

    combined_notes = f"{spec_rights_note} {item_note}"
    if any(kw in combined_notes for kw in ('유치권', '법정지상권', '대항력 있는', '대항력있는', '매수인 인수', '소멸되지')):
        if '대항력 포기' not in combined_notes and '대항력포기' not in combined_notes:
            has_surviving_right = True

    if '대항력 포기' in combined_notes or '대항력포기' in combined_notes:
        has_senior_tenant = False

    if has_senior_tenant or has_surviving_right:
        spec_opposing_power = '선순위·인수주의'
    elif len(tenants) > 0:
        if has_unknown_tenant:
            spec_opposing_power = '임차인있음(전입확인)'
        else:
            spec_opposing_power = '대항력없음(안전)'
    elif senior_raw or wrt_ymd or active_rlet:
        if poss_cd in ('02', '03', '07', '11', '13'):
            spec_opposing_power = '임차인있음(전입확인)'
        else:
            spec_opposing_power = '임차인없음(채무자/공실)'
    else:
        spec_opposing_power = '명세서미발급(신건등)'

    return {
        'spec_wrt_date': wrt_ymd,
        'spec_senior_date': senior_raw or '-',
        'spec_end_div_date': end_div_ymd or '-',
        'spec_opposing_power': spec_opposing_power,
        'spec_tenant_summary': spec_tenant_summary,
        'spec_rights_note': spec_rights_note,
        '_dxdy_stat': str(dxdy.get('auctnGdsStatCd') or '').strip(),
        '_dxdy_date': normalize_date(dxdy.get('dspslDxdyYmd')) or '',
        '_dxdy_win': parse_money(dxdy.get('dspslAmt')),
        '_dxdy_min': parse_money(dxdy.get('lwsDspslPrc')),
        '_dxdy_fail': int(dxdy.get('flbdNcnt') or 0),
    }


def _spec_worker_batch(batch_rows: list[dict]) -> dict[str, dict[str, str]]:
    """단일 HTTP Keep-Alive 연결을 재사용하여 배치 물건들의 매각물건명세서·현황조사서를 고속 수집"""
    results: dict[str, dict[str, str]] = {}
    ua = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36'

    def connect_session() -> tuple[http.client.HTTPSConnection, dict[str, str]]:
        conn = http.client.HTTPSConnection('www.courtauction.go.kr', timeout=15)
        conn.request('GET', '/pgj/index.on', headers={'User-Agent': ua, 'Connection': 'keep-alive'})
        resp0 = conn.getresponse()
        resp0.read()
        cookies = [v.split(';', 1)[0] for k, v in resp0.getheaders() if k.lower() == 'set-cookie']
        hdrs = {
            'User-Agent': ua,
            'Accept': 'application/json',
            'Content-Type': 'application/json;charset=UTF-8',
            'Origin': 'https://www.courtauction.go.kr',
            'X-Requested-With': 'XMLHttpRequest',
            'Connection': 'keep-alive',
            'Cookie': '; '.join(cookies),
        }
        return conn, hdrs

    conn = None
    base_headers: dict[str, str] = {}
    try:
        conn, base_headers = connect_session()
    except Exception:
        return results

    for r in batch_rows:
        case_no = str(r.get('case_no') or '')
        did = str(r.get('doc_id') or '')
        if len(did) < 21 or not did.startswith('B'):
            continue
        cort_cd = did[:7]
        cs_no = did[7:21]
        seq = str(r.get('item_no') or '1')

        dxdy: dict = {}
        dstrt: list[dict] = []
        rlet_lst: list[dict] = []
        lser_lst: list[dict] = []

        for attempt in range(2):
            try:
                if conn is None:
                    conn, base_headers = connect_session()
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
                    dxdy = dtl_res.get('dspslGdsDxdyInfo') or {}
                    dstrt = dtl_res.get('dstrtDemnInfo') or []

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
                    rlet_lst = curst_res.get('dlt_ordTsRlet') or []
                    lser_lst = curst_res.get('dlt_ordTsLserLtn') or []
                break
            except Exception:
                try:
                    if conn:
                        conn.close()
                except Exception:
                    pass
                conn = None
                time.sleep(0.3)

        parsed = parse_spec_and_curst_data(
            dxdy=dxdy,
            dstrt=dstrt,
            rlet_lst=rlet_lst,
            lser_lst=lser_lst,
            item_seq=seq,
            item_note=str(r.get('note') or ''),
        )
        results[case_no] = parsed
        time.sleep(0.05)

    try:
        if conn:
            conn.close()
    except Exception:
        pass
    return results


def enrich_rows_with_specifications(rows: list[dict], max_workers: int = 4) -> int:
    """
    입찰예정 물건 중 아직 매각물건명세서/임차인현황이 저장되지 않은 물건 및
    과거 매각기일이 지났으나 매각결과검색 기간(7~14일)을 벗어나 상태 갱신이 필요한 물건을 대상으로
    최선순위설정일(말소기준권리), 배당요구종기일, 임차인·점유현황, 대항력 유무 및 최신 기일 결과를 수집합니다.
    이미 명세서 데이터가 저장된 미래 입찰예정 물건은 재요청하지 않고 기존 데이터를 보존합니다.
    """
    today_ymd = datetime.now().strftime('%Y-%m-%d')
    targets: list[dict] = []
    for r in rows:
        status = str(r.get('result_status') or '')
        if not status.startswith('입찰예정'):
            continue
        sale_date = str(r.get('sale_date') or '')
        is_past_scheduled = bool(sale_date and sale_date < today_ymd)
        existing_power = str(r.get('spec_opposing_power') or '').strip()
        existing_senior = str(r.get('spec_senior_date') or '').strip()
        # 미래 입찰예정 물건 중 이미 유효한 매각물건명세서(말소기준권리 등)가 저장되어 있으면 스킵
        if (
            not is_past_scheduled
            and existing_power
            and existing_power not in ('', '-', '명세서미발급(신건등)')
            and existing_senior
            and existing_senior != '-'
        ):
            continue
        targets.append(r)

    if not targets:
        return 0

    # 유찰 1회 이상 물건을 우선 배치
    targets.sort(key=lambda x: (-int(x.get('fail_count') or 0), str(x.get('sale_date') or '')))

    num_workers = max(1, min(max_workers, len(targets)))
    batches: list[list[dict]] = [[] for _ in range(num_workers)]
    for idx, item in enumerate(targets):
        batches[idx % num_workers].append(item)

    merged_specs: dict[str, dict] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=num_workers) as executor:
        futures = [executor.submit(_spec_worker_batch, b) for b in batches if b]
        for fut in concurrent.futures.as_completed(futures):
            try:
                res = fut.result()
                merged_specs.update(res)
            except Exception:
                pass

    updated_cnt = 0
    spec_keys = (
        'spec_wrt_date',
        'spec_senior_date',
        'spec_end_div_date',
        'spec_opposing_power',
        'spec_tenant_summary',
        'spec_rights_note',
    )
    for r in rows:
        cno = str(r.get('case_no') or '')
        if cno in merged_specs:
            spec = merged_specs[cno]
            for k in spec_keys:
                v = spec.get(k)
                if v:
                    r[k] = v

            # 매각기일이 이미 지난 '입찰예정' 물건의 경우 사건상세(dxdy) 결과로 매각/유찰/차기일 상태 자동 보정
            sale_date = str(r.get('sale_date') or '')
            if str(r.get('result_status') or '').startswith('입찰예정') and sale_date and sale_date < today_ymd:
                dxdy_stat = str(spec.get('_dxdy_stat') or '')
                dxdy_date = str(spec.get('_dxdy_date') or '')
                dxdy_win = spec.get('_dxdy_win')
                dxdy_min = spec.get('_dxdy_min')
                dxdy_fail = int(spec.get('_dxdy_fail') or 0)

                if dxdy_win or dxdy_stat == '02':
                    r['result_status'] = '매각'
                    if dxdy_win:
                        r['winning_price'] = dxdy_win
                    if dxdy_date:
                        r['sale_date'] = dxdy_date
                    r['source_url'] = PAGE_URL
                elif dxdy_date and dxdy_date >= today_ymd:
                    r['sale_date'] = dxdy_date
                    r['result_status'] = '입찰예정'
                    if dxdy_min:
                        r['minimum_price'] = dxdy_min
                    r['fail_count'] = max(int(r.get('fail_count') or 0), dxdy_fail)
                else:
                    r['result_status'] = '유찰'
                    if dxdy_date and dxdy_date > sale_date:
                        r['sale_date'] = dxdy_date
                    r['fail_count'] = max(int(r.get('fail_count') or 0), dxdy_fail)
                    r['source_url'] = PAGE_URL
                enrich_row(r)

            updated_cnt += 1
    return updated_cnt


def save_rows_to_db(rows: list[dict]):
    init_db(reset=False)
    conn = sqlite3.connect(DB_PATH)
    allowed_regions = tuple(r_name for _, r_name in TARGET_REGIONS)
    placeholders = ','.join('?' for _ in allowed_regions)
    # 경기·충북·충남 외 지역 및 아파트 외 초기 테스트 레코드 정리
    conn.execute(
        f"DELETE FROM auction_records WHERE region NOT IN ({placeholders}) OR purpose NOT LIKE ?",
        (*allowed_regions, f"%{TARGET_SUB}%"),
    )
    for row in rows:
        conn.execute(
            '''
            INSERT INTO auction_records (
                doc_id, case_no, case_year, sale_year, item_no, court_name, purpose,
                region, sigungu, address, detail, note,
                appraisal_price, minimum_price, min_rate, sale_date,
                result_status, winning_price, sale_rate, fail_count,
                spec_wrt_date, spec_senior_date, spec_end_div_date,
                spec_opposing_power, spec_tenant_summary, spec_rights_note,
                lat, lng, source_file, source_url, collected_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(case_no) DO UPDATE SET
                doc_id = excluded.doc_id,
                case_year = excluded.case_year,
                sale_year = excluded.sale_year,
                item_no = excluded.item_no,
                court_name = excluded.court_name,
                purpose = excluded.purpose,
                region = excluded.region,
                sigungu = excluded.sigungu,
                address = COALESCE(NULLIF(excluded.address, ''), auction_records.address),
                detail = CASE
                    WHEN excluded.detail IS NOT NULL AND excluded.detail != '-' THEN excluded.detail
                    ELSE auction_records.detail
                END,
                note = CASE
                    WHEN excluded.note IS NOT NULL AND excluded.note != '-' THEN excluded.note
                    ELSE auction_records.note
                END,
                appraisal_price = COALESCE(excluded.appraisal_price, auction_records.appraisal_price),
                minimum_price = COALESCE(excluded.minimum_price, auction_records.minimum_price),
                min_rate = COALESCE(excluded.min_rate, auction_records.min_rate),
                sale_date = COALESCE(excluded.sale_date, auction_records.sale_date),
                result_status = excluded.result_status,
                winning_price = excluded.winning_price,
                sale_rate = excluded.sale_rate,
                fail_count = MAX(COALESCE(excluded.fail_count, 0), COALESCE(auction_records.fail_count, 0)),
                spec_wrt_date = COALESCE(NULLIF(excluded.spec_wrt_date, ''), auction_records.spec_wrt_date),
                spec_senior_date = CASE
                    WHEN excluded.spec_senior_date IS NOT NULL AND excluded.spec_senior_date NOT IN ('', '-') THEN excluded.spec_senior_date
                    ELSE auction_records.spec_senior_date
                END,
                spec_end_div_date = CASE
                    WHEN excluded.spec_end_div_date IS NOT NULL AND excluded.spec_end_div_date NOT IN ('', '-') THEN excluded.spec_end_div_date
                    ELSE auction_records.spec_end_div_date
                END,
                spec_opposing_power = CASE
                    WHEN excluded.spec_opposing_power IS NOT NULL AND excluded.spec_opposing_power != '' THEN excluded.spec_opposing_power
                    ELSE auction_records.spec_opposing_power
                END,
                spec_tenant_summary = CASE
                    WHEN excluded.spec_tenant_summary IS NOT NULL AND excluded.spec_tenant_summary NOT IN ('', '-') THEN excluded.spec_tenant_summary
                    ELSE auction_records.spec_tenant_summary
                END,
                spec_rights_note = CASE
                    WHEN excluded.spec_rights_note IS NOT NULL AND excluded.spec_rights_note NOT IN ('', '-') THEN excluded.spec_rights_note
                    ELSE auction_records.spec_rights_note
                END,
                lat = excluded.lat,
                lng = excluded.lng,
                source_url = excluded.source_url,
                collected_at = excluded.collected_at
            ''',
            (
                row.get('doc_id'),
                row.get('case_no'),
                row.get('case_year'),
                row.get('sale_year'),
                row.get('item_no'),
                row.get('court_name'),
                row.get('purpose'),
                row.get('region'),
                row.get('sigungu'),
                row.get('address'),
                row.get('detail'),
                row.get('note'),
                row.get('appraisal_price'),
                row.get('minimum_price'),
                row.get('min_rate'),
                row.get('sale_date'),
                row.get('result_status'),
                row.get('winning_price'),
                row.get('sale_rate'),
                row.get('fail_count'),
                row.get('spec_wrt_date'),
                row.get('spec_senior_date'),
                row.get('spec_end_div_date'),
                row.get('spec_opposing_power'),
                row.get('spec_tenant_summary'),
                row.get('spec_rights_note'),
                row.get('lat'),
                row.get('lng'),
                'court_live_results.json',
                row.get('source_url'),
                row.get('collected_at'),
            ),
        )
    conn.commit()
    conn.close()


def save_rows_to_csv(rows: list[dict]):
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        '사건번호', '사건연도', '매각연도', '관할법원', '용도', '시도', '시군구', '소재지', '내역', '비고',
        '감정평가액', '최저매각가격', '최저가율(%)', '매각기일', '매각결과', '매각대금', '매각가율(%)', '유찰횟수',
        '대항력/권리분석', '최선순위설정(말소기준)', '배당요구종기일', '임차인/점유현황', '명세서비고/인수권리'
    ]
    with RAW_CSV_PATH.open('w', newline='', encoding='utf-8-sig') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for r in rows:
            writer.writerow({
                '사건번호': r['case_no'],
                '사건연도': r.get('case_year') or '',
                '매각연도': r.get('sale_year') or '',
                '관할법원': r['court_name'],
                '용도': r['purpose'],
                '시도': r['region'],
                '시군구': r['sigungu'],
                '소재지': r['address'],
                '내역': r['detail'],
                '비고': r['note'],
                '감정평가액': r['appraisal_price'] or '',
                '최저매각가격': r['minimum_price'] or '',
                '최저가율(%)': r.get('min_rate') or '',
                '매각기일': r['sale_date'] or '',
                '매각결과': r['result_status'] or '',
                '매각대금': r['winning_price'] or '',
                '매각가율(%)': r.get('sale_rate') or '',
                '유찰횟수': r['fail_count'],
                '대항력/권리분석': r.get('spec_opposing_power') or '',
                '최선순위설정(말소기준)': r.get('spec_senior_date') or '',
                '배당요구종기일': r.get('spec_end_div_date') or '',
                '임차인/점유현황': r.get('spec_tenant_summary') or '',
                '명세서비고/인수권리': r.get('spec_rights_note') or '',
            })


def build_standalone_html(rows: list[dict], region_counts: dict[str, int], collected_at: str) -> str:
    rows_json = json.dumps(rows, ensure_ascii=False)
    coords_json = json.dumps(SIGUNGU_COORDS, ensure_ascii=False)
    detailed_provinces = load_detailed_province_polygons()
    provinces_json = json.dumps(detailed_provinces, ensure_ascii=False)
    subway_json = json.dumps(SUBWAY_LINES, ensure_ascii=False)
    highway_json = json.dumps(HIGHWAY_LINES, ensure_ascii=False)
    total_cnt = len(rows)
    sched_rows_py = [r for r in rows if str(r.get('result_status') or '').startswith('입찰예정')]
    sched_cnt = len(sched_rows_py)
    sold_cnt = sum(1 for r in rows if str(r.get('result_status') or '').startswith('매각'))
    failed_cnt = total_cnt - sched_cnt - sold_cnt
    concluded_cnt = sold_cnt + failed_cnt
    region_summary_str = ' · '.join(f"{k} {v}건" for k, v in region_counts.items())

    # 서버사이드 KPI 초기값 사전 계산 (모바일 네트워크 지연·CDN 차단 시에도 '-' 대신 즉시 데이터 표시)
    sold_rate_rows = [r for r in rows if r.get('sale_rate') is not None]
    if sold_rate_rows:
        init_avg_rate = f"{sum(float(r['sale_rate']) for r in sold_rate_rows) / len(sold_rate_rows):.1f}%"
        init_avg_rate_sub = f"매각금액 확인 {len(sold_rate_rows)}건 평균"
        tot_app = sum(float(r.get('appraisal_price') or 0) for r in sold_rate_rows)
        tot_win = sum(float(r.get('winning_price') or 0) for r in sold_rate_rows)
        init_weighted_rate = f"{(tot_win / tot_app * 100):.1f}%" if tot_app > 0 else "-"
        init_weighted_sub = f"총 낙찰액 {tot_win / 100000000:.1f}억 / 감정액 {tot_app / 100000000:.1f}억"
        s_rates = [float(r['sale_rate']) for r in sold_rate_rows]
        init_minmax_rate = f"{max(s_rates):.1f}% / {min(s_rates):.1f}%"
        init_minmax_sub = f"최고 {max(s_rates):.1f}% · 최저 {min(s_rates):.1f}%"
    else:
        init_avg_rate = "-"
        init_avg_rate_sub = "감정평가액 대비 낙찰가 비율"
        init_weighted_rate = "-"
        init_weighted_sub = "총 매각대금 ÷ 총 감정평가액"
        init_minmax_rate = "-"
        init_minmax_sub = "선택 조건 내 매각 물건 기준"

    init_sold_ratio = f"{(sold_cnt / concluded_cnt * 100):.1f}%" if concluded_cnt > 0 else "-"
    init_sold_ratio_sub = f"결과종료 {concluded_cnt}건 중 {sold_cnt}건 매각 / {failed_cnt}건 유찰" if concluded_cnt > 0 else "결과종료(매각+유찰) 중 매각 성사율"

    sched_new_cnt = sum(1 for r in sched_rows_py if int(r.get('fail_count') or 0) == 0)
    sched_fail1_cnt = sched_cnt - sched_new_cnt
    sched_under100_cnt = sum(1 for r in sched_rows_py if r.get('min_rate') is not None and float(r['min_rate']) < 100)
    sched_safe_cnt = sum(
        1 for r in sched_rows_py
        if r.get('spec_opposing_power') in ('임차인없음(채무자/공실)', '대항력없음(안전)')
    )
    sched_min_rows = [r for r in sched_rows_py if r.get('min_rate') is not None]
    sched_avg_min = f"{sum(float(r['min_rate']) for r in sched_min_rows) / len(sched_min_rows):.1f}%" if sched_min_rows else "-"
    init_sched_cnt_str = f"{sched_cnt}건"
    init_sched_sub = f"신건 {sched_new_cnt}건 · 유찰1회+ {sched_fail1_cnt}건 (예정 최저가율 {sched_avg_min})"

    all_min_rows = [r for r in rows if r.get('min_rate') is not None]
    all_avg_min = f"{sum(float(r['min_rate']) for r in all_min_rows) / len(all_min_rows):.1f}%" if all_min_rows else "-"
    init_total_cnt_str = f"{total_cnt}건"
    init_total_sub = f"예정 {sched_cnt} · 매각 {sold_cnt} · 유찰 {failed_cnt} (평균 최저가율 {all_avg_min})"

    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>대법원 법원경매 아파트 통합 대시보드 (상세검색 입찰예정 + 매각결과·매각가율)</title>
  <link rel="stylesheet" href="https://cdn.datatables.net/2.1.8/css/dataTables.dataTables.min.css" />
  <style>
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      padding: 20px;
      font-family: "Malgun Gothic", "Apple SD Gothic Neo", sans-serif;
      background: #f1f5f9;
      color: #0f172a;
    }}
    .container {{
      max-width: 1740px;
      margin: 0 auto;
      display: flex;
      flex-direction: column;
      gap: 18px;
    }}
    .card {{
      background: #ffffff;
      border: 1px solid #e2e8f0;
      border-radius: 14px;
      padding: 20px 24px;
      box-shadow: 0 2px 10px rgba(15, 23, 42, 0.04);
      min-width: 0;
      max-width: 100%;
    }}
    .table-responsive-wrap {{
      width: 100%;
      max-width: 100%;
      overflow-x: auto;
      -webkit-overflow-scrolling: touch;
    }}
    .header-bar {{
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      flex-wrap: wrap;
      gap: 14px;
    }}
    .header-title h1 {{
      margin: 0 0 6px 0;
      font-size: 1.48rem;
      color: #0f172a;
      letter-spacing: -0.02em;
    }}
    .header-sub {{
      font-size: 13px;
      color: #475569;
      line-height: 1.5;
    }}
    .pipeline-badges {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      align-items: center;
    }}
    .schedule-pill {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      background: #f0fdf4;
      border: 1px solid #bbf7d0;
      color: #166534;
      padding: 7px 13px;
      border-radius: 999px;
      font-size: 12px;
      font-weight: 700;
    }}
    .active-selection-banner {{
      display: inline-flex;
      align-items: center;
      gap: 8px;
      background: #eff6ff;
      border: 1px solid #bfdbfe;
      color: #1e40af;
      padding: 7px 14px;
      border-radius: 999px;
      font-size: 12.5px;
      font-weight: 700;
    }}
    /* 원클릭 진행/매각결과 모드 탭 */
    .quick-mode-bar {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 10px;
      margin-top: 14px;
      padding-top: 14px;
      border-top: 1px solid #e2e8f0;
    }}
    .mode-tabs {{
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
    }}
    .mode-tab-btn {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      border: 1px solid #cbd5e1;
      background: #f8fafc;
      color: #334155;
      padding: 8px 14px;
      border-radius: 10px;
      font-size: 13px;
      font-weight: 700;
      cursor: pointer;
      transition: all 0.15s;
    }}
    .mode-tab-btn:hover {{
      background: #eff6ff;
      border-color: #93c5fd;
      color: #1e40af;
    }}
    .mode-tab-btn.active {{
      background: #1e40af;
      color: #ffffff;
      border-color: #1e40af;
      box-shadow: 0 2px 8px rgba(30, 64, 175, 0.22);
    }}
    .mode-tab-btn .cnt-pill {{
      background: rgba(15, 23, 42, 0.08);
      color: inherit;
      padding: 2px 7px;
      border-radius: 999px;
      font-size: 11.5px;
      font-weight: 800;
    }}
    .mode-tab-btn.active .cnt-pill {{
      background: rgba(255, 255, 255, 0.24);
      color: #ffffff;
    }}
    /* 필터 바 */
    .filter-panel {{
      display: flex;
      gap: 10px;
      align-items: center;
      flex-wrap: wrap;
      background: #f8fafc;
      border: 1px solid #e2e8f0;
      border-radius: 12px;
      padding: 12px 16px;
      margin-top: 12px;
    }}
    .filter-group {{
      display: flex;
      align-items: center;
      gap: 6px;
      background: #ffffff;
      border: 1px solid #cbd5e1;
      border-radius: 8px;
      padding: 6px 10px;
    }}
    .filter-group label {{
      font-size: 12px;
      font-weight: 700;
      color: #334155;
      white-space: nowrap;
    }}
    .drilldown-sep {{
      color: #94a3b8;
      font-weight: bold;
      font-size: 12px;
    }}
    select {{
      border: 1px solid #cbd5e1;
      border-radius: 6px;
      padding: 5px 8px;
      font-size: 13px;
      background: #fff;
      color: #0f172a;
      cursor: pointer;
    }}
    .btn-reset {{
      border: 1px solid #94a3b8;
      background: #0f172a;
      color: #ffffff;
      border-radius: 8px;
      padding: 8px 14px;
      font-size: 13px;
      font-weight: 600;
      cursor: pointer;
      transition: all 0.15s;
    }}
    .btn-reset:hover {{
      background: #1e293b;
    }}
    /* KPI 요약 카드 그리드 (6열) */
    .kpi-grid {{
      display: grid;
      grid-template-columns: repeat(6, 1fr);
      gap: 12px;
    }}
    @media (max-width: 1400px) {{
      .kpi-grid {{ grid-template-columns: repeat(3, 1fr); }}
    }}
    @media (max-width: 860px) {{
      .kpi-grid {{ grid-template-columns: repeat(2, 1fr); }}
    }}
    .kpi-card {{
      background: #ffffff;
      border: 1px solid #e2e8f0;
      border-radius: 12px;
      padding: 15px 16px;
      box-shadow: 0 2px 6px rgba(15, 23, 42, 0.03);
      display: flex;
      flex-direction: column;
      justify-content: space-between;
    }}
    .kpi-card.highlight {{
      background: linear-gradient(135deg, #ecfdf5 0%, #ffffff 100%);
      border-color: #6ee7b7;
    }}
    .kpi-card.highlight-sched {{
      background: linear-gradient(135deg, #eff6ff 0%, #ffffff 100%);
      border-color: #93c5fd;
    }}
    .kpi-label {{
      font-size: 12px;
      font-weight: 700;
      color: #64748b;
      margin-bottom: 6px;
    }}
    .kpi-value {{
      font-size: 1.55rem;
      font-weight: 800;
      color: #0f172a;
      letter-spacing: -0.02em;
    }}
    .kpi-card.highlight .kpi-value {{
      color: #047857;
    }}
    .kpi-card.highlight-sched .kpi-value {{
      color: #1d4ed8;
    }}
    .kpi-sub {{
      font-size: 11.5px;
      color: #64748b;
      margin-top: 6px;
      line-height: 1.35;
    }}
    /* 지도 + 차트 2단 레이아웃 */
    .visual-grid {{
      display: grid;
      grid-template-columns: 1.08fr 0.92fr;
      gap: 18px;
    }}
    @media (max-width: 1280px) {{
      .visual-grid {{ grid-template-columns: 1fr; }}
    }}
    .section-head {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 10px;
      margin-bottom: 12px;
    }}
    .section-title {{
      font-size: 1.05rem;
      font-weight: 800;
      color: #0f172a;
      margin: 0;
    }}
    .map-region-tabs, .chart-tabs {{
      display: flex;
      gap: 6px;
      flex-wrap: wrap;
    }}
    .tab-btn {{
      border: 1px solid #cbd5e1;
      background: #f8fafc;
      color: #334155;
      padding: 6px 12px;
      border-radius: 8px;
      font-size: 12px;
      font-weight: 700;
      cursor: pointer;
      transition: all 0.15s;
    }}
    .tab-btn.active {{
      background: #1d4ed8;
      color: #ffffff;
      border-color: #1d4ed8;
    }}
    /* API Key 불필요 내장 SVG 지역모양/좌표 지도 */
    .svg-map-wrap {{
      position: relative;
      width: 100%;
      height: 540px;
      background: linear-gradient(180deg, #e0f2fe 0%, #f1f5f9 100%);
      border: 1px solid #cbd5e1;
      border-radius: 12px;
      overflow: hidden;
      user-select: none;
      cursor: grab;
    }}
    .svg-map-wrap.dragging {{
      cursor: grabbing;
    }}
    #koreaSvgMap {{
      width: 100%;
      height: 100%;
      display: block;
    }}
    .province-poly {{
      transition: fill 0.18s, fill-opacity 0.18s;
      cursor: pointer;
    }}
    .province-poly:hover {{
      filter: brightness(0.95);
    }}
    .context-poly {{
      pointer-events: none;
    }}
    .sgg-node-group {{
      cursor: pointer;
    }}
    .sgg-node-group:hover .sgg-badge-box {{
      stroke: #facc15;
      stroke-width: 2px;
    }}
    .map-tooltip {{
      position: absolute;
      pointer-events: none;
      background: rgba(15, 23, 42, 0.95);
      color: #ffffff;
      padding: 10px 14px;
      border-radius: 10px;
      font-size: 12px;
      line-height: 1.5;
      box-shadow: 0 8px 20px rgba(0, 0, 0, 0.25);
      border: 1px solid rgba(255, 255, 255, 0.15);
      z-index: 50;
      display: none;
      min-width: 195px;
    }}
    .map-overlay-guide {{
      position: absolute;
      top: 12px;
      left: 12px;
      background: rgba(255, 255, 255, 0.92);
      border: 1px solid #cbd5e1;
      border-radius: 8px;
      padding: 8px 12px;
      font-size: 12px;
      color: #334155;
      box-shadow: 0 2px 6px rgba(0,0,0,0.06);
      pointer-events: none;
      z-index: 20;
    }}
    .map-zoom-controls {{
      position: absolute;
      top: 12px;
      right: 12px;
      display: flex;
      flex-direction: column;
      gap: 6px;
      z-index: 25;
    }}
    .zoom-btn {{
      background: #ffffff;
      border: 1px solid #94a3b8;
      color: #0f172a;
      border-radius: 8px;
      padding: 6px 10px;
      font-size: 12px;
      font-weight: 800;
      cursor: pointer;
      box-shadow: 0 2px 6px rgba(15, 23, 42, 0.1);
      transition: all 0.12s;
    }}
    .zoom-btn:hover {{
      background: #eff6ff;
      border-color: #2563eb;
      color: #1d4ed8;
    }}
    .map-layer-toggles {{
      position: absolute;
      bottom: 12px;
      left: 12px;
      display: flex;
      gap: 6px;
      flex-wrap: wrap;
      z-index: 25;
      background: rgba(255, 255, 255, 0.94);
      border: 1px solid #cbd5e1;
      border-radius: 10px;
      padding: 6px 10px;
      box-shadow: 0 2px 8px rgba(15, 23, 42, 0.1);
    }}
    .layer-chk-label {{
      display: inline-flex;
      align-items: center;
      gap: 5px;
      font-size: 12px;
      font-weight: 700;
      color: #1e293b;
      cursor: pointer;
      padding: 2px 6px;
      border-radius: 6px;
      transition: background 0.12s;
    }}
    .layer-chk-label:hover {{
      background: #f1f5f9;
    }}
    .layer-chk-label input {{
      accent-color: #1d4ed8;
      cursor: pointer;
    }}
    .infra-node {{
      cursor: pointer;
    }}
    .infra-node:hover circle, .infra-node:hover rect {{
      stroke: #facc15;
      stroke-width: 2px;
    }}
    .map-legend {{
      display: flex;
      gap: 14px;
      flex-wrap: wrap;
      align-items: center;
      margin-top: 10px;
      font-size: 12px;
      color: #475569;
    }}
    .legend-item {{
      display: flex;
      align-items: center;
      gap: 5px;
    }}
    .legend-dot {{
      width: 12px;
      height: 12px;
      border-radius: 50%;
      display: inline-block;
    }}
    .chart-wrap {{
      position: relative;
      height: 365px;
      width: 100%;
    }}
    /* 시군구 요약 미니 테이블 */
    .sgg-summary-box {{
      margin-top: 12px;
      max-height: 175px;
      overflow-y: auto;
      border: 1px solid #e2e8f0;
      border-radius: 8px;
    }}
    .sgg-summary-table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 12px;
    }}
    .sgg-summary-table th {{
      position: sticky;
      top: 0;
      background: #f1f5f9;
      color: #334155;
      padding: 6px 10px;
      text-align: center;
      font-weight: 700;
      border-bottom: 1px solid #cbd5e1;
    }}
    .sgg-summary-table td {{
      padding: 6px 10px;
      border-bottom: 1px solid #f1f5f9;
      text-align: center;
      cursor: pointer;
    }}
    .sgg-summary-table tr:hover td {{
      background: #eff6ff;
    }}
    .sgg-summary-table tr.active-row td {{
      background: #dbeafe;
      font-weight: 700;
    }}
    /* 하단 DataTable */
    table.dataTable {{
      width: 100% !important;
      max-width: 100% !important;
      font-size: 12.5px;
      border-collapse: collapse;
      margin: 0 !important;
    }}
    table.dataTable thead th {{
      background: #f8fafc;
      color: #1e293b;
      font-weight: 700;
      font-size: 12px;
      padding: 9px 6px !important;
      border-bottom: 2px solid #cbd5e1;
      white-space: nowrap;
      text-align: center;
      line-height: 1.25;
    }}
    table.dataTable tbody td {{
      vertical-align: middle;
      padding: 8px 6px !important;
      overflow-wrap: anywhere;
    }}
    .cell-case {{
      font-weight: 700;
      color: #1e40af;
      white-space: nowrap;
      font-size: 12.5px;
    }}
    .cell-court {{
      display: block;
      font-size: 11px;
      color: #6b7280;
      font-weight: 400;
      margin-top: 2px;
      white-space: nowrap;
    }}
    .cell-purpose {{
      white-space: nowrap;
      font-size: 12px;
      font-weight: 700;
      color: #334155;
      text-align: center;
    }}
    .cell-purpose-sub {{
      display: block;
      font-size: 10.5px;
      font-weight: 400;
      color: #64748b;
    }}
    .cell-addr {{
      min-width: 140px;
      max-width: 220px;
      white-space: normal;
      line-height: 1.38;
      font-weight: 500;
      word-break: keep-all;
      overflow-wrap: break-word;
    }}
    .cell-detail {{
      min-width: 120px;
      max-width: 190px;
      white-space: normal;
      line-height: 1.38;
      color: #4b5563;
      font-size: 11.5px;
      word-break: keep-all;
      overflow-wrap: break-word;
    }}
    .cell-note {{
      min-width: 95px;
      max-width: 165px;
      white-space: normal;
      line-height: 1.35;
      color: #6b7280;
      font-size: 11.5px;
      word-break: keep-all;
      overflow-wrap: break-word;
    }}
    .cell-price {{
      text-align: right;
      font-variant-numeric: tabular-nums;
      white-space: nowrap;
      font-weight: 600;
      font-size: 12px;
    }}
    .cell-price.sold-price {{
      color: #047857;
      font-weight: 700;
    }}
    .sub-rate {{
      display: block;
      font-size: 10.5px;
      color: #64748b;
      font-weight: 500;
    }}
    .cell-date {{
      text-align: center;
      white-space: nowrap;
      font-size: 12px;
    }}
    .badge-status {{
      display: inline-block;
      padding: 3px 9px;
      border-radius: 999px;
      font-size: 11.5px;
      font-weight: 700;
      text-align: center;
      white-space: nowrap;
    }}
    .badge-sold {{
      background: #d1fae5;
      color: #065f46;
    }}
    .badge-scheduled {{
      background: #dbeafe;
      color: #1e40af;
    }}
    .badge-failed {{
      background: #fee2e2;
      color: #991b1b;
    }}
    .fail-sub {{
      display: block;
      font-size: 10.5px;
      color: #6b7280;
      margin-top: 2px;
      text-align: center;
      white-space: nowrap;
    }}
    .rate-box {{
      min-width: 82px;
      text-align: right;
      white-space: nowrap;
    }}
    .rate-num {{
      font-weight: 800;
      font-size: 12.5px;
    }}
    .rate-bar-bg {{
      width: 100%;
      height: 6px;
      background: #e2e8f0;
      border-radius: 999px;
      margin-top: 4px;
      overflow: hidden;
    }}
    .rate-bar-fill {{
      height: 100%;
      border-radius: 999px;
    }}
    .ref-rate-pill {{
      display: inline-block;
      font-size: 10.5px;
      font-weight: 700;
      color: #4f46e5;
      background: #eef2ff;
      border: 1px solid #c7d2fe;
      padding: 2px 6px;
      border-radius: 6px;
      margin-bottom: 2px;
    }}
    .ref-gap-sub {{
      display: block;
      font-size: 10.5px;
      color: #475569;
    }}
    .cell-spec {{
      min-width: 175px;
      max-width: 245px;
      white-space: normal;
      line-height: 1.38;
      font-size: 11.5px;
      color: #334155;
      word-break: keep-all;
      overflow-wrap: break-word;
    }}
    .spec-badge {{
      display: inline-block;
      padding: 2px 8px;
      border-radius: 6px;
      font-size: 11px;
      font-weight: 800;
      margin-bottom: 4px;
    }}
    .spec-safe-clean {{
      background: #dcfce7;
      color: #166534;
      border: 1px solid #86efac;
    }}
    .spec-safe-junior {{
      background: #dbeafe;
      color: #1e40af;
      border: 1px solid #93c5fd;
    }}
    .spec-warn-senior {{
      background: #fee2e2;
      color: #991b1b;
      border: 1px solid #fca5a5;
    }}
    .spec-check {{
      background: #fef3c7;
      color: #92400e;
      border: 1px solid #fde68a;
    }}
    .spec-none {{
      background: #f1f5f9;
      color: #64748b;
      border: 1px solid #cbd5e1;
    }}
    .spec-meta {{
      display: block;
      font-size: 11.5px;
      color: #0f172a;
      font-weight: 600;
      margin-bottom: 2px;
    }}
    .spec-tenant {{
      display: block;
      font-size: 11.5px;
      color: #334155;
    }}
    .spec-rmk {{
      display: block;
      font-size: 11px;
      color: #b45309;
      margin-top: 2px;
      font-weight: 600;
    }}
    /* 사건번호 클릭 링크 & 법원 경매상세정보 모달 */
    .case-link {{
      display: inline-flex;
      align-items: center;
      gap: 4px;
      color: #1d4ed8;
      font-weight: 800;
      text-decoration: none;
      padding: 2px 6px;
      margin: -2px -6px;
      border-radius: 6px;
      transition: all 0.15s;
      cursor: pointer;
    }}
    .case-link:hover {{
      background: #dbeafe;
      color: #1e3a8a;
      text-decoration: underline;
    }}
    .case-link-badge {{
      display: inline-block;
      font-size: 10px;
      font-weight: 700;
      background: #eff6ff;
      color: #2563eb;
      border: 1px solid #bfdbfe;
      padding: 1px 5px;
      border-radius: 4px;
    }}
    .addr-naver-link {{
      color: #0f172a;
      text-decoration: none;
      display: inline;
      border-radius: 4px;
      transition: color 0.15s, background-color 0.15s;
      cursor: pointer;
    }}
    .addr-naver-link:hover {{
      color: #047857;
      text-decoration: underline;
      background: #ecfdf5;
    }}
    .naver-land-badge {{
      display: inline-block;
      font-size: 10px;
      font-weight: 800;
      background: #ecfdf5;
      color: #03964a;
      border: 1px solid #86efac;
      padding: 0px 5px;
      border-radius: 4px;
      margin-left: 4px;
      vertical-align: middle;
      white-space: nowrap;
      line-height: 1.5;
    }}
    .btn-naver-land {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      background: #03c75a;
      color: #ffffff;
      border: none;
      padding: 8px 14px;
      border-radius: 8px;
      font-size: 12.5px;
      font-weight: 700;
      cursor: pointer;
      text-decoration: none;
      box-shadow: 0 2px 6px rgba(3, 199, 90, 0.25);
    }}
    .btn-naver-land:hover {{
      background: #02a94b;
    }}
    .modal-backdrop {{
      display: none;
      position: fixed;
      inset: 0;
      background: rgba(15, 23, 42, 0.62);
      z-index: 9999;
      align-items: center;
      justify-content: center;
      padding: 20px;
      backdrop-filter: blur(2px);
    }}
    .modal-backdrop.open {{
      display: flex;
    }}
    .modal-dialog {{
      background: #ffffff;
      width: 100%;
      max-width: 1080px;
      max-height: 90vh;
      border-radius: 16px;
      box-shadow: 0 20px 50px rgba(15, 23, 42, 0.3);
      display: flex;
      flex-direction: column;
      overflow: hidden;
      border: 1px solid #cbd5e1;
    }}
    .modal-header {{
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 12px;
      padding: 18px 24px;
      background: #0f172a;
      color: #ffffff;
    }}
    .modal-title-wrap h2 {{
      margin: 0 0 4px 0;
      font-size: 1.25rem;
      color: #ffffff;
      display: flex;
      align-items: center;
      gap: 10px;
      flex-wrap: wrap;
    }}
    .modal-sub {{
      font-size: 12.5px;
      color: #cbd5e1;
    }}
    .modal-close-btn {{
      background: rgba(255, 255, 255, 0.12);
      border: 1px solid rgba(255, 255, 255, 0.25);
      color: #ffffff;
      border-radius: 8px;
      padding: 6px 12px;
      font-size: 13px;
      font-weight: 700;
      cursor: pointer;
      white-space: nowrap;
    }}
    .modal-close-btn:hover {{
      background: rgba(255, 255, 255, 0.24);
    }}
    .modal-action-bar {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 10px;
      padding: 12px 24px;
      background: #eff6ff;
      border-bottom: 1px solid #bfdbfe;
    }}
    .modal-action-btns {{
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
    }}
    .btn-court-go {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      background: #1d4ed8;
      color: #ffffff;
      border: none;
      padding: 8px 14px;
      border-radius: 8px;
      font-size: 12.5px;
      font-weight: 700;
      cursor: pointer;
      text-decoration: none;
      box-shadow: 0 2px 6px rgba(29, 78, 216, 0.25);
    }}
    .btn-court-go:hover {{
      background: #1e40af;
    }}
    .btn-court-sub {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      background: #ffffff;
      color: #1e293b;
      border: 1px solid #94a3b8;
      padding: 8px 12px;
      border-radius: 8px;
      font-size: 12px;
      font-weight: 700;
      cursor: pointer;
      text-decoration: none;
    }}
    .btn-court-sub:hover {{
      background: #f8fafc;
      border-color: #64748b;
    }}
    .modal-body {{
      padding: 20px 24px;
      overflow-y: auto;
      display: flex;
      flex-direction: column;
      gap: 18px;
    }}
    .dtl-section-title {{
      font-size: 14px;
      font-weight: 800;
      color: #0f172a;
      margin: 0 0 8px 0;
      padding-left: 10px;
      border-left: 4px solid #2563eb;
      display: flex;
      align-items: center;
      justify-content: space-between;
    }}
    .dtl-grid-table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 12.5px;
    }}
    .dtl-grid-table th {{
      background: #f8fafc;
      color: #334155;
      font-weight: 700;
      padding: 9px 12px;
      border: 1px solid #cbd5e1;
      width: 15%;
      text-align: left;
      white-space: nowrap;
    }}
    .dtl-grid-table td {{
      padding: 9px 12px;
      border: 1px solid #cbd5e1;
      color: #0f172a;
      width: 35%;
      line-height: 1.45;
    }}
    .dtl-list-table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 12px;
    }}
    .dtl-list-table th {{
      background: #f1f5f9;
      color: #1e293b;
      font-weight: 700;
      padding: 8px 10px;
      border: 1px solid #cbd5e1;
      text-align: center;
      white-space: nowrap;
    }}
    .dtl-list-table td {{
      padding: 8px 10px;
      border: 1px solid #cbd5e1;
      text-align: center;
      line-height: 1.4;
    }}
    .copy-toast {{
      font-size: 12px;
      font-weight: 700;
      color: #047857;
      background: #d1fae5;
      border: 1px solid #6ee7b7;
      padding: 5px 10px;
      border-radius: 6px;
      display: none;
    }}
    .btn-mobile-link {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      background: linear-gradient(135deg, #2563eb 0%, #4f46e5 100%);
      color: #ffffff;
      border: none;
      padding: 8px 14px;
      border-radius: 999px;
      font-size: 12.5px;
      font-weight: 800;
      cursor: pointer;
      box-shadow: 0 2px 8px rgba(37, 99, 235, 0.28);
      transition: all 0.15s;
    }}
    .btn-mobile-link:hover {{
      transform: translateY(-1px);
      box-shadow: 0 4px 12px rgba(37, 99, 235, 0.38);
    }}
    .mobile-link-grid {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 16px;
    }}
    .mobile-link-card {{
      border: 1px solid #cbd5e1;
      border-radius: 12px;
      padding: 16px;
      background: #f8fafc;
      display: flex;
      flex-direction: column;
      align-items: center;
      text-align: center;
      gap: 10px;
    }}
    .mobile-url-box {{
      width: 100%;
      background: #ffffff;
      border: 1px solid #93c5fd;
      border-radius: 8px;
      padding: 8px 10px;
      font-family: Consolas, monospace;
      font-size: 13px;
      font-weight: 700;
      color: #1e40af;
      word-break: break-all;
    }}
    /* 스마트폰/태블릿 모바일 반응형 최적화 */
    @media (max-width: 768px) {{
      body {{
        padding: 10px;
      }}
      .card {{
        padding: 14px;
        border-radius: 12px;
      }}
      .header-title h1 {{
        font-size: 1.15rem;
      }}
      .mode-tabs {{
        flex-wrap: nowrap;
        overflow-x: auto;
        padding-bottom: 4px;
        -webkit-overflow-scrolling: touch;
      }}
      .mode-tab-btn {{
        white-space: nowrap;
        padding: 7px 11px;
        font-size: 12px;
      }}
      .filter-panel {{
        padding: 10px;
        gap: 8px;
      }}
      .filter-group {{
        width: 100%;
        flex-wrap: wrap;
      }}
      .kpi-grid {{
        grid-template-columns: repeat(2, 1fr);
        gap: 8px;
      }}
      .kpi-value {{
        font-size: 1.25rem;
      }}
      .svg-map-wrap {{
        height: 390px;
      }}
      .map-overlay-guide {{
        display: none;
      }}
      .modal-backdrop {{
        padding: 8px;
      }}
      .modal-dialog {{
        max-height: 94vh;
        border-radius: 12px;
      }}
      .modal-header, .modal-action-bar, .modal-body {{
        padding: 12px 14px;
      }}
      .dtl-grid-table th, .dtl-grid-table td {{
        display: block;
        width: 100%;
      }}
      .mobile-link-grid {{
        grid-template-columns: 1fr;
      }}
    }}
  </style>
</head>
<body>
  <div class="container">
    <!-- 상단 헤더 & 원클릭 상태 모드 탭 & 필터 -->
    <div class="card">
      <div class="header-bar">
        <div class="header-title">
          <h1>대법원 법원경매 아파트 통합 대시보드 (물건상세검색 입찰예정 + 매각물건명세서 + 매각결과·매각가율)</h1>
          <div class="header-sub">
            수집 지역: <strong>{region_summary_str} (총 {total_cnt}건 · 사건번호 중복제거)</strong> |
            상태 구성: <strong style="color:#1d4ed8;">입찰예정 {sched_cnt}건</strong> · <strong style="color:#047857;">매각완료 {sold_cnt}건</strong> · <strong style="color:#b91c1c;">유찰 {failed_cnt}건</strong> |
            용도: <strong>건물 &gt; 주거용건물 &gt; 아파트</strong> | 수집시각: {collected_at}
          </div>
        </div>
        <div class="pipeline-badges">
          <button type="button" class="btn-mobile-link" id="btnOpenMobileModal" title="스마트폰(LTE/5G/Wi-Fi)에서 접속할 수 있는 링크와 QR코드를 확인합니다">
            📱 모바일 접속 링크 &amp; QR코드
          </button>
          <div class="schedule-pill" title="매일 새벽 04:00 물건상세검색(입찰예정)·매각물건명세서 선행 수집 후 매각결과검색 병합, 기존 매각결과 영구 보존">
            ⏰ 매일 새벽 04:00 자동 수집 · 매각물건명세서 &amp; 기저장 매각결과 영구 보존
          </div>
          <div class="active-selection-banner" id="selectionBanner">
            현재 선택 지역: 전체 지역 (경기도·충청북도·충청남도)
          </div>
        </div>
      </div>

      <!-- 원클릭 진행상태 / 매각결과 빠른 전환 탭 -->
      <div class="quick-mode-bar">
        <div class="mode-tabs" id="quickModeTabs">
          <button type="button" class="mode-tab-btn active" data-result="" data-fail="" data-minrate="" data-rights="">
            📊 전체 통합 조회 <span class="cnt-pill" id="tabCntAll">{total_cnt}건</span>
          </button>
          <button type="button" class="mode-tab-btn" data-result="입찰예정" data-fail="" data-minrate="" data-rights="">
            📅 입찰예정 물건 (상세검색) <span class="cnt-pill" id="tabCntSched">{sched_cnt}건</span>
          </button>
          <button type="button" class="mode-tab-btn" data-result="입찰예정" data-fail="1+" data-minrate="" data-rights="">
            🔥 유찰 1회 이상 입찰예정 <span class="cnt-pill" id="tabCntSchedFail1">{sched_fail1_cnt}건</span>
          </button>
          <button type="button" class="mode-tab-btn" data-result="입찰예정" data-fail="" data-minrate="under100" data-rights="">
            📉 최저가율 100% 제외 입찰예정 <span class="cnt-pill" id="tabCntSchedUnder100">{sched_under100_cnt}건</span>
          </button>
          <button type="button" class="mode-tab-btn" data-result="입찰예정" data-fail="" data-minrate="" data-rights="안전물건">
            🛡️ 안전 입찰예정 (임차인없음·후순위) <span class="cnt-pill" id="tabCntSchedSafe">{sched_safe_cnt}건</span>
          </button>
          <button type="button" class="mode-tab-btn" data-result="결과합계" data-fail="" data-minrate="" data-rights="">
            🏆 매각결과 합계 (매각+유찰) <span class="cnt-pill" id="tabCntConcluded">{sold_cnt + failed_cnt}건</span>
          </button>
          <button type="button" class="mode-tab-btn" data-result="매각" data-fail="" data-minrate="" data-rights="">
            ✅ 매각완료 (낙찰가율 확인) <span class="cnt-pill" id="tabCntSold">{sold_cnt}건</span>
          </button>
          <button type="button" class="mode-tab-btn" data-result="유찰" data-fail="" data-minrate="" data-rights="">
            ⚠️ 유찰 (기일종료) <span class="cnt-pill" id="tabCntFailed">{failed_cnt}건</span>
          </button>
        </div>
      </div>

      <div class="filter-panel">
        <div class="filter-group">
          <label for="regionFilter">소재지(시/도)</label>
          <select id="regionFilter">
            <option value="">전체 ({total_cnt}건)</option>
            <option value="경기도">경기도 ({region_counts.get('경기도', 0)}건)</option>
            <option value="충청북도">충청북도 ({region_counts.get('충청북도', 0)}건)</option>
            <option value="충청남도">충청남도 ({region_counts.get('충청남도', 0)}건)</option>
          </select>
          <span class="drilldown-sep">&gt;</span>
          <label for="sigunguFilter">시/군/구</label>
          <select id="sigunguFilter">
            <option value="">시/군/구 전체</option>
          </select>
        </div>

        <div class="filter-group">
          <label for="caseYearFilter">사건연도</label>
          <select id="caseYearFilter">
            <option value="">전체 연도</option>
          </select>
          <span class="drilldown-sep">|</span>
          <label for="saleYearFilter">매각연도</label>
          <select id="saleYearFilter">
            <option value="">전체 연도</option>
          </select>
          <span class="drilldown-sep">&gt;</span>
          <label for="saleDateFilter">매각기일</label>
          <select id="saleDateFilter">
            <option value="">전체 일자</option>
          </select>
        </div>

        <div class="filter-group">
          <label for="resultFilter">진행/매각결과</label>
          <select id="resultFilter">
            <option value="">전체 (상세검색+결과검색)</option>
            <option value="입찰예정">입찰예정 (물건상세검색)</option>
            <option value="결과합계">매각결과 합계 (매각+유찰)</option>
            <option value="매각">매각완료 (낙찰)</option>
            <option value="유찰">유찰 (기일종료)</option>
          </select>
          <span class="drilldown-sep">|</span>
          <label for="failCountFilter">유찰횟수</label>
          <select id="failCountFilter">
            <option value="">유찰횟수 전체</option>
            <option value="0">신건 (유찰 0회)</option>
            <option value="1+">1회 이상 유찰 (명세서 완비)</option>
            <option value="2+">2회 이상 유찰</option>
            <option value="3+">3회 이상 유찰</option>
          </select>
          <span class="drilldown-sep">|</span>
          <label for="minRateFilter">최저가율</label>
          <select id="minRateFilter">
            <option value="">최저가율 전체</option>
            <option value="under100">📉 100% 제외 (감정가 미만 · 99% 이하)</option>
            <option value="le80">80% 이하 (20%+ 감가)</option>
            <option value="le70">70% 이하 (30%+ 감가)</option>
            <option value="le60">60% 이하 (40%+ 감가)</option>
            <option value="le50">50% 이하 (반값 이하)</option>
            <option value="only100">100% 이상 (감정가 동일)</option>
          </select>
          <span class="drilldown-sep">|</span>
          <label for="rightsFilter">권리/임차인(명세서)</label>
          <select id="rightsFilter">
            <option value="">권리/대항력 전체</option>
            <option value="안전물건">🛡️ 안전물건 합계 (임차인없음+대항력없음)</option>
            <option value="임차인없음(채무자/공실)">🟢 임차인없음 (채무자·소유자·공실)</option>
            <option value="대항력없음(안전)">🔵 대항력없음 (후순위 임차인·안전)</option>
            <option value="선순위·인수주의">🔴 선순위·인수주의 (대항력·인수권리 주의)</option>
            <option value="임차인있음(전입확인)">🟠 임차인있음 (전입일 확인필요)</option>
            <option value="명세서미발급(신건등)">⚪ 명세서미발급 (신건·과거결과)</option>
          </select>
        </div>

        <div class="filter-group" style="display:none;">
          <select id="lclFilter"><option value="건물" selected>건물</option></select>
          <select id="mclFilter"><option value="주거용건물" selected>주거용건물</option></select>
          <select id="sclFilter"><option value="아파트" selected>아파트</option></select>
        </div>

        <button type="button" class="btn-reset" id="resetBtn">필터 초기화</button>
      </div>
    </div>

    <!-- 핵심 KPI 6개 카드 (매각결과 지표 + 입찰예정 지표 통합) -->
    <div class="kpi-grid">
      <div class="kpi-card highlight">
        <div class="kpi-label">평균 매각가율 (건별 평균)</div>
        <div class="kpi-value" id="kpiAvgSaleRate">{init_avg_rate}</div>
        <div class="kpi-sub" id="kpiAvgSaleRateSub">{init_avg_rate_sub}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">총액기준 매각가율 (가중평균)</div>
        <div class="kpi-value" id="kpiWeightedRate">{init_weighted_rate}</div>
        <div class="kpi-sub" id="kpiWeightedRateSub">{init_weighted_sub}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">최고 / 최저 매각가율</div>
        <div class="kpi-value" id="kpiMinMaxRate">{init_minmax_rate}</div>
        <div class="kpi-sub" id="kpiMinMaxRateSub">{init_minmax_sub}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">매각률 (경매종료 대비 낙찰률)</div>
        <div class="kpi-value" id="kpiSoldRatio">{init_sold_ratio}</div>
        <div class="kpi-sub" id="kpiSoldRatioSub">{init_sold_ratio_sub}</div>
      </div>
      <div class="kpi-card highlight-sched">
        <div class="kpi-label">입찰예정 물건 (물건상세검색)</div>
        <div class="kpi-value" id="kpiSchedCount">{init_sched_cnt_str}</div>
        <div class="kpi-sub" id="kpiSchedCountSub">{init_sched_sub}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">전체 조회 물건 &amp; 평균 최저가율</div>
        <div class="kpi-value" id="kpiTotalCount">{init_total_cnt_str}</div>
        <div class="kpi-sub" id="kpiTotalCountSub">{init_total_sub}</div>
      </div>
    </div>

    <!-- 지도 시각화 & 시군구별 매각가율 차트 -->
    <div class="visual-grid">
      <!-- 좌측: 정밀 외곽경계 + 스크롤 확대 + 드래그 이동 SVG 지도 -->
      <div class="card">
        <div class="section-head">
          <h3 class="section-title">지역모양·좌표 매각가율 &amp; 입찰예정 지도 (휠 확대·드래그·클릭 필터)</h3>
          <div class="map-region-tabs">
            <button type="button" class="tab-btn active" data-region="">물건 중심 전체</button>
            <button type="button" class="tab-btn" data-region="경기도">경기도 확대</button>
            <button type="button" class="tab-btn" data-region="충청북도">충청북도 확대</button>
            <button type="button" class="tab-btn" data-region="충청남도">충청남도 확대</button>
          </div>
        </div>
        <div class="svg-map-wrap" id="svgMapContainer">
          <div class="map-overlay-guide">
            <strong>지도 조작 안내</strong><br>
            • <b>마우스 휠</b>: 커서 기준 확대 / 축소 (확대 시 밀집지역 상세 분리)<br>
            • <b>마우스 드래그</b>: 지도 화면 이동 (주변 서울·대전·세종·전북·경북 확인)<br>
            • <b>도 영역 / 시군구 배지 클릭</b>: 해당 지역 중심으로 확대 및 필터링
          </div>
          <div class="map-zoom-controls">
            <button type="button" class="zoom-btn" id="btnZoomIn" title="확대">+ 확대</button>
            <button type="button" class="zoom-btn" id="btnZoomOut" title="축소">- 축소</button>
            <button type="button" class="zoom-btn" id="btnZoomReset" title="물건 중심 위치로 초기화">🎯 물건 중심</button>
          </div>
          <div class="map-layer-toggles">
            <label class="layer-chk-label" title="수도권·충청권 지하철/광역전철/KTX 노선 및 주요 역 표시">
              <input type="checkbox" id="chkSubway" checked />
              <span>🚇 지하철·전철 노선/역</span>
            </label>
            <label class="layer-chk-label" title="경부·서해안·중부·영동·수도권제1순환 등 고속도로 및 IC/JC 표시">
              <input type="checkbox" id="chkHighway" checked />
              <span>🛣️ 고속도로 노선/IC</span>
            </label>
            <label class="layer-chk-label" title="확대하지 않아도 모든 역과 IC 이름을 항상 표시">
              <input type="checkbox" id="chkInfraLabels" />
              <span>🏷️ 역·IC 이름 전체표시</span>
            </label>
          </div>
          <svg id="koreaSvgMap" viewBox="115 110 560 560" preserveAspectRatio="xMidYMid meet"></svg>
          <div class="map-tooltip" id="mapTooltip"></div>
        </div>
        <div class="map-legend">
          <strong>배지 색상 범례:</strong>
          <span class="legend-item"><span class="legend-dot" style="background:#059669;"></span>매각가율 85%+</span>
          <span class="legend-item"><span class="legend-dot" style="background:#2563eb;"></span>75% ~ 85%</span>
          <span class="legend-item"><span class="legend-dot" style="background:#d97706;"></span>65% ~ 75%</span>
          <span class="legend-item"><span class="legend-dot" style="background:#dc2626;"></span>65% 미만</span>
          <span class="legend-item"><span class="legend-dot" style="background:#4f46e5;"></span>입찰예정 (매각결과 아직 없음)</span>
          <span class="legend-item"><span class="legend-dot" style="background:#64748b;"></span>유찰만 존재 (예정·매각 0건)</span>
          <span style="margin-left:6px;color:#94a3b8;">|</span>
          <strong>교통망:</strong>
          <span class="legend-item"><span style="display:inline-block;width:16px;height:3px;background:#0052A4;border-radius:2px;"></span>지하철(●역)</span>
          <span class="legend-item"><span style="display:inline-block;width:16px;height:4px;background:#dc2626;border:1px dashed #fde047;border-radius:2px;"></span>고속도로(◆IC)</span>
        </div>
      </div>

      <!-- 우측: 시군구별 매각가율 차트 & 요약표 -->
      <div class="card">
        <div class="section-head">
          <h3 class="section-title" id="chartTitle">시/군/구별 평균 매각가율 (%)</h3>
          <div class="chart-tabs">
            <button type="button" class="tab-btn active" data-chart="sigungu">시/군/구별 매각가율</button>
            <button type="button" class="tab-btn" data-chart="counts">시/군/구별 예정·매각·유찰 건수</button>
            <button type="button" class="tab-btn" data-chart="year">사건연도별 추이</button>
            <button type="button" class="tab-btn" data-chart="dist">매각가율 구간 분포</button>
          </div>
        </div>
        <div class="chart-wrap">
          <canvas id="rateChart"></canvas>
        </div>
        <div class="sgg-summary-box">
          <table class="sgg-summary-table">
            <thead>
              <tr>
                <th>시/도</th>
                <th>시/군/구 (클릭 선택)</th>
                <th>전체</th>
                <th style="color:#1d4ed8;">입찰예정</th>
                <th style="color:#047857;">매각</th>
                <th style="color:#b91c1c;">유찰</th>
                <th>평균 최저가율</th>
                <th>평균 매각가율</th>
              </tr>
            </thead>
            <tbody id="sggSummaryBody"></tbody>
          </table>
        </div>
      </div>
    </div>

    <!-- 하단 상세 DataTable -->
    <div class="card">
      <div class="section-head">
        <h3 class="section-title">사건번호별 물건상세(입찰예정) · 매각물건명세서(권리·임차인 분석) · 매각결과 통합 내역</h3>
      </div>
      <div class="table-responsive-wrap">
        <table id="auctionTable" class="display" style="width:100%">
          <thead>
            <tr>
              <th>사건번호</th>
              <th>용도</th>
              <th>소재지</th>
              <th>내역</th>
              <th>비고</th>
              <th>매각물건명세서<br><span style="font-size:10.5px;font-weight:600;color:#64748b;">(권리·임차인 분석)</span></th>
              <th>감정평가액</th>
              <th>최저매각가격</th>
              <th>매각기일</th>
              <th>진행/매각결과</th>
              <th>매각대금</th>
              <th>매각가율<br><span style="font-size:10.5px;font-weight:600;color:#64748b;">(지역낙찰참고)</span></th>
            </tr>
          </thead>
          <tbody></tbody>
        </table>
      </div>
    </div>
  </div>

  <!-- 대법원 법원경매 사건·물건 상세정보 실시간 모달 -->
  <div class="modal-backdrop" id="caseDetailModal">
    <div class="modal-dialog" role="dialog" aria-modal="true">
      <div class="modal-header">
        <div class="modal-title-wrap">
          <h2 id="mdlTitle">사건상세정보</h2>
          <div class="modal-sub" id="mdlSubTitle">-</div>
        </div>
        <button type="button" class="modal-close-btn" id="btnCloseModal">✕ 닫기 (ESC)</button>
      </div>
      <div class="modal-action-bar">
        <div class="modal-action-btns">
          <button type="button" class="btn-court-go" id="btnOpenCourtCaseSearch">
            🏛️ 대법원 경매사건검색 새창 열기 (사건번호 자동복사)
          </button>
          <button type="button" class="btn-naver-land" id="btnOpenNaverLand">
            🏠 네이버 부동산 시세·매물 보기
          </button>
          <button type="button" class="btn-court-sub" id="btnOpenCourtDirectPopup" title="현재 화면에 대법원 실시간 물건상세·기일내역·임차인현황·감정평가요항을 즉시 불러옵니다">
            🔄 대법원 실시간 상세정보 다시 불러오기
          </button>
          <button type="button" class="btn-court-sub" id="btnCopyCaseNo">
            📋 사건번호·소재지 복사
          </button>
        </div>
        <span class="copy-toast" id="mdlCopyToast">복사 완료!</span>
      </div>
      <div class="modal-body" id="mdlBodyContent"></div>
    </div>
  </div>

  <!-- 스마트폰/모바일 접속 링크 & QR코드 모달 -->
  <div class="modal-backdrop" id="mobileAccessModal">
    <div class="modal-dialog" style="max-width:780px;" role="dialog" aria-modal="true">
      <div class="modal-header">
        <div class="modal-title-wrap">
          <h2>📱 모바일(스마트폰·태블릿) 접속 링크 &amp; QR코드</h2>
          <div class="modal-sub">외부(5G/LTE) 또는 동일 Wi-Fi에서 아래 링크나 QR코드로 대시보드에 바로 접속할 수 있습니다</div>
        </div>
        <button type="button" class="modal-close-btn" id="btnCloseMobileModal">✕ 닫기</button>
      </div>
      <div class="modal-body" id="mobileModalBody"></div>
    </div>
  </div>

  <script src="https://code.jquery.com/jquery-3.7.1.min.js" crossorigin="anonymous"></script>
  <script src="https://cdn.datatables.net/2.1.8/js/dataTables.min.js" crossorigin="anonymous"></script>
  <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.4/dist/chart.umd.min.js" crossorigin="anonymous"></script>
  <script>
    // 모바일 외부망(LTE/5G/터널)에서 jQuery CDN이 지연되거나 차단될 때를 대비한 경량 Vanilla JS 호환 폴리필
    if (typeof window.jQuery === 'undefined') {{
      const MiniQ = function (sel) {{
        let els = [];
        if (!sel) els = [];
        else if (sel === document || sel === window) els = [sel];
        else if (typeof sel === 'string') {{
          if (sel.trim().startsWith('<')) {{
            const div = document.createElement('div');
            div.innerHTML = sel.trim();
            els = Array.from(div.children);
          }} else {{
            els = Array.from(document.querySelectorAll(sel));
          }}
        }} else if (sel instanceof Element || sel instanceof Document || sel instanceof Window) {{
          els = [sel];
        }} else if (sel.els) {{
          els = sel.els;
        }} else if (sel.length !== undefined) {{
          els = Array.from(sel);
        }}
        const api = {{
          els: els,
          length: els.length,
          ready: function (fn) {{
            if (document.readyState !== 'loading') setTimeout(fn, 0);
            else document.addEventListener('DOMContentLoaded', fn);
            return api;
          }},
          val: function (v) {{
            if (v === undefined) return els[0] ? els[0].value : '';
            els.forEach(e => {{ if (e) e.value = v; }});
            return api;
          }},
          text: function (t) {{
            if (t === undefined) return els[0] ? els[0].textContent : '';
            els.forEach(e => {{ if (e) e.textContent = t; }});
            return api;
          }},
          html: function (h) {{
            if (h === undefined) return els[0] ? els[0].innerHTML : '';
            els.forEach(e => {{ if (e) e.innerHTML = h; }});
            return api;
          }},
          attr: function (k, v) {{
            if (v === undefined) return els[0] ? els[0].getAttribute(k) : null;
            els.forEach(e => {{ if (e && e.setAttribute) e.setAttribute(k, v); }});
            return api;
          }},
          addClass: function (c) {{
            els.forEach(e => {{ if (e && e.classList) e.classList.add(c); }});
            return api;
          }},
          removeClass: function (c) {{
            els.forEach(e => {{ if (e && e.classList) e.classList.remove(c); }});
            return api;
          }},
          toggleClass: function (c, state) {{
            els.forEach(e => {{
              if (!e || !e.classList) return;
              if (state === undefined) e.classList.toggle(c);
              else if (state) e.classList.add(c);
              else e.classList.remove(c);
            }});
            return api;
          }},
          hasClass: function (c) {{
            return !!(els[0] && els[0].classList && els[0].classList.contains(c));
          }},
          each: function (fn) {{
            els.forEach((e, idx) => fn.call(e, idx, e));
            return api;
          }},
          find: function (subSel) {{
            const found = [];
            els.forEach(e => {{
              if (e && e.querySelectorAll) found.push(...Array.from(e.querySelectorAll(subSel)));
            }});
            return MiniQ(found);
          }},
          on: function (evt, fn) {{
            const evts = String(evt).split(/\\s+/);
            els.forEach(e => {{
              if (!e || !e.addEventListener) return;
              evts.forEach(ev => {{
                if (ev) e.addEventListener(ev, function (event) {{ fn.call(e, event); }});
              }});
            }});
            return api;
          }}
        }};
        return api;
      }};
      window.$ = window.jQuery = MiniQ;
    }}
    const auctionRows = {rows_json};
    const sigunguCoords = {coords_json};
    const DETAILED_PROVINCES = {provinces_json};
    const SUBWAY_LINES = {subway_json};
    const HIGHWAY_LINES = {highway_json};

    let showSubwayLayer = true;
    let showHighwayLayer = true;
    let showAllInfraLabels = false;

    const PROVINCE_STYLE = {{
      '경기도': {{ fill: '#dbeafe', activeFill: '#bfdbfe', stroke: '#2563eb' }},
      '충청북도': {{ fill: '#dcfce7', activeFill: '#bbf7d0', stroke: '#059669' }},
      '충청남도': {{ fill: '#fef3c7', activeFill: '#fde68a', stroke: '#d97706' }}
    }};

    // 시/군/구별 전체 누적 평균 매각가율 사전 계산 (입찰예정 물건 조회 시 지역 낙찰가율 참고치로 활용)
    const globalSggRefMap = {{}};
    (function buildGlobalSggRef() {{
      const tmp = {{}};
      auctionRows.forEach(r => {{
        const k = `${{r.region}}|${{r.sigungu || '기타'}}`;
        if (!tmp[k]) tmp[k] = {{ sum: 0, cnt: 0 }};
        if (r.sale_rate !== null && r.sale_rate !== undefined) {{
          tmp[k].sum += Number(r.sale_rate);
          tmp[k].cnt += 1;
        }}
      }});
      Object.keys(tmp).forEach(k => {{
        globalSggRefMap[k] = tmp[k].cnt > 0 ? Number((tmp[k].sum / tmp[k].cnt).toFixed(1)) : null;
      }});
    }})();

    // 위경도 -> SVG 평면 좌표 변환 (전북·경북·강원·서울 포함 전체 기준)
    const LON_MIN = 125.60, LON_MAX = 129.60;
    const LAT_MIN = 35.30, LAT_MAX = 38.65;
    const SVG_W = 1000, SVG_H = 1000;

    function projectCoord(lat, lng) {{
      const x = ((lng - LON_MIN) / (LON_MAX - LON_MIN)) * (SVG_W - 60) + 30;
      const y = ((LAT_MAX - lat) / (LAT_MAX - LAT_MIN)) * (SVG_H - 60) + 30;
      return [Number(x.toFixed(1)), Number(y.toFixed(1))];
    }}

    // 특정 도(시/도) 외곽선 폴리곤 및 소속 물건 좌표를 기반으로 지역 중심 확대 뷰박스 계산
    function computeProvinceViewBox(regionName, pad = 28) {{
      const pData = DETAILED_PROVINCES[regionName];
      let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
      if (pData && pData.rings) {{
        pData.rings.forEach(ring => {{
          ring.forEach(([lat, lng]) => {{
            const [x, y] = projectCoord(lat, lng);
            if (x < minX) minX = x;
            if (x > maxX) maxX = x;
            if (y < minY) minY = y;
            if (y > maxY) maxY = y;
          }});
        }});
      }}
      auctionRows.forEach(r => {{
        if (r.region === regionName && r.lat && r.lng) {{
          const [x, y] = projectCoord(r.lat, r.lng);
          if (x < minX) minX = x;
          if (x > maxX) maxX = x;
          if (y < minY) minY = y;
          if (y > maxY) maxY = y;
        }}
      }});
      if (!isFinite(minX)) return {{ x: 140, y: 140, w: 540, h: 530 }};
      const cx = (minX + maxX) / 2;
      const cy = (minY + maxY) / 2;
      const span = Math.max(maxX - minX + pad * 2, maxY - minY + pad * 2, 220);
      return {{
        x: Number((cx - span / 2).toFixed(1)),
        y: Number((cy - span / 2).toFixed(1)),
        w: Number(span.toFixed(1)),
        h: Number(span.toFixed(1))
      }};
    }}

    // 전체 경매 물건(경기·충북·충남)이 한눈에 중앙에 들어오는 물건 중심 뷰박스 계산
    function computeAllItemsViewBox() {{
      let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
      auctionRows.forEach(r => {{
        if (r.lat && r.lng) {{
          const [x, y] = projectCoord(r.lat, r.lng);
          if (x < minX) minX = x;
          if (x > maxX) maxX = x;
          if (y < minY) minY = y;
          if (y > maxY) maxY = y;
        }}
      }});
      if (!isFinite(minX)) return {{ x: 115, y: 125, w: 620, h: 620 }};
      const cx = (minX + maxX) / 2;
      const cy = (minY + maxY) / 2;
      const span = Math.max(maxX - minX + 110, maxY - minY + 110, 520);
      return {{
        x: Number((cx - span / 2).toFixed(1)),
        y: Number((cy - span / 2).toFixed(1)),
        w: Number(span.toFixed(1)),
        h: Number(span.toFixed(1))
      }};
    }}

    // 웹 진입 시 물건이 위치한 경기·충북·충남 중심 기본 뷰박스
    const DEFAULT_ITEMS_VIEWBOX = computeAllItemsViewBox();
    let currentViewBox = {{ ...DEFAULT_ITEMS_VIEWBOX }};
    let isDraggingMap = false;
    let dragStartClient = {{ x: 0, y: 0 }};
    let dragStartViewBox = {{ ...DEFAULT_ITEMS_VIEWBOX }};
    let didDragMove = false;

    function ringToPointsAttr(ring) {{
      return ring.map(([lat, lng]) => projectCoord(lat, lng).join(',')).join(' ');
    }}

    let dataTableInstance = null;
    let rateChartInstance = null;
    let currentChartMode = 'sigungu';

    function formatPrice(value) {{
      if (value === null || value === undefined || value === '' || Number(value) <= 0) return '-';
      return Number(value).toLocaleString('ko-KR') + '원';
    }}

    function escapeHtml(str) {{
      if (!str) return '';
      return String(str)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;');
    }}

    function getRateColor(rate) {{
      if (rate === null || rate === undefined || isNaN(rate)) return '#64748b';
      if (rate >= 85) return '#059669';
      if (rate >= 75) return '#2563eb';
      if (rate >= 65) return '#d97706';
      return '#dc2626';
    }}

    function getBadgeColorForStat(stat) {{
      if (stat.avgSaleRate !== null && stat.avgSaleRate !== undefined) {{
        return getRateColor(stat.avgSaleRate);
      }}
      // 매각완료 건이 아직 없으나 입찰예정 물건이 존재하는 시/군/구는 인디고 블루(#4f46e5)로 표시
      if (stat.scheduled > 0) {{
        return '#4f46e5';
      }}
      // 입찰예정도 없고 매각도 없이 오직 유찰만 존재하는 경우에만 슬레이트 회색(#64748b) 표시
      return '#64748b';
    }}

    function getBadgeTextForStat(stat) {{
      if (stat.avgSaleRate !== null && stat.avgSaleRate !== undefined) {{
        return `${{stat.avgSaleRate}}%`;
      }}
      if (stat.scheduled > 0) {{
        return `예정(${{stat.scheduled}}건)`;
      }}
      return `유찰(${{stat.failed}}건)`;
    }}

    function initYearFilters() {{
      const caseYears = Array.from(new Set(auctionRows.map(r => r.case_year).filter(Boolean))).sort((a, b) => b.localeCompare(a));
      const saleYears = Array.from(new Set(auctionRows.map(r => r.sale_year).filter(Boolean))).sort((a, b) => b.localeCompare(a));

      const cySel = document.getElementById('caseYearFilter');
      cySel.innerHTML = '<option value="">사건연도 전체</option>' +
        caseYears.map(y => {{
          const cnt = auctionRows.filter(r => r.case_year === y).length;
          return `<option value="${{y}}">${{y}}년 (${{y}}타경 · ${{cnt}}건)</option>`;
        }}).join('');

      const sySel = document.getElementById('saleYearFilter');
      sySel.innerHTML = '<option value="">매각연도 전체</option>' +
        saleYears.map(y => {{
          const cnt = auctionRows.filter(r => r.sale_year === y).length;
          return `<option value="${{y}}">${{y}}년 (${{cnt}}건)</option>`;
        }}).join('');

      const saleDates = Array.from(new Set(auctionRows.map(r => r.sale_date).filter(Boolean))).sort((a, b) => b.localeCompare(a));
      const sdSel = document.getElementById('saleDateFilter');
      if (sdSel) {{
        sdSel.innerHTML = '<option value="">매각기일 전체</option>' +
          saleDates.map(d => {{
            const cnt = auctionRows.filter(r => r.sale_date === d).length;
            return `<option value="${{d}}">${{d}} (${{cnt}}건)</option>`;
          }}).join('');
      }}
    }}

    function populateSigungu() {{
      const regionVal = $('#regionFilter').val();
      const sigunguSet = new Set();
      auctionRows.forEach(r => {{
        if ((!regionVal || r.region === regionVal) && r.sigungu) {{
          sigunguSet.add(r.sigungu);
        }}
      }});
      const sorted = Array.from(sigunguSet).sort((a, b) => a.localeCompare(b, 'ko'));
      const sel = document.getElementById('sigunguFilter');
      const prevVal = sel.value;
      sel.innerHTML = '<option value="">시/군/구 전체</option>' +
        sorted.map(s => `<option value="${{escapeHtml(s)}}">${{escapeHtml(s)}}</option>`).join('');
      if (sorted.includes(prevVal)) {{
        sel.value = prevVal;
      }} else {{
        sel.value = '';
      }}
    }}

    function getFilteredRows(ignoreSigungu = false, ignoreRegion = false, ignoreStatus = false) {{
      const regionVal = ignoreRegion ? '' : $('#regionFilter').val();
      const sigunguVal = ignoreSigungu ? '' : $('#sigunguFilter').val();
      const caseYearVal = $('#caseYearFilter').val();
      const saleYearVal = $('#saleYearFilter').val();
      const saleDateVal = $('#saleDateFilter').val();
      const lclVal = $('#lclFilter').val();
      const mclVal = $('#mclFilter').val();
      const sclVal = $('#sclFilter').val();
      const resultVal = ignoreStatus ? '' : $('#resultFilter').val();
      const failVal = ignoreStatus ? '' : $('#failCountFilter').val();
      const minRateVal = ignoreStatus ? '' : ($('#minRateFilter').val() || '');
      const rightsVal = ignoreStatus ? '' : $('#rightsFilter').val();

      return auctionRows.filter(row => {{
        const regionOk = !regionVal || row.region === regionVal;
        const sigunguOk = !sigunguVal || row.sigungu === sigunguVal;
        const cyOk = !caseYearVal || row.case_year === caseYearVal;
        const syOk = !saleYearVal || row.sale_year === saleYearVal;
        const sdOk = !saleDateVal || row.sale_date === saleDateVal;
        const lclOk = !lclVal || row.purpose_lcl === lclVal || (row.purpose && row.purpose.includes(lclVal));
        const mclOk = !mclVal || row.purpose_mcl === mclVal || (row.purpose && row.purpose.includes(mclVal));
        const sclOk = !sclVal || row.purpose_scl === sclVal || (row.purpose && row.purpose.includes(sclVal));

        let resultOk = true;
        if (resultVal === '결과합계') {{
          resultOk = row.result_status.startsWith('매각') || row.result_status === '유찰';
        }} else if (resultVal) {{
          resultOk = row.result_status.startsWith(resultVal);
        }}

        let failOk = true;
        const fc = Number(row.fail_count || 0);
        if (failVal === '0') failOk = fc === 0;
        else if (failVal === '1+') failOk = fc >= 1;
        else if (failVal === '2+') failOk = fc >= 2;
        else if (failVal === '3+') failOk = fc >= 3;

        let minRateOk = true;
        const mr = (row.min_rate !== null && row.min_rate !== undefined && row.min_rate !== '') ? Number(row.min_rate) : null;
        if (minRateVal === 'under100') minRateOk = mr !== null && mr < 100;
        else if (minRateVal === 'le80') minRateOk = mr !== null && mr <= 80;
        else if (minRateVal === 'le70') minRateOk = mr !== null && mr <= 70;
        else if (minRateVal === 'le60') minRateOk = mr !== null && mr <= 60;
        else if (minRateVal === 'le50') minRateOk = mr !== null && mr <= 50;
        else if (minRateVal === 'only100') minRateOk = mr !== null && mr >= 100;

        let rightsOk = true;
        const pwr = row.spec_opposing_power || '명세서미발급(신건등)';
        if (rightsVal === '안전물건') {{
          rightsOk = pwr === '임차인없음(채무자/공실)' || pwr === '대항력없음(안전)';
        }} else if (rightsVal) {{
          rightsOk = pwr === rightsVal;
        }}

        return regionOk && sigunguOk && cyOk && syOk && sdOk && lclOk && mclOk && sclOk && resultOk && failOk && minRateOk && rightsOk;
      }});
    }}

    function aggregateBySigungu(rows) {{
      const map = new Map();
      rows.forEach(r => {{
        const key = `${{r.region}}|${{r.sigungu || '기타'}}`;
        if (!map.has(key)) {{
          map.set(key, {{
            region: r.region,
            sigungu: r.sigungu || '기타',
            lat: r.lat,
            lng: r.lng,
            total: 0,
            scheduled: 0,
            sold: 0,
            failed: 0,
            rateSum: 0,
            rateCount: 0,
            minRateSum: 0,
            minRateCount: 0,
            appraisalSum: 0,
            winningSum: 0
          }});
        }}
        const g = map.get(key);
        g.total += 1;
        if (r.result_status.startsWith('입찰예정')) {{
          g.scheduled += 1;
        }} else if (r.result_status.startsWith('매각')) {{
          g.sold += 1;
        }} else {{
          g.failed += 1;
        }}
        if (r.sale_rate !== null && r.sale_rate !== undefined) {{
          g.rateSum += Number(r.sale_rate);
          g.rateCount += 1;
          g.appraisalSum += Number(r.appraisal_price || 0);
          g.winningSum += Number(r.winning_price || 0);
        }}
        if (r.min_rate !== null && r.min_rate !== undefined) {{
          g.minRateSum += Number(r.min_rate);
          g.minRateCount += 1;
        }}
      }});

      const list = Array.from(map.values()).map(g => {{
        const key = `${{g.region}}|${{g.sigungu}}`;
        return {{
          ...g,
          avgSaleRate: g.rateCount > 0 ? Number((g.rateSum / g.rateCount).toFixed(1)) : null,
          refSaleRate: globalSggRefMap[key] !== undefined ? globalSggRefMap[key] : null,
          weightedSaleRate: g.appraisalSum > 0 ? Number((g.winningSum / g.appraisalSum * 100).toFixed(1)) : null,
          avgMinRate: g.minRateCount > 0 ? Number((g.minRateSum / g.minRateCount).toFixed(1)) : null
        }};
      }});

      return list.sort((a, b) => {{
        if (b.avgSaleRate === null && a.avgSaleRate === null) {{
          if (b.scheduled !== a.scheduled) return b.scheduled - a.scheduled;
          return b.total - a.total;
        }}
        if (b.avgSaleRate === null) return -1;
        if (a.avgSaleRate === null) return 1;
        return b.avgSaleRate - a.avgSaleRate;
      }});
    }}

    function aggregateByProvince(rows) {{
      const map = {{}};
      ['경기도', '충청북도', '충청남도'].forEach(p => {{
        map[p] = {{ total: 0, scheduled: 0, sold: 0, failed: 0, rateSum: 0, rateCount: 0, avgRate: null }};
      }});
      rows.forEach(r => {{
        if (!map[r.region]) return;
        map[r.region].total += 1;
        if (r.result_status.startsWith('입찰예정')) map[r.region].scheduled += 1;
        else if (r.result_status.startsWith('매각')) map[r.region].sold += 1;
        else map[r.region].failed += 1;
        if (r.sale_rate !== null && r.sale_rate !== undefined) {{
          map[r.region].rateSum += Number(r.sale_rate);
          map[r.region].rateCount += 1;
        }}
      }});
      Object.keys(map).forEach(p => {{
        if (map[p].rateCount > 0) {{
          map[p].avgRate = Number((map[p].rateSum / map[p].rateCount).toFixed(1));
        }}
      }});
      return map;
    }}

    function updateQuickModeTabCounts() {{
      const baseRows = getFilteredRows(false, false, true);
      const allCnt = baseRows.length;
      const schedRows = baseRows.filter(r => r.result_status.startsWith('입찰예정'));
      const schedFail1Cnt = schedRows.filter(r => Number(r.fail_count || 0) >= 1).length;
      const schedUnder100Cnt = schedRows.filter(r => r.min_rate !== null && r.min_rate !== undefined && Number(r.min_rate) < 100).length;
      const schedSafeCnt = schedRows.filter(r => r.spec_opposing_power === '임차인없음(채무자/공실)' || r.spec_opposing_power === '대항력없음(안전)').length;
      const soldCnt = baseRows.filter(r => r.result_status.startsWith('매각')).length;
      const failCnt = baseRows.filter(r => r.result_status === '유찰').length;

      $('#tabCntAll').text(`${{allCnt}}건`);
      $('#tabCntSched').text(`${{schedRows.length}}건`);
      $('#tabCntSchedFail1').text(`${{schedFail1Cnt}}건`);
      $('#tabCntSchedUnder100').text(`${{schedUnder100Cnt}}건`);
      $('#tabCntSchedSafe').text(`${{schedSafeCnt}}건`);
      $('#tabCntConcluded').text(`${{soldCnt + failCnt}}건`);
      $('#tabCntSold').text(`${{soldCnt}}건`);
      $('#tabCntFailed').text(`${{failCnt}}건`);

      const curRes = $('#resultFilter').val();
      const curFail = $('#failCountFilter').val();
      const curMinRate = $('#minRateFilter').val() || '';
      const curRights = $('#rightsFilter').val();
      $('#quickModeTabs .mode-tab-btn').each(function () {{
        const btnRes = $(this).attr('data-result') || '';
        const btnFail = $(this).attr('data-fail') || '';
        const btnMinRate = $(this).attr('data-minrate') || '';
        const btnRights = $(this).attr('data-rights') || '';
        $(this).toggleClass('active', btnRes === curRes && btnFail === curFail && btnMinRate === curMinRate && btnRights === curRights);
      }});
    }}

    function updateKPIs(filtered) {{
      updateQuickModeTabCounts();

      const total = filtered.length;
      const soldRows = filtered.filter(r => r.sale_rate !== null && r.sale_rate !== undefined);
      const soldCnt = filtered.filter(r => r.result_status.startsWith('매각')).length;
      const schedRows = filtered.filter(r => r.result_status.startsWith('입찰예정'));
      const schedCnt = schedRows.length;
      const failCnt = total - soldCnt - schedCnt;
      const concludedCnt = soldCnt + failCnt;

      if (soldRows.length > 0) {{
        const avgRate = (soldRows.reduce((s, r) => s + Number(r.sale_rate), 0) / soldRows.length).toFixed(1);
        const totalAppraisal = soldRows.reduce((s, r) => s + Number(r.appraisal_price || 0), 0);
        const totalWinning = soldRows.reduce((s, r) => s + Number(r.winning_price || 0), 0);
        const weightedRate = totalAppraisal > 0 ? (totalWinning / totalAppraisal * 100).toFixed(1) : '-';
        const rates = soldRows.map(r => Number(r.sale_rate));
        const maxRate = Math.max(...rates).toFixed(1);
        const minRate = Math.min(...rates).toFixed(1);

        $('#kpiAvgSaleRate').text(`${{avgRate}}%`);
        $('#kpiAvgSaleRateSub').text(`매각금액 확인 ${{soldRows.length}}건 평균`);
        $('#kpiWeightedRate').text(`${{weightedRate}}%`);
        $('#kpiWeightedRateSub').text(`총 낙찰액 ${{(totalWinning / 100000000).toFixed(1)}}억 / 감정액 ${{(totalAppraisal / 100000000).toFixed(1)}}억`);
        $('#kpiMinMaxRate').text(`${{maxRate}}% / ${{minRate}}%`);
        $('#kpiMinMaxRateSub').text(`최고 ${{maxRate}}% · 최저 ${{minRate}}%`);
      }} else {{
        // 입찰예정 전용 필터 선택 시에도 해당 지역 전체 누적 평균 매각가율을 참고치로 표시
        const baseSoldRows = getFilteredRows(false, false, true).filter(r => r.sale_rate !== null && r.sale_rate !== undefined);
        if (baseSoldRows.length > 0) {{
          const refAvg = (baseSoldRows.reduce((s, r) => s + Number(r.sale_rate), 0) / baseSoldRows.length).toFixed(1);
          $('#kpiAvgSaleRate').text(`${{refAvg}}%`);
          $('#kpiAvgSaleRateSub').text(`선택지역 누적 매각 ${{baseSoldRows.length}}건 참고치`);
        }} else {{
          $('#kpiAvgSaleRate').text('-');
          $('#kpiAvgSaleRateSub').text('선택 조건 내 매각 완료 물건 없음');
        }}
        $('#kpiWeightedRate').text('-');
        $('#kpiWeightedRateSub').text('현재 필터 내 매각완료 0건');
        $('#kpiMinMaxRate').text('-');
        $('#kpiMinMaxRateSub').text('현재 필터 내 매각완료 0건');
      }}

      const soldRatio = concludedCnt > 0 ? (soldCnt / concludedCnt * 100).toFixed(1) : '0.0';
      $('#kpiSoldRatio').text(concludedCnt > 0 ? `${{soldRatio}}%` : '-');
      $('#kpiSoldRatioSub').text(concludedCnt > 0 ? `결과종료 ${{concludedCnt}}건 중 ${{soldCnt}}건 매각 / ${{failCnt}}건 유찰` : `결과종료 물건 없음 (입찰예정 전용 조회)`);

      const schedNewCnt = schedRows.filter(r => Number(r.fail_count || 0) === 0).length;
      const schedFailCnt = schedCnt - schedNewCnt;
      const schedMinRows = schedRows.filter(r => r.min_rate !== null && r.min_rate !== undefined);
      const schedAvgMin = schedMinRows.length > 0
        ? (schedMinRows.reduce((s, r) => s + Number(r.min_rate), 0) / schedMinRows.length).toFixed(1) + '%'
        : '-';
      $('#kpiSchedCount').text(`${{schedCnt}}건`);
      $('#kpiSchedCountSub').text(`신건 ${{schedNewCnt}}건 · 유찰1회+ ${{schedFailCnt}}건 (예정 최저가율 ${{schedAvgMin}})`);

      const minRateRows = filtered.filter(r => r.min_rate !== null && r.min_rate !== undefined);
      const avgMinRate = minRateRows.length > 0
        ? (minRateRows.reduce((s, r) => s + Number(r.min_rate), 0) / minRateRows.length).toFixed(1) + '%'
        : '-';
      $('#kpiTotalCount').text(`${{total}}건`);
      $('#kpiTotalCountSub').text(`예정 ${{schedCnt}} · 매각 ${{soldCnt}} · 유찰 ${{failCnt}} (평균 최저가율 ${{avgMinRate}})`);

      const rVal = $('#regionFilter').val();
      const sVal = $('#sigunguFilter').val();
      const cyVal = $('#caseYearFilter').val();
      let bannerText = '현재 선택 지역: ';
      bannerText += rVal ? rVal : '전체 지역 (경기도·충청북도·충청남도)';
      if (sVal) bannerText += ` > ${{sVal}}`;
      if (cyVal) bannerText += ` | 사건연도: ${{cyVal}}년`;
      $('#selectionBanner').text(bannerText);
    }}

    function applyViewBoxToSvg() {{
      const svg = document.getElementById('koreaSvgMap');
      if (!svg) return;
      svg.setAttribute(
        'viewBox',
        `${{currentViewBox.x.toFixed(1)}} ${{currentViewBox.y.toFixed(1)}} ${{currentViewBox.w.toFixed(1)}} ${{currentViewBox.h.toFixed(1)}}`
      );
    }}

    function setViewBoxForSelection(regionName, sigunguName) {{
      if (sigunguName && sigunguCoords[sigunguName]) {{
        const [lat, lng] = sigunguCoords[sigunguName];
        const [cx, cy] = projectCoord(lat, lng);
        currentViewBox = {{
          x: Number((cx - 75).toFixed(1)),
          y: Number((cy - 75).toFixed(1)),
          w: 150,
          h: 150
        }};
      }} else if (regionName && DETAILED_PROVINCES[regionName]) {{
        currentViewBox = computeProvinceViewBox(regionName, 26);
      }} else {{
        currentViewBox = {{ ...DEFAULT_ITEMS_VIEWBOX }};
      }}
      applyViewBoxToSvg();
    }}

    // 직사각형 라벨 충돌 회피 (겹침 완전 방지) + Semantic Zoom 스케일 반영 렌더링
    function renderSvgMap(allRegionRows) {{
      const svg = document.getElementById('koreaSvgMap');
      const tooltip = document.getElementById('mapTooltip');
      const selectedRegion = $('#regionFilter').val();
      const selectedSigungu = $('#sigunguFilter').val();

      applyViewBoxToSvg();

      // 현재 줌 배율에 맞춘 스케일 계수 (확대할수록 화면상 배지 크기 일정하게 유지 & 간격 확보)
      const zoomScale = Math.max(0.28, Math.min(1.25, currentViewBox.w / 540));

      const provStats = aggregateByProvince(allRegionRows);
      const sggStats = aggregateBySigungu(allRegionRows);

      let html = '';

      // 1. 배경 위경도 격자선
      html += `<g class="map-grid" stroke="#cbd5e1" stroke-opacity="0.55" stroke-width="${{(0.8 * zoomScale).toFixed(2)}}" stroke-dasharray="${{(3 * zoomScale).toFixed(1)}},${{(3 * zoomScale).toFixed(1)}}">`;
      for (let lat = 35.4; lat <= 38.4; lat += 0.4) {{
        const [, y] = projectCoord(lat, LON_MIN);
        html += `<line x1="0" y1="${{y}}" x2="${{SVG_W}}" y2="${{y}}" />`;
      }}
      for (let lng = 125.8; lng <= 129.4; lng += 0.4) {{
        const [x] = projectCoord(LAT_MIN, lng);
        html += `<line x1="${{x}}" y1="0" x2="${{x}}" y2="${{SVG_H}}" />`;
      }}
      html += '</g>';

      // 2. 주변 지역 폴리곤 (서울, 인천, 강원, 대전, 세종, 전북, 경북)
      Object.entries(DETAILED_PROVINCES).forEach(([provName, pData]) => {{
        if (pData.role !== 'context') return;
        const [lx, ly] = projectCoord(pData.labelLatLng[0], pData.labelLatLng[1]);
        html += `<g class="context-group" data-prov="${{provName}}">`;
        pData.rings.forEach(ring => {{
          const pts = ringToPointsAttr(ring);
          html += `<polygon class="context-poly" data-prov="${{provName}}" points="${{pts}}" fill="#e2e8f0" fill-opacity="0.72" stroke="#94a3b8" stroke-width="${{(1.1 * zoomScale).toFixed(2)}}" stroke-linejoin="round" style="cursor:pointer;" />`;
        }});
        html += `<text x="${{lx}}" y="${{ly}}" text-anchor="middle" fill="#64748b" font-size="${{(13 * zoomScale).toFixed(1)}}" font-weight="800" pointer-events="none">${{pData.label}}</text>`;
        html += `</g>`;
      }});

      // 3. 경매 물건 대상 지역 (경기도, 충청북도, 충청남도) 정밀 외곽 폴리곤
      Object.entries(DETAILED_PROVINCES).forEach(([provName, pData]) => {{
        if (pData.role !== 'target') return;
        const style = PROVINCE_STYLE[provName];
        const isProvSelected = selectedRegion === provName;
        const isDimmed = selectedRegion && !isProvSelected;
        const st = provStats[provName] || {{ total: 0, sold: 0, avgRate: null }};
        const [lx, ly] = projectCoord(pData.labelLatLng[0], pData.labelLatLng[1]);

        const fillCol = isProvSelected ? style.activeFill : style.fill;
        const opacity = isDimmed ? '0.42' : '0.92';
        const strokeW = (isProvSelected ? 2.6 : 1.6) * zoomScale;

        html += `<g class="province-group" data-prov="${{provName}}">`;
        pData.rings.forEach(ring => {{
          const pts = ringToPointsAttr(ring);
          html += `<polygon class="province-poly" data-prov="${{provName}}" points="${{pts}}" fill="${{fillCol}}" fill-opacity="${{opacity}}" stroke="${{style.stroke}}" stroke-width="${{strokeW.toFixed(2)}}" stroke-linejoin="round" />`;
        }});
        html += `
          <text x="${{lx}}" y="${{ly}}" text-anchor="middle" fill="${{style.stroke}}" fill-opacity="0.28"
            font-size="${{(20 * zoomScale).toFixed(1)}}" font-weight="900" pointer-events="none">
            ${{provName}} ${{st.avgRate !== null ? st.avgRate + '%' : ''}}
          </text>
        </g>`;
      }});

      const isZoomedMid = currentViewBox.w <= 340;
      const isZoomedDeep = currentViewBox.w <= 200;

      // 3-A. 고속도로 노선 및 IC/JC 표시 레이어
      if (showHighwayLayer) {{
        html += `<g class="highway-layer">`;
        HIGHWAY_LINES.forEach(hw => {{
          const pts = hw.ics.map(ic => projectCoord(ic.lat, ic.lng).join(',')).join(' ');
          // 고속도로 외곽선 + 내부 중앙선
          html += `<polyline points="${{pts}}" fill="none" stroke="${{hw.color}}" stroke-width="${{(3.0 * zoomScale).toFixed(2)}}" stroke-opacity="0.72" stroke-linecap="round" stroke-linejoin="round" />`;
          html += `<polyline points="${{pts}}" fill="none" stroke="#fef08a" stroke-width="${{(1.0 * zoomScale).toFixed(2)}}" stroke-opacity="0.88" stroke-dasharray="${{(4 * zoomScale).toFixed(1)}},${{(3 * zoomScale).toFixed(1)}}" stroke-linecap="round" stroke-linejoin="round" pointer-events="none" />`;

          // 노선 중간 지점에 고속도로 노선번호 방패 배지 표시
          const midIdx = Math.floor(hw.ics.length / 2);
          if (hw.ics[midIdx]) {{
            const [mx, my] = projectCoord(hw.ics[midIdx].lat, hw.ics[midIdx].lng);
            const bw = 18 * zoomScale;
            const bh = 12 * zoomScale;
            html += `
              <g pointer-events="none">
                <rect x="${{(mx - bw / 2).toFixed(1)}}" y="${{(my - bh / 2).toFixed(1)}}" width="${{bw.toFixed(1)}}" height="${{bh.toFixed(1)}}" rx="${{(3 * zoomScale).toFixed(1)}}" fill="${{hw.color}}" stroke="#ffffff" stroke-width="${{(0.9 * zoomScale).toFixed(2)}}" />
                <text x="${{mx.toFixed(1)}}" y="${{(my + 3.0 * zoomScale).toFixed(1)}}" text-anchor="middle" fill="#ffffff" font-size="${{(7.2 * zoomScale).toFixed(2)}}" font-weight="900">${{hw.no}}</text>
              </g>
            `;
          }}

          // 각 IC / JC 마커 및 라벨
          hw.ics.forEach(ic => {{
            const [ix, iy] = projectCoord(ic.lat, ic.lng);
            const r = (ic.major ? 2.8 : 2.1) * zoomScale;
            const showLbl = showAllInfraLabels || isZoomedDeep || (isZoomedMid && ic.major);
            html += `
              <g class="infra-node" data-kind="고속도로 IC/JC" data-line="${{escapeHtml(hw.name)}}" data-name="${{escapeHtml(ic.name)}}" data-color="${{hw.color}}" data-lat="${{ic.lat}}" data-lng="${{ic.lng}}">
                <rect x="${{(ix - r).toFixed(1)}}" y="${{(iy - r).toFixed(1)}}" width="${{(r * 2).toFixed(1)}}" height="${{(r * 2).toFixed(1)}}" transform="rotate(45 ${{ix.toFixed(1)}} ${{iy.toFixed(1)}})" fill="#ffffff" stroke="${{hw.color}}" stroke-width="${{(1.3 * zoomScale).toFixed(2)}}" />
                ${{showLbl ? `<text x="${{ix.toFixed(1)}}" y="${{(iy - 4.2 * zoomScale).toFixed(1)}}" text-anchor="middle" fill="#7f1d1d" stroke="#ffffff" stroke-width="${{(2.2 * zoomScale).toFixed(2)}}" paint-order="stroke" font-size="${{(7.6 * zoomScale).toFixed(2)}}" font-weight="800" pointer-events="none">${{escapeHtml(ic.name)}}</text>` : ''}}
              </g>
            `;
          }});
        }});
        html += `</g>`;
      }}

      // 3-B. 지하철·광역전철·KTX 노선 및 역 위치 표시 레이어
      if (showSubwayLayer) {{
        html += `<g class="subway-layer">`;
        SUBWAY_LINES.forEach(line => {{
          const pts = line.stations.map(st => projectCoord(st.lat, st.lng).join(',')).join(' ');
          html += `<polyline points="${{pts}}" fill="none" stroke="#ffffff" stroke-width="${{(3.4 * zoomScale).toFixed(2)}}" stroke-opacity="0.82" stroke-linecap="round" stroke-linejoin="round" pointer-events="none" />`;
          html += `<polyline points="${{pts}}" fill="none" stroke="${{line.color}}" stroke-width="${{(2.1 * zoomScale).toFixed(2)}}" stroke-opacity="0.92" stroke-linecap="round" stroke-linejoin="round" />`;

          line.stations.forEach(st => {{
            const [sx, sy] = projectCoord(st.lat, st.lng);
            const r = (st.major ? 2.7 : 2.0) * zoomScale;
            const showLbl = showAllInfraLabels || isZoomedDeep || (isZoomedMid && st.major);
            html += `
              <g class="infra-node" data-kind="지하철·전철역" data-line="${{escapeHtml(line.name)}}" data-name="${{escapeHtml(st.name)}}" data-color="${{line.color}}" data-lat="${{st.lat}}" data-lng="${{st.lng}}">
                <circle cx="${{sx.toFixed(1)}}" cy="${{sy.toFixed(1)}}" r="${{r.toFixed(2)}}" fill="#ffffff" stroke="${{line.color}}" stroke-width="${{(1.4 * zoomScale).toFixed(2)}}" />
                ${{showLbl ? `<text x="${{sx.toFixed(1)}}" y="${{(sy + 8.8 * zoomScale).toFixed(1)}}" text-anchor="middle" fill="#0f172a" stroke="#ffffff" stroke-width="${{(2.2 * zoomScale).toFixed(2)}}" paint-order="stroke" font-size="${{(7.6 * zoomScale).toFixed(2)}}" font-weight="800" pointer-events="none">${{escapeHtml(st.name)}}</text>` : ''}}
              </g>
            `;
          }});
        }});
        html += `</g>`;
      }}

      // 4. 시/군/구 라벨 직사각형 충돌 회피(Non-Overlapping Layout) 계산
      const visibleStats = sggStats.filter(stat => stat.lat && stat.lng && (!selectedRegion || stat.region === selectedRegion));
      const nodes = visibleStats.map(stat => {{
        const [rawX, rawY] = projectCoord(stat.lat, stat.lng);
        const shortName = stat.sigungu
          .replace(/^(수원시|성남시|안양시|부천시|안산시|고양시|용인시|화성시|청주시|천안시)\\s+/, '$1·');
        const rateText = getBadgeTextForStat(stat);
        const boxW = Math.max(58, (Math.max(shortName.length, rateText.length) * 7.2 + 16)) * zoomScale;
        const boxH = 26 * zoomScale;
        return {{
          stat,
          shortName,
          rateText,
          rawX,
          rawY,
          x: rawX,
          y: rawY,
          w: boxW,
          h: boxH
        }};
      }});

      // 반복 충돌 밀어내기 (라벨 박스가 절대 겹치지 않도록 분리)
      const padX = 4 * zoomScale;
      const padY = 3 * zoomScale;
      for (let iter = 0; iter < 85; iter++) {{
        for (let i = 0; i < nodes.length; i++) {{
          for (let j = i + 1; j < nodes.length; j++) {{
            const a = nodes[i];
            const b = nodes[j];
            const overlapX = (a.w / 2 + b.w / 2 + padX) - Math.abs(a.x - b.x);
            const overlapY = (a.h / 2 + b.h / 2 + padY) - Math.abs(a.y - b.y);
            if (overlapX > 0 && overlapY > 0) {{
              let dx = a.x - b.x;
              let dy = a.y - b.y;
              if (Math.abs(dx) < 0.01 && Math.abs(dy) < 0.01) {{
                dx = (i % 2 === 0 ? 1 : -1) * 0.5;
                dy = (j % 2 === 0 ? 1 : -1) * 0.5;
              }}
              if (overlapX < overlapY) {{
                const push = (overlapX / 2) * (dx >= 0 ? 1 : -1);
                a.x += push;
                b.x -= push;
              }} else {{
                const push = (overlapY / 2) * (dy >= 0 ? 1 : -1);
                a.y += push;
                b.y -= push;
              }}
            }}
          }}
          // 원래 좌표로부터 너무 멀어지지 않도록 약한 복원력 적용
          nodes[i].x += (nodes[i].rawX - nodes[i].x) * 0.05;
          nodes[i].y += (nodes[i].rawY - nodes[i].y) * 0.05;
        }}
      }}

      // 먼저 모든 지시선(Leader Lines)과 실제 위치 핀(Pin Dot)을 그림
      html += `<g class="sgg-pins-layer">`;
      nodes.forEach(n => {{
        const color = getBadgeColorForStat(n.stat);
        const dist = Math.hypot(n.x - n.rawX, n.y - n.rawY);
        if (dist > 3 * zoomScale) {{
          html += `<line x1="${{n.rawX.toFixed(1)}}" y1="${{n.rawY.toFixed(1)}}" x2="${{n.x.toFixed(1)}}" y2="${{n.y.toFixed(1)}}" stroke="#334155" stroke-width="${{(1.1 * zoomScale).toFixed(2)}}" stroke-opacity="0.7" />`;
        }}
        html += `<circle cx="${{n.rawX.toFixed(1)}}" cy="${{n.rawY.toFixed(1)}}" r="${{(3.0 * zoomScale).toFixed(2)}}" fill="${{color}}" stroke="#ffffff" stroke-width="${{(1.0 * zoomScale).toFixed(2)}}" />`;
      }});
      html += `</g>`;

      // 그 위에 겹치지 않는 시/군/구 매각가율·입찰예정 배지 렌더링
      nodes.forEach(n => {{
        const stat = n.stat;
        const color = getBadgeColorForStat(stat);
        const isSelected = selectedSigungu === stat.sigungu;
        const rx = (n.x - n.w / 2).toFixed(1);
        const ry = (n.y - n.h / 2).toFixed(1);
        const fontTitle = (9.5 * zoomScale).toFixed(2);
        const fontRate = (10.0 * zoomScale).toFixed(2);
        const strokeCol = isSelected ? '#facc15' : '#ffffff';
        const strokeW = ((isSelected ? 2.6 : 1.3) * zoomScale).toFixed(2);
        const rateLabel = stat.avgSaleRate !== null
          ? `${{stat.avgSaleRate}}%`
          : (stat.refSaleRate !== null ? `매각 0건 (누적참고 ${{stat.refSaleRate}}%)` : '매각완료 없음');

        html += `
          <g class="sgg-node-group"
             data-region="${{escapeHtml(stat.region)}}"
             data-sigungu="${{escapeHtml(stat.sigungu)}}"
             data-total="${{stat.total}}"
             data-scheduled="${{stat.scheduled}}"
             data-sold="${{stat.sold}}"
             data-failed="${{stat.failed}}"
             data-rate="${{escapeHtml(rateLabel)}}"
             data-minrate="${{stat.avgMinRate !== null ? stat.avgMinRate + '%' : '-'}}">
            <rect class="sgg-badge-box"
              x="${{rx}}" y="${{ry}}"
              width="${{n.w.toFixed(1)}}" height="${{n.h.toFixed(1)}}"
              rx="${{(6 * zoomScale).toFixed(1)}}"
              fill="${{color}}" fill-opacity="0.95"
              stroke="${{strokeCol}}" stroke-width="${{strokeW}}" />
            <text x="${{n.x.toFixed(1)}}" y="${{(n.y - 2.2 * zoomScale).toFixed(1)}}"
              text-anchor="middle" fill="#ffffff" font-size="${{fontTitle}}" font-weight="700" pointer-events="none">
              ${{escapeHtml(n.shortName)}}
            </text>
            <text x="${{n.x.toFixed(1)}}" y="${{(n.y + 9.2 * zoomScale).toFixed(1)}}"
              text-anchor="middle" fill="#ffffff" font-size="${{fontRate}}" font-weight="900" pointer-events="none">
              ${{n.rateText}}
            </text>
          </g>
        `;
      }});

      svg.innerHTML = html;

      // 이벤트 바인딩: 지하철역 및 고속도로 IC/JC 호버 툴팁 & 클릭 확대
      $(svg).find('.infra-node')
        .on('mouseenter', function () {{
          if (isDraggingMap) return;
          const kind = $(this).attr('data-kind');
          const lineName = $(this).attr('data-line');
          const name = $(this).attr('data-name');
          const col = $(this).attr('data-color');
          tooltip.innerHTML = `
            <div style="font-weight:800;font-size:13px;color:#fde047;margin-bottom:4px;">[${{kind}}] ${{name}}</div>
            <div>노선명: <strong style="color:#ffffff;">${{lineName}}</strong> <span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:${{col}};vertical-align:middle;margin-left:4px;"></span></div>
            <div style="margin-top:4px;font-size:11px;color:#cbd5e1;">클릭하면 이 역/IC 중심으로 확대합니다</div>
          `;
          tooltip.style.display = 'block';
        }})
        .on('mousemove', function (e) {{
          const wrapRect = document.getElementById('svgMapContainer').getBoundingClientRect();
          let left = e.clientX - wrapRect.left + 14;
          let top = e.clientY - wrapRect.top + 14;
          if (left + 215 > wrapRect.width) left -= 225;
          if (top + 95 > wrapRect.height) top -= 105;
          tooltip.style.left = left + 'px';
          tooltip.style.top = top + 'px';
        }})
        .on('mouseleave', function () {{
          tooltip.style.display = 'none';
        }})
        .on('click', function (e) {{
          if (didDragMove) return;
          e.stopPropagation();
          tooltip.style.display = 'none';
          const lat = parseFloat($(this).attr('data-lat'));
          const lng = parseFloat($(this).attr('data-lng'));
          if (!isNaN(lat) && !isNaN(lng)) {{
            const [cx, cy] = projectCoord(lat, lng);
            currentViewBox = {{
              x: Number((cx - 65).toFixed(1)),
              y: Number((cy - 65).toFixed(1)),
              w: 130,
              h: 130
            }};
            renderSvgMap(getFilteredRows(true, true));
          }}
        }});

      // 이벤트 바인딩: 주변(컨텍스트) 지역 폴리곤 클릭 시 해당 지역 중심으로 확대
      $(svg).find('.context-poly').on('click', function (e) {{
        if (didDragMove) return;
        e.stopPropagation();
        const prov = $(this).attr('data-prov');
        if (prov && DETAILED_PROVINCES[prov]) {{
          currentViewBox = computeProvinceViewBox(prov, 35);
          renderSvgMap(getFilteredRows(true, true));
        }}
      }});

      // 이벤트 바인딩: 도 영역 클릭 시 시/도 전환 및 해당 지역 중심으로 확대 (드래그 이동과 구분)
      $(svg).find('.province-poly').on('click', function (e) {{
        if (didDragMove) return;
        e.stopPropagation();
        const prov = $(this).attr('data-prov');
        if ($('#regionFilter').val() === prov && !$('#sigunguFilter').val()) {{
          $('#regionFilter').val('');
        }} else {{
          $('#regionFilter').val(prov);
        }}
        populateSigungu();
        $('#sigunguFilter').val('');
        syncMapRegionTabs();
        setViewBoxForSelection($('#regionFilter').val(), '');
        refreshAll();
      }});

      // 이벤트 바인딩: 시/군/구 배지 클릭 및 호버 툴팁
      $(svg).find('.sgg-node-group')
        .on('mouseenter', function () {{
          if (isDraggingMap) return;
          const rg = $(this).attr('data-region');
          const sg = $(this).attr('data-sigungu');
          const tot = $(this).attr('data-total');
          const sch = $(this).attr('data-scheduled');
          const sld = $(this).attr('data-sold');
          const fld = $(this).attr('data-failed');
          const rt = $(this).attr('data-rate');
          const mrt = $(this).attr('data-minrate');

          tooltip.innerHTML = `
            <div style="font-weight:800;font-size:13px;color:#93c5fd;margin-bottom:4px;">[${{rg}}] ${{sg}}</div>
            <div>평균 매각가율: <strong style="color:#34d399;font-size:13px;">${{rt}}</strong></div>
            <div>평균 최저매각가율: ${{mrt}}</div>
            <div>물건수: 총 <b>${{tot}}건</b> (<span style="color:#93c5fd;font-weight:700;">입찰예정 ${{sch}}</span> / <span style="color:#6ee7b7;font-weight:700;">매각 ${{sld}}</span> / <span style="color:#fca5a5;">유찰 ${{fld}}</span>)</div>
            <div style="margin-top:4px;font-size:11px;color:#cbd5e1;">클릭하면 이 시/군/구 중심으로 확대합니다</div>
          `;
          tooltip.style.display = 'block';
        }})
        .on('mousemove', function (e) {{
          const wrapRect = document.getElementById('svgMapContainer').getBoundingClientRect();
          let left = e.clientX - wrapRect.left + 14;
          let top = e.clientY - wrapRect.top + 14;
          if (left + 235 > wrapRect.width) left -= 245;
          if (top + 125 > wrapRect.height) top -= 135;
          tooltip.style.left = left + 'px';
          tooltip.style.top = top + 'px';
        }})
        .on('mouseleave', function () {{
          tooltip.style.display = 'none';
        }})
        .on('click', function (e) {{
          if (didDragMove) return;
          e.stopPropagation();
          tooltip.style.display = 'none';
          const rg = $(this).attr('data-region');
          const sg = $(this).attr('data-sigungu');
          if ($('#regionFilter').val() !== rg) {{
            $('#regionFilter').val(rg);
            populateSigungu();
          }}
          if ($('#sigunguFilter').val() === sg) {{
            $('#sigunguFilter').val('');
          }} else {{
            $('#sigunguFilter').val(sg);
          }}
          syncMapRegionTabs();
          setViewBoxForSelection($('#regionFilter').val(), $('#sigunguFilter').val());
          refreshAll();
        }});
    }}

    // 마우스 휠 확대/축소 + 드래그 이동 초기화
    function initSvgMapPanZoom() {{
      const container = document.getElementById('svgMapContainer');

      container.addEventListener('wheel', function (e) {{
        e.preventDefault();
        const rect = container.getBoundingClientRect();
        const mouseXRatio = (e.clientX - rect.left) / rect.width;
        const mouseYRatio = (e.clientY - rect.top) / rect.height;

        const zoomFactor = e.deltaY < 0 ? 0.82 : 1.22;
        const newW = Math.max(70, Math.min(960, currentViewBox.w * zoomFactor));
        const newH = Math.max(70, Math.min(960, currentViewBox.h * zoomFactor));

        const focusX = currentViewBox.x + currentViewBox.w * mouseXRatio;
        const focusY = currentViewBox.y + currentViewBox.h * mouseYRatio;

        currentViewBox.x = focusX - newW * mouseXRatio;
        currentViewBox.y = focusY - newH * mouseYRatio;
        currentViewBox.w = newW;
        currentViewBox.h = newH;

        renderSvgMap(getFilteredRows(true, true));
      }}, {{ passive: false }});

      container.addEventListener('mousedown', function (e) {{
        if (e.target.closest('.map-zoom-controls') || e.target.closest('.map-layer-toggles')) return;
        isDraggingMap = true;
        didDragMove = false;
        dragStartClient = {{ x: e.clientX, y: e.clientY }};
        dragStartViewBox = {{ ...currentViewBox }};
        container.classList.add('dragging');
      }});

      $('#chkSubway').on('change', function () {{
        showSubwayLayer = this.checked;
        renderSvgMap(getFilteredRows(true, true));
      }});

      $('#chkHighway').on('change', function () {{
        showHighwayLayer = this.checked;
        renderSvgMap(getFilteredRows(true, true));
      }});

      $('#chkInfraLabels').on('change', function () {{
        showAllInfraLabels = this.checked;
        renderSvgMap(getFilteredRows(true, true));
      }});

      window.addEventListener('mousemove', function (e) {{
        if (!isDraggingMap) return;
        const dx = e.clientX - dragStartClient.x;
        const dy = e.clientY - dragStartClient.y;
        if (Math.hypot(dx, dy) > 4) {{
          didDragMove = true;
        }}
        const rect = container.getBoundingClientRect();
        const scaleX = dragStartViewBox.w / rect.width;
        const scaleY = dragStartViewBox.h / rect.height;
        currentViewBox.x = dragStartViewBox.x - dx * scaleX;
        currentViewBox.y = dragStartViewBox.y - dy * scaleY;
        applyViewBoxToSvg();
      }});

      window.addEventListener('mouseup', function () {{
        if (!isDraggingMap) return;
        isDraggingMap = false;
        container.classList.remove('dragging');
      }});

      // 모바일 스마트폰·태블릿 1손가락 터치 드래그 & 2손가락 핀치 줌 지원
      let pinchStartDist = 0;
      let pinchStartViewBox = null;

      container.addEventListener('touchstart', function (e) {{
        if (e.target.closest('.map-zoom-controls') || e.target.closest('.map-layer-toggles')) return;
        if (e.touches.length === 1) {{
          isDraggingMap = true;
          didDragMove = false;
          dragStartClient = {{ x: e.touches[0].clientX, y: e.touches[0].clientY }};
          dragStartViewBox = {{ ...currentViewBox }};
        }} else if (e.touches.length === 2) {{
          isDraggingMap = false;
          pinchStartDist = Math.hypot(
            e.touches[0].clientX - e.touches[1].clientX,
            e.touches[0].clientY - e.touches[1].clientY
          );
          pinchStartViewBox = {{ ...currentViewBox }};
        }}
      }}, {{ passive: true }});

      container.addEventListener('touchmove', function (e) {{
        if (e.touches.length === 1 && isDraggingMap) {{
          const dx = e.touches[0].clientX - dragStartClient.x;
          const dy = e.touches[0].clientY - dragStartClient.y;
          if (Math.hypot(dx, dy) > 5) {{
            didDragMove = true;
            e.preventDefault();
          }}
          const rect = container.getBoundingClientRect();
          const scaleX = dragStartViewBox.w / rect.width;
          const scaleY = dragStartViewBox.h / rect.height;
          currentViewBox.x = dragStartViewBox.x - dx * scaleX;
          currentViewBox.y = dragStartViewBox.y - dy * scaleY;
          applyViewBoxToSvg();
        }} else if (e.touches.length === 2 && pinchStartDist > 10 && pinchStartViewBox) {{
          e.preventDefault();
          const curDist = Math.hypot(
            e.touches[0].clientX - e.touches[1].clientX,
            e.touches[0].clientY - e.touches[1].clientY
          );
          const zoomRatio = pinchStartDist / Math.max(20, curDist);
          const newW = Math.max(70, Math.min(960, pinchStartViewBox.w * zoomRatio));
          const newH = Math.max(70, Math.min(960, pinchStartViewBox.h * zoomRatio));
          const cx = pinchStartViewBox.x + pinchStartViewBox.w / 2;
          const cy = pinchStartViewBox.y + pinchStartViewBox.h / 2;
          currentViewBox.w = newW;
          currentViewBox.h = newH;
          currentViewBox.x = cx - newW / 2;
          currentViewBox.y = cy - newH / 2;
          applyViewBoxToSvg();
        }}
      }}, {{ passive: false }});

      container.addEventListener('touchend', function () {{
        if (isDraggingMap || pinchStartViewBox) {{
          isDraggingMap = false;
          pinchStartViewBox = null;
          renderSvgMap(getFilteredRows(true, true));
        }}
      }});

      $('#btnZoomIn').on('click', function () {{
        const cx = currentViewBox.x + currentViewBox.w / 2;
        const cy = currentViewBox.y + currentViewBox.h / 2;
        currentViewBox.w = Math.max(70, currentViewBox.w * 0.75);
        currentViewBox.h = Math.max(70, currentViewBox.h * 0.75);
        currentViewBox.x = cx - currentViewBox.w / 2;
        currentViewBox.y = cy - currentViewBox.h / 2;
        renderSvgMap(getFilteredRows(true, true));
      }});

      $('#btnZoomOut').on('click', function () {{
        const cx = currentViewBox.x + currentViewBox.w / 2;
        const cy = currentViewBox.y + currentViewBox.h / 2;
        currentViewBox.w = Math.min(960, currentViewBox.w * 1.32);
        currentViewBox.h = Math.min(960, currentViewBox.h * 1.32);
        currentViewBox.x = cx - currentViewBox.w / 2;
        currentViewBox.y = cy - currentViewBox.h / 2;
        renderSvgMap(getFilteredRows(true, true));
      }});

      $('#btnZoomReset').on('click', function () {{
        setViewBoxForSelection('', '');
        renderSvgMap(getFilteredRows(true, true));
      }});
    }}

    function renderSigunguSummaryTable(regionRows) {{
      const sggStats = aggregateBySigungu(regionRows);
      const selectedSigungu = $('#sigunguFilter').val();
      const tbody = document.getElementById('sggSummaryBody');

      tbody.innerHTML = sggStats.map(s => {{
        const isAct = selectedSigungu === s.sigungu ? 'active-row' : '';
        let rateStr = '<span style="color:#94a3b8;">-</span>';
        if (s.avgSaleRate !== null) {{
          rateStr = `<span style="color:${{getRateColor(s.avgSaleRate)}};font-weight:800;">${{s.avgSaleRate}}%</span>`;
        }} else if (s.refSaleRate !== null) {{
          rateStr = `<span style="color:#6366f1;font-size:11px;font-weight:700;" title="현재 필터 내 매각 0건 · 해당 시군구 누적 평균 매각가율">참고 ${{s.refSaleRate}}%</span>`;
        }}
        return `
          <tr class="${{isAct}}" data-region="${{escapeHtml(s.region)}}" data-sigungu="${{escapeHtml(s.sigungu)}}">
            <td>${{escapeHtml(s.region)}}</td>
            <td>${{escapeHtml(s.sigungu)}}</td>
            <td><b>${{s.total}}건</b></td>
            <td style="color:#1d4ed8;font-weight:700;">${{s.scheduled}}건</td>
            <td style="color:#047857;font-weight:700;">${{s.sold}}건</td>
            <td style="color:#b91c1c;">${{s.failed}}건</td>
            <td>${{s.avgMinRate !== null ? s.avgMinRate + '%' : '-'}}</td>
            <td>${{rateStr}}</td>
          </tr>
        `;
      }}).join('');

      $('#sggSummaryBody tr').on('click', function () {{
        const rg = $(this).attr('data-region');
        const sg = $(this).attr('data-sigungu');
        if ($('#regionFilter').val() !== rg) {{
          $('#regionFilter').val(rg);
          populateSigungu();
        }}
        if ($('#sigunguFilter').val() === sg) {{
          $('#sigunguFilter').val('');
        }} else {{
          $('#sigunguFilter').val(sg);
        }}
        syncMapRegionTabs();
        setViewBoxForSelection($('#regionFilter').val(), $('#sigunguFilter').val());
        refreshAll();
      }});
    }}

    function updateChart(regionRows, filteredRows) {{
      if (typeof window.Chart === 'undefined') return;
      const canvasEl = document.getElementById('rateChart');
      if (!canvasEl) return;
      const ctx = canvasEl.getContext('2d');
      if (rateChartInstance) {{
        rateChartInstance.destroy();
      }}

      if (currentChartMode === 'sigungu') {{
        $('#chartTitle').text('시/군/구별 평균 매각가율 vs 최저가율 (%) — 막대 클릭 시 해당 지역 선택');
        const allSgg = aggregateBySigungu(regionRows);
        const sggStats = allSgg.filter(s => s.avgSaleRate !== null || s.refSaleRate !== null);
        const labels = sggStats.map(s => s.sigungu);
        const avgRates = sggStats.map(s => s.avgSaleRate !== null ? s.avgSaleRate : s.refSaleRate);
        const minRates = sggStats.map(s => s.avgMinRate || 0);
        const colors = sggStats.map(s => getRateColor(s.avgSaleRate !== null ? s.avgSaleRate : s.refSaleRate));

        rateChartInstance = new Chart(ctx, {{
          type: 'bar',
          data: {{
            labels: labels,
            datasets: [
              {{
                label: '평균 매각가율 (%)',
                data: avgRates,
                backgroundColor: colors,
                borderRadius: 6
              }},
              {{
                label: '평균 최저매각가율 (%)',
                data: minRates,
                backgroundColor: '#cbd5e1',
                borderRadius: 6
              }}
            ]
          }},
          options: {{
            responsive: true,
            maintainAspectRatio: false,
            onClick: (evt, elements) => {{
              if (elements.length > 0) {{
                const idx = elements[0].index;
                const chosen = sggStats[idx];
                if (chosen) {{
                  if ($('#regionFilter').val() !== chosen.region) {{
                    $('#regionFilter').val(chosen.region);
                    populateSigungu();
                  }}
                  $('#sigunguFilter').val($('#sigunguFilter').val() === chosen.sigungu ? '' : chosen.sigungu);
                  syncMapRegionTabs();
                  setViewBoxForSelection($('#regionFilter').val(), $('#sigunguFilter').val());
                  refreshAll();
                }}
              }}
            }},
            plugins: {{
              legend: {{ position: 'top' }},
              tooltip: {{
                callbacks: {{
                  afterLabel: (context) => {{
                    const st = sggStats[context.dataIndex];
                    return `전체 ${{st.total}}건 (입찰예정 ${{st.scheduled}}건 / 매각 ${{st.sold}}건 / 유찰 ${{st.failed}}건)`;
                  }}
                }}
              }}
            }},
            scales: {{
              y: {{
                beginAtZero: true,
                max: 115,
                title: {{ display: true, text: '비율 (%)' }}
              }}
            }}
          }}
        }});
      }} else if (currentChartMode === 'counts') {{
        $('#chartTitle').text('시/군/구별 입찰예정 · 매각 · 유찰 물건수 (건) — 막대 클릭 시 해당 지역 선택');
        const sggStats = aggregateBySigungu(regionRows).sort((a, b) => b.total - a.total).slice(0, 28);
        rateChartInstance = new Chart(ctx, {{
          type: 'bar',
          data: {{
            labels: sggStats.map(s => s.sigungu),
            datasets: [
              {{
                label: '입찰예정 (건)',
                data: sggStats.map(s => s.scheduled),
                backgroundColor: '#3b82f6',
                borderRadius: 4
              }},
              {{
                label: '매각완료 (건)',
                data: sggStats.map(s => s.sold),
                backgroundColor: '#10b981',
                borderRadius: 4
              }},
              {{
                label: '유찰 (건)',
                data: sggStats.map(s => s.failed),
                backgroundColor: '#f87171',
                borderRadius: 4
              }}
            ]
          }},
          options: {{
            responsive: true,
            maintainAspectRatio: false,
            onClick: (evt, elements) => {{
              if (elements.length > 0) {{
                const idx = elements[0].index;
                const chosen = sggStats[idx];
                if (chosen) {{
                  if ($('#regionFilter').val() !== chosen.region) {{
                    $('#regionFilter').val(chosen.region);
                    populateSigungu();
                  }}
                  $('#sigunguFilter').val($('#sigunguFilter').val() === chosen.sigungu ? '' : chosen.sigungu);
                  syncMapRegionTabs();
                  setViewBoxForSelection($('#regionFilter').val(), $('#sigunguFilter').val());
                  refreshAll();
                }}
              }}
            }},
            scales: {{
              x: {{ stacked: true }},
              y: {{ stacked: true, beginAtZero: true, title: {{ display: true, text: '물건수 (건)' }} }}
            }}
          }}
        }});
      }} else if (currentChartMode === 'year') {{
        $('#chartTitle').text('사건연도별 평균 매각가율 (%) 및 입찰예정·매각 물건수');
        const yearMap = new Map();
        filteredRows.forEach(r => {{
          const y = r.case_year || '기타';
          if (!yearMap.has(y)) yearMap.set(y, {{ year: y, total: 0, scheduled: 0, sold: 0, rateSum: 0, rateCnt: 0 }});
          const item = yearMap.get(y);
          item.total += 1;
          if (r.result_status.startsWith('입찰예정')) item.scheduled += 1;
          if (r.sale_rate !== null && r.sale_rate !== undefined) {{
            item.sold += 1;
            item.rateSum += Number(r.sale_rate);
            item.rateCnt += 1;
          }}
        }});
        const yearStats = Array.from(yearMap.values()).sort((a, b) => a.year.localeCompare(b.year));

        rateChartInstance = new Chart(ctx, {{
          type: 'bar',
          data: {{
            labels: yearStats.map(y => `${{y.year}}년 (${{y.year}}타경)`),
            datasets: [
              {{
                type: 'line',
                label: '평균 매각가율 (%)',
                data: yearStats.map(y => y.rateCnt > 0 ? Number((y.rateSum / y.rateCnt).toFixed(1)) : 0),
                borderColor: '#1d4ed8',
                backgroundColor: '#1d4ed8',
                borderWidth: 3,
                tension: 0.25,
                yAxisID: 'yRate'
              }},
              {{
                type: 'bar',
                label: '입찰예정 물건수 (건)',
                data: yearStats.map(y => y.scheduled),
                backgroundColor: '#60a5fa',
                borderRadius: 6,
                yAxisID: 'yCount'
              }},
              {{
                type: 'bar',
                label: '매각완료 물건수 (건)',
                data: yearStats.map(y => y.sold),
                backgroundColor: '#10b981',
                borderRadius: 6,
                yAxisID: 'yCount'
              }}
            ]
          }},
          options: {{
            responsive: true,
            maintainAspectRatio: false,
            scales: {{
              yRate: {{
                type: 'linear',
                position: 'left',
                beginAtZero: true,
                max: 110,
                title: {{ display: true, text: '매각가율 (%)' }}
              }},
              yCount: {{
                type: 'linear',
                position: 'right',
                beginAtZero: true,
                grid: {{ drawOnChartArea: false }},
                title: {{ display: true, text: '물건수 (건)' }}
              }}
            }}
          }}
        }});
      }} else {{
        $('#chartTitle').text('매각가율 구간별 물건 분포 (매각 완료 물건 기준)');
        const buckets = [
          {{ label: '50% 미만', min: 0, max: 50, count: 0, color: '#dc2626' }},
          {{ label: '50% ~ 65%', min: 50, max: 65, count: 0, color: '#f97316' }},
          {{ label: '65% ~ 75%', min: 65, max: 75, count: 0, color: '#eab308' }},
          {{ label: '75% ~ 85%', min: 75, max: 85, count: 0, color: '#2563eb' }},
          {{ label: '85% ~ 95%', min: 85, max: 95, count: 0, color: '#10b981' }},
          {{ label: '95% 이상', min: 95, max: 999, count: 0, color: '#059669' }}
        ];
        filteredRows.forEach(r => {{
          if (r.sale_rate !== null && r.sale_rate !== undefined) {{
            const v = Number(r.sale_rate);
            const b = buckets.find(bk => v >= bk.min && v < bk.max);
            if (b) b.count += 1;
          }}
        }});

        rateChartInstance = new Chart(ctx, {{
          type: 'bar',
          data: {{
            labels: buckets.map(b => b.label),
            datasets: [{{
              label: '매각 물건수 (건)',
              data: buckets.map(b => b.count),
              backgroundColor: buckets.map(b => b.color),
              borderRadius: 8
            }}]
          }},
          options: {{
            responsive: true,
            maintainAspectRatio: false,
            scales: {{
              y: {{ beginAtZero: true, title: {{ display: true, text: '물건수 (건)' }} }}
            }}
          }}
        }});
      }}
    }}

    function extractNaverLandQuery(address, sigungu) {{
      const s = String(address || '').replace(/\\s+/g, ' ').trim();
      if (!s) return '';

      // 1) 도로명주소 + 괄호 표기: 예) 경기도 화성시 영통로61번길 10 110동 703호 (반월동,신영통현대아파트)
      const mParen = s.match(/\\(([^()]+)\\)\\s*$/);
      if (mParen) {{
        const inner = mParen[1].trim();
        const prefix = s.slice(0, mParen.index).trim();
        const parts = inner.split(',').map(p => p.trim()).filter(Boolean);
        let sgg = String(sigungu || '').trim();
        if (!sgg) {{
          const mSgg = prefix.match(/^(?:경기도|충청북도|충청남도)\\s+([가-힣]+(?:시|군)(?:\\s+[가-힣]+구)?)/);
          if (mSgg) sgg = mSgg[1];
        }}
        const mEm = prefix.match(/\\s([가-힣]+(?:읍|면))\\s/);
        const em = mEm ? mEm[1] : '';
        let qParts = [];
        if (parts.length >= 2) {{
          const dong = parts[0];
          const cname = parts.slice(1).join(' ');
          qParts = [sgg, cname.includes(dong) ? '' : dong, cname];
        }} else {{
          const cname = parts[0] || '';
          qParts = [sgg, (em && !cname.includes(em)) ? em : '', cname];
        }}
        return qParts.filter(Boolean).join(' ').replace(/\\s+/g, ' ').replace(/[/]+/g, ' ').trim();
      }}

      // 2) 지번주소: 말미 동·층·호 제거 후 시군구+읍면동+단지명(단지명 없으면 지번 포함) 추출
      const stripped = s.replace(/(?:\\s+(?:제?\\d+(?:-\\d+)?동|제?[가-하A-Za-z]동|제?(?:지하|B)?\\d+층(?:\\s*제?\\d+호)?|제?\\d+호))+\\s*$/i, '').trim();
      const mJibun = stripped.match(/^(?:경기도|충청북도|충청남도)\\s+(.+?)\\s+((?:산\\s*)?\\d+(?:-\\d+)?)(?:\\s+외\\s*\\d+필지)?(?:\\s+(.+))?$/);
      if (mJibun) {{
        const loc = (mJibun[1] || '').trim();
        const jibun = (mJibun[2] || '').trim();
        const cname = (mJibun[3] || '').trim();
        const q = (cname && cname.length >= 2) ? `${{loc}} ${{cname}}` : `${{loc}} ${{jibun}}`;
        return q.replace(/\\s+/g, ' ').replace(/[/]+/g, ' ').trim();
      }}
      return stripped.replace(/[/]+/g, ' ').trim();
    }}

    function buildNaverLandUrl(address, sigungu) {{
      const q = extractNaverLandQuery(address, sigungu);
      if (!q) return 'https://fin.land.naver.com/map';
      return `https://m.land.naver.com/search/result/${{encodeURIComponent(q)}}`;
    }}

    function buildTableRow(row) {{
      const caseHtml = `<div class="cell-case"><a href="javascript:void(0)" class="case-link" onclick="openCaseDetailModal('${{escapeHtml(row.case_no)}}')" title="클릭하면 대법원 법원경매 상세정보(기일내역·명세서·임차인·감정평가요항) 및 대법원 사이트 바로가기를 엽니다">${{escapeHtml(row.case_no)}} <span class="case-link-badge">상세</span></a><span class="cell-court">${{escapeHtml(row.court_name || '')}} ${{escapeHtml(row.dept_name || '')}}</span></div>`;
      const sclTxt = row.purpose_scl || '아파트';
      const purposeHtml = `<div class="cell-purpose" title="${{escapeHtml(row.purpose)}}">${{escapeHtml(sclTxt)}}<span class="cell-purpose-sub">건물·주거용</span></div>`;
      const naverQuery = extractNaverLandQuery(row.address, row.sigungu);
      const naverUrl = buildNaverLandUrl(row.address, row.sigungu);
      const addrHtml = `<div class="cell-addr"><a href="${{naverUrl}}" target="_blank" rel="noopener noreferrer" class="addr-naver-link" title="네이버 부동산에서 '${{escapeHtml(naverQuery)}}' 시세·실거래·매물 바로 보기">${{escapeHtml(row.address)}}<span class="naver-land-badge">N 부동산</span></a></div>`;
      const detailHtml = `<div class="cell-detail">${{escapeHtml(row.detail)}}</div>`;
      const noteHtml = `<div class="cell-note">${{escapeHtml(row.note)}}</div>`;

      const pwr = row.spec_opposing_power || '';
      const senior = row.spec_senior_date && row.spec_senior_date !== '-' ? row.spec_senior_date : '';
      const divDate = row.spec_end_div_date && row.spec_end_div_date !== '-' ? row.spec_end_div_date : '';
      const tenantSum = row.spec_tenant_summary && row.spec_tenant_summary !== '-' ? row.spec_tenant_summary : '';
      const rightsNote = row.spec_rights_note && row.spec_rights_note !== '-' ? row.spec_rights_note : '';

      let specBadgeCls = 'spec-none';
      let specBadgeTxt = pwr || '명세서미발급(신건등)';
      if (pwr === '임차인없음(채무자/공실)') {{
        specBadgeCls = 'spec-safe-clean';
        specBadgeTxt = '🟢 임차인없음(채무자/공실)';
      }} else if (pwr === '대항력없음(안전)') {{
        specBadgeCls = 'spec-safe-junior';
        specBadgeTxt = '🔵 대항력없음(후순위·안전)';
      }} else if (pwr === '선순위·인수주의') {{
        specBadgeCls = 'spec-warn-senior';
        specBadgeTxt = '🔴 선순위·인수주의';
      }} else if (pwr === '임차인있음(전입확인)') {{
        specBadgeCls = 'spec-check';
        specBadgeTxt = '🟠 임차인있음(전입확인)';
      }}

      let specLines = `<span class="spec-badge ${{specBadgeCls}}">${{escapeHtml(specBadgeTxt)}}</span>`;
      if (senior || divDate) {{
        const sPart = senior ? `말소기준: ${{escapeHtml(senior)}}` : '';
        const dPart = divDate ? `배당종기: ${{escapeHtml(divDate)}}` : '';
        specLines += `<span class="spec-meta">${{[sPart, dPart].filter(Boolean).join(' | ')}}</span>`;
      }}
      if (tenantSum) {{
        specLines += `<span class="spec-tenant">${{escapeHtml(tenantSum)}}</span>`;
      }}
      if (rightsNote) {{
        specLines += `<span class="spec-rmk">※ ${{escapeHtml(rightsNote)}}</span>`;
      }}
      const specHtml = `<div class="cell-spec">${{specLines}}</div>`;

      const appraisalHtml = `<div class="cell-price" data-order="${{row.appraisal_price || 0}}">${{formatPrice(row.appraisal_price)}}</div>`;

      const minRateSub = row.min_rate !== null && row.min_rate !== undefined
        ? `<span class="sub-rate">(최저가율 ${{row.min_rate}}%)</span>` : '';
      const minBidHtml = `<div class="cell-price" data-order="${{row.minimum_price || 0}}">${{formatPrice(row.minimum_price)}}${{minRateSub}}</div>`;

      const saleDateHtml = `<div class="cell-date">${{escapeHtml(row.sale_date || '-')}}</div>`;

      const isSold = row.result_status.startsWith('매각');
      const isSched = row.result_status.startsWith('입찰예정');
      const badgeCls = isSold ? 'badge-sold' : (isSched ? 'badge-scheduled' : 'badge-failed');
      const statusBadge = `<span class="badge-status ${{badgeCls}}">${{escapeHtml(row.result_status)}}</span>` +
        (row.fail_count > 0 ? `<span class="fail-sub">(유찰 ${{row.fail_count}}회)</span>` : '<span class="fail-sub">(신건)</span>');

      const soldPriceHtml = `<div class="cell-price ${{isSold ? 'sold-price' : ''}}" data-order="${{row.winning_price || 0}}">${{formatPrice(row.winning_price)}}</div>`;

      const sggKey = `${{row.region}}|${{row.sigungu || '기타'}}`;
      const refSggRate = globalSggRefMap[sggKey];

      let saleRateHtml = `<div class="rate-box" data-order="-1"><span style="color:#94a3b8;">-</span></div>`;
      if (row.sale_rate !== null && row.sale_rate !== undefined) {{
        const c = getRateColor(row.sale_rate);
        const w = Math.min(100, Math.max(5, Number(row.sale_rate)));
        saleRateHtml = `
          <div class="rate-box" data-order="${{row.sale_rate}}">
            <span class="rate-num" style="color:${{c}};">${{row.sale_rate}}%</span>
            <div class="rate-bar-bg">
              <div class="rate-bar-fill" style="width:${{w}}%;background:${{c}};"></div>
            </div>
          </div>
        `;
      }} else if (isSched && refSggRate !== null && refSggRate !== undefined) {{
        const gapVal = row.min_rate !== null && row.min_rate !== undefined
          ? Number((refSggRate - Number(row.min_rate)).toFixed(1))
          : null;
        const gapTxt = gapVal !== null
          ? `<span class="ref-gap-sub">최저가 대비 ${{gapVal >= 0 ? '+' + gapVal : gapVal}}%p</span>`
          : '';
        saleRateHtml = `
          <div class="rate-box" data-order="${{refSggRate * 0.001}}">
            <span class="ref-rate-pill" title="해당 시/군/구 아파트 평균 매각가율 참고치">지역낙찰 ${{refSggRate}}%</span>
            ${{gapTxt}}
          </div>
        `;
      }}

      return [
        caseHtml,
        purposeHtml,
        addrHtml,
        detailHtml,
        noteHtml,
        specHtml,
        appraisalHtml,
        minBidHtml,
        saleDateHtml,
        statusBadge,
        soldPriceHtml,
        saleRateHtml
      ];
    }}

    let currentModalRow = null;

    function fmtYmd(v) {{
      if (!v) return '-';
      const s = String(v).trim().replace(/[^0-9]/g, '');
      if (s.length === 8) return `${{s.slice(0, 4)}}-${{s.slice(4, 6)}}-${{s.slice(6, 8)}}`;
      return String(v);
    }}

    function fmtHm(v) {{
      if (!v) return '';
      const s = String(v).trim();
      if (s.length === 4) return `${{s.slice(0, 2)}}:${{s.slice(2, 4)}}`;
      return s;
    }}

    function showCopyToast(msg) {{
      const el = document.getElementById('mdlCopyToast');
      if (!el) return;
      el.textContent = msg;
      el.style.display = 'inline-block';
      setTimeout(() => {{ el.style.display = 'none'; }}, 3500);
    }}

    function copyTextToClipboard(text, msg) {{
      if (navigator.clipboard && navigator.clipboard.writeText) {{
        navigator.clipboard.writeText(text).then(() => showCopyToast(msg)).catch(() => {{}});
      }} else {{
        const ta = document.createElement('textarea');
        ta.value = text;
        document.body.appendChild(ta);
        ta.select();
        document.execCommand('copy');
        document.body.removeChild(ta);
        showCopyToast(msg);
      }}
    }}

    const DXDY_KND_MAP = {{
      '01': '매각기일',
      '02': '매각결정기일',
      '03': '대금지급기한',
      '04': '대금지급및배당기일',
      '05': '배당기일'
    }};

    const DXDY_RSLT_MAP = {{
      '001': '매각',
      '002': '유찰',
      '003': '최고가매수신고',
      '004': '매각허가',
      '005': '매각불허가',
      '006': '기일변경',
      '007': '차순위매수신고',
      '012': '납부',
      '013': '미납'
    }};

    const AEE_ITM_MAP = {{
      '00083001': '위치 및 주위환경',
      '00083002': '교통상황',
      '00083003': '대중교통 및 도로상황',
      '00083004': '형태 및 이용상태',
      '00083005': '건물의 구조 및 면적',
      '00083006': '이용상태',
      '00083007': '설비내역',
      '00083008': '토지이용계획 및 제한상태',
      '00083009': '공부와의 차이',
      '00083010': '기타 참고사항'
    }};

    function renderBaseModalHtml(row, liveStatusHtml) {{
      const isSold = row.result_status.startsWith('매각');
      const isSched = row.result_status.startsWith('입찰예정');
      const badgeCls = isSold ? 'badge-sold' : (isSched ? 'badge-scheduled' : 'badge-failed');
      const deposit10 = row.minimum_price ? formatPrice(Math.round(Number(row.minimum_price) * 0.1)) : '-';
      const mNum = String(row.case_no || '').match(/^(\\d{{4}})타경(\\d+)$/);
      const csYear = mNum ? mNum[1] : (row.case_year || '');
      const csNumOnly = mNum ? mNum[2] : (row.case_no || '');

      return `
        <div style="background:#f8fafc;border:1px solid #cbd5e1;border-radius:10px;padding:11px 14px;font-size:12.5px;color:#334155;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;">
          <div>
            💡 <b>대법원 경매사건검색 안내</b>: 상단 파란 버튼을 누르면 사건번호 숫자(<b>${{escapeHtml(csNumOnly)}}</b>)가 자동 복사되며, 대법원 검색창에서 <b>법원: ${{escapeHtml(row.court_name)}}</b> · <b>연도: ${{escapeHtml(csYear)}}</b> · <b>번호: ${{escapeHtml(csNumOnly)}} (Ctrl+V)</b>로 즉시 조회할 수 있습니다.
          </div>
        </div>

        <div>
          <h4 class="dtl-section-title">
            <span>Ⅰ. 사건 및 매각물건 핵심 요약 (DB 저장 기준)</span>
            <span class="badge-status ${{badgeCls}}">${{escapeHtml(row.result_status)}} (${{row.fail_count > 0 ? '유찰 ' + row.fail_count + '회' : '신건'}})</span>
          </h4>
          <table class="dtl-grid-table">
            <tbody>
              <tr>
                <th>사건번호 / 물건번호</th>
                <td><strong>${{escapeHtml(row.case_no)}}</strong> (물건번호 ${{escapeHtml(row.item_no || '1')}})</td>
                <th>관할법원 / 담당계</th>
                <td>${{escapeHtml(row.court_name || '-')}} ${{escapeHtml(row.dept_name || '')}}</td>
              </tr>
              <tr>
                <th>소재지</th>
                <td colspan="3">
                  <a href="${{buildNaverLandUrl(row.address, row.sigungu)}}" target="_blank" rel="noopener noreferrer" class="addr-naver-link" style="font-weight:700;" title="네이버 부동산에서 시세·실거래·매물 바로 보기">
                    ${{escapeHtml(row.address)}}<span class="naver-land-badge">N 부동산 바로가기 ↗</span>
                  </a>
                </td>
              </tr>
              <tr>
                <th>물건내역 (구조·면적)</th>
                <td>${{escapeHtml(row.detail || '-')}}</td>
                <th>용도</th>
                <td>${{escapeHtml(row.purpose || '-')}}</td>
              </tr>
              <tr>
                <th>감정평가액</th>
                <td><strong>${{formatPrice(row.appraisal_price)}}</strong></td>
                <th>최저매각가격 (최저가율)</th>
                <td><strong style="color:#1d4ed8;">${{formatPrice(row.minimum_price)}}</strong> ${{row.min_rate ? '(' + row.min_rate + '%)' : ''}} · <span style="color:#475569;font-size:11.5px;">입찰보증금(10%): ${{deposit10}}</span></td>
              </tr>
              <tr>
                <th>매각기일</th>
                <td><strong>${{escapeHtml(row.sale_date || '-')}}</strong></td>
                <th>매각대금 (낙찰가율)</th>
                <td><strong style="color:#047857;">${{formatPrice(row.winning_price)}}</strong> ${{row.sale_rate ? '(' + row.sale_rate + '%)' : ''}}</td>
              </tr>
              <tr>
                <th>매각물건명세서 권리분석</th>
                <td><strong>${{escapeHtml(row.spec_opposing_power || '명세서미발급(신건등)')}}</strong></td>
                <th>최선순위설정 / 배당종기</th>
                <td>말소기준: <strong>${{escapeHtml(row.spec_senior_date || '-')}}</strong> | 배당요구종기: <strong>${{escapeHtml(row.spec_end_div_date || '-')}}</strong></td>
              </tr>
              <tr>
                <th>임차인 / 점유현황 요약</th>
                <td colspan="3">${{escapeHtml(row.spec_tenant_summary || '-')}}</td>
              </tr>
              <tr>
                <th>물건·명세서 비고 / 인수권리</th>
                <td colspan="3" style="color:#b45309;font-weight:600;">${{escapeHtml(row.spec_rights_note && row.spec_rights_note !== '-' ? row.spec_rights_note : (row.note || '-'))}}</td>
              </tr>
            </tbody>
          </table>
        </div>

        <div id="mdlLiveCourtContainer">
          ${{liveStatusHtml}}
        </div>
      `;
    }}

    function renderLiveCourtDetailSection(data, row) {{
      if (!data || !data.ok) {{
        const errMsg = (data && data.error) ? data.error : '로컬 서버(app.py · http://127.0.0.1:5000)가 실행 중이면 대법원 실시간 기일내역·현황조사서·감정평가요항표를 즉시 불러옵니다.';
        return `
          <div style="background:#fffbeb;border:1px solid #fde68a;border-radius:10px;padding:12px 16px;font-size:12.5px;color:#92400e;">
            ℹ️ <b>대법원 실시간 상세 API 안내</b>: ${{escapeHtml(errMsg)}}
          </div>
        `;
      }}

      const csBase = data.csBaseInfo || {{}};
      const dxdyInfo = data.dspslGdsDxdyInfo || {{}};
      const dstrtLst = data.dstrtDemnInfo || [];
      const dxdyLst = data.gdsDspslDxdyLst || [];
      const bldLst = (data.bldSdtrDtlLstAll && data.bldSdtrDtlLstAll[0]) ? data.bldSdtrDtlLstAll[0] : (data.bldSdtrDtlLstAll || []);
      const aeeLst = data.aeeWevlMnpntLst || [];
      const rletLst = data.curstRletLst || [];
      const lserLst = data.curstLserLst || [];

      const endDivYmd = dstrtLst.length > 0 ? fmtYmd(dstrtLst[0].dstrtDemnLstprdYmd) : (row.spec_end_div_date || '-');
      const dposRate = dxdyInfo.prchDposRate || 10;
      const lwsPrc = dxdyInfo.fstPbancLwsDspslPrc || dxdyInfo.lwsDspslPrc || row.minimum_price;
      const dposAmt = lwsPrc ? formatPrice(Math.round(Number(lwsPrc) * (Number(dposRate) / 100))) : '-';

      let html = '';

      // Ⅱ. 대법원 실시간 사건 기본정보 & 매각물건명세서 원문
      html += `
        <div>
          <h4 class="dtl-section-title">
            <span>Ⅱ. 대법원 실시간 사건기본정보 &amp; 매각물건명세서 상세</span>
            <span style="font-size:11.5px;color:#059669;font-weight:700;">● 대법원 서버 실시간 연동됨</span>
          </h4>
          <table class="dtl-grid-table">
            <tbody>
              <tr>
                <th>사건명</th>
                <td><strong>${{escapeHtml(csBase.csNm || '부동산경매')}}</strong></td>
                <th>담당계 / 전화번호</th>
                <td>${{escapeHtml(csBase.cortAuctnJdbnNm || row.dept_name || '-')}} (${{escapeHtml(csBase.jdbnTelno || '-')}})</td>
              </tr>
              <tr>
                <th>사건접수일 / 개시결정일</th>
                <td>접수: ${{fmtYmd(csBase.csRcptYmd)}} | 개시결정: <strong>${{fmtYmd(csBase.csCmdcYmd)}}</strong></td>
                <th>청구금액 / 배당요구종기일</th>
                <td>청구액: <strong>${{formatPrice(csBase.clmAmt)}}</strong> | 배당종기: <strong style="color:#1d4ed8;">${{escapeHtml(endDivYmd)}}</strong></td>
              </tr>
              <tr>
                <th>매각기일 / 입찰장소</th>
                <td><strong>${{fmtYmd(dxdyInfo.dspslDxdyYmd || row.sale_date)}} ${{fmtHm(dxdyInfo.fstDspslHm)}}</strong> (${{escapeHtml(dxdyInfo.dspslPlcNm || '-')}})</td>
                <th>매각결정기일 / 장소</th>
                <td>${{fmtYmd(dxdyInfo.dspslDcsnDxdyYmd)}} ${{fmtHm(dxdyInfo.dspslDcsnHm)}} (${{escapeHtml(dxdyInfo.dspslDcsnPlcNm || '-')}})</td>
              </tr>
              <tr>
                <th>최선순위 설정일자 (말소기준)</th>
                <td><strong style="color:#dc2626;">${{escapeHtml(dxdyInfo.tprtyRnkHypthcStngDts || row.spec_senior_date || '-')}}</strong></td>
                <th>매수신청보증금 / 명세서작성일</th>
                <td>최저가의 ${{dposRate}}% (<strong>${{dposAmt}}</strong>) | 작성일: ${{fmtYmd(dxdyInfo.gdsSpcfcWrtYmd || row.spec_wrt_date)}}</td>
              </tr>
              <tr>
                <th>매각으로 소멸되지 않는 권리</th>
                <td colspan="3" style="color:#991b1b;font-weight:700;">${{escapeHtml(dxdyInfo.ndstrcRghCtt || '해당사항 없음')}}</td>
              </tr>
              <tr>
                <th>설정된 지상권 개요</th>
                <td colspan="3">${{escapeHtml(dxdyInfo.sprfcExstcDts || '해당사항 없음')}}</td>
              </tr>
              <tr>
                <th>매각물건명세서 비고</th>
                <td colspan="3" style="color:#b45309;font-weight:600;">${{escapeHtml(dxdyInfo.gdsSpcfcRmk || dxdyInfo.dspslGdsRmk || row.note || '-')}}</td>
              </tr>
            </tbody>
          </table>
        </div>
      `;

      // Ⅲ. 현황조사서 (부동산 점유관계 및 임차인 상세 목록)
      let possTexts = rletLst.map(r => {{
        const ctt = String(r.gdsPossCtt || '').replace(/<[^>]+>/g, ' ').replace(/\\s+/g, ' ').trim();
        return ctt ? `• [물건 ${{r.objctSeq || '1'}}] ${{escapeHtml(ctt)}}` : '';
      }}).filter(Boolean).join('<br>');

      let tenantRowsHtml = '';
      if (lserLst.length > 0) {{
        tenantRowsHtml = lserLst.map((t, i) => `
          <tr>
            <td>${{i + 1}}</td>
            <td><strong>${{escapeHtml(t.intrpsNm || '-')}}</strong></td>
            <td>${{escapeHtml(t.lesPartCtt || '-')}}</td>
            <td><strong>${{escapeHtml(t.mvinDtlCtt || '-')}}</strong></td>
            <td>${{escapeHtml(t.rgstryCrtcpCfmtnCtt || '-')}}</td>
            <td style="text-align:right;font-weight:700;">${{escapeHtml(t.lesDposDts || '-')}}</td>
            <td style="text-align:right;">${{escapeHtml(t.mmrntAmtDts || '-')}}</td>
          </tr>
        `).join('');
      }} else {{
        tenantRowsHtml = `<tr><td colspan="7" style="color:#64748b;padding:12px;">현황조사서상 등재된 임차인 내역이 없습니다. (채무자·소유자 점유 또는 전입세대 없음)</td></tr>`;
      }}

      html += `
        <div style="margin-top:16px;">
          <h4 class="dtl-section-title">
            <span>Ⅲ. 현황조사서 (점유관계 및 임차인 상세 현황)</span>
            <span style="font-size:12px;color:#475569;">등재 임차인 ${{lserLst.length}}명</span>
          </h4>
          ${{possTexts ? `<div style="background:#f8fafc;border:1px solid #cbd5e1;border-radius:8px;padding:10px 14px;font-size:12px;line-height:1.5;margin-bottom:8px;color:#1e293b;"><b>[점유관계 조사내용]</b><br>${{possTexts}}</div>` : ''}}
          <table class="dtl-list-table">
            <thead>
              <tr>
                <th>순번</th>
                <th>임차인(점유자)</th>
                <th>점유부분</th>
                <th>전입일자</th>
                <th>확정일자/등기일</th>
                <th>보증금</th>
                <th>차임(월세)</th>
              </tr>
            </thead>
            <tbody>${{tenantRowsHtml}}</tbody>
          </table>
        </div>
      `;

      // Ⅳ. 회차별 기일내역 (gdsDspslDxdyLst)
      if (dxdyLst.length > 0) {{
        const dxdyRowsHtml = dxdyLst.map((d, idx) => {{
          const knd = DXDY_KND_MAP[d.auctnDxdyKndCd] || d.auctnDxdyKndCd || '매각기일';
          const rslt = DXDY_RSLT_MAP[d.auctnDxdyRsltCd] || (d.auctnDxdyGdsStatCd === '00' ? '진행예정' : (d.auctnDxdyRsltCd || '-'));
          const rsltColor = rslt.includes('매각') ? '#047857' : (rslt === '유찰' ? '#b91c1c' : '#1d4ed8');
          return `
            <tr>
              <td>${{idx + 1}}회</td>
              <td><strong>${{fmtYmd(d.dxdyYmd)}}</strong> ${{fmtHm(d.dxdyHm)}}</td>
              <td>${{escapeHtml(knd)}}</td>
              <td>${{escapeHtml(d.dxdyPlcNm || '-')}}</td>
              <td style="text-align:right;font-weight:600;">${{formatPrice(d.tsLwsDspslPrc)}}</td>
              <td style="font-weight:800;color:${{rsltColor}};">${{escapeHtml(rslt)}}</td>
              <td style="text-align:right;font-weight:700;color:#047857;">${{formatPrice(d.dspslAmt)}}</td>
            </tr>
          `;
        }}).join('');

        html += `
          <div style="margin-top:16px;">
            <h4 class="dtl-section-title">
              <span>Ⅳ. 회차별 기일내역 (매각기일 · 최저매각가격 · 결과 히스토리)</span>
              <span style="font-size:12px;color:#475569;">총 ${{dxdyLst.length}}회 기일</span>
            </h4>
            <table class="dtl-list-table">
              <thead>
                <tr>
                  <th>회차</th>
                  <th>기일일시</th>
                  <th>기일종류</th>
                  <th>기일장소</th>
                  <th>최저매각가격</th>
                  <th>기일결과</th>
                  <th>매각대금</th>
                </tr>
              </thead>
              <tbody>${{dxdyRowsHtml}}</tbody>
            </table>
          </div>
        `;
      }}

      // Ⅴ. 건물 구조 및 감정평가요항표
      if ((Array.isArray(bldLst) && bldLst.length > 0) || aeeLst.length > 0) {{
        const bldTxt = Array.isArray(bldLst)
          ? bldLst.map(b => `${{escapeHtml(b.rletDvsDts || '')}} ${{escapeHtml(b.bldSdtrDtlDts || '')}}`).join(' / ')
          : '';
        const aeeRows = aeeLst.map((a, idx) => {{
          const title = AEE_ITM_MAP[a.aeeWevlMnpntItmCd] || `평가요항 ${{idx + 1}}`;
          return `
            <tr>
              <th>${{escapeHtml(title)}}</th>
              <td colspan="3">${{escapeHtml(a.aeeWevlMnpntCtt || '-')}}</td>
            </tr>
          `;
        }}).join('');

        html += `
          <div style="margin-top:16px;">
            <h4 class="dtl-section-title">
              <span>Ⅴ. 건물 구조·면적 및 감정평가요항표</span>
            </h4>
            <table class="dtl-grid-table">
              <tbody>
                ${{bldTxt ? `<tr><th>건물 구조·층별면적</th><td colspan="3" style="white-space:pre-line;">${{bldTxt}}</td></tr>` : ''}}
                ${{aeeRows}}
              </tbody>
            </table>
          </div>
        `;
      }}

      return html;
    }}

    function fetchLiveCourtDetailForModal(row) {{
      const container = document.getElementById('mdlLiveCourtContainer');
      if (!container) return;
      container.innerHTML = `
        <div style="background:#eff6ff;border:1px solid #bfdbfe;border-radius:10px;padding:14px 16px;font-size:13px;color:#1e40af;font-weight:700;">
          ⏳ 대법원 법원경매 서버에서 실시간 상세정보(기일내역 · 매각물건명세서 · 현황조사서 임차인 · 감정평가요항표)를 조회 중입니다...
        </div>
      `;

      const qs = new URLSearchParams({{
        doc_id: row.doc_id || '',
        case_no: row.case_no || '',
        item_no: row.item_no || '1',
        court_name: row.court_name || ''
      }}).toString();

      const apiUrl = (window.location.protocol === 'file:')
        ? `http://127.0.0.1:5000/api/case-detail?${{qs}}`
        : `/api/case-detail?${{qs}}`;

      fetch(apiUrl)
        .then(resp => resp.json())
        .then(data => {{
          if (currentModalRow && currentModalRow.case_no === row.case_no) {{
            container.innerHTML = renderLiveCourtDetailSection(data, row);
          }}
        }})
        .catch(() => {{
          if (currentModalRow && currentModalRow.case_no === row.case_no) {{
            container.innerHTML = renderLiveCourtDetailSection({{ ok: false }}, row);
          }}
        }});
    }}

    function openCaseDetailModal(caseNo) {{
      const row = auctionRows.find(r => r.case_no === caseNo);
      if (!row) return;
      currentModalRow = row;

      $('#mdlTitle').text(`${{row.case_no}} (${{row.court_name || ''}} ${{row.dept_name || ''}})`);
      $('#mdlSubTitle').text(`${{row.address || ''}} | ${{row.detail || ''}}`);
      $('#mdlBodyContent').html(renderBaseModalHtml(row, ''));
      $('#caseDetailModal').addClass('open');

      fetchLiveCourtDetailForModal(row);
    }}

    function closeCaseDetailModal() {{
      $('#caseDetailModal').removeClass('open');
      currentModalRow = null;
    }}

    function syncMapRegionTabs() {{
      const curRegion = $('#regionFilter').val();
      $('.map-region-tabs .tab-btn').each(function () {{
        $(this).toggleClass('active', $(this).attr('data-region') === curRegion);
      }});
    }}

    function renderFallbackTableRows(rows) {{
      const tbody = document.querySelector('#auctionTable tbody');
      if (!tbody) return;
      const slice = rows.slice(0, 150);
      tbody.innerHTML = slice.map(r => {{
        const cols = buildTableRow(r);
        return `<tr>${{cols.map(c => `<td>${{c}}</td>`).join('')}}</tr>`;
      }}).join('');
    }}

    function refreshAll() {{
      const filteredRows = getFilteredRows(false, false);
      const regionLevelRows = getFilteredRows(true, false);
      const allProvincesRows = getFilteredRows(true, true);

      try {{ updateKPIs(filteredRows); }} catch (e) {{ console.error(e); }}
      try {{ renderSvgMap(allProvincesRows); }} catch (e) {{ console.error(e); }}
      try {{ renderSigunguSummaryTable(regionLevelRows); }} catch (e) {{ console.error(e); }}
      try {{ updateChart(regionLevelRows, filteredRows); }} catch (e) {{ console.error(e); }}

      if (dataTableInstance) {{
        dataTableInstance.clear();
        dataTableInstance.rows.add(filteredRows.map(buildTableRow));
        dataTableInstance.draw();
      }} else {{
        renderFallbackTableRows(filteredRows);
      }}
    }}

    $(document).ready(function () {{
      try {{ initYearFilters(); }} catch (e) {{ console.error(e); }}
      try {{ populateSigungu(); }} catch (e) {{ console.error(e); }}
      try {{ initSvgMapPanZoom(); }} catch (e) {{ console.error(e); }}

      // DataTables 초기화 전에도 먼저 KPI·지도·요약표를 즉시 렌더링하여 모바일 화면 공백('-') 방지
      setViewBoxForSelection('', '');
      refreshAll();

      try {{
        if (window.jQuery && $.fn && typeof $.fn.DataTable === 'function') {{
          dataTableInstance = $('#auctionTable').DataTable({{
            data: auctionRows.map(buildTableRow),
            autoWidth: false,
            paging: true,
            searching: true,
            ordering: true,
            pageLength: 20,
            lengthMenu: [10, 20, 40, 50, 100, 300],
            order: [[8, 'desc'], [11, 'desc']],
            language: {{
              search: '통합검색:',
              lengthMenu: '_MENU_ 개씩 보기',
              info: '총 _TOTAL_건 중 _START_ ~ _END_ 표시',
              infoEmpty: '표시할 데이터가 없습니다.',
              infoFiltered: '(전체 _MAX_건에서 필터링됨)',
              zeroRecords: '조건에 맞는 경매 물건이 없습니다.',
              paginate: {{
                first: '처음',
                last: '마지막',
                next: '다음',
                previous: '이전'
              }}
            }}
          }});
        }}
      }} catch (e) {{
        console.error('DataTables init fallback:', e);
        renderFallbackTableRows(getFilteredRows(false, false));
      }}

      $('#regionFilter').on('change', function () {{
        populateSigungu();
        syncMapRegionTabs();
        setViewBoxForSelection($('#regionFilter').val(), '');
        refreshAll();
      }});

      $('#sigunguFilter').on('change', function () {{
        setViewBoxForSelection($('#regionFilter').val(), $('#sigunguFilter').val());
        refreshAll();
      }});

      $('#caseYearFilter, #saleYearFilter, #saleDateFilter, #lclFilter, #mclFilter, #sclFilter, #resultFilter, #failCountFilter, #minRateFilter, #rightsFilter').on('change', function () {{
        refreshAll();
      }});

      $('#quickModeTabs .mode-tab-btn').on('click', function () {{
        const resMode = $(this).attr('data-result') || '';
        const failMode = $(this).attr('data-fail') || '';
        const minRateMode = $(this).attr('data-minrate') || '';
        const rightsMode = $(this).attr('data-rights') || '';
        $('#resultFilter').val(resMode);
        $('#failCountFilter').val(failMode);
        $('#minRateFilter').val(minRateMode);
        $('#rightsFilter').val(rightsMode);
        refreshAll();
      }});

      $('.map-region-tabs .tab-btn').on('click', function () {{
        const rg = $(this).attr('data-region');
        $('#regionFilter').val(rg);
        populateSigungu();
        $('#sigunguFilter').val('');
        syncMapRegionTabs();
        setViewBoxForSelection(rg, '');
        refreshAll();
      }});

      $('.chart-tabs .tab-btn').on('click', function () {{
        $('.chart-tabs .tab-btn').removeClass('active');
        $(this).addClass('active');
        currentChartMode = $(this).attr('data-chart');
        refreshAll();
      }});

      $('#resetBtn').on('click', function () {{
        $('#regionFilter').val('');
        populateSigungu();
        $('#sigunguFilter').val('');
        $('#caseYearFilter').val('');
        $('#saleYearFilter').val('');
        $('#saleDateFilter').val('');
        $('#lclFilter').val('건물');
        $('#mclFilter').val('주거용건물');
        $('#sclFilter').val('아파트');
        $('#resultFilter').val('');
        $('#failCountFilter').val('');
        $('#minRateFilter').val('');
        $('#rightsFilter').val('');
        syncMapRegionTabs();
        setViewBoxForSelection('', '');
        refreshAll();
      }});

      $('#btnCloseModal').on('click', function () {{
        closeCaseDetailModal();
      }});

      $('#caseDetailModal').on('click', function (e) {{
        if (e.target === this) {{
          closeCaseDetailModal();
        }}
      }});

      $(document).on('keydown', function (e) {{
        if (e.key === 'Escape' && $('#caseDetailModal').hasClass('open')) {{
          closeCaseDetailModal();
        }}
      }});

      $('#btnOpenCourtCaseSearch').on('click', function () {{
        if (!currentModalRow) return;
        const mNum = String(currentModalRow.case_no || '').match(/^(\\d{{4}})타경(\\d+)$/);
        const csNumOnly = mNum ? mNum[2] : (currentModalRow.case_no || '');
        copyTextToClipboard(csNumOnly, `사건번호 '${{csNumOnly}}' 복사됨! 대법원 창에서 법원(${{currentModalRow.court_name}}) 선택 후 Ctrl+V 하세요.`);
        window.open('https://www.courtauction.go.kr/pgj/index.on?w2xPath=/pgj/ui/pgj100/PGJ159M00.xml', '_blank');
      }});

      $('#btnOpenNaverLand').on('click', function () {{
        if (!currentModalRow) return;
        const url = buildNaverLandUrl(currentModalRow.address, currentModalRow.sigungu);
        window.open(url, '_blank', 'noopener,noreferrer');
      }});

      $('#btnOpenCourtDirectPopup').on('click', function () {{
        if (!currentModalRow) return;
        fetchLiveCourtDetailForModal(currentModalRow);
      }});

      $('#btnCopyCaseNo').on('click', function () {{
        if (!currentModalRow) return;
        const txt = `[${{currentModalRow.court_name}}] ${{currentModalRow.case_no}} | ${{currentModalRow.address}}`;
        copyTextToClipboard(txt, '사건번호 및 소재지 복사 완료!');
      }});

      function renderMobileModalHtml(info) {{
        const ghPagesUrl = 'https://tojung-e.github.io/auction/';
        const isCloudHosted = window.location.protocol === 'https:' && !window.location.hostname.includes('127.0.0.1') && !window.location.hostname.includes('localhost');
        const cloudUrl = isCloudHosted ? window.location.href.split('#')[0] : ghPagesUrl;
        const pubUrl = (info && info.public_url) ? info.public_url : cloudUrl;
        const lanUrl = (info && info.lan_url) ? info.lan_url : (window.location.origin.startsWith('http') ? window.location.origin : 'http://192.168.75.60:5000');

        const pubQr = pubUrl ? `https://api.qrserver.com/v1/create-qr-code/?size=160x160&data=${{encodeURIComponent(pubUrl)}}` : '';
        const lanQr = (lanUrl && !lanUrl.includes('0.x')) ? `https://api.qrserver.com/v1/create-qr-code/?size=160x160&data=${{encodeURIComponent(lanUrl)}}` : '';

        return `
          <div class="mobile-link-grid">
            <div class="mobile-link-card" style="border-color:#93c5fd;background:#eff6ff;">
              <div style="font-size:14px;font-weight:800;color:#1e3a8a;">🌐 1. 외부 어디서나 접속 (5G / LTE / GitHub Pages)</div>
              <div style="font-size:12px;color:#475569;">${{isCloudHosted ? '✅ 현재 24시간 상시 클라우드 링크로 접속 중 (PC 꺼도 작동)' : '집 밖에서도 스마트폰으로 대시보드 및 상세정보 조회 가능'}}</div>
              ${{pubUrl ? `
                <img src="${{pubQr}}" alt="외부 접속 QR코드" style="width:150px;height:150px;border-radius:10px;border:1px solid #bfdbfe;background:#fff;padding:6px;" />
                <div class="mobile-url-box">${{escapeHtml(pubUrl)}}</div>
                <div style="display:flex;gap:8px;flex-wrap:wrap;justify-content:center;">
                  <a href="${{escapeHtml(pubUrl)}}" target="_blank" class="btn-court-go">🔗 새 탭으로 열기</a>
                  <button type="button" class="btn-court-sub" onclick="navigator.clipboard.writeText('${{escapeHtml(pubUrl)}}');alert('모바일 링크가 복사되었습니다! 카카오톡 나에게 보내기 등으로 스마트폰에서 여세요.');">📋 외부 링크 복사</button>
                </div>
              ` : `
                <div style="padding:18px 12px;background:#ffffff;border:1px dashed #93c5fd;border-radius:10px;font-size:12.5px;color:#1e40af;line-height:1.55;">
                  <b>외부 공개 링크 안내</b><br>
                  • GitHub Pages 배포 시: <code>https://&lt;아이디&gt;.github.io/&lt;저장소명&gt;/</code> 주소로 PC가 꺼져 있어도 24시간 접속됩니다.<br>
                  • 로컬 서버 실행 시: <code>python app.py</code> 실행 시 자동 외부 터널 링크가 생성됩니다.
                </div>
              `}}
            </div>

            <div class="mobile-link-card">
              <div style="font-size:14px;font-weight:800;color:#0f172a;">📶 2. 동일 Wi-Fi (공유기) 고속 접속</div>
              <div style="font-size:12px;color:#475569;">PC와 스마트폰이 같은 공유기(Wi-Fi)에 연결되어 있을 때</div>
              ${{lanQr ? `<img src="${{lanQr}}" alt="Wi-Fi 접속 QR코드" style="width:150px;height:150px;border-radius:10px;border:1px solid #cbd5e1;background:#fff;padding:6px;" />` : ''}}
              <div class="mobile-url-box" style="color:#0f172a;border-color:#cbd5e1;">${{escapeHtml(lanUrl)}}</div>
              <div style="display:flex;gap:8px;flex-wrap:wrap;justify-content:center;">
                <a href="${{escapeHtml(lanUrl)}}" target="_blank" class="btn-court-sub">🔗 링크 열기</a>
                <button type="button" class="btn-court-sub" onclick="navigator.clipboard.writeText('${{escapeHtml(lanUrl)}}');alert('Wi-Fi 모바일 링크가 복사되었습니다!');">📋 Wi-Fi 링크 복사</button>
              </div>
            </div>
          </div>

          <div style="background:#f0fdf4;border:1px solid #bbf7d0;border-radius:10px;padding:12px 16px;font-size:12.5px;color:#166534;line-height:1.55;">
            ☁️ <b>PC가 꺼져 있을 때도 24시간 모바일에서 여는 팁</b>:<br>
            현재 이 <code>auction_datatable.html</code> 파일에는 <b>전체 경매물건·지도·지하철/고속도로·매각물건명세서 데이터가 파일 1개 안에 모두 내장</b>되어 있습니다.
            파일을 카카오톡 <b>나에게 보내기</b>로 전송해 스마트폰 브라우저로 바로 열거나, 무료 정적 호스팅(<b>Netlify Drop: app.netlify.com/drop</b> 또는 <b>GitHub Pages</b>)에 드래그 앤 드롭하면 PC를 꺼두어도 24시간 접속 가능한 영구 웹 링크가 만들어집니다.
          </div>
        `;
      }}

      function openMobileAccessModal() {{
        $('#mobileModalBody').html('<div style="padding:20px;text-align:center;font-weight:700;color:#1e40af;">⏳ 모바일 접속 링크 및 QR코드 정보를 불러오는 중...</div>');
        $('#mobileAccessModal').addClass('open');

        const apiUrl = (window.location.protocol === 'file:')
          ? 'http://127.0.0.1:5000/api/access-info'
          : '/api/access-info';

        fetch(apiUrl)
          .then(r => r.json())
          .then(info => {{
            $('#mobileModalBody').html(renderMobileModalHtml(info));
          }})
          .catch(() => {{
            $('#mobileModalBody').html(renderMobileModalHtml(null));
          }});
      }}

      $('#btnOpenMobileModal').on('click', function () {{
        openMobileAccessModal();
      }});

      $('#btnCloseMobileModal').on('click', function () {{
        $('#mobileAccessModal').removeClass('open');
      }});

      $('#mobileAccessModal').on('click', function (e) {{
        if (e.target === this) {{
          $('#mobileAccessModal').removeClass('open');
        }}
      }});
    }});
  </script>
</body>
</html>
"""


# 지난주(2026-10-29) 수집 로그에서 복원된 10/22 유찰 물건 백업 레코드
RECOVERED_OCT22_RECORDS: list[dict] = [
    {
        "doc_id": "B0002142024013008978411",
        "case_no": "2024타경89784",
        "raw_case_no": "2024타경89784",
        "item_no": "1",
        "court_name": "의정부지방법원",
        "dept_name": "경매5계",
        "purpose": "건물/주거용건물/아파트",
        "purpose_lcl": "건물",
        "purpose_mcl": "주거용건물",
        "purpose_scl": "아파트",
        "region": "경기도",
        "sigungu": "연천군",
        "address": "경기도 연천군 전곡읍 전곡리 381-7 1층101호",
        "detail": "[집합건물 구조 철근콘크리트조 면적 59.81㎡]",
        "note": "건축법상 사용승인 받지 않은 건물로 대지권 미등기 상태임. (최저매각가격은 건물만의 평가가격임)",
        "appraisal_price": 53200000,
        "minimum_price": 6259000,
        "sale_date": "2026-10-22",
        "result_status": "유찰",
        "winning_price": None,
        "fail_count": 7,
        "source_url": PAGE_URL,
        "collected_at": "2026-10-29 22:10:29",
    },
    {
        "doc_id": "B0002142025013007232511",
        "case_no": "2025타경72325",
        "raw_case_no": "2025타경72325",
        "item_no": "1",
        "court_name": "의정부지방법원",
        "dept_name": "경매5계",
        "purpose": "건물/주거용건물/아파트",
        "purpose_lcl": "건물",
        "purpose_mcl": "주거용건물",
        "purpose_scl": "아파트",
        "region": "경기도",
        "sigungu": "의정부시",
        "address": "경기도 의정부시 의정부동 214-76 혜성루첸리 10층1005호",
        "detail": "[집합건물 철근콘크리트구조 21.314㎡]",
        "note": "-",
        "appraisal_price": 150000000,
        "minimum_price": 73500000,
        "sale_date": "2026-10-22",
        "result_status": "유찰",
        "winning_price": None,
        "fail_count": 6,
        "source_url": PAGE_URL,
        "collected_at": "2026-10-29 22:10:29",
    },
    {
        "doc_id": "B0002142025013007244011",
        "case_no": "2025타경72440",
        "raw_case_no": "2025타경72440",
        "item_no": "1",
        "court_name": "의정부지방법원",
        "dept_name": "경매5계",
        "purpose": "건물/주거용건물/아파트",
        "purpose_lcl": "건물",
        "purpose_mcl": "주거용건물",
        "purpose_scl": "아파트",
        "region": "경기도",
        "sigungu": "의정부시",
        "address": "경기도 의정부시 의정부동 167-16 드림타운 6층611호",
        "detail": "[집합건물 철근콘크리트구조 15.52㎡]",
        "note": "-",
        "appraisal_price": 84000000,
        "minimum_price": 84000000,
        "sale_date": "2026-10-22",
        "result_status": "유찰",
        "winning_price": None,
        "fail_count": 8,
        "source_url": PAGE_URL,
        "collected_at": "2026-10-29 22:10:29",
    },
    {
        "doc_id": "B0002142026013007043911",
        "case_no": "2026타경70439",
        "raw_case_no": "2026타경70439",
        "item_no": "1",
        "court_name": "의정부지방법원",
        "dept_name": "경매5계",
        "purpose": "건물/주거용건물/아파트",
        "purpose_lcl": "건물",
        "purpose_mcl": "주거용건물",
        "purpose_scl": "아파트",
        "region": "경기도",
        "sigungu": "의정부시",
        "address": "경기도 의정부시 민락동 757-4 탑석드림캐슬아파트 405동 7층704호",
        "detail": "[집합건물 철근콘크리트 벽식구조 59.42㎡]",
        "note": "-",
        "appraisal_price": 362000000,
        "minimum_price": 362000000,
        "sale_date": "2026-10-22",
        "result_status": "유찰",
        "winning_price": None,
        "fail_count": 1,
        "source_url": PAGE_URL,
        "collected_at": "2026-10-29 22:10:29",
    },
]


def merge_two_records(existing: dict, incoming: dict) -> dict:
    """
    기존 레코드(existing)와 신규 수집 레코드(incoming)를 병합하되,
    이미 저장된 매각결과(매각대금·매각가율·매각상태)나 매각물건명세서 데이터가 절대 유실되지 않도록 보호합니다.
    """
    existing = enrich_row(dict(existing))
    incoming = enrich_row(dict(incoming))
    merged = dict(existing)

    existing_status = str(existing.get('result_status') or '')
    incoming_status = str(incoming.get('result_status') or '')
    existing_is_sold = existing_status.startswith('매각') or bool(existing.get('winning_price'))
    incoming_is_sold = incoming_status.startswith('매각') or bool(incoming.get('winning_price'))

    existing_date = str(existing.get('sale_date') or '')
    incoming_date = str(incoming.get('sale_date') or '')

    # 기본 메타데이터 보완 (더 상세한 텍스트 우선 보존)
    for k in ('doc_id', 'court_name', 'dept_name', 'purpose', 'purpose_lcl', 'purpose_mcl', 'purpose_scl', 'region', 'sigungu', 'address'):
        if incoming.get(k) and (not merged.get(k) or merged.get(k) == '-'):
            merged[k] = incoming[k]

    for text_key in ('detail', 'note'):
        inc_val = str(incoming.get(text_key) or '').strip()
        ex_val = str(merged.get(text_key) or '').strip()
        if inc_val and inc_val != '-' and (not ex_val or ex_val == '-' or len(inc_val) > len(ex_val)):
            merged[text_key] = inc_val

    # 매각물건명세서 및 임차인 현황 필드 보존
    for spec_key in ('spec_wrt_date', 'spec_senior_date', 'spec_end_div_date', 'spec_opposing_power', 'spec_tenant_summary', 'spec_rights_note'):
        inc_spec = str(incoming.get(spec_key) or '').strip()
        ex_spec = str(merged.get(spec_key) or '').strip()
        if inc_spec and inc_spec not in ('', '-', '명세서미발급(신건등)'):
            merged[spec_key] = inc_spec
        elif not ex_spec and inc_spec:
            merged[spec_key] = inc_spec

    if incoming.get('appraisal_price'):
        merged['appraisal_price'] = incoming['appraisal_price']

    merged['fail_count'] = max(int(existing.get('fail_count') or 0), int(incoming.get('fail_count') or 0))

    # 1) 신규 데이터가 '매각'(낙찰) 결과인 경우 -> 매각결과 컬럼 업데이트!
    if incoming_is_sold:
        merged['result_status'] = incoming_status if incoming_status.startswith('매각') else '매각'
        if incoming.get('winning_price'):
            merged['winning_price'] = incoming['winning_price']
        if incoming.get('minimum_price'):
            merged['minimum_price'] = incoming['minimum_price']
        if incoming_date:
            merged['sale_date'] = incoming_date
        if incoming.get('source_url'):
            merged['source_url'] = incoming['source_url']
    # 2) 기존 데이터가 이미 '매각'(낙찰) 완료된 물건인 경우 -> 절대 '입찰예정'이나 '유찰'로 덮어쓰지 않고 보존!
    elif existing_is_sold:
        merged['result_status'] = existing_status if existing_status.startswith('매각') else '매각'
        merged['winning_price'] = existing.get('winning_price')
    # 3) 아직 매각되지 않은 물건 (입찰예정 <-> 유찰 간 전환)
    else:
        if incoming_date > existing_date:
            # 더 최신(미래) 매각기일이 잡힌 경우 (예: 지난 기일 유찰 후 다음 차수 입찰예정 기일이 잡힘)
            merged['sale_date'] = incoming_date
            merged['result_status'] = incoming_status
            if incoming.get('minimum_price'):
                merged['minimum_price'] = incoming['minimum_price']
            if incoming.get('source_url'):
                merged['source_url'] = incoming['source_url']
        elif incoming_date == existing_date:
            # 같은 기일이라면 '입찰예정'보다 기일 종료 후 결과인 '유찰'을 우선 반영
            if existing_status == '입찰예정' and incoming_status == '유찰':
                merged['result_status'] = '유찰'
                if incoming.get('source_url'):
                    merged['source_url'] = incoming['source_url']
            else:
                if incoming.get('minimum_price') and not merged.get('minimum_price'):
                    merged['minimum_price'] = incoming['minimum_price']
                if str(incoming.get('source_url') or '') == DETAIL_PAGE_URL:
                    merged['source_url'] = DETAIL_PAGE_URL

    merged['collected_at'] = incoming.get('collected_at') or existing.get('collected_at')
    return enrich_row(merged)


def deduplicate_by_case_no(rows: list[dict]) -> tuple[list[dict], int]:
    dedup_map: dict[str, dict] = {}
    removed_count = 0
    for row in rows:
        case_no = (row.get('raw_case_no') or row.get('case_no') or '').strip()
        if not case_no:
            continue
        row['case_no'] = case_no
        row['raw_case_no'] = case_no
        if case_no not in dedup_map:
            dedup_map[case_no] = enrich_row(dict(row))
        else:
            removed_count += 1
            dedup_map[case_no] = merge_two_records(dedup_map[case_no], row)
    return list(dedup_map.values()), removed_count


def load_existing_db_rows() -> list[dict]:
    """SQLite DB(auction.db)에 이미 저장된 모든 레코드를 읽어와 유실을 이중 방지합니다."""
    if not DB_PATH.exists():
        return []
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        db_rows = conn.execute('SELECT * FROM auction_records').fetchall()
        conn.close()
        result = []
        for r in db_rows:
            d = dict(r)
            d['raw_case_no'] = d.get('case_no') or ''
            result.append(enrich_row(d))
        return result
    except Exception:
        return []


def record_crawl_history_log(summary: dict, trigger_source: str = '수동/즉시 실행'):
    """크롤링 실행 결과를 crawl_schedule.log 및 SQLite crawl_history 테이블에 기록합니다."""
    log_path = DATA_DIR / 'crawl_schedule.log'
    log_path.parent.mkdir(parents=True, exist_ok=True)
    ts = summary.get('collected_at') or datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    sc = summary.get('status_counts') or {}
    rc = summary.get('region_counts') or {}
    line = (
        f"[{ts}] [{trigger_source}] 크롤링 완료: 총 누적 {summary.get('deduplicated_total_count')}건 "
        f"(입찰예정 {sc.get('입찰예정', 0)}건 · 매각 {sc.get('매각', 0)}건 · 유찰 {sc.get('유찰', 0)}건 | "
        f"경기 {rc.get('경기도', 0)} · 충북 {rc.get('충청북도', 0)} · 충남 {rc.get('충청남도', 0)} | "
        f"명세서신규수집 {summary.get('spec_fetched_count', 0)}건)\n"
    )
    with log_path.open('a', encoding='utf-8') as f:
        f.write(line)

    try:
        conn = sqlite3.connect(DB_PATH)
        conn.execute(
            '''
            CREATE TABLE IF NOT EXISTS crawl_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                collected_at TEXT,
                trigger_source TEXT,
                raw_fetched_count INTEGER,
                total_count INTEGER,
                scheduled_count INTEGER,
                sold_count INTEGER,
                failed_count INTEGER,
                spec_fetched_count INTEGER,
                avg_sale_rate REAL
            )
            '''
        )
        conn.execute(
            '''
            INSERT INTO crawl_history (
                collected_at, trigger_source, raw_fetched_count, total_count,
                scheduled_count, sold_count, failed_count, spec_fetched_count, avg_sale_rate
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''',
            (
                ts,
                trigger_source,
                summary.get('raw_fetched_count', 0),
                summary.get('deduplicated_total_count', 0),
                sc.get('입찰예정', 0),
                sc.get('매각', 0),
                sc.get('유찰', 0),
                summary.get('spec_fetched_count', 0),
                summary.get('avg_sale_rate_percent', 0.0),
            ),
        )
        conn.commit()
        conn.close()
    except Exception:
        pass


def collect_live_results(use_cached_if_available: bool = False, trigger_source: str = '수동/즉시 실행'):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    collected_at = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    existing_rows: list[dict] = [enrich_row(dict(r)) for r in RECOVERED_OCT22_RECORDS]

    # 1) SQLite DB에 저장되어 있던 기존 매각결과/물건 데이터 로드 (유실 방지 안전장치 1)
    existing_rows.extend(load_existing_db_rows())

    # 2) 기존 저장된 JSON 데이터가 있으면 삭제하지 않고 로드하여 누적 병합 (유실 방지 안전장치 2)
    if RAW_JSON_PATH.exists():
        try:
            cached_rows = json.loads(RAW_JSON_PATH.read_text(encoding='utf-8'))
            if isinstance(cached_rows, list) and cached_rows:
                existing_rows.extend(enrich_row(r) for r in cached_rows)
        except Exception:
            pass

    rows: list[dict] = list(existing_rows)
    raw_total_count = len(rows)

    if not use_cached_if_available or not existing_rows:
        opener = create_session_opener()
        fetched_rows: list[dict] = []

        for sd_cd, region_name in TARGET_REGIONS:
            # [단계 1] 물건상세검색(PGJ151) 조회 -> 앞으로 경매 진행될 '입찰예정' 물건 선행 확보
            detail_items = fetch_detail_search_items_for_region(opener, sd_cd=sd_cd)
            fetched_rows.extend(
                transform_item(item, region_name, collected_at, source_type='detail')
                for item in detail_items
            )

            # [단계 2] 최신 매각결과검색(PGJ158) 조회 -> 경매 종료된 물건에 매각결과·매각대금·매각가율 업데이트
            raw_items = fetch_court_items_for_region(opener, sd_cd=sd_cd)
            fetched_rows.extend(
                transform_item(item, region_name, collected_at, source_type='result')
                for item in raw_items
            )

        raw_total_count = len(fetched_rows)
        rows.extend(fetched_rows)

    if not rows:
        raise RuntimeError('공식 법원 페이지 API에서 결과 행을 추출하지 못했습니다.')

    allowed_region_set = {r_name for _, r_name in TARGET_REGIONS}
    rows = [
        r for r in rows
        if r.get('region') in allowed_region_set
        and (r.get('purpose_scl') == TARGET_SUB or TARGET_SUB in str(r.get('purpose') or ''))
        and not str(r.get('note') or '').startswith('근린생활시설(')
    ]

    rows, duplicate_removed_count = deduplicate_by_case_no(rows)

    # [단계 4] 입찰예정 물건에 대한 매각물건명세서(최선순위설정일·배당종기·비고) 및 현황조사서(임차인·대항력) 수집
    spec_fetched_count = 0
    if not use_cached_if_available:
        spec_fetched_count = enrich_rows_with_specifications(rows, max_workers=4)

    region_counts: dict[str, int] = {}
    for _, r_name in TARGET_REGIONS:
        region_counts[r_name] = sum(1 for r in rows if r.get('region') == r_name)

    RAW_JSON_PATH.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')
    save_rows_to_csv(rows)
    save_rows_to_db(rows)

    html_content = build_standalone_html(rows, region_counts, collected_at)
    HTML_OUTPUT_PATH.write_text(html_content, encoding='utf-8')
    INDEX_HTML_PATH.write_text(html_content, encoding='utf-8')

    sold_with_rate = [r for r in rows if r.get('sale_rate') is not None]
    avg_sale_rate = round(sum(r['sale_rate'] for r in sold_with_rate) / len(sold_with_rate), 1) if sold_with_rate else 0.0
    status_counts = {
        '입찰예정': sum(1 for r in rows if str(r.get('result_status') or '').startswith('입찰예정')),
        '매각': sum(1 for r in rows if str(r.get('result_status') or '').startswith('매각')),
        '유찰': sum(1 for r in rows if str(r.get('result_status') or '') == '유찰'),
    }

    summary = {
        'raw_fetched_count': raw_total_count,
        'duplicate_removed_count': duplicate_removed_count,
        'deduplicated_total_count': len(rows),
        'spec_fetched_count': spec_fetched_count,
        'region_counts': region_counts,
        'status_counts': status_counts,
        'sold_with_rate_count': len(sold_with_rate),
        'avg_sale_rate_percent': avg_sale_rate,
        'raw_json': str(RAW_JSON_PATH),
        'raw_csv': str(RAW_CSV_PATH),
        'sqlite_db': str(DB_PATH),
        'html_file': str(HTML_OUTPUT_PATH),
        'collected_at': collected_at,
    }
    if not use_cached_if_available:
        record_crawl_history_log(summary, trigger_source=trigger_source)
    return rows, summary


if __name__ == '__main__':
    use_cache = '--cached' in sys.argv
    rows, summary = collect_live_results(use_cached_if_available=use_cache)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
