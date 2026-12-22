"""
LLM(GMS, OpenAI 호환) 호출: 사용자 문장 → 검색 조건 JSON.

LLM 에게는 사용자가 쓴 문장과 직전 검색 조건만 보낸다.
회원 정보·축제 데이터는 보내지 않고, 축제 검색과 답변 문장은 서버가 만든다.
(LLM 이 없는 축제를 지어내지 않게 하기 위해)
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
  "fee": "free" | "partial" | "paid" | null,
  "sort": "default" | "popular" | "soon" | "reviews" | "distance",
  "basis": null | "bookmarks" | "reviews" | "preferences",
  "transit": true | false,
  "plan": true | false
}}

규칙
- intent: 축제를 찾거나 고르는 말이면 search, 인사·감사는 greeting, 축제와 상관없는 질문(날씨, 맛집, 숙소 등)은 unsupported.
- reset: 문장만 읽어도 뜻이 통하는 새 질문이면 true (예: "이번 주말에 아이랑 갈 만한 축제").
  "서울도", "다음 달은?", "무료만", "찜 많은 순으로"처럼 직전 질문에 기대는 짧은 말일 때만 false.
  true 면 직전 조건은 무시하고, false 면 직전 조건에서 바뀐 부분만 고쳐서 전체 조건을 다시 적어.
- 날짜: "이번 주말"은 이번 토·일, "다음 달"은 다음 달 1일~말일, "12월"처럼 달만 말하면 가장 가까운 앞으로의 그 달.
  날짜를 말하지 않았으면 start, end 는 null.
- 지역: "부산"→부산, "제주도"→제주, "강릉"처럼 시·군이면 그 시·도(강원)를 regions 에 넣고 keyword 에 시·군 이름을 넣어.
- 테마: 분위기를 테마 목록에서 골라. 예) 불꽃놀이·빛축제→야경, 아이랑·가족→체험·가족, 벚꽃·단풍→꽃·자연.
  테마로 옮기기 어려운 구체적인 말(벚꽃, 산천어, 커피)은 keyword 에 넣어.
- keyword: 낱말 한두 개만. "축제", "행사" 같은 말과 regions 에 넣은 시·도 이름은 빼.
- fee: "무료", "돈 안 드는"→free, "일부 유료", "부분 유료", "체험만 유료"→partial,
  "유료", "돈 내는", "입장료 있는"→paid, 요금을 말하지 않았으면 null.
- sort: "인기", "사람 많이 찜한"→popular, "곧 열리는", "날짜가 가까운", "시작일 순"→soon, "후기 많은"→reviews,
  "가까운 곳", "거리순", "거리상으로", "내 근처", "주변"→distance, 그 밖에는 default.
  "가까운"이 날짜인지 거리인지 애매하면 distance.
- basis: "내가 찜한 축제와 비슷한"→bookmarks, "내 후기와 비슷한"→reviews, "내 취향", "내 선호"→preferences.
- transit: 교통편, 가는 방법, 주차를 물으면 true.
- plan: 여행 일정·코스를 짜 달라고 하면 true.
"""


def extract(message, previous, regions, tags, today: date):
    """문장 → 조건 dict (검증 전). 실패하면 LLMError."""
    if not settings.GMS_KEY:
        raise LLMError('GMS_KEY 가 설정되지 않았습니다.')
    prompt = SYSTEM_PROMPT.format(
        today=today.isoformat(), weekday=WEEKDAYS[today.weekday()],
        regions=', '.join(regions), tags=', '.join(tags),
        previous=json.dumps(previous or {}, ensure_ascii=False),
    )
    try:
        response = requests.post(
            settings.GMS_URL,
            headers={'Authorization': f'Bearer {settings.GMS_KEY}', 'Content-Type': 'application/json'},
            json={
                'model': settings.GMS_MODEL,
                'messages': [{'role': 'system', 'content': prompt}, {'role': 'user', 'content': message}],
                'response_format': {'type': 'json_object'},
                'reasoning_effort': 'low',     # 조건 추출만 하므로 짧게 생각
                'max_completion_tokens': 1000,  # 생각하는 토큰 포함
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
