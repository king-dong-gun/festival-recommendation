"""
축제 도우미: LLM 이 뽑은 조건을 검증하고, 우리 DB 에서 축제를 찾아 답을 만든다.

1) clean(): LLM 응답·직전 조건을 허용된 값만 남긴다 (지역·테마는 목록에 있는 것만, 날짜는 형식 검사)
2) 검색: 조건으로 거르고 정렬해 기본 3개 (몇 개를 말했으면 그 개수, 최대 6개)
     sort  default 진행 중·가까운 날짜 순 (60일 넘는 상설 행사는 뒤로)
           popular 찜 많은 순 / soon 시작일 순 / reviews 후기 많은 순
           distance 내 위치에서 가까운 순 (위치는 프론트가 브라우저에서 받아 보내고, LLM 에는 보내지 않는다)
     basis bookmarks·reviews·preferences 면 그 기준과 지역·테마가 맞는 축제만 점수순
           (찜·후기 기준이면 이미 찜·후기한 축제는 뺀다)
3) 결과가 없으면 조건을 하나씩 풀어서 다시 찾는다
     날짜를 말했으면 같은 조건으로 작년 같은 시기 → 테마 → 키워드 → 무료 → 지역 순으로 뺀다
4) 답 문장·안내·이어서 물어볼 말은 템플릿으로 만든다 (LLM 이 축제 정보를 지어내지 않게)
5) 축제마다 한 줄 설명(summary)·추천 이유(reason)는 views 가 llm.describe() 로 받아 덮어쓴다.
   여기서는 LLM 이 실패해도 보여 줄 기본 문장(소개 첫 문장, 맞은 조건)을 붙여 둔다.
6) 주변 정보(nearby): "○○축제 근처 밥집", "첫 번째 축제 가는 방법"
   축제 하나를 정하고(이름 → 직전 목록 순서 → 직전 첫 축제) nearby 모듈(카카오·TAGO)로 sections 를 만든다.
   filters.shown 에 직전에 보여 준 축제 id 를 담아 두어 "거기", "2번"을 알아듣는다 (LLM 에는 보내지 않는다).
"""
import re

import calendar
import contextvars
import math
from dataclasses import dataclass, field
from datetime import date, timedelta

from django.conf import settings
from django.db.models import Count, Q

from festivals import recommendations
from festivals.models import REGIONS, Festival, Tag

from . import nearby as around
from . import plan as planner

DEFAULT_COUNT = 3
MAX_COUNT = 6
MAX_TAGS = 2
MAX_KEYWORD = 30
MAX_LABEL = 12
MAX_RANGE_DAYS = 366
LONG_DAYS = 60
SORTS = {'default': None, 'popular': '찜 많은 순', 'soon': '시작일 순', 'reviews': '후기 많은 순',
         'distance': '가까운 순'}
BASES = {
    'bookmarks': '찜한 축제와 비슷한',
    'reviews': '후기를 쓴 축제와 비슷한',
    'preferences': '내 취향에 맞는',
}
# 요금 조건: 무료는 '일부 유료'(무료 + 일부 체험 유료)까지, 일부 유료·유료는 그것만
FEES = {
    'free': ('무료', ('free', 'partial')),
    'partial': ('일부 유료', ('partial',)),
    'paid': ('유료', ('paid',)),
}
ONGOING = '진행 중'
STOPWORDS = {'축제', '행사', '페스티벌', '축제들'}

GREETING = '안녕하세요! 지역, 날짜, 분위기를 말해 주시면 축제어때에 있는 축제 중에서 골라 드릴게요.'
UNSUPPORTED = "저는 축제 찾기만 도와드릴 수 있어요. '이번 주말 서울 축제'처럼 물어봐 주세요."
EXAMPLES = ['이번 주말에 갈 만한 무료 축제', '부산 야경 축제 추천해줘', '아이랑 갈 만한 체험 축제']
NOTE_PARTIAL = '일부 유료로 표시된 축제는 체험·공연 일부에 요금이 있어요.'
NOTE_UNKNOWN = '요금 정보가 없는 축제는 공연·체험마다 요금이 다를 수 있어요. 자세히 보기에서 확인해 주세요.'
NOTE_DISTANCE = '거리는 내 위치에서 축제장까지의 직선거리예요.'
NEED_LOCATION = '내 위치를 알려 주시면 가까운 순으로 찾아 드릴게요.'
NOTE_MAX_COUNT = f'한 번에 {MAX_COUNT}개까지 보여 드려요.'
FEE_TEXT = {'free': '무료', 'partial': '일부 유료', 'paid': '유료', 'unknown': '요금 정보 없음'}
MAX_OVERVIEW = 500
MAX_PROGRAM = 200
NEARBY = {  # 종류: (제목·이어서 물어볼 말, 답 끝말)
    'transit': ('가는 방법', '가는 방법이에요.'),
    'food': ('주변 음식점', '주변 음식점이에요.'),
    'cafe': ('주변 카페', '주변 카페예요.'),
    'stay': ('주변 숙소', '주변 숙소예요.'),
}
ASK_FESTIVAL = "어느 축제 주변을 찾을까요? '화천산천어축제 근처 음식점'처럼 축제 이름을 같이 말해 주세요."
NO_COORDS = '이 축제는 위치 정보가 없어서 주변을 찾을 수 없어요. 자세히 보기에서 장소를 확인해 주세요.'
NOTE_PLACES = '별점과 후기는 카카오맵에서 확인해 주세요. 음식점·카페·숙소는 축제장에서 가까운 순이에요.'
NOTE_TRANSIT_DATA = ('버스는 국토교통부 버스 정보, 지하철·주차장은 카카오맵 기준이에요. '
                     '갈아타는 경로와 걸리는 시간은 길찾기에서 확인해 주세요.')
# 국토교통부 TAGO 에 버스 데이터가 없거나(서울·인천 정류장 0개) 노선이 거의 비어 있는(부산) 지역은
# 버스 조회(한 번에 3~5초)를 건너뛰고 지하철로 안내한다 (2026-12-23 지역별 점검)
NO_BUS_REGIONS = {'서울', '부산', '인천'}
NOTE_SUBWAY_ONLY = ('이 지역은 버스 노선 정보가 없어서 지하철로 안내해요. '
                    '버스와 갈아타는 경로는 길찾기에서 확인해 주세요.')
SUBWAY_SHOW = 3  # 가까운 지하철역 칸에 보여 줄 수
NOTE_ODSAY = ('대중교통 경로는 ODsay, 지하철역·주차장은 카카오맵 기준이에요. '
              '배차 간격과 막차 시간은 길찾기에서 확인해 주세요.')
# 외부 서비스를 못 쓸 때 (원인, 대신 할 수 있는 방법)
KAKAO_PROBLEMS = {
    around.FAILED: '주변 정보 서비스에서 답을 받지 못했어요. 카카오맵에서 축제장 주변을 확인해 주세요.',
    around.KEY_MISSING: '주변 정보 서비스가 연결되어 있지 않아요. 카카오맵에서 축제장 주변을 확인해 주세요.',
    around.NETWORK: '주변 정보 서비스와 연결이 원활하지 않아요. 카카오맵에서 축제장 주변을 확인해 주세요.',
}
ODSAY_PROBLEMS = {
    around.FAILED: '길찾기 서비스에서 답을 받지 못해 가까운 지하철·버스 정보로 안내해요.',
    around.KEY_MISSING: '길찾기 서비스가 연결되어 있지 않아 가까운 지하철·버스 정보로 안내해요.',
    around.NETWORK: '길찾기 서비스와 연결이 원활하지 않아 가까운 지하철·버스 정보로 안내해요.',
}
NOTE_KAKAO_TRANSIT = '지하철역·주차장은 카카오맵 기준이에요. 갈아타는 경로는 길찾기에서 확인해 주세요.'
MAX_NAME = 40
# 일정 짜기
PLAN_ASK_REGION = ("어느 지역으로 여행하세요? '서울에서 부산으로 2박 3일'처럼 말해 주세요.",
                   ['부산', '강원', '제주'])
PLAN_ASK_BOTH = ("언제, 얼마나 여행하세요? '이번 주말 1박 2일'처럼 말해 주세요.",
                 ['이번 주말 1박 2일', '다음 주 금요일부터 2박 3일'])
PLAN_ASK_DAYS = ("얼마나 여행하세요? '2박 3일', '당일치기'처럼 말해 주세요.", ['당일치기', '1박 2일', '2박 3일'])
PLAN_ASK_START = ("언제 출발하세요? '12월 26일', '이번 주말'처럼 말해 주세요.", ['이번 주말', '다음 주 금요일'])
NOTE_PLAN_DATA = ('이동은 ODsay, 음식점·숙소·관광명소는 카카오맵 기준이에요. '
                  '축제 운영 시간과 휴무일은 자세히 보기에서 확인해 주세요.')
NOTE_PLAN_NONE = '이 기간에 열리는 축제가 없어서 관광명소 위주로 짰어요.'
NOTE_PLAN_FILLED = '기간 안에 열리는 축제가 적어서 남는 일정은 근처 관광명소로 채웠어요.'
NOTE_PLAN_NO_ORIGIN = "출발지를 같이 말하면 오가는 길도 일정에 넣어 드려요. 예: '서울에서 출발'"
PLAN_ODSAY_PROBLEMS = {
    around.FAILED: '길찾기 서비스에서 답을 받지 못해 이동은 카카오맵 길찾기 링크로 안내해요.',
    around.KEY_MISSING: '길찾기 서비스가 연결되어 있지 않아 이동은 카카오맵 길찾기 링크로 안내해요.',
    around.NETWORK: '길찾기 서비스와 연결이 원활하지 않아 이동은 카카오맵 길찾기 링크로 안내해요.',
}
PLAN_CANDIDATES = 30
NOTE_LAST_YEAR = '이 시기 일정이 아직 올라오지 않아 작년 같은 시기에 열린 축제를 보여 드려요. 올해 날짜는 바뀔 수 있어요.'


@dataclass
class Conditions:
    regions: list = field(default_factory=list)
    start: date = None
    end: date = None
    date_label: str = None
    tags: list = field(default_factory=list)
    keyword: str = None
    count: int = None  # 보여 줄 개수 (말하지 않았으면 None → DEFAULT_COUNT)
    fee: str = None  # free / partial / paid / None
    sort: str = 'default'
    basis: str = None
    location: tuple = None  # (위도, 경도) 가까운 순 정렬용, filters(→ LLM)에는 넣지 않는다
    shown: list = field(default_factory=list)  # 직전에 보여 준 축제 id ("거기", "2번"), LLM 에는 보내지 않는다
    plan: bool = False  # 일정 짜기 중 (되물은 뒤 "2박 3일"처럼 답해도 이어 가려고 filters 에 남긴다)
    days: int = None  # 여행 일수 (2박 3일 → 3)
    origin: str = None  # 출발지 (일정 짜기)

    def to_json(self):
        return {
            'regions': self.regions,
            'start': self.start.isoformat() if self.start else None,
            'end': self.end.isoformat() if self.end else None,
            'date_label': self.date_label,
            'tags': self.tags,
            'keyword': self.keyword,
            'count': self.count,
            'fee': self.fee,
            'sort': self.sort,
            'basis': self.basis,
            'shown': self.shown,
            'plan': self.plan,
            'days': self.days,
            'origin': self.origin,
        }

    def for_llm(self):
        """LLM 에 보내는 직전 조건 (축제 id 는 빼고)."""
        data = self.to_json()
        data.pop('shown')
        return data

    def chips(self):
        chips = list(self.regions)
        if self.start:
            chips.append(self.date_label or date_text(self.start, self.end))
        if self.keyword:
            chips.append(f"'{self.keyword}'")
        if self.fee:
            chips.append(FEES[self.fee][0])
        chips += [f'#{tag}' for tag in self.tags]
        if SORTS.get(self.sort):
            chips.append(SORTS[self.sort])
        return chips


def date_text(start, end):
    """2026-12-01~2026-12-31 → '2026년 12월', 그 밖에는 '12.26~12.27'."""
    if start.day == 1 and end == start.replace(day=calendar.monthrange(start.year, start.month)[1]):
        return f'{start.year}년 {start.month}월'
    if start == end:
        return f'{start.month}.{start.day}'
    return f'{start.month}.{start.day}~{end.month}.{end.day}'


def _parse_date(value):
    try:
        return date.fromisoformat(str(value)) if value else None
    except ValueError:
        return None


def _text(value, limit):
    if not isinstance(value, str):
        return None
    value = ' '.join(value.split())[:limit]
    return value or None


def _names(value, allowed, limit=None):
    if not isinstance(value, list):
        return []
    names = []
    for name in value:
        if isinstance(name, str) and name in allowed and name not in names:
            names.append(name)
    return names[:limit] if limit else names


def _count(value):
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        return None
    return min(value, MAX_COUNT)


def clean(raw, tag_names):
    """LLM 응답이나 프론트가 보낸 직전 조건 → 허용된 값만 남긴 Conditions."""
    if not isinstance(raw, dict):
        return Conditions()
    start, end = _parse_date(raw.get('start')), _parse_date(raw.get('end'))
    if start and not end:
        end = start
    elif end and not start:
        start = end
    if start and end < start:
        start, end = end, start
    if start and (end - start).days > MAX_RANGE_DAYS:
        start = end = None
    sort = raw.get('sort') if raw.get('sort') in SORTS else 'default'
    basis = raw.get('basis') if raw.get('basis') in BASES else None
    return Conditions(
        regions=_names(raw.get('regions'), REGIONS),
        start=start,
        end=end,
        date_label=_text(raw.get('date_label'), MAX_LABEL) if start else None,
        tags=_names(raw.get('tags'), tag_names, MAX_TAGS),
        keyword=_text(raw.get('keyword'), MAX_KEYWORD),
        count=_count(raw.get('count')),
        fee=raw.get('fee') if raw.get('fee') in FEES else ('free' if raw.get('free') is True else None),
        sort=sort,
        basis=basis,
        shown=[i for i in raw.get('shown') or [] if isinstance(i, int) and not isinstance(i, bool)][:MAX_COUNT]
        if isinstance(raw.get('shown'), list) else [],
        plan=raw.get('plan') is True,
        days=_days(raw.get('days')),
        origin=_text(raw.get('origin'), MAX_NAME),
    )


def _days(value):
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        return None
    return min(value, planner.MAX_DAYS)


# ---------- 검색 ----------

def _queryset(cond, today, start=None, end=None):
    queryset = Festival.objects.prefetch_related('tags')
    if cond.regions:
        queryset = queryset.filter(region__in=cond.regions)
    if cond.tags:
        queryset = queryset.filter(tags__name__in=cond.tags).distinct()
    for word in keyword_words(cond.keyword):  # 낱말마다 이름·주소·장소·소개·프로그램 중 하나에 있어야 함
        queryset = queryset.filter(Q(title__icontains=word) | Q(address__icontains=word)
                                   | Q(event_place__icontains=word) | Q(overview__icontains=word)
                                   | Q(program__icontains=word))
    if cond.fee:
        queryset = queryset.filter(fee_type__in=FEES[cond.fee][1])
    if cond.sort == 'distance':
        queryset = queryset.filter(map_x__isnull=False, map_y__isnull=False)
    if start:
        queryset = queryset.filter(start_date__lte=end, end_date__gte=start)
        if end >= today:  # 이번 달처럼 오늘이 낀 기간이면 이미 끝난 축제는 뺀다
            queryset = queryset.filter(end_date__gte=today)
    else:
        queryset = queryset.filter(end_date__gte=today)
    return queryset


def keyword_words(keyword):
    """'강릉 커피 축제' → ['강릉', '커피'] (축제·행사 같은 말은 뺀다)"""
    return [w for w in (keyword or '').split() if w not in STOPWORDS]


def distance_km(location, festival):
    """두 좌표 사이 직선거리 (km, 하버사인)"""
    lat1, lng1, lat2, lng2 = map(math.radians, (*location, festival.map_y, festival.map_x))
    a = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(a))


def km_text(km):
    return f'{km:.1f}km' if km < 10 else f'{km:.0f}km'


def _visit_order(festival, today):
    """갈 수 있는 날(진행 중이면 오늘)이 빠른 순 → 기간이 짧은 순."""
    return max(festival.start_date, today), (festival.end_date - festival.start_date).days, festival.pk


def _date_reason(festival, today):
    if festival.end_date < today:
        return f'{festival.start_date.year}년 {festival.start_date.month}월 개최'
    return recommendations._date_score(festival, today)[1]


def _rank(festivals, cond, pref, today):
    """정렬하고 카드에 보여 줄 추천 이유를 붙인다."""
    ranked = []
    for festival in festivals:
        reasons = []
        if pref is not None:
            score, pref_reasons = recommendations._preference_score(festival, pref)
            if score == 0:
                continue
            if festival.end_date >= today:
                score += recommendations._date_score(festival, today)[0]
            festival.rank = (-score, *_visit_order(festival, today))
            # 답 문장에 이미 '찜한 축제와 비슷한'이 있으므로 카드에는 지역·테마만
            reasons += [r for r in pref_reasons if r != recommendations.ACTIVITY_REASON]
        elif cond.sort == 'popular':
            festival.rank = (-festival.saves, *_visit_order(festival, today))
            if festival.saves:
                reasons.append(f'찜 {festival.saves}개')
        elif cond.sort == 'reviews':
            festival.rank = (-festival.reviews, *_visit_order(festival, today))
            if festival.reviews:
                reasons.append(f'후기 {festival.reviews}개')
        elif cond.sort == 'distance':
            km = distance_km(cond.location, festival)
            festival.rank = (km, *_visit_order(festival, today))
            reasons.append(km_text(km))
        elif cond.sort == 'soon':
            # 곧 시작하는 축제가 먼저, 이미 시작한 축제는 그 뒤에
            festival.rank = (festival.start_date < today, festival.start_date, festival.pk)
        else:
            long = (festival.end_date - festival.start_date).days > LONG_DAYS
            festival.rank = (long, *_visit_order(festival, today))
        date_reason = _date_reason(festival, today)
        if date_reason != ONGOING:  # 진행 중은 카드의 상태 배지와 겹친다
            reasons.append(date_reason)
        festival.reasons = reasons[:3]
        ranked.append(festival)
    ranked.sort(key=lambda f: f.rank)
    return ranked


def _pick(ranked, pref, limit):
    """같은 축제(연도·회차만 다른 것)는 하나만, 찜·후기 기준이면 이미 본 축제는 빼고 최대 limit 개."""
    seen_ids = set(pref.seen_ids) if pref else set()
    seen_titles = set(pref.seen_titles) if pref else set()
    results = []
    for festival in ranked:
        key = recommendations._base_title(festival.title)
        if festival.pk in seen_ids or key in seen_titles:
            continue
        seen_titles.add(key)
        results.append(festival)
        if len(results) == limit:
            break
    return results


def _search(cond, pref, today, start, end):
    queryset = _queryset(cond, today, start, end)
    if pref is None and cond.sort == 'popular':
        queryset = queryset.annotate(saves=Count('bookmarks', distinct=True))
    elif pref is None and cond.sort == 'reviews':
        queryset = queryset.annotate(reviews=Count('posts', filter=Q(posts__category='review'), distinct=True))
    return _pick(_rank(queryset, cond, pref, today), pref, cond.count or DEFAULT_COUNT)


def _relaxations(cond):
    """조건을 하나씩 뺀 단계들: (조건, 뺀 것 설명)."""
    steps = [(cond, None)]
    current, dropped = cond, []
    for attr, empty, label in (('tags', [], lambda c: ' '.join(f'#{t}' for t in c.tags)),
                               ('keyword', None, lambda c: f"'{c.keyword}'"),
                               ('fee', None, lambda c: FEES[c.fee][0]),
                               ('regions', [], lambda c: '·'.join(c.regions))):
        if getattr(current, attr):
            dropped.append(label(current))
            current = Conditions(**{**current.__dict__, attr: empty})
            steps.append((current, ', '.join(dropped)))
    return steps


def find(cond, pref, today):
    """(축제 목록, 뺀 조건 설명, 작년 기준 여부)."""
    for step, dropped in _relaxations(cond):
        results = _search(step, pref, today, cond.start, cond.end)
        if results:
            return results, dropped, False
        if cond.start:
            last_start, last_end = _last_year(cond.start), _last_year(cond.end)
            results = _search(step, pref, today, last_start, last_end)
            if results:
                return results, dropped, True
    return [], None, False


def _last_year(day):
    try:
        return day.replace(year=day.year - 1)
    except ValueError:  # 2월 29일
        return day.replace(year=day.year - 1, day=28)


def basis_preference(user, basis):
    if basis == 'preferences':
        return recommendations.Preference(
            regions=list(user.preferred_regions or []),
            tag_ids=set(user.preferred_tags.values_list('id', flat=True)),
        )
    pref = recommendations.Preference()
    ids = (recommendations.bookmarked_ids(user) if basis == 'bookmarks'
           else recommendations.reviewed_ids(user))
    recommendations.add_activity(pref, ids)
    return pref


# ---------- 답 만들기 ----------

def _first_sentence(text, limit=60):
    """소개글 첫 문장 (너무 길면 자르고 …)."""
    text = ' '.join((text or '').split())
    if not text:
        return None
    match = re.match(r'.+?(?:다\.|요\.|[.!?])(?=\s|$)', text)
    sentence = match.group(0) if match else text
    return sentence if len(sentence) <= limit else sentence[:limit - 1].rstrip() + '…'


def fallback_lines(festival, cond):
    """LLM 설명이 없을 때 쓰는 한 줄 설명·추천 이유."""
    summary = _first_sentence(festival.overview) or f'{festival.event_place or festival.region}에서 열리는 축제예요.'
    matched = [c for c in cond.chips() if c != SORTS.get(cond.sort)] + list(festival.reasons)
    reason = f"{', '.join(matched)} 조건에 맞아요." if matched else '지금 갈 수 있는 축제예요.'
    return summary, reason


def describe_input(festivals, cond):
    """llm.describe() 에 보낼 공개 축제 정보 (회원 정보·위치는 넣지 않는다)."""
    chips = [c for c in cond.chips() if c != SORTS.get(cond.sort)]
    return [{
        'id': f.pk,
        'title': f.title,
        'region': f.region,
        'period': f'{f.start_date.isoformat()} ~ {f.end_date.isoformat()}',
        'place': f.event_place or f.address or '',
        'fee': FEE_TEXT.get(f.fee_type, ''),
        'tags': [t.name for t in f.tags.all()],
        'overview': ' '.join((f.overview or '').split())[:MAX_OVERVIEW],
        'program': ' '.join((f.program or '').split())[:MAX_PROGRAM],
        'matched': chips + list(f.reasons),
    } for f in festivals]

def _suggestions(cond, user):
    candidates = []
    candidates.append('다음 달은?' if cond.start else '이번 주말 축제')
    if not cond.fee:
        candidates.append('무료 축제만')
    if cond.sort != 'popular' and not cond.basis:
        candidates.append('찜 많은 순으로')
    if user.is_authenticated and not cond.basis:
        candidates.append('내 취향에 맞는 축제')
    return candidates[:3]


def _reply(cond, count, dropped):
    if dropped:
        return f'딱 맞는 축제가 없어서 {dropped} 조건을 빼고 {count}개를 찾았어요.'
    if cond.basis:
        return f'{BASES[cond.basis]} 축제 {count}개를 골랐어요.'
    sort = SORTS.get(cond.sort)
    chips = ', '.join(chip for chip in cond.chips() if chip != sort)
    if chips and sort:
        return f'{chips} 축제를 {sort}으로 {count}개 찾았어요.'
    if chips:
        return f'{chips} 조건으로 축제 {count}개를 찾았어요.'
    if sort:
        return f'{sort}으로 축제 {count}개를 찾았어요.'
    return f'지금 갈 수 있는 축제 {count}개를 골랐어요.'


def answer(raw, previous, user, today, location=None):
    """LLM 응답(raw) + 직전 조건(previous) → 프론트 응답 dict (festivals 는 모델 객체 목록).

    가까운 순인데 위치가 없으면 need_location=True 로 답하고, 프론트가 위치를 받아 다시 묻는다.
    """
    tag_names = set(Tag.objects.values_list('name', flat=True))
    intent = raw.get('intent')
    if intent in ('greeting', 'unsupported'):
        return {
            'reply': GREETING if intent == 'greeting' else UNSUPPORTED,
            'chips': [], 'festivals': [], 'notes': [],
            'suggestions': EXAMPLES, 'filters': previous.to_json(),
        }

    if raw.get('plan') is True:
        return answer_plan(raw, today, tag_names)
    if raw.get('nearby') in NEARBY:
        return answer_nearby(raw, previous, today)

    cond = clean(raw, tag_names)
    cond.location = location
    if cond.sort == 'distance' and not location:
        return {
            'reply': NEED_LOCATION, 'chips': cond.chips(), 'festivals': [], 'notes': [],
            'suggestions': [], 'filters': cond.to_json(), 'need_location': True,
        }
    notes = []

    pref = None
    if cond.basis:
        if not user.is_authenticated:
            cond.basis = None
            return {
                'reply': '로그인하면 내 찜·후기·취향을 바탕으로 골라 드릴 수 있어요.',
                'chips': [], 'festivals': [], 'notes': notes,
                'suggestions': EXAMPLES, 'filters': cond.to_json(),
            }
        pref = basis_preference(user, cond.basis)
        if pref.is_empty:
            label = {'bookmarks': '찜한 축제가', 'reviews': '후기를 쓴 축제가', 'preferences': '저장한 선호 지역·테마가'}
            notes.append(f'아직 {label[cond.basis]} 없어서 찜 많은 축제를 보여 드려요.')
            cond.basis, cond.sort, pref = None, 'popular', None

    festivals, dropped, last_year = find(cond, pref, today)
    if not festivals:
        return {
            'reply': '조건에 맞는 축제를 찾지 못했어요. 지역이나 날짜를 바꿔 물어봐 주세요.',
            'chips': cond.chips(), 'festivals': [], 'notes': notes,
            'suggestions': _suggestions(cond, user), 'filters': cond.to_json(),
        }

    if last_year:
        notes.append(NOTE_LAST_YEAR)
    if cond.fee in ('free', 'partial') and any(f.fee_type == 'partial' for f in festivals):
        notes.append(NOTE_PARTIAL)
    if any(f.fee_type == 'unknown' for f in festivals):
        notes.append(NOTE_UNKNOWN)
    if isinstance(raw.get('count'), int) and not isinstance(raw.get('count'), bool) and raw['count'] > MAX_COUNT:
        notes.append(NOTE_MAX_COUNT)
    elif cond.count and len(festivals) < cond.count:
        notes.append(f'조건에 맞는 축제가 {len(festivals)}개뿐이에요.')
    for festival in festivals:
        festival.summary, festival.reason = fallback_lines(festival, cond)
    cond.shown = [f.pk for f in festivals]
    if cond.sort == 'distance' and not cond.basis:
        notes.append(NOTE_DISTANCE)
    return {
        'reply': _reply(cond, len(festivals), dropped),
        'chips': cond.chips(),
        'festivals': festivals,
        'notes': notes,
        'suggestions': _suggestions(cond, user),
        'filters': cond.to_json(),
        'conditions': cond,  # views 가 llm.describe() 입력을 만들 때 쓰고 응답에서는 뺀다
    }


# ---------- 주변 정보 ----------

def _find_festival(name, today):
    """축제 이름 → 진행 중·예정 축제 먼저, 없으면 가장 최근에 끝난 축제."""
    for words in (keyword_words(name), keyword_words(name.replace('축제', ' '))):
        if not words:
            continue
        queryset = Festival.objects.all()
        for word in words:
            queryset = queryset.filter(title__icontains=word)
        festival = (queryset.filter(end_date__gte=today).order_by('start_date', 'pk').first()
                    or queryset.order_by('-end_date', 'pk').first())
        if festival:
            return festival
    return None


def target_festival(raw, previous, today):
    """주변 정보를 볼 축제: 순서(2번) → 이름 → 직전 첫 축제."""
    pick = raw.get('pick')
    if isinstance(pick, int) and not isinstance(pick, bool) and 1 <= pick <= len(previous.shown):
        festival = Festival.objects.filter(pk=previous.shown[pick - 1]).first()
        if festival:
            return festival
    name = _text(raw.get('festival'), MAX_NAME)
    if name:
        return _find_festival(name, today)
    if previous.shown:
        return Festival.objects.filter(pk=previous.shown[0]).first()
    return None


def _section(title, items, empty, link=None):
    return {'title': title, 'items': items, 'empty': empty, 'link': link}


def _places_section(kind, festival):
    radius = around.CATEGORIES[kind][1]
    title = NEARBY[kind][0]
    within = f'{radius // 1000}km' if radius >= 1000 else f'{radius}m'
    return _section(f'{title} (축제장 {within} 안, 가까운 순)',
                    around.places(kind, festival.map_y, festival.map_x),
                    f'축제장 {within} 안에서 찾지 못했어요.')


def _subway_item(route, origin):
    detail = f"{route['board']}에서 타서 {route['alight']}에서 내려요. 내려서 축제장까지 {route['alight_distance']}."
    if not origin['name'].startswith(route['board']):  # 출발지가 역이 아니면 역까지 거리도
        detail = f"{origin['name']}에서 {route['board']}까지 {route['board_distance']}, " + detail
    return {'name': route['line'], 'info': '지하철', 'detail': detail}


def _odsay_sections(paths, origin, festival):
    """ODsay 결과 → sections. 시외면 첫 경로의 도착지(부산역 등)에서 축제장까지도 이어서 찾는다."""
    start = origin['name']
    if paths['kind'] == 'walk':
        return [_section(f'{start}에서 가는 방법', [], '축제장까지 700m 안이라 걸어서 갈 수 있어요.')]
    if paths['kind'] == 'city':
        return [_section(f'{start}에서 가는 방법 (빠른 순)', paths['items'],
                         '대중교통 경로를 찾지 못했어요. 아래 길찾기에서 확인해 주세요.')]
    sections = [_section(f'{start}에서 시외 이동', paths['items'],
                         '시외 교통편을 찾지 못했어요. 아래 길찾기에서 확인해 주세요.')]
    end = paths['end']
    local = around.transit_paths(end, festival) if end else None
    if local and local['kind'] == 'walk':
        sections.append(_section(f"{end['name']}에서 축제장까지", [], '700m 안이라 걸어서 갈 수 있어요.'))
    elif local and local['kind'] == 'city':
        sections.append(_section(f"{end['name']}에서 축제장까지 (빠른 순)", local['items'],
                                 '대중교통 경로를 찾지 못했어요. 아래 길찾기에서 확인해 주세요.'))
    return sections


def _transit_sections(festival, origin_name):
    """가는 방법: (sections, 찾은 출발지 또는 None, 쓴 방식 odsay/bus/subway/kakao).
    출발지가 있으면 ODsay 경로 → (ODsay 를 못 쓰면) 같은 노선 지하철 + TAGO 한 번에 가는 버스."""
    lat, lng = festival.map_y, festival.map_x
    odsay = bool(settings.ODSAY_API_KEY)
    use_bus = festival.region not in NO_BUS_REGIONS
    with around.ThreadPoolExecutor(max_workers=4) as pool:
        def submit(fn, *args):  # 실패 이유(around.track)를 같은 곳에 모으려고 context 를 넘긴다
            return pool.submit(contextvars.copy_context().run, fn, *args)

        subway = submit(around.places, 'subway', lat, lng)
        parking = submit(around.places, 'parking', lat, lng)
        # 근처 버스 정류장(TAGO, 3~5초)은 ODsay 가 없을 때만
        stops = submit(around.stops, lat, lng) if use_bus and not odsay else None
        origin = submit(around.geocode, origin_name, (lat, lng)) if origin_name else None
        subway, parking = subway.result(), parking.result()
        stops = stops.result() if stops else []
        origin = origin.result() if origin else None
    sections = []
    paths = around.transit_paths(origin, festival) if origin else None
    mode = 'odsay' if odsay else ('bus' if use_bus else 'subway')
    if paths:
        sections += _odsay_sections(paths, origin, festival)
    elif origin:
        mode = 'bus' if use_bus else 'subway'  # ODsay 를 못 쓰면 예전 방식
        routes = around.subway_routes(origin, subway)
        if routes or not use_bus:
            sections.append(_section(
                f"{origin['name']}에서 지하철로 한 번에",
                [_subway_item(route, origin) for route in routes],
                '한 번에 가는 지하철 노선이 없어요. 갈아타는 경로는 아래 길찾기에서 확인해 주세요.'))
    if origin and not paths and use_bus:
        buses = around.direct_buses(origin, festival, ends=stops or None)
        sections.append(_section(
            f"{origin['name']}에서 한 번에 가는 버스",
            [{'name': f"{b['no']}번", 'info': b['type'],
              'detail': f"{b['board']} 정류장에서 타서 {b['alight']} 정류장에서 내려요."} for b in buses],
            '한 번에 가는 시내버스를 찾지 못했어요. 갈아타는 경로는 아래 길찾기에서 확인해 주세요.'))
    sections.append(_section('가까운 지하철역', subway[:SUBWAY_SHOW], '2km 안에 지하철역이 없어요.'))
    stop_items = [{'name': name, 'info': '버스 정류장'} for name in around.stop_names(stops)]
    if stop_items:
        sections.append(_section('가까운 버스 정류장', stop_items, ''))
    sections.append(_section('가까운 주차장', parking, '1km 안에서 주차장을 찾지 못했어요.',
                             link={'label': '카카오맵 길찾기' + (f" ({origin['name']} 출발)" if origin else ''),
                                   'url': around.route_link(festival, origin)}))
    if not origin:
        mode = 'bus' if stops else 'kakao'
    return sections, origin, mode


def answer_nearby(raw, previous, today):
    """축제 주변 교통·음식점·카페·숙소. LLM 없이 카카오·TAGO 실제 데이터로만 답한다."""
    kind = raw['nearby']
    title, ending = NEARBY[kind]
    suggestions = [label for k, (label, _) in NEARBY.items() if k != kind]
    festival = target_festival(raw, previous, today)
    base = {'chips': [title], 'notes': [], 'sections': [], 'describe': False}
    if festival is None:
        return {**base, 'reply': ASK_FESTIVAL, 'festivals': [], 'suggestions': EXAMPLES,
                'filters': previous.to_json()}
    previous.shown = [festival.pk]
    festival.summary = festival.reason = ''  # 카드만 (번호·설명 없이)
    result = {**base, 'festivals': [festival], 'suggestions': suggestions, 'filters': previous.to_json()}
    if festival.map_x is None or festival.map_y is None:
        return {**result, 'reply': NO_COORDS, 'suggestions': []}

    origin_name = _text(raw.get('origin'), MAX_NAME)
    problems = around.track()
    if kind == 'transit':
        sections, origin, mode = _transit_sections(festival, origin_name)
        reply = (f"{origin['name']}에서 {festival.title} {ending}" if origin
                 else f'{festival.title} {ending}')
        notes = [{'odsay': NOTE_ODSAY, 'bus': NOTE_TRANSIT_DATA, 'subway': NOTE_SUBWAY_ONLY,
                          'kakao': NOTE_KAKAO_TRANSIT}[mode]]
        if origin_name and not origin:
            notes.insert(0, f"'{origin_name}' 위치를 찾지 못해서 축제장 근처 교통편만 보여 드려요.")
    else:
        sections = [_places_section(kind, festival)]
        reply = f'{festival.title} {ending}'
        notes = [NOTE_PLACES]
    warnings = [table[problems[service]] for service, table in (('kakao', KAKAO_PROBLEMS), ('odsay', ODSAY_PROBLEMS))
                if service in problems]
    return {**result, 'reply': reply, 'sections': sections, 'notes': warnings + notes}


# ---------- 일정 짜기 ----------

def _plan_festivals(cond, today, start, end):
    """기간에 열리는 그 지역 축제 (좌표 있는 것), 추천 순. 테마·키워드로 없으면 지역만으로."""
    steps = [Conditions(regions=cond.regions, tags=cond.tags, keyword=cond.keyword, fee=cond.fee),
             Conditions(regions=cond.regions)]
    for step in steps:
        queryset = _queryset(step, today, start, end).filter(map_x__isnull=False, map_y__isnull=False)
        found = _pick(_rank(queryset, step, None, today), None, PLAN_CANDIDATES)
        if found:
            return found
    return []


def _plan_origin(name):
    """출발지: '서울', '대구'처럼 도시 이름이면 그 도시 역(서울역, 대구역)을 먼저 (카카오는 '서울'을 경복궁으로 찾는다)."""
    if len(name) <= 4 and not name.endswith(('역', '터미널', '공항')):
        found = around.geocode(name + '역')
        if found:
            return found
    return around.geocode(name)


def _plan_chips(cond, start):
    chips = list(cond.regions[:1])
    if start and cond.days:
        end = start + timedelta(days=cond.days - 1)
        chips.append(date_text(start, end))
    if cond.days:
        chips.append(planner.days_text(cond.days))
    if cond.origin:
        chips.append(f'{cond.origin} 출발')
    return chips


def answer_plan(raw, today, tag_names):
    """여행 일정: 지역·기간·출발일이 빠지면 되묻고, 다 있으면 하루별 일정(sections)."""
    cond = clean(raw, tag_names)
    cond.plan = True
    cond.regions = cond.regions[:1]
    if not cond.days and cond.start and cond.end > cond.start:  # "25일부터 27일까지"
        cond.days = min((cond.end - cond.start).days + 1, planner.MAX_DAYS)
    start = cond.start if cond.start and cond.start >= today else None
    cond.start = start
    cond.end = start + timedelta(days=cond.days - 1) if start and cond.days else None
    cond.date_label = None
    base = {'chips': _plan_chips(cond, start), 'festivals': [], 'notes': [], 'sections': [],
            'describe': False, 'filters': cond.to_json()}
    ask = (PLAN_ASK_REGION if not cond.regions else PLAN_ASK_BOTH if not cond.days and not start
           else PLAN_ASK_DAYS if not cond.days else PLAN_ASK_START if not start else None)
    if ask:
        return {**base, 'reply': ask[0], 'suggestions': ask[1]}

    region, days = cond.regions[0], cond.days
    festivals = _plan_festivals(cond, today, start, cond.end)
    chosen = planner.choose(festivals, start, days)
    used = [f for day in chosen for f in day]
    problems = around.track()
    origin = _plan_origin(cond.origin) if cond.origin else None
    sections = planner.build(chosen, start, days, origin=origin, area=cond.keyword or region)

    for festival in used:
        festival.summary = festival.reason = ''
    cond.shown = [f.pk for f in used]
    notes = [KAKAO_PROBLEMS[problems['kakao']]] if 'kakao' in problems else []
    if 'odsay' in problems and origin:
        notes.append(PLAN_ODSAY_PROBLEMS[problems['odsay']])
    if not used:
        notes.append(NOTE_PLAN_NONE)
    elif len(used) < sum(planner.festival_quota(days)):
        notes.append(NOTE_PLAN_FILLED)
    if cond.origin and not origin:
        notes.append(f"'{cond.origin}' 위치를 찾지 못해서 오가는 길은 빼고 짰어요.")
    elif not cond.origin:
        notes.append(NOTE_PLAN_NO_ORIGIN)
    notes.append(NOTE_PLAN_DATA)
    start_text = f'{origin["name"]}에서 출발하는 ' if origin else ''
    trip = '축제 여행' if used else '여행'  # 기간에 열리는 축제가 없으면 관광명소로만
    place = cond.keyword or region  # '강릉'처럼 시·군을 말했으면 그 이름
    reply = f'{start_text}{place} {planner.days_text(days)} {trip} 일정이에요.'
    suggestions = ['하루 더 늘려 줘'] if days < planner.MAX_DAYS else []
    if used:
        suggestions.append(f'{used[0].title} 근처 카페')
    return {**base, 'reply': reply, 'festivals': used, 'sections': sections, 'notes': notes,
            'suggestions': suggestions, 'filters': cond.to_json(), 'plan_input': planner.outline(sections)}
