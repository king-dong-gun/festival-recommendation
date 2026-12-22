"""
축제 fixture 의 각 축제에 TourAPI 소개 정보(detailIntro2)를 채운다.
    운영 시간(play_time), 이용 요금(fee), 행사 장소(event_place), 프로그램(program), 문의 전화(tel)
    요금 분류(fee_type): 요금 원문을 free / partial / paid / unknown 으로 판정 (fee_type_of)

detailIntro2 는 축제 하나당 한 번 불러야 해서, 응답을 캐시에 저장하고 이미 받은 축제는 다시 부르지 않는다.
끝나지 않은 축제부터 받으므로, 일일 호출 한도에 걸려 멈춰도 지금 열리는 축제 정보는 먼저 채워진다.
한도에 걸리면 다음 날 같은 명령을 다시 실행하면 이어서 받는다.

사용법 (back/ 에서):
    python manage.py collect_details            # 받을 것 받고 fixture 갱신
    python manage.py collect_details --limit 50 # 이번에는 50건만 호출
    python manage.py collect_details --offline  # 호출 없이 캐시만으로 fixture 갱신

결과물:
    festivals/fixtures/festivals.json      → python manage.py loaddata festivals
    festivals/data/intro_cache.json        → 응답 캐시 (git 에 올리지 않음)
"""

import collections
import html
import json
import re
import time
from datetime import date
from pathlib import Path

from django.core.management.base import BaseCommand

from .collect_festivals import APP_DIR, DEFAULT_OUTPUT, Command as Collect, QuotaExceeded

INTRO_CACHE_PATH = APP_DIR / 'data' / 'intro_cache.json'
FESTIVAL_TYPE = 15  # TourAPI 콘텐츠 타입: 축제공연행사

# TourAPI 필드 → Festival 필드 (최대 길이, None 이면 제한 없음)
INTRO_FIELDS = {
    'playtime': ('play_time', None),
    'usetimefestival': ('fee', None),
    'eventplace': ('event_place', 300),
    'program': ('program', None),
    'sponsor1tel': ('tel', 100),
}


def clean_text(value):
    """<br> 은 줄바꿈으로, 나머지 태그는 지우고, HTML 엔티티를 푼다."""
    if not value:
        return ''
    text = re.sub(r'<br\s*/?>', '\n', str(value), flags=re.IGNORECASE)
    text = re.sub(r'<[^>]+>', '', text)
    text = html.unescape(text)
    # 줄바꿈 없이 붙어 오는 목록 ("- 성인 12,000원- 어린이 9,000원※ 할인") 을 줄마다 나눈다
    text = re.sub(r'(?<=\S)(- |※)', r'\n\1', text)
    text = '\n'.join(line.strip() for line in text.splitlines())
    return re.sub(r'\n{3,}', '\n\n', text).strip()


# "무료" 로 시작하면 무료 (입장료 무료, 무료 입장 포함). "- 일반 65,000원 ※ 무료: 24개월 미만" 은 유료.
FREE_HEAD = re.compile(r'^[-·※]?(입장료|관람료|참가비|입장|관람)?무료')
PAID_HINT = re.compile(r'\d[\d,]*원|유료')


def fee_type_of(fee):
    """요금 원문 → free / partial(무료지만 일부 유료) / paid / unknown(공연별 상이, 홈페이지 참조, 빈 값)."""
    text = re.sub(r'\s', '', fee or '')
    if not text:
        return 'unknown'
    if FREE_HEAD.match(text):
        return 'partial' if PAID_HINT.search(text) else 'free'
    if PAID_HINT.search(text):
        return 'paid'
    return 'unknown'


def intro_fields(raw):
    """캐시에 저장한 detailIntro2 응답 하나 → Festival 필드 dict."""
    raw = raw or {}
    fields = {}
    for source, (target, limit) in INTRO_FIELDS.items():
        text = clean_text(raw.get(source))
        fields[target] = text[:limit] if limit else text
    fields['fee_type'] = fee_type_of(fields['fee'])
    return fields


def load_intro_cache():
    if INTRO_CACHE_PATH.exists():
        return json.loads(INTRO_CACHE_PATH.read_text(encoding='utf-8'))
    return {}


def save_intro_cache(cache):
    INTRO_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    INTRO_CACHE_PATH.write_text(json.dumps(cache, ensure_ascii=False), encoding='utf-8')


class Command(BaseCommand):
    help = '축제 fixture 에 TourAPI 소개 정보(운영 시간·요금·장소·프로그램·문의 전화)를 채웁니다.'

    def add_arguments(self, parser):
        parser.add_argument('--fixture', default=str(DEFAULT_OUTPUT))
        parser.add_argument('--limit', type=int, default=0, help='이번에 호출할 최대 건수 (0 = 제한 없음)')
        parser.add_argument('--offline', action='store_true', help='API 호출 없이 캐시만으로 fixture 갱신')

    def handle(self, *args, **options):
        path = Path(options['fixture'])
        rows = json.loads(path.read_text(encoding='utf-8'))
        festivals = [row['fields'] for row in rows if row['model'] == 'festivals.festival']
        cache = load_intro_cache()

        if not options['offline']:
            self._fetch(festivals, cache, options['limit'])

        filled = 0
        for fields in festivals:
            raw = cache.get(fields['content_id'])
            fields.update(intro_fields(raw))
            filled += raw is not None
        path.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')

        fee_types = collections.Counter(f['fee_type'] for f in festivals)
        self.stdout.write(self.style.SUCCESS(
            f'{path.name}: 축제 {len(festivals)}건 중 소개 정보 {filled}건 채움 '
            f'(운영 시간 {sum(1 for f in festivals if f["play_time"])}건, 요금 {sum(1 for f in festivals if f["fee"])}건)'))
        self.stdout.write('  요금 분류: ' + ', '.join(f'{k} {fee_types[k]}' for k in ('free', 'partial', 'paid', 'unknown')))
        if filled < len(festivals):
            self.stdout.write(f'  아직 받지 않은 축제 {len(festivals) - filled}건: 다음에 같은 명령으로 이어서 받습니다.')

    def _fetch(self, festivals, cache, limit):
        today = date.today().isoformat()
        # 끝나지 않은 축제 먼저, 그다음 최근에 끝난 축제 순
        todo = sorted((f for f in festivals if f['content_id'] not in cache),
                      key=lambda f: (f['end_date'] < today, -int(f['end_date'].replace('-', ''))))
        if limit:
            todo = todo[:limit]
        cached = sum(1 for f in festivals if f['content_id'] in cache)
        self.stdout.write(f'소개 정보 수집: 캐시 {cached}건, 신규 호출 {len(todo)}건')
        api = Collect()
        api.key = api._service_key()
        try:
            for i, fields in enumerate(todo, 1):
                cid = fields['content_id']
                items = api._items(api._call('detailIntro2', contentId=cid, contentTypeId=FESTIVAL_TYPE))
                item = items[0] if items else {}
                cache[cid] = {key: item.get(key) or '' for key in INTRO_FIELDS}
                if i % 50 == 0:
                    save_intro_cache(cache)
                    self.stdout.write(f'  {i}/{len(todo)}')
                time.sleep(0.1)
        except QuotaExceeded as e:
            self.stdout.write(self.style.WARNING(
                f'일일 호출 한도에 걸려 중단했습니다 ({e}). 내일 같은 명령을 다시 실행하면 이어서 받습니다.'))
        finally:
            save_intro_cache(cache)
