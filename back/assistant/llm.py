"""
LLM(GMS, OpenAI 호환) 호출 두 가지.

1) extract(): 사용자 문장 → 검색 조건 JSON
   사용자가 쓴 문장과 직전 검색 조건만 보낸다. 축제 검색은 서버가 우리 DB 에서 한다.
2) describe(): 서버가 찾은 축제 → 축제마다 한 줄 설명·추천 이유
3) plan_text(): 서버가 짠 여행 일정(장소 이름·시간대) → 하루마다 요약 한 문장
   우리 DB 의 공개 축제 정보(이름·기간·장소·요금·소개)와 사용자 문장만 보내고 "이 정보로만" 쓰게 한다.
회원 정보·위치는 어느 쪽에도 보내지 않는다. (LLM 이 없는 축제를 지어내지 않게 축제 목록은 늘 서버가 정한다)
"""

import json
from datetime import date

import requests
from django.conf import settings

WEEKDAYS = '월화수목금토일'


class LLMError(Exception):
    """GMS 호출 실패 (키 없음, 시간 초과, 응답 형식 오류)"""


SYSTEM_PROMPT = """너는 한국 지역 축제 검색 서비스 '축제어때'의 검색 조건 추출기야.
사용자 문장을 읽고 아래 JSON 하나만 답해. 설명이나 다른 글은 쓰지 마.

오늘: {today} ({weekday}요일)
지역 목록: {regions}
테마 목록: {tags}
직전 검색 조건: {previous}

{{
  "intent": "search" | "greeting" | "unsupported",
  "reset": true | false,
  "regions": [지역 목록에 있는 이름만, 없으면 []],
  "start": "YYYY-MM-DD" 또는 null,
  "end": "YYYY-MM-DD" 또는 null,
  "date_label": "날짜를 짧게 (예: 이번 주말, 12월, 다음 달)" 또는 null,
  "tags": [테마 목록에 있는 이름만, 최대 2개],
  "keyword": "축제 이름이나 장소 (예: 벚꽃, 광안리)" 또는 null,
  "count": 숫자 또는 null,
  "fee": "free" | "partial" | "paid" | null,
  "sort": "default" | "popular" | "soon" | "reviews" | "distance",
  "basis": null | "bookmarks" | "reviews" | "preferences",
  "nearby": null | "transit" | "food" | "cafe" | "stay",
  "festival": "주변 정보를 물은 축제 이름" 또는 null,
  "pick": 숫자 또는 null,
  "origin": "출발지 (예: 동대구역)" 또는 null,
  "plan": true | false,
  "days": 숫자 또는 null
}}

규칙
- intent: 축제를 찾거나 고르는 말, 축제 주변 교통·음식점·카페·숙소를 묻는 말이면 search,
  인사·감사는 greeting, 축제와 상관없는 질문(날씨, 쇼핑, 일반 상식 등)은 unsupported.
- reset: 문장만 읽어도 뜻이 통하는 새 질문이면 true (예: "이번 주말에 아이랑 갈 만한 축제").
  "서울도", "다음 달은?", "무료만", "찜 많은 순으로"처럼 직전 질문에 기대는 짧은 말일 때만 false.
  true 면 직전 조건은 무시하고, false 면 직전 조건에서 바뀐 부분만 고쳐서 전체 조건을 다시 적어.
- 날짜: "이번 주말"은 이번 토·일, "다음 달"은 다음 달 1일~말일, "12월"처럼 달만 말하면 가장 가까운 앞으로의 그 달.
  날짜를 말하지 않았으면 start, end 는 null.
- 지역: "부산"→부산, "제주도"→제주, "강릉"처럼 시·군이면 그 시·도(강원)를 regions 에 넣고 keyword 에 시·군 이름을 넣어.
- 테마: 분위기를 테마 목록에서 골라. 예) 불꽃놀이·빛축제→야경, 아이랑·가족→체험·가족, 벚꽃·단풍→꽃·자연.
  테마로 옮기기 어려운 구체적인 말(벚꽃, 산천어, 커피)은 keyword 에 넣어.
- keyword: 낱말 한두 개만. "축제", "행사" 같은 말과 regions 에 넣은 시·도 이름은 빼.
- count: "5개", "두 곳", "하나만"처럼 몇 개를 보여 달라고 말했을 때만 그 숫자, 말하지 않았으면 null.
- fee: "무료", "돈 안 드는"→free, "일부 유료", "부분 유료", "체험만 유료"→partial,
  "유료", "돈 내는", "입장료 있는"→paid, 요금을 말하지 않았으면 null.
- sort: "인기", "사람 많이 찜한"→popular, "곧 열리는", "날짜가 가까운", "시작일 순"→soon, "후기 많은"→reviews,
  "가까운 곳", "거리순", "거리상으로", "내 근처", "주변"→distance, 그 밖에는 default.
  "가까운"이 날짜인지 거리인지 애매하면 distance.
- basis: "내가 찜한 축제와 비슷한"→bookmarks, "내 후기와 비슷한"→reviews, "내 취향", "내 선호"→preferences.
- nearby: 특정 축제(또는 직전에 보여 준 축제) 주변 정보를 물을 때만.
  가는 방법·교통편·버스·지하철·주차→transit, 밥집·맛집·음식점·먹을 곳→food, 카페→cafe, 숙소·호텔·잘 곳→stay.
  축제를 찾는 질문이면 null. nearby 가 있으면 reset 은 false 로 두고 다른 검색 조건은 직전 그대로 적어.
- festival: nearby 일 때 사용자가 말한 축제 이름 (예: "산천어축제 근처 밥집"→"산천어축제").
  "거기", "그 축제", "첫 번째"처럼 직전 축제를 가리키면 null.
- pick: "첫 번째", "2번", "두 번째 축제"처럼 직전 목록의 순서를 말하면 그 숫자, 아니면 null.
- origin: "동대구역에서", "서울역 출발"처럼 출발지를 말했을 때만 그 장소 이름.
- plan: 여행 일정·코스·여행 계획을 짜 달라고 하면 true (intent 는 search).
  직전 조건의 plan 이 true 이고 날짜·기간·출발지·지역만 답하면("2박 3일", "이번 주말", "부산") plan 은 true,
  reset 은 false 로 두고 직전 조건에 답한 것만 바꿔. "하루 더 늘려 줘"면 days 를 직전 값보다 1 크게.
  plan 일 때 regions 는 여행 갈 지역 하나, origin 은 출발지("서울에서 부산으로"→regions [부산], origin 서울),
  start 는 출발하는 날("이번 주말"→이번 토요일, "25일부터"→그날), 말하지 않았으면 null.
- days: 여행 일수. "2박 3일"→3, "1박 2일"→2, "당일치기"→1, "3일 동안"→3, 말하지 않았으면 null.
"""


DESCRIBE_PROMPT = """너는 한국 지역 축제 추천 서비스 '축제어때'의 안내 문장 작성기야.
사용자 질문과, 서버가 우리 DB 에서 찾은 축제 정보(JSON 배열)를 받는다.
축제마다 짧은 설명과 추천 이유를 써서 아래 JSON 하나만 답해. 다른 글은 쓰지 마.

{{"items": [{{"id": 축제 id, "summary": "한 줄 설명", "reason": "추천 이유"}}]}}

규칙
- summary: 어떤 축제인지 한 문장, 45자 안쪽. 소개·프로그램에 있는 내용만 쓴다.
  받은 정보에 없는 날짜·요금·장소·프로그램·인원·순위는 절대 지어내지 마.
  소개가 비어 있으면 이름·장소만으로 담백하게 써.
- reason: 사용자 질문과 이 축제가 어떻게 맞는지 한 문장, 35자 안쪽.
  "matched"(질문에서 맞은 조건)와 축제 정보에 있는 내용만 근거로 써.
- 축제 이름은 summary·reason 에 다시 쓰지 마 (화면에 따로 나온다).
- 존댓말 "~예요/~이에요/~어요"로 쓰고, 이모지와 과장(최고, 꼭, 무조건)은 쓰지 마.
- 받은 축제를 모두 받은 순서대로 한 번씩 적어.
"""
MAX_SUMMARY = 80

PLAN_PROMPT = """너는 한국 지역 축제 여행 서비스 '축제어때'의 일정 안내 문장 작성기야.
사용자 질문과, 서버가 실제 데이터로 짠 여행 일정(날짜별 시간대·장소 이름)을 받는다.
날짜마다 그날 일정을 한 문장으로 요약해서 아래 JSON 하나만 답해. 다른 글은 쓰지 마.

{{"days": ["1일 차 요약", "2일 차 요약", ...]}}

규칙
- 받은 날짜 수만큼, 받은 순서대로 적어. 한 문장, 50자 안쪽.
- 받은 장소 이름과 시간대만 근거로 써. 없는 장소·시각·요금·거리·메뉴는 절대 지어내지 마.
- 장소 이름은 한두 개만 짧게 넣고, 그날 흐름이 보이게 써 (예: 오후에 해운대 빛축제를 보고 근처에서 저녁을 먹어요).
- 존댓말 "~예요/~어요"로 쓰고, 이모지와 과장(최고, 꼭, 무조건)은 쓰지 마.
"""


def _chat(system, user, max_tokens):
    """GMS 채팅 호출 → JSON 객체. 실패하면 LLMError."""
    if not settings.GMS_KEY:
        raise LLMError('GMS_KEY 가 설정되지 않았습니다.')
    try:
        response = requests.post(
            settings.GMS_URL,
            headers={'Authorization': f'Bearer {settings.GMS_KEY}', 'Content-Type': 'application/json'},
            json={
                'model': settings.GMS_MODEL,
                'messages': [{'role': 'system', 'content': system}, {'role': 'user', 'content': user}],
                'response_format': {'type': 'json_object'},
                'reasoning_effort': 'low',            # 짧게 생각
                'max_completion_tokens': max_tokens,  # 생각하는 토큰 포함
            },
            timeout=settings.GMS_TIMEOUT,
        )
        response.raise_for_status()
        content = response.json()['choices'][0]['message']['content']
        data = json.loads(content)
    except (requests.RequestException, KeyError, IndexError, TypeError, ValueError) as error:
        raise LLMError(str(error)) from error
    if not isinstance(data, dict):
        raise LLMError('JSON 객체가 아닙니다.')
    return data


def extract(message, previous, regions, tags, today: date):
    """문장 → 조건 dict (검증 전). 실패하면 LLMError."""
    prompt = SYSTEM_PROMPT.format(
        today=today.isoformat(), weekday=WEEKDAYS[today.weekday()],
        regions=', '.join(regions), tags=', '.join(tags),
        previous=json.dumps(previous or {}, ensure_ascii=False),
    )
    return _chat(prompt, message, 1000)


def _line(value):
    if not isinstance(value, str):
        return None
    value = ' '.join(value.split())[:MAX_SUMMARY]
    return value or None


def describe(message, festivals):
    """축제 정보 목록 [{id, title, ...}] → {id: {'summary', 'reason'}} (빈 값은 빠짐). 실패하면 LLMError."""
    user = json.dumps({'question': message, 'festivals': festivals}, ensure_ascii=False)
    data = _chat(DESCRIBE_PROMPT, user, 800 + 250 * len(festivals))
    items = data.get('items')
    if not isinstance(items, list):
        raise LLMError('items 가 없습니다.')
    ids = {f['id'] for f in festivals}
    result = {}
    for item in items:
        if isinstance(item, dict) and item.get('id') in ids:
            lines = {k: _line(item.get(k)) for k in ('summary', 'reason')}
            result[item['id']] = {k: v for k, v in lines.items() if v}
    return result


def plan_text(message, outline):
    """일정 뼈대 [{day, items[{slot, name, info}]}] → 하루마다 요약 문장 목록 (빈 문장은 ''). 실패하면 LLMError."""
    user = json.dumps({'question': message, 'plan': outline}, ensure_ascii=False)
    data = _chat(PLAN_PROMPT, user, 800 + 200 * len(outline))
    days = data.get('days')
    if not isinstance(days, list):
        raise LLMError('days 가 없습니다.')
    lines = [_line(day) or '' for day in days[:len(outline)]]
    return lines + [''] * (len(outline) - len(lines))
