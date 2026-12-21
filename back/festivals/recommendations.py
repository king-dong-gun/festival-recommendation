"""
축제 추천 (점수제).

1) 후보: 아직 끝나지 않은 축제 (진행 중 + 예정)
2) 점수
     선호 지역 일치                +3
     선호 테마 겹침 (태그 하나당)  +2
     진행 중 또는 7일 안에 시작    +2
     30일 안에 시작                +1
     60일 넘게 하는 상설 행사      -1   (상위를 독차지하지 않도록)
3) 점수 높은 순 → 갈 수 있는 날(진행 중이면 오늘)이 빠른 순 → 기간이 짧은 순
4) 결과가 부족하면 '매년 이맘때' 축제로 보충
     이미 끝났지만 이번 달·다음 달에 열렸던 축제 (축제는 대부분 매년 열림)
     → source = 'seasonal'

맞춤 추천(선호 지역·테마)과 비슷한 축제(현재 축제의 지역·테마)가 같은 함수를 쓴다.
"""

import re
from dataclasses import dataclass, field

from .models import Festival

REGION_SCORE = 3
TAG_SCORE = 2
SOON_SCORE = 2        # 진행 중 또는 SOON_DAYS 안에 시작
NEAR_SCORE = 1        # NEAR_DAYS 안에 시작
LONG_PENALTY = -1     # LONG_DAYS 넘게 하는 상설 행사
SOON_DAYS = 7
NEAR_DAYS = 30
LONG_DAYS = 60

UPCOMING = 'upcoming'
SEASONAL = 'seasonal'


@dataclass
class Preference:
    regions: list = field(default_factory=list)
    tag_ids: set = field(default_factory=set)

    @property
    def is_empty(self):
        return not self.regions and not self.tag_ids


def _base_title(title):
    """연도·회차를 뗀 축제 이름 (같은 축제의 다른 해 개최분을 한 번만 보여 주기 위해)."""
    title = re.sub(r'(19|20)\d{2}\s*년?', ' ', title)
    title = re.sub(r'제?\s*\d+\s*회', ' ', title)
    return re.sub(r'\s+', '', title)


def _preference_score(festival, pref):
    score, reasons = 0, []
    if festival.region in pref.regions:
        score += REGION_SCORE
        reasons.append(festival.region)
    for tag in festival.tags.all():  # prefetch_related('tags') 전제
        if tag.id in pref.tag_ids:
            score += TAG_SCORE
            reasons.append(f'#{tag.name}')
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
    # 동점이면: 갈 수 있는 날(진행 중이면 오늘)이 빠른 순 → 기간이 짧은 순 (상설 행사보다 이번 축제 먼저)
    ranked.sort(key=lambda f: (-f.score, max(f.start_date, today),
                               (f.end_date - f.start_date).days, f.pk))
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


def _merge(groups, limit):
    """그룹 순서대로 채우되, 같은 축제(연도·회차만 다른 것)는 한 번만."""
    results, seen_ids, seen_titles = [], set(), set()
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

    선호가 있으면: 선호와 맞는 진행·예정 → 선호와 맞는 '이맘때' 축제 → 그 밖의 가까운 축제
    선호가 없으면(비로그인 포함): 가까운 진행·예정 축제 → '이맘때' 축제
    """
    if pref.is_empty:
        groups = [_upcoming(pref, today, None, False), _seasonal(pref, today, None, False)]
    else:
        groups = [
            _upcoming(pref, today, None, True),
            _seasonal(pref, today, None, True),
            _upcoming(Preference(), today, None, False),
        ]
    return _merge(groups, limit)


def similar(festival, today, limit):
    """현재 축제와 지역·테마가 겹치는 축제 (자기 자신과 같은 이름의 다른 해 개최분 제외)."""
    pref = Preference(regions=[festival.region], tag_ids={t.id for t in festival.tags.all()})
    groups = [
        _upcoming(pref, today, festival.pk, True),
        _seasonal(pref, today, festival.pk, True),
    ]
    own_title = _base_title(festival.title)
    groups = [[f for f in group if _base_title(f.title) != own_title] for group in groups]
    return _merge(groups, limit)
