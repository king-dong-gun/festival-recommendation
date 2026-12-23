"""
축제 주변 정보: 카카오 로컬 + ODsay 대중교통 길찾기 + 국토교통부 TAGO 버스정류소정보.

- ODsay (ODSAY_API_KEY, 있으면 먼저)
    transit_paths(): 출발지 → 축제장 대중교통 경로 (버스·지하철·환승·걸리는 시간·요금), 시외면 열차·고속버스 구간

- 카카오 로컬 (KAKAO_REST_KEY)
    places(): 축제 좌표 주변 분류 검색 (지하철역 SW8, 주차장 PK6, 음식점 FD6, 카페 CE7, 숙박 AD5), 가까운 순
    geocode(): "동대구역" 같은 출발지 이름 → 좌표 (축제 근처 20km 안을 먼저 찾는다)
- TAGO (TAGO_API_KEY, 없으면 TOUR_API_KEY)
    stops(): 좌표 근처 버스 정류장
    direct_buses(): 출발지 근처 정류장과 축제 근처 정류장을 둘 다 지나는 노선 = 갈아타지 않고 가는 버스
    TAGO 는 지역마다 데이터가 다르다: 서울은 정류장도 거의 없고, 부산은 정류장은 있지만 경유 노선이 비어 있다.
    한 번에 가는 버스를 못 찾으면 근처 정류장·지하철역과 카카오맵 길찾기(대중교통 경로 포함)로 안내한다.
    TAGO 는 한 번에 3~5초 걸려서 여러 호출을 동시에 보낸다.

키가 없거나 API 가 실패하면 빈 목록을 돌려준다 (그 칸만 비우고 답한다).
실패 이유는 track() 으로 모아서 답 아래 안내에 쓴다: 키 없음 / 오류 응답 / 네트워크 (시간 초과·연결 실패).
성공한 결과만 캐시(settings.CACHES['nearby'], 파일)에 하루 둔다. 서버를 다시 켜도 남고, 실패는 다음 질문에 다시 시도.
LLM 은 부르지 않는다: 장소·노선은 모두 이 API 들의 실제 데이터다.
"""

import contextvars
import logging
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote, unquote

import requests
from django.conf import settings
from django.core.cache import caches

logger = logging.getLogger(__name__)

KAKAO_URL = 'https://dapi.kakao.com/v2/local/search/'
TAGO_URL = 'https://apis.data.go.kr/1613000/BusSttnInfoInqireService/'
ODSAY_URL = 'https://api.odsay.com/v1/api/searchPubTransPathT'
ODSAY_NEAR = '-98'  # 출발지·도착지가 700m 안 (걸어갈 거리)
INTERCITY = {4: '열차', 5: '고속버스', 6: '시외버스', 7: '항공'}  # 시외 구간 trafficType
LIMITED_BUS = '맞춤'  # 출근·새벽 맞춤버스처럼 정해진 시간에만 다니는 노선은 축제 길 안내에서 뺀다
CACHE_SECONDS = 60 * 60 * 24
CACHE_VERSION = 5  # 저장 형식이 바뀌면 올린다 (파일 캐시에 남은 예전 형식을 쓰지 않게)
STOP_LIMIT = 6  # 출발지·축제 근처에서 노선을 볼 정류장 수 (호출 수를 줄이려고)

# 분류: 카카오 코드, 반경(m), 보여 줄 개수, 설명으로 쓸 분류 단계
#   (예: '음식점 > 한식 > 육류,고기' 에서 1 → 한식, '여행 > 숙박 > 호텔' 에서 2 → 호텔, None 이면 설명 없음)
CATEGORIES = {
    'subway': ('SW8', 2000, 5, 2),  # 설명 = 노선 (수도권2호선, 부산1호선 …)
    'parking': ('PK6', 1000, 3, None),
    'food': ('FD6', 1000, 5, 1),
    'cafe': ('CE7', 1000, 5, 2),
    'stay': ('AD5', 3000, 5, 2),
    'sight': ('AT4', 5000, 8, 2),  # 관광명소 (일정 짜기에서 축제가 모자랄 때)
}
# 관광명소는 분류 검색(가까운 순)이 아니라 '관광명소' 키워드 검색: 많이 찾는 곳이 먼저 나온다
SIGHT_QUERY = '관광명소'
AREA_SIGHTS = 15  # 지역 전체에서 찾을 때 (기간에 축제가 하나도 없을 때)


KEY_MISSING, FAILED, NETWORK = 'key', 'failed', 'network'
_problems = contextvars.ContextVar('nearby_problems', default=None)


def track():
    """이번 질문에서 생긴 실패 이유를 모을 dict ({'kakao' | 'odsay': KEY_MISSING | FAILED | NETWORK}).
    다른 스레드에서 부를 때는 contextvars.copy_context().run 으로 넘겨야 같은 dict 에 모인다."""
    found = {}
    _problems.set(found)
    return found


def _report(service, reason):
    found = _problems.get()
    if found is not None:
        found.setdefault(service, reason)


def _reason(error):
    return NETWORK if isinstance(error, (requests.Timeout, requests.ConnectionError)) else FAILED


def _cache():
    return caches['nearby']


def _get(url, params, headers=None, timeout=None):
    response = requests.get(url, params=params, headers=headers, timeout=timeout or settings.NEARBY_TIMEOUT)
    response.raise_for_status()
    return response.json()


# ---------- 카카오 로컬 ----------

def _kakao(kind, params):
    """문서 목록, 키가 없거나 실패하면 None."""
    if not settings.KAKAO_REST_KEY:
        _report('kakao', KEY_MISSING)
        return None
    try:
        data = _get(KAKAO_URL + kind + '.json', params,
                    headers={'Authorization': f'KakaoAK {settings.KAKAO_REST_KEY}'})
        return data.get('documents') or []
    except (requests.RequestException, ValueError) as error:
        logger.warning('카카오 로컬 호출 실패: %s', error)
        _report('kakao', _reason(error))
        return None


def distance_text(meters):
    meters = int(meters)
    return f'{meters}m' if meters < 1000 else f'{meters / 1000:.1f}km'


def _place(doc, level):
    category = (doc.get('category_name') or '').split(' > ')
    info = '' if level is None else category[min(level, len(category) - 1)]
    name = doc.get('place_name', '')
    if doc.get('category_group_code') == 'SW8':  # '강남역 2호선' → '강남역' (노선은 info 에)
        name = name.split(' ')[0]
    return {
        'name': name,
        'info': info,
        'distance': distance_text(doc['distance']) if doc.get('distance') else '',
        'address': doc.get('road_address_name') or doc.get('address_name') or '',
        'lat': float(doc['y']) if doc.get('y') else None,
        'lng': float(doc['x']) if doc.get('x') else None,
        'url': doc.get('place_url') or f"https://map.kakao.com/link/search/{quote(doc.get('place_name', ''))}",
    }


def places(kind, lat, lng):
    """축제 좌표 주변 kind(subway/parking/food/cafe/stay) 장소, 가까운 순."""
    code, radius, size, level = CATEGORIES[kind]
    key = f'nearby:v{CACHE_VERSION}:{kind}:{lat:.4f}:{lng:.4f}'
    found = _cache().get(key)
    if found is None:
        params = {'category_group_code': code, 'x': lng, 'y': lat, 'radius': radius, 'size': size}
        docs = (_kakao('keyword', {**params, 'query': SIGHT_QUERY}) if kind == 'sight'
                else _kakao('category', {**params, 'sort': 'distance'}))
        if docs is None:
            return []
        found = [_place(doc, level) for doc in docs]
        _cache().set(key, found, CACHE_SECONDS)
    return found


def area_sights(area):
    """'제주', '강릉' 같은 지역 이름 → 그 지역 관광명소 (많이 찾는 순)."""
    key = f'nearby:v{CACHE_VERSION}:area_sights:{area}'
    found = _cache().get(key)
    if found is None:
        docs = _kakao('keyword', {'query': f'{area} {SIGHT_QUERY}', 'category_group_code': 'AT4', 'size': AREA_SIGHTS})
        if docs is None:
            return []
        found = [_place(doc, CATEGORIES['sight'][3]) for doc in docs]
        _cache().set(key, found, CACHE_SECONDS)
    return found


def geocode(name, near=None):
    """출발지 이름 → {'name', 'lat', 'lng'} 또는 None. near(위도, 경도)가 있으면 그 근처 20km 를 먼저."""
    tries = []
    if near:
        tries.append({'query': name, 'x': near[1], 'y': near[0], 'radius': 20000, 'size': 1})
    tries.append({'query': name, 'size': 1})
    for params in tries:
        docs = _kakao('keyword', params)
        if docs:
            doc = docs[0]
            name = doc['place_name']
            if doc.get('category_group_code') == 'SW8':  # '강남역 2호선' → '강남역'
                name = name.split(' ')[0]
            return {'name': name, 'lat': float(doc['y']), 'lng': float(doc['x'])}
    return None


def subway_routes(origin, stations, limit=2):
    """출발지 근처 역과 축제 근처 역(stations)이 같은 노선이면 갈아타지 않고 가는 지하철
    [{line, board, board_distance, alight, alight_distance}] (축제에서 가까운 역 먼저)."""
    starts = places('subway', origin['lat'], origin['lng'])
    found, lines = [], set()
    for end in stations:
        for start in starts:
            line = end['info']
            if line and line == start['info'] and line not in lines and start['name'] != end['name']:
                lines.add(line)
                found.append({'line': line, 'board': start['name'], 'board_distance': start['distance'],
                              'alight': end['name'], 'alight_distance': end['distance']})
    return found[:limit]


# ---------- ODsay 대중교통 길찾기 ----------

def _station(name, subway):
    return name + '역' if subway and name and not name.endswith('역') else name


def _leg(sub):
    """subPath 하나 → (노선 이름, '강남역 → 삼성역 (5분)') / 걷기는 None."""
    kind = sub.get('trafficType')
    lane = (sub.get('lane') or [{}])[0]
    if kind == 1:
        label = lane.get('name', '지하철')
    elif kind == 2:
        no = str(lane.get('busNo', ''))
        no, _, note = no.partition('(')  # '1001(심야)' → '1001번 (심야)'
        label = (no + '번' if no[-1:].isdigit() else no) + (f' ({note.rstrip(")")})' if note else '')
    else:
        return None
    subway = kind == 1
    return label, (f"{_station(sub.get('startName', ''), subway)} → {_station(sub.get('endName', ''), subway)}"
                   f" ({sub.get('sectionTime')}분)")


def _city_path(path):
    info = path.get('info') or {}
    if any(LIMITED_BUS in str(lane.get('busNo', '')) for sub in path.get('subPath') or []
           for lane in sub.get('lane') or []):
        return None
    legs = [leg for leg in map(_leg, path.get('subPath') or []) if leg]
    if not legs:
        return None
    walk = sum(s.get('sectionTime') or 0 for s in path.get('subPath') or [] if s.get('trafficType') == 3)
    transfers = len(legs) - 1
    summary = f"{info.get('totalTime')}분 · {info.get('payment', 0):,}원"
    if transfers:
        summary += f' · 환승 {transfers}번'
    detail = ', '.join(f'{label} {text}' for label, text in legs) if len(legs) > 1 else legs[0][1]
    if walk:
        detail += f' · 걷기 {walk}분'
    return {'name': ' → '.join(label for label, _ in legs), 'info': summary, 'detail': detail}


def _intercity_path(path):
    """시외 경로 → (item, 출발역 {name, lat, lng}, 도착역 {name, lat, lng}) / 시외 구간이 없으면 None."""
    info = path.get('info') or {}
    subs = [s for s in path.get('subPath') or [] if s.get('trafficType') in INTERCITY]
    if not subs:
        return None

    def stop(sub, key):  # 열차는 '부산' → '부산역'
        return _station(sub.get(key, ''), sub['trafficType'] == 4)

    item = {'name': ' → '.join(INTERCITY[s['trafficType']] for s in subs),
            'info': f"{info.get('totalTime')}분 · {info.get('totalPayment', 0):,}원",
            'detail': ', '.join(f"{stop(s, 'startName')} → {stop(s, 'endName')}" for s in subs)}
    def point(sub, side):
        x, y = sub.get(side + 'X'), sub.get(side + 'Y')
        return {'name': stop(sub, side + 'Name'), 'lat': float(y), 'lng': float(x)} if x and y else None

    return item, point(subs[0], 'start'), point(subs[-1], 'end')


def _odsay(params):
    """ODsay 응답 result, 걸어갈 거리면 ODSAY_NEAR, 키가 없거나 실패하면 None."""
    if not settings.ODSAY_API_KEY:
        _report('odsay', KEY_MISSING)
        return None
    try:
        data = _get(ODSAY_URL, {**params, 'apiKey': settings.ODSAY_API_KEY})
    except (requests.RequestException, ValueError) as error:
        logger.warning('ODsay 호출 실패: %s', error)
        _report('odsay', _reason(error))
        return None
    error = data.get('error')
    if error:
        error = error[0] if isinstance(error, list) else error
        if str(error.get('code')) == ODSAY_NEAR:
            return ODSAY_NEAR
        logger.warning('ODsay 오류: %s', error)
        _report('odsay', FAILED)
        return None
    return data.get('result')


def transit_paths(origin, festival, limit=3):
    """출발지 → 축제장 대중교통.
    {'kind': 'city' | 'intercity' | 'walk', 'items': [{name, info, detail}],
     'start'·'end': 시외면 첫 경로의 출발역·도착역 {name, lat, lng}} 또는 None(못 씀)."""
    key = (f"nearby:v{CACHE_VERSION}:odsay:{origin['lat']:.4f}:{origin['lng']:.4f}:"
           f'{festival.map_y:.4f}:{festival.map_x:.4f}')
    found = _cache().get(key)
    if found is not None:
        return found
    result = _odsay({'SX': origin['lng'], 'SY': origin['lat'], 'EX': festival.map_x, 'EY': festival.map_y})
    if result is None:
        return None
    if result == ODSAY_NEAR:
        found = {'kind': 'walk', 'items': [], 'start': None, 'end': None}
    else:
        paths = result.get('path') or []
        intercity = result.get('searchType') == 1
        items, stations, seen = [], [], set()
        for path in paths:
            item, *ends = (_intercity_path(path) or (None, None, None)) if intercity else (_city_path(path), None, None)
            mark = item and (item['name'], item['detail'] if intercity else item['info'])
            if item and mark not in seen:
                seen.add(mark)
                items.append(item)
                stations.append(ends)
            if len(items) == limit:
                break
        start, end = stations[0] if stations else (None, None)
        found = {'kind': 'intercity' if intercity else 'city', 'items': items, 'start': start, 'end': end}
    _cache().set(key, found, CACHE_SECONDS)
    return found


def link_between(start, end):
    """카카오맵 길찾기 start → end ({name, lat, lng})."""
    return (f"https://map.kakao.com/link/from/{quote(start['name'])},{start['lat']},{start['lng']}"
            f"/to/{quote(end['name'])},{end['lat']},{end['lng']}")


def route_link(festival, origin=None):
    """카카오맵 길찾기 (출발지를 모르면 도착지만 넣는다)."""
    to = f'{quote(festival.title)},{festival.map_y},{festival.map_x}'
    if origin:
        return f"https://map.kakao.com/link/from/{quote(origin['name'])},{origin['lat']},{origin['lng']}/to/{to}"
    return f'https://map.kakao.com/link/to/{to}'


# ---------- TAGO 버스 ----------

def _tago(operation, params):
    """항목 목록, 키가 없거나 실패하면 None."""
    key = settings.TAGO_API_KEY
    if not key:
        return None
    params = {'serviceKey': unquote(key), '_type': 'json', 'numOfRows': 10, **params}
    for attempt in range(2):  # "가용한 세션이 없습니다"(resultCode 99) 같은 일시 오류는 한 번 더
        try:
            data = _get(TAGO_URL + operation, params, timeout=settings.TAGO_TIMEOUT)['response']
            code = str(data['header']['resultCode'])
            if code not in ('0', '00'):
                raise ValueError(f"TAGO {code} {data['header'].get('resultMsg')}")
            body = data['body']
        except requests.Timeout as error:  # 느린 건 다시 해도 느리다
            logger.warning('TAGO 호출 실패: %s', error)
            return None
        except (requests.RequestException, ValueError, KeyError, TypeError) as error:
            logger.warning('TAGO 호출 실패: %s', error)
            continue
        items = body.get('items') if isinstance(body, dict) else None
        item = items.get('item') if isinstance(items, dict) else None
        if item is None:
            return []
        return item if isinstance(item, list) else [item]
    return None


def stops(lat, lng):
    """좌표 근처 정류장 [{name, city, node}] (가까운 순)."""
    key = f'nearby:stops:{lat:.4f}:{lng:.4f}'
    found = _cache().get(key)
    if found is None:
        items = _tago('getCrdntPrxmtSttnList', {'gpsLati': lat, 'gpsLong': lng})
        if items is None:
            return []
        found = [{'name': s.get('nodenm', ''), 'city': s.get('citycode'), 'node': s.get('nodeid')}
                 for s in items if s.get('citycode') and s.get('nodeid')]
        _cache().set(key, found, CACHE_SECONDS)
    return found


def routes(stop):
    """정류장을 지나는 노선 [{id, no, type}]."""
    key = f"nearby:routes:{stop['city']}:{stop['node']}"
    found = _cache().get(key)
    if found is None:
        items = _tago('getSttnThrghRouteList', {'cityCode': stop['city'], 'nodeid': stop['node']})
        if items is None:
            return []
        found = [{'id': r.get('routeid'), 'no': str(r.get('routeno', '')), 'type': r.get('routetp') or ''}
                 for r in items if r.get('routeid')]
        _cache().set(key, found, CACHE_SECONDS)
    return found


def direct_buses(origin, festival, ends=None, limit=3):
    """출발지 근처 정류장과 축제 근처 정류장을 모두 지나는 노선 [{no, type, board, alight}].
    ends: 이미 찾아 둔 축제 근처 정류장 (없으면 여기서 찾는다)."""
    with ThreadPoolExecutor(max_workers=2) as pool:
        start_job = pool.submit(stops, origin['lat'], origin['lng'])
        end_job = None if ends is not None else pool.submit(stops, festival.map_y, festival.map_x)
        starts = start_job.result()
        ends = ends if end_job is None else end_job.result()
    # 노선 id 는 도시(citycode)마다 달라서 양쪽에 같이 있는 도시의 정류장만 본다.
    # (대구 정류장이 경산 코드로 한 번 더 나오는 것처럼 겹치는 지역이 있다)
    common = {s['city'] for s in starts} & {s['city'] for s in ends}
    starts = [s for s in starts if s['city'] in common][:STOP_LIMIT]
    ends = [s for s in ends if s['city'] in common][:STOP_LIMIT]
    if not starts or not ends:
        return []
    with ThreadPoolExecutor(max_workers=6) as pool:  # TAGO 동시 세션 한도(30)를 넘지 않게
        lists = list(pool.map(routes, starts + ends))
    start_routes, end_routes = lists[:len(starts)], lists[len(starts):]
    alight = {}  # 노선 id → 내릴 정류장 (축제에서 가까운 정류장 먼저)
    for stop, found in zip(ends, end_routes):
        for route in found:
            alight.setdefault(route['id'], stop['name'])
    buses, seen = [], set()
    for stop, found in zip(starts, start_routes):  # 출발지에서 가까운 정류장 먼저
        for route in found:
            if route['id'] in alight and route['id'] not in seen:
                seen.add(route['id'])
                buses.append({'no': route['no'], 'type': route['type'],
                              'board': stop['name'], 'alight': alight[route['id']]})
    return buses[:limit]


def stop_names(found, limit=3):
    """정류장 이름만, 같은 이름은 하나로."""
    names = []
    for stop in found:
        if stop['name'] and stop['name'] not in names:
            names.append(stop['name'])
    return names[:limit]
