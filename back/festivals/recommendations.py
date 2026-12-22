"""
축제 추천 (점수제).

1) 후보: 아직 끝나지 않은 축제 (진행 중 + 예정)
2) 점수
     선호 지역 일치                         +3
     선호 테마 겹침 (태그 하나당)           +2
     찜·후기한 축제의 지역 (1개당 +1)       최대 +2
     찜·후기한 축제의 테마 (태그별 1개당 +1) 태그 하나당 최대 +2
     → 테마는 가장 잘 맞는 태그 1개만 더한다 (태그가 많이 붙은 다른 지역 축제가 선호 지역을 이기지 않도록)
     진행 중 또는 7일 안에 시작             +2
     30일 안에 시작                         +1
     60일 넘게 하는 상설 행사               -1   (상위를 독차지하지 않도록)
   저장한 선호가 중심이고 찜·후기는 보조 점수다. 찜 점수의 상한을 선호 점수 이하로 두어
   많이 찜한 다른 지역·테마가 저장한 선호를 넘어서지 않게 한다.
3) 점수 높은 순 → 갈 수 있는 날(진행 중이면 오늘)이 빠른 순 → 기간이 짧은 순
4) 이미 찜했거나 후기를 쓴 축제는 추천에서 뺀다 (같은 축제의 다른 해 개최분 포함)
5) 결과가 부족하면 '매년 이맘때' 축제로 보충
     이미 끝났지만 이번 달·다음 달에 열렸던 축제 (축제는 대부분 매년 열림)
     → source = 'seasonal'
6) 선호도 찜·후기도 없으면(비로그인 포함) 인기 추천: 찜 많은 순 → source = 'popular'

맞춤 추천(선호 + 찜·후기)과 비슷한 축제(현재 축제의 지역·테마)가 같은 점수 함수를 쓴다.
"""

import re
from collections import Counter
from dataclasses import dataclass, field

from django.db.models import Count

from .models import Festival

REGION_SCORE = 3
TAG_SCORE = 2
ACTIVITY_REGION_MAX = 2   # 찜·후기한 축제의 지역: 1개당 +1, 최대 (선호 지역 +3 보다 작게)
ACTIVITY_TAG_MAX = 2      # 찜·후기한 축제의 테마: 태그별 1개당 +1, 최대 (선호 테마 +2 이하)
MAX_TAG_MATCHES = 1       # 테마 점수는 가장 잘 맞는 태그 몇 개까지만 더할지
SOON_SCORE = 2        # 진행 중 또는 SOON_DAYS 안에 시작
NEAR_SCORE = 1        # NEAR_DAYS 안에 시작
LONG_PENALTY = -1     # LONG_DAYS 넘게 하는 상설 행사
SOON_DAYS = 7
NEAR_DAYS = 30
LONG_DAYS = 60
INTEREST_TOP = 3      # 응답의 interests 에 보여 줄 관심 지역·테마 수

UPCOMING = 'upcoming'
SEASONAL = 'seasonal'
POPULAR = 'popular'

ACTIVITY_REASON = '내 찜·후기와 비슷해요'


@dataclass
class Preference:
    regions: list = field(default_factory=list)          # 저장한 선호 지역
    tag_ids: set = field(default_factory=set)             # 저장한 선호 테마
    region_counts: Counter = field(default_factory=Counter)  # 찜·후기한 축제의 지역별 개수
    tag_counts: Counter = field(default_factory=Counter)     # 찜·후기한 축제의 테마(id)별 개수
    tag_names: dict = field(default_factory=dict)            # 테마 id → 이름 (interests 응답용)
    seen_ids: set = field(default_factory=set)               # 이미 찜했거나 후기를 쓴 축제
    seen_titles: set = field(default_factory=set)

    @property
    def is_empty(self):
        return not (self.regions or self.tag_ids or self.region_counts or self.tag_counts)

    def interests(self):
        """찜·후기에서 뽑은 관심 지역·테마 (많은 순 상위 몇 개)."""
        return {
            'regions': [{'name': name, 'count': n} for name, n in self.region_counts.most_common(INTEREST_TOP)],
            'tags': [{'name': self.tag_names[tag_id], 'count': n}
                     for tag_id, n in self.tag_counts.most_common(INTEREST_TOP)],
        }


def build_preference(user):
    """로그인 회원의 추천 기준: 저장한 선호 + 찜한 축제 + 후기를 쓴 축제."""
    pref = Preference(
        regions=list(user.preferred_regions or []),
        tag_ids=set(user.preferred_tags.values_list('id', flat=True)),
    )
    add_activity(pref, bookmarked_ids(user) | reviewed_ids(user))
    return pref


def bookmarked_ids(user):
    return set(user.bookmarks.values_list('festival_id', flat=True))


def reviewed_ids(user):
    from community.models import Post  # community 가 festivals 를 참조하므로 여기서 가져온다

    return set(Post.objects.filter(author=user, category=Post.REVIEW, festival__isnull=False)
               .values_list('festival_id', flat=True))


def add_activity(pref, festival_ids):
    """찜·후기한 축제들의 지역·테마를 관심으로 더하고, 그 축제들은 추천에서 빼도록 기록한다."""
    for festival in Festival.objects.filter(pk__in=festival_ids).prefetch_related('tags'):
        pref.seen_ids.add(festival.pk)
        pref.seen_titles.add(_base_title(festival.title))
        pref.region_counts[festival.region] += 1
        for tag in festival.tags.all():
            pref.tag_counts[tag.id] += 1
            pref.tag_names[tag.id] = tag.name


def _base_title(title):
    """연도·회차를 뗀 축제 이름 (같은 축제의 다른 해 개최분을 한 번만 보여 주기 위해)."""
    title = re.sub(r'(19|20)\d{2}\s*년?', ' ', title)
    title = re.sub(r'제?\s*\d+\s*회', ' ', title)
    return re.sub(r'\s+', '', title)


def _preference_score(festival, pref):
    # from_activity: 저장한 선호에 없는 지역·테마가 찜·후기 덕분에 맞았을 때만 True.
    # 선호로 이미 맞은 축제에 찜 점수가 더해진 경우는 '내 찜·후기와 비슷해요'를 붙이지 않는다.
    score, reasons, from_activity = 0, [], False
    region = festival.region
    region_score = REGION_SCORE if region in pref.regions else 0
    activity = min(pref.region_counts[region], ACTIVITY_REGION_MAX)
    if region_score or activity:
        score += region_score + activity
        reasons.append(region)
        from_activity = from_activity or not region_score
    matches = []
    for tag in festival.tags.all():  # prefetch_related('tags') 전제
        tag_score = TAG_SCORE if tag.id in pref.tag_ids else 0
        activity = min(pref.tag_counts[tag.id], ACTIVITY_TAG_MAX)
        if tag_score or activity:
            matches.append((tag_score + activity, not tag_score, tag.name))
    matches.sort(key=lambda m: -m[0])  # 안정 정렬: 같은 점수는 태그 순서 유지
    for tag_score, activity_only, name in matches[:MAX_TAG_MATCHES]:
        score += tag_score
        reasons.append(f'#{name}')
        from_activity = from_activity or activity_only
    if from_activity:
        reasons.append(ACTIVITY_REASON)
    return score, reasons


def _date_score(festival, today):
    if festival.start_date <= today <= festival.end_date:
        score, reason = SOON_SCORE, '진행 중'
    else:
        days = (festival.start_date - today).days
        if days <= SOON_DAYS:
            score, reason = SOON_SCORE, f'{days}일 후 시작'
        elif days <= NEAR_DAYS:
            score, reason = NEAR_SCORE, f'{days}일 후 시작'
        else:
            score, reason = 0, f'{festival.start_date.month}월 {festival.start_date.day}일 시작'
    if (festival.end_date - festival.start_date).days > LONG_DAYS:
        score += LONG_PENALTY
    return score, reason


def _annotate(festival, score, reasons, source):
    festival.score = score
    festival.reasons = reasons
    festival.source = source
    return festival


def _date_order(festival, today):
    # 동점이면: 갈 수 있는 날(진행 중이면 오늘)이 빠른 순 → 기간이 짧은 순 (상설 행사보다 이번 축제 먼저)
    return max(festival.start_date, today), (festival.end_date - festival.start_date).days, festival.pk


def _upcoming(pref, today, exclude_id, require_match):
    """진행 중·예정 축제를 점수순으로. require_match 면 선호와 하나라도 맞는 것만."""
    queryset = Festival.objects.filter(end_date__gte=today).prefetch_related('tags')
    if exclude_id:
        queryset = queryset.exclude(pk=exclude_id)
    ranked = []
    for festival in queryset:
        pref_score, reasons = _preference_score(festival, pref)
        if require_match and pref_score == 0:
            continue
        date_score, date_reason = _date_score(festival, today)
        ranked.append(_annotate(festival, pref_score + date_score, reasons + [date_reason], UPCOMING))
    ranked.sort(key=lambda f: (-f.score, *_date_order(f, today)))
    return ranked


def _seasonal(pref, today, exclude_id, require_match):
    """이미 끝났지만 이번 달·다음 달에 열렸던 축제 (연도 무관)."""
    months = {today.month, today.month % 12 + 1}
    queryset = (Festival.objects.filter(end_date__lt=today, start_date__month__in=months)
                .prefetch_related('tags').order_by('-start_date', 'pk'))
    if exclude_id:
        queryset = queryset.exclude(pk=exclude_id)
    ranked = []
    for festival in queryset:
        pref_score, reasons = _preference_score(festival, pref)
        if require_match and pref_score == 0:
            continue
        label = f'{festival.start_date.year}년 {festival.start_date.month}월 개최'
        ranked.append(_annotate(festival, pref_score, reasons + [label], SEASONAL))
    ranked.sort(key=lambda f: -f.score)  # 안정 정렬: 같은 점수는 최근 개최 순 유지
    return ranked


def _popular(today):
    """찜이 1개 이상인 진행·예정 축제를 찜 많은 순으로 (같으면 진행 중·임박한 순)."""
    queryset = (Festival.objects.filter(end_date__gte=today)
                .annotate(saves=Count('bookmarks')).filter(saves__gt=0))
    ranked = []
    for festival in queryset:
        date_score, date_reason = _date_score(festival, today)
        festival.date_score = date_score
        ranked.append(_annotate(festival, festival.saves, [f'찜 {festival.saves}개', date_reason], POPULAR))
    ranked.sort(key=lambda f: (-f.score, -f.date_score, *_date_order(f, today)))
    return ranked


def _merge(groups, limit, seen_ids=(), seen_titles=()):
    """그룹 순서대로 채우되, 같은 축제(연도·회차만 다른 것)와 이미 본 축제는 한 번도 넣지 않는다."""
    results, seen_ids, seen_titles = [], set(seen_ids), set(seen_titles)
    for group in groups:
        for festival in group:
            key = _base_title(festival.title)
            if festival.pk in seen_ids or key in seen_titles:
                continue
            results.append(festival)
            seen_ids.add(festival.pk)
            seen_titles.add(key)
            if len(results) >= limit:
                return results
    return results


def recommend(pref, today, limit):
    """맞춤 추천.

    선호·찜·후기가 있으면: 맞는 진행·예정 축제 → 맞는 '이맘때' 축제 → 인기 축제 → 가까운 축제
    없으면(비로그인 포함) 인기 추천: 인기 축제 → 가까운 축제 → '이맘때' 축제
    """
    empty = Preference()
    if pref.is_empty:
        groups = [_popular(today), _upcoming(empty, today, None, False), _seasonal(empty, today, None, False)]
    else:
        groups = [
            _upcoming(pref, today, None, True),
            _seasonal(pref, today, None, True),
            _popular(today),
            _upcoming(empty, today, None, False),
        ]
    return _merge(groups, limit, pref.seen_ids, pref.seen_titles)


def similar(festival, today, limit):
    """현재 축제와 지역·테마가 겹치는 축제 (자기 자신과 같은 이름의 다른 해 개최분 제외)."""
    pref = Preference(regions=[festival.region], tag_ids={t.id for t in festival.tags.all()})
    groups = [
        _upcoming(pref, today, festival.pk, True),
        _seasonal(pref, today, festival.pk, True),
    ]
    return _merge(groups, limit, seen_titles={_base_title(festival.title)})
