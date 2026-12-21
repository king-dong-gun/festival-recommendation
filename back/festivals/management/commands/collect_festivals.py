"""
한국관광공사 TourAPI(KorService2)에서 축제 데이터를 수집해 fixture(JSON)로 저장한다.

사용법 (back/ 에서):
    python manage.py collect_festivals                      # 2025-01-01 이후 시작 축제 수집
    python manage.py collect_festivals --start-date 20240101
    python manage.py collect_festivals --skip-overview      # 소개글(상세 API) 없이 빠르게

결과물:
    festivals/fixtures/festivals.json   → python manage.py loaddata festivals
    festivals/data/overview_cache.json  → 상세 API 응답 캐시 (호출 한도 절약, 이어받기용)

DB에 직접 쓰지 않으므로 migrate 전에도 실행할 수 있다.
"""

import html
import json
import re
import time
from datetime import date, datetime
from pathlib import Path
from urllib.parse import unquote

import requests
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from festivals.tagging import apply_tags

BASE_URL = 'https://apis.data.go.kr/B551011/KorService2'
APP_DIR = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT = APP_DIR / 'fixtures' / 'festivals.json'
CACHE_PATH = APP_DIR / 'data' / 'overview_cache.json'

# 법정동 시·도 코드 (lDongRegnCd)
LDONG_REGION = {
    '11': '서울', '26': '부산', '27': '대구', '28': '인천', '29': '광주',
    '30': '대전', '31': '울산', '36': '세종', '41': '경기', '43': '충북',
    '44': '충남', '46': '전남', '47': '경북', '48': '경남', '50': '제주',
    '51': '강원', '52': '전북', '42': '강원', '45': '전북',
}
# TourAPI 구 지역코드 (areacode)
AREA_REGION = {
    '1': '서울', '2': '인천', '3': '대전', '4': '대구', '5': '광주',
    '6': '부산', '7': '울산', '8': '세종', '31': '경기', '32': '강원',
    '33': '충북', '34': '충남', '35': '경북', '36': '경남', '37': '전북',
    '38': '전남', '39': '제주',
}
# 주소 첫 단어 → 시·도 (코드가 모두 비어 있을 때 대비)
ADDR_PREFIX_REGION = [
    ('서울', '서울'), ('부산', '부산'), ('대구', '대구'), ('인천', '인천'),
    ('광주', '광주'), ('대전', '대전'), ('울산', '울산'), ('세종', '세종'),
    ('경기', '경기'), ('강원', '강원'), ('충청북', '충북'), ('충북', '충북'),
    ('충청남', '충남'), ('충남', '충남'), ('전라북', '전북'), ('전북', '전북'),
    ('전라남', '전남'), ('전남', '전남'), ('경상북', '경북'), ('경북', '경북'),
    ('경상남', '경남'), ('경남', '경남'), ('제주', '제주'),
]


class QuotaExceeded(Exception):
    """일일 호출 한도 초과."""


class Command(BaseCommand):
    help = 'TourAPI에서 축제 데이터를 수집해 festivals/fixtures/festivals.json 으로 저장합니다.'

    def add_arguments(self, parser):
        parser.add_argument('--start-date', default='20250101',
                            help='이 날짜 이후 시작하는 축제 (YYYYMMDD, 기본 20250101)')
        parser.add_argument('--end-date', default='',
                            help='이 날짜까지 시작하는 축제 (YYYYMMDD, 선택)')
        parser.add_argument('--skip-overview', action='store_true',
                            help='상세 API(소개글) 호출을 건너뜀')
        parser.add_argument('--output', default=str(DEFAULT_OUTPUT), help='fixture 저장 경로')

    # ------------------------------------------------------------------ API
    def _service_key(self):
        key = settings.TOUR_API_KEY
        if not key:
            raise CommandError('back/.env 에 TOUR_API_KEY 를 설정해 주세요.')
        # 포털의 "Encoding" 키를 넣어도 requests 가 다시 인코딩하지 않도록 디코딩
        return unquote(key) if '%' in key else key

    def _call(self, operation, **params):
        query = {
            'serviceKey': self.key,
            'MobileOS': 'ETC',
            'MobileApp': 'FestivalRecommend',
            '_type': 'json',
            **params,
        }
        last_error = None
        for attempt in range(3):
            try:
                res = requests.get(f'{BASE_URL}/{operation}', params=query, timeout=15)
                res.raise_for_status()
                try:
                    data = res.json()
                except ValueError:
                    # 인증 오류 등은 _type=json 이어도 XML 로 내려온다
                    text = res.text
                    if 'LIMITED_NUMBER_OF_SERVICE_REQUESTS' in text:
                        raise QuotaExceeded(text[:200])
                    raise CommandError(f'{operation} 응답이 JSON 이 아닙니다:\n{text[:500]}')
                header = data.get('response', {}).get('header', {})
                code = header.get('resultCode')
                if code not in ('0000', '00', None):
                    msg = header.get('resultMsg', '')
                    if code == '22' or 'LIMITED' in msg:
                        raise QuotaExceeded(msg)
                    raise CommandError(f'{operation} 오류 {code}: {msg}')
                return data['response']['body']
            except requests.RequestException as e:
                last_error = e
                time.sleep(1 + attempt)
        raise CommandError(f'{operation} 요청 실패: {last_error}')

    @staticmethod
    def _items(body):
        items = body.get('items') or {}
        if not isinstance(items, dict):  # 결과가 없으면 "" 로 온다
            return []
        item = items.get('item') or []
        return item if isinstance(item, list) else [item]

    # ------------------------------------------------------------ 변환 유틸
    @staticmethod
    def _parse_date(value):
        try:
            return datetime.strptime(str(value).strip(), '%Y%m%d').date()
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _parse_coord(value):
        try:
            num = float(value)
        except (TypeError, ValueError):
            return None
        return num or None  # 0 은 좌표 없음으로 처리

    @staticmethod
    def _region(item):
        region = LDONG_REGION.get(str(item.get('lDongRegnCd') or '').strip())
        if region:
            return region
        region = AREA_REGION.get(str(item.get('areacode') or '').strip())
        if region:
            return region
        addr = (item.get('addr1') or '').strip()
        for prefix, name in ADDR_PREFIX_REGION:
            if addr.startswith(prefix):
                return name
        return None

    @staticmethod
    def _clean_overview(text):
        if not text:
            return None
        text = re.sub(r'<br\s*/?>', '\n', text, flags=re.IGNORECASE)
        text = re.sub(r'<[^>]+>', '', text)
        text = html.unescape(text).strip()
        return text or None

    # ----------------------------------------------------------------- 수집
    def _fetch_list(self, start_date, end_date):
        rows, page, total = [], 1, None
        while True:
            params = {'eventStartDate': start_date, 'numOfRows': 100, 'pageNo': page, 'arrange': 'A'}
            if end_date:
                params['eventEndDate'] = end_date
            body = self._call('searchFestival2', **params)
            total = int(body.get('totalCount') or 0)
            items = self._items(body)
            rows.extend(items)
            self.stdout.write(f'  목록 {page}페이지: {len(rows)}/{total}')
            if not items or len(rows) >= total:
                break
            page += 1
            time.sleep(0.2)
        return rows

    def _fetch_overviews(self, content_ids, cache):
        todo = [cid for cid in content_ids if cid not in cache]
        self.stdout.write(f'상세(소개글) 수집: 캐시 {len(content_ids) - len(todo)}건, 신규 호출 {len(todo)}건')
        try:
            for i, cid in enumerate(todo, 1):
                items = self._items(self._call('detailCommon2', contentId=cid))
                cache[cid] = items[0].get('overview', '') if items else ''
                if i % 50 == 0:
                    self._save_cache(cache)
                    self.stdout.write(f'  {i}/{len(todo)}')
                time.sleep(0.1)
        except QuotaExceeded as e:
            self.stdout.write(self.style.WARNING(
                f'일일 호출 한도에 걸려 중단했습니다 ({e}). 내일 같은 명령을 다시 실행하면 이어서 받습니다.'))
        finally:
            self._save_cache(cache)

    @staticmethod
    def _load_cache():
        if CACHE_PATH.exists():
            return json.loads(CACHE_PATH.read_text(encoding='utf-8'))
        return {}

    @staticmethod
    def _save_cache(cache):
        CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        CACHE_PATH.write_text(json.dumps(cache, ensure_ascii=False), encoding='utf-8')

    @staticmethod
    def _existing_pks(output):
        """기존 fixture 의 content_id → pk 를 유지해 다른 fixture(후기 등)의 FK가 깨지지 않게 한다."""
        if not output.exists():
            return {}
        data = json.loads(output.read_text(encoding='utf-8'))
        return {row['fields']['content_id']: row['pk'] for row in data
                if row['model'] == 'festivals.festival'}

    # ----------------------------------------------------------------- main
    def handle(self, *args, **options):
        self.key = self._service_key()
        output = Path(options['output'])

        self.stdout.write(f"축제 목록 수집 (eventStartDate={options['start_date']})")
        raw = self._fetch_list(options['start_date'], options['end_date'])

        festivals, skipped = {}, 0
        for item in raw:
            cid = str(item.get('contentid') or '').strip()
            title = (item.get('title') or '').strip()
            start = self._parse_date(item.get('eventstartdate'))
            end = self._parse_date(item.get('eventenddate'))
            region = self._region(item)
            if not (cid and title and start and end and region) or cid in festivals:
                skipped += 1
                continue
            address = ' '.join(filter(None, [(item.get('addr1') or '').strip(),
                                             (item.get('addr2') or '').strip()]))
            festivals[cid] = {
                'content_id': cid,
                'title': title[:100],
                'region': region,
                'address': address[:200] or None,
                'start_date': start,
                'end_date': max(start, end),
                'image_url': (item.get('firstimage') or '').strip() or None,
                'map_x': self._parse_coord(item.get('mapx')),
                'map_y': self._parse_coord(item.get('mapy')),
                'overview': None,
            }
        self.stdout.write(f'유효 {len(festivals)}건 / 제외 {skipped}건 (필수값 누락·중복)')

        if not options['skip_overview']:
            cache = self._load_cache()
            self._fetch_overviews(list(festivals), cache)
            for cid, fest in festivals.items():
                fest['overview'] = self._clean_overview(cache.get(cid))

        # fixture 작성 (기존 pk 유지, 신규는 뒤에 이어 붙임)
        pk_map = self._existing_pks(output)
        next_pk = max(pk_map.values(), default=0) + 1
        rows = []
        for fest in sorted(festivals.values(), key=lambda f: (f['start_date'], f['content_id'])):
            pk = pk_map.get(fest['content_id'])
            if pk is None:
                pk, next_pk = next_pk, next_pk + 1
            fields = {k: (v.isoformat() if isinstance(v, date) else v) for k, v in fest.items()}
            rows.append({'model': 'festivals.festival', 'pk': pk, 'fields': fields})
        rows = apply_tags(rows)  # 테마 태그 자동 분류 (Tag 행이 앞에 붙음)

        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')

        today = date.today().isoformat()
        rows = [r for r in rows if r['model'] == 'festivals.festival']
        upcoming = sum(1 for r in rows if r['fields']['end_date'] >= today)
        no_overview = sum(1 for r in rows if not r['fields']['overview'])
        self.stdout.write(self.style.SUCCESS(
            f'저장 완료: {output} ({len(rows)}건, 진행 중·예정 {upcoming}건, 소개글 없음 {no_overview}건)'))
        if len(rows) < 500:
            self.stdout.write(self.style.WARNING(
                '500건 미만입니다. --start-date 를 더 이전으로 잡아 다시 실행해 보세요.'))
