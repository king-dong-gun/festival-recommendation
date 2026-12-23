"""
여행 일정 짜기: 서버가 실제 데이터로 하루하루 뼈대를 만든다 (LLM 은 하루 요약 문장만, views 에서).

- 축제: 우리 DB (search.answer_plan 이 기간·지역에 열리는 축제를 골라 넘긴다)
- 이동: ODsay (시외면 열차·버스 + 도착역에서 다음 장소까지), 못 쓰면 카카오맵 길찾기 링크
- 음식점·숙소·관광명소: 카카오 로컬

하루에 넣는 축제 수 (최대)
    도착하는 날·떠나는 날은 이동 위주라 축제 없이 관광명소 1곳, 중간 날은 축제 2개
    → 2박 3일 2개, 3박 4일 4개 / 1박 2일 이하는 하루 축제 1개
축제가 모자라면 그 자리를 근처 관광명소로 채운다.
시간은 오전·오후·저녁 시간대만 쓴다 (축제 운영 시간 데이터가 들쭉날쭉해서 시각은 정하지 않는다).
운영 시간이 16시 이후에 시작하는 축제(야경 등)는 저녁에 넣는다.
"""

import contextvars
import math
import re
from datetime import timedelta
from types import SimpleNamespace

from . import nearby as around

MAX_DAYS = 7
WEEKDAYS = '월화수목금토일'
EVENING_HOUR = 16
TIME = re.compile(r'(\d{1,2})\s*:\s*\d{2}')
MAX_PLAY_TIME = 30


def days_text(days):
    return '당일치기' if days == 1 else f'{days - 1}박 {days}일'


def day_title(index, day):
    return f'{index + 1}일 차 · {day.month}/{day.day}({WEEKDAYS[day.weekday()]})'


def festival_quota(days):
    """하루에 넣을 축제 수 (최대)."""
    if days <= 2:
        return [1] * days
    return [0] + [2] * (days - 2) + [0]


def stop_count(days):
    """하루에 들를 곳 수 (축제 + 모자라면 관광명소)."""
    if days <= 2:
        return [1] * days
    return [1] + [2] * (days - 2) + [1]


def is_evening(festival):
    match = TIME.search(festival.play_time or '')
    return bool(match) and int(match.group(1)) >= EVENING_HOUR


def _km(a, b):
    lat1, lng1, lat2, lng2 = map(math.radians, (a['lat'], a['lng'], b['lat'], b['lng']))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def _festival_stop(festival):
    return {'kind': 'festival', 'festival': festival, 'name': festival.title,
            'lat': festival.map_y, 'lng': festival.map_x, 'evening': is_evening(festival)}


def _sight_stop(place):
    return {'kind': 'sight', 'place': place, 'name': place['name'],
            'lat': place['lat'], 'lng': place['lng'], 'evening': False}


def _parallel(calls):
    """[(함수, 인자...)] 를 동시에 부르고 결과를 같은 순서로. 실패 이유(around.track)가 모이게 context 를 넘긴다."""
    if not calls:
        return []
    with around.ThreadPoolExecutor(max_workers=min(8, len(calls))) as pool:
        futures = [pool.submit(contextvars.copy_context().run, fn, *args) for fn, *args in calls]
        return [future.result() for future in futures]


def choose(festivals, start, days):
    """하루마다 넣을 축제 [[축제, ...], ...]: 그날 열리는 축제만, 같은 날 두 번째는 첫 번째와 가까운 것."""
    used, plan = set(), []
    for index, quota in enumerate(festival_quota(days)):
        day = start + timedelta(days=index)
        pool = [f for f in festivals if f.pk not in used and f.start_date <= day <= f.end_date]
        picked = []
        while pool and len(picked) < quota:
            if picked:
                first = _festival_stop(picked[0])
                pool.sort(key=lambda f: _km(first, _festival_stop(f)))
            picked.append(pool.pop(0))
        picked.sort(key=is_evening)  # 저녁 축제는 뒤로
        used.update(f.pk for f in picked)
        plan.append(picked)
    return plan


def _anchors(chosen, area):
    """관광명소를 찾을 곳: 그날 축제, 없으면 가장 가까운 날의 축제 근처 5km (('sight', 위도, 경도)),
    축제가 하나도 없으면 지역 전체 (('area', 지역 이름))."""
    keys = []
    for index in range(len(chosen)):
        near = sorted((abs(index - i), i) for i, day in enumerate(chosen) if day)
        if near:
            festival = chosen[near[0][1]][0]
            keys.append(('sight', round(festival.map_y, 4), round(festival.map_x, 4)))
        else:
            keys.append(('area', area) if area else None)
    return keys


def _fill(chosen, area, days):
    """모자란 자리를 관광명소로 채운 하루별 들를 곳 [[stop, ...], ...]."""
    anchors = _anchors(chosen, area)
    # 축제가 모두 저녁이면 낮에 들를 관광명소 하나 더
    need = [max(0, want - len(day)) + (1 if day and all(is_evening(f) for f in day) and len(day) >= want else 0)
            for want, day in zip(stop_count(days), chosen)]
    keys = sorted({a for a, n in zip(anchors, need) if a and n})
    found = dict(zip(keys, _parallel([(around.places, *k) if k[0] == 'sight' else (around.area_sights, k[1])
                                      for k in keys])))
    used, plan = set(), []
    for day, anchor, count in zip(chosen, anchors, need):
        stops = [_festival_stop(f) for f in day]
        pool = [p for p in found.get(anchor, []) if p['name'] not in used and p['lat'] is not None] if count else []
        sights = []
        while pool and len(sights) < count:
            if sights or stops:  # 같은 날은 먼저 정한 곳과 가까운 곳
                base = (sights or stops)[0]
                pool.sort(key=lambda p: _km(base, p))
            place = pool.pop(0)
            used.add(place['name'])
            sights.append(_sight_stop(place))
        # 저녁 축제가 있으면 관광명소를 먼저
        stops = sights + stops if any(s['evening'] for s in stops) else stops + sights
        plan.append(stops)
    return plan


def _slots(stops, index, days):
    """들를 곳마다 시간대: 저녁 축제는 저녁, 낮에 들를 곳은 떠나는 날 오전 / 도착하는 날 오후 / 중간 날 오전·오후."""
    daytime = sum(not stop['evening'] for stop in stops)
    if index == days - 1 and days > 1:
        base = ['오전'] * daytime
    elif index == 0:
        base = ['오후'] * daytime
    elif daytime >= 2:
        base = ['오전'] + ['오후'] * (daytime - 1)
    else:
        base = ['오후' if daytime < len(stops) else '오전'] * daytime
    slots = iter(base)
    return ['저녁' if stop['evening'] else next(slots) for stop in stops]


def _point(stop):
    return {'name': stop['name'], 'lat': stop['lat'], 'lng': stop['lng']}


def _dest(point):
    return SimpleNamespace(map_y=point['lat'], map_x=point['lng'], title=point['name'])


def _move_items(paths, start, end):
    """ODsay 결과 하나 → 이동 항목 (가장 빠른 경로 하나). 못 쓰면 카카오맵 길찾기만."""
    url = around.link_between(start, end)
    if paths is None or (paths['kind'] != 'walk' and not paths['items']):
        return [{'slot': '이동', 'name': f"{start['name']} → {end['name']}", 'info': '',
                 'detail': '경로는 카카오맵 길찾기에서 확인해 주세요.', 'url': url}]
    if paths['kind'] == 'walk':
        return [{'slot': '이동', 'name': '걸어서', 'info': '700m 안',
                 'detail': f"{start['name']} → {end['name']}", 'url': url}]
    best = paths['items'][0]
    return [{'slot': '이동', 'name': best['name'], 'info': best['info'], 'detail': best['detail'], 'url': url}]


def _place_item(slot, place):
    return {'slot': slot, 'name': place['name'], 'info': place['info'],
            'distance': place.get('distance', ''), 'url': place['url']}


def _stop_item(slot, stop):
    if stop['kind'] == 'festival':
        festival = stop['festival']
        play = (festival.play_time or '').split('\n')[0].strip(' -·')[:MAX_PLAY_TIME]
        return {'slot': slot, 'name': festival.title, 'info': ' · '.join(filter(None, ['축제', play])),
                'detail': festival.event_place or festival.address or '', 'url': f'/festivals/{festival.pk}'}
    place = stop['place']
    return {'slot': slot, 'name': place['name'], 'info': ' · '.join(filter(None, ['관광명소', place['info']])),
            'detail': place['address'], 'url': place['url']}


def _pick_place(places, used):
    for place in places or []:
        if place['name'] not in used:
            used.add(place['name'])
            return place
    return None


def build(chosen, start, days, origin=None, area=None):
    """하루별 sections [{title, items[], empty, text}].

    chosen: choose() 결과, origin: 출발지 {name, lat, lng} 또는 None (없으면 오가는 길은 뺀다)
    area: 축제가 하나도 없을 때 관광명소를 찾을 지역 이름 (예: 제주, 강릉)
    """
    plan = _fill(chosen, area, days)
    # 1) 들를 곳 주변 음식점·숙소, 들를 곳 사이 이동을 한꺼번에
    calls, keys = [], []

    def need(key, fn, *args):
        keys.append(key)
        calls.append((fn, *args))

    for index, stops in enumerate(plan):
        for n, stop in enumerate(stops):
            need(('food', index, n), around.places, 'food', stop['lat'], stop['lng'])
            if n:
                need(('move', index, n), around.transit_paths, _point(stops[n - 1]), _dest(_point(stop)))
        if stops and index < days - 1:
            need(('stay', index), around.places, 'stay', stops[-1]['lat'], stops[-1]['lng'])
    first = next((s for day in plan for s in day), None)  # 첫 날에 들를 곳이 없으면 그다음 날
    last = next((s for day in reversed(plan) for s in reversed(day)), None)
    if origin and first:
        need(('go',), around.transit_paths, origin, _dest(_point(first)))
    if origin and last:
        need(('back',), around.transit_paths, _point(last), _dest(origin))
    found = dict(zip(keys, _parallel(calls)))

    # 2) 시외 이동이면 역과 들를 곳 사이 (서울 → 부산역 다음 부산역 → 첫 장소, 마지막 장소 → 부산역 다음 열차)
    local = []
    go, back = found.get(('go',)), found.get(('back',))
    if go and go['kind'] == 'intercity' and go['end']:
        local.append(('go', around.transit_paths, go['end'], _dest(_point(first))))
    if back and back['kind'] == 'intercity' and back['start']:
        local.append(('back', around.transit_paths, _point(last), _dest(back['start'])))
    local = dict(zip([k for k, *_ in local], _parallel([call for _, *call in local])))

    sections, used = [], set()
    for index, stops in enumerate(plan):
        day = start + timedelta(days=index)
        items = []
        if index == 0 and origin and first:
            if go and go['kind'] == 'intercity' and go['end']:
                items += _move_items(go, origin, go['end'])
                items += _move_items(local.get('go'), go['end'], _point(first))
            else:
                items += _move_items(go, origin, _point(first))
        slots = _slots(stops, index, days)
        # 식사는 하루 점심·저녁 한 번씩: 점심은 오전에 들른 곳 근처, 저녁은 첫 저녁 축제 전(없으면 마지막 곳 다음)
        lunch_at = next((n for n, slot in enumerate(slots) if slot == '오전'), None)
        evening_at = next((n for n, slot in enumerate(slots) if slot == '저녁'), None)
        dinner_at = evening_at if evening_at is not None else (len(stops) - 1 if index < days - 1 or days == 1 else None)
        for n, (stop, slot) in enumerate(zip(stops, slots)):
            if n:
                items += _move_items(found.get(('move', index, n)), _point(stops[n - 1]), _point(stop))
            if n == dinner_at and evening_at is not None:  # 저녁 축제는 저녁을 먹고 나서
                meal = _pick_place(found.get(('food', index, n)), used)
                items += [_place_item('저녁', meal)] if meal else []
            items.append(_stop_item(slot, stop))
            if n == lunch_at or (n == dinner_at and evening_at is None):
                meal = _pick_place(found.get(('food', index, n)), used)
                items += [_place_item('점심' if n == lunch_at else '저녁', meal)] if meal else []
        if index < days - 1 and stops:
            stay = _pick_place(found.get(('stay', index)), used)
            if stay:
                items.append(_place_item('숙소', stay))
        if index == days - 1 and origin and last:
            if back and back['kind'] == 'intercity' and back['start']:
                items += _move_items(local.get('back'), _point(last), back['start'])
                items += _move_items(back, back['start'], origin)
            else:
                items += _move_items(back, _point(last), origin)
        sections.append({'title': day_title(index, day), 'items': items, 'text': '',
                         'empty': '이 날은 들를 곳을 찾지 못했어요. 자유 일정으로 보내 보세요.'})
    return sections


def outline(sections):
    """LLM 에 보낼 일정 뼈대 (장소 이름·시간대만)."""
    return [{'day': s['title'], 'items': [{'slot': i['slot'], 'name': i['name'], 'info': i['info']}
                                          for i in s['items'] if i['slot'] != '이동']} for s in sections]
