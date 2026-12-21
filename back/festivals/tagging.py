"""
축제 테마 태그 자동 분류 (키워드 규칙 기반).

점수 = (축제명에 키워드가 있으면 3점) + (소개글에 키워드가 나온 횟수)
점수가 태그별 기준(min_score) 이상이면 태그를 붙인다.
'체험', '공연'처럼 대부분의 소개글에 등장하는 단어는 기준을 높여 변별력을 확보한다.
"""

# pk 는 fixture·회원 선호 태그에서 참조하므로 바꾸지 않는다.
TAG_RULES = [
    {'pk': 1, 'name': '야경', 'min_score': 2, 'keywords': [
        '야경', '야간', '불꽃', '빛축제', '빛 축제', '조명', '라이트', '미디어아트', '미디어파사드',
        '등불', '유등', '연등', '달빛', '별빛', '나이트', '드론쇼', '드론 쇼', '밤하늘', '야시장']},
    {'pk': 2, 'name': '먹거리', 'min_score': 2, 'keywords': [
        '먹거리', '음식', '푸드', '미식', '요리', '시식', '맛집', '특산물', '한우', '막걸리', '와인',
        '맥주', '커피', '디저트', '김치', '젓갈', '수산물', '농산물', '로컬푸드', '전어', '대게', '굴축제',
        '떡볶이', '빵', '치맥', '국밥', '전통주', '먹방', '푸드트럭', '향토음식']},
    {'pk': 3, 'name': '꽃·자연', 'min_score': 2, 'keywords': [
        '꽃', '벚꽃', '장미', '튤립', '국화', '유채', '연꽃', '단풍', '숲', '정원', '철쭉', '억새',
        '진달래', '수국', '매화', '코스모스', '해바라기', '라벤더', '수목원', '생태']},
    {'pk': 4, 'name': '전통·역사', 'min_score': 2, 'keywords': [
        '전통', '역사', '민속', '문화재', '유산', '유적', '고택', '한복', '국악', '제례', '농악',
        '향교', '서원', '왕릉', '궁궐', '성곽', '읍성', '사찰', '탈춤', '줄다리기', '씨름']},
    {'pk': 5, 'name': '음악·공연', 'min_score': 3, 'keywords': [
        '음악', '콘서트', '뮤직', '재즈', '버스킹', '오케스트라', '가요', '밴드', '록페스티벌', '힙합',
        '클래식', '뮤지컬', '공연', 'K-POP', '케이팝']},
    {'pk': 6, 'name': '체험·가족', 'min_score': 3, 'keywords': [
        '어린이', '가족', '키즈', '아이들', '만들기', '놀이', '체험', '동물', '캐릭터', '물총']},
    {'pk': 7, 'name': '바다·물', 'min_score': 2, 'keywords': [
        '바다', '해변', '해수욕', '물놀이', '갯벌', '해양', '항구', '포구', '어촌', '요트', '서핑',
        '강변', '호수', '수상레저']},
    {'pk': 8, 'name': '겨울', 'min_score': 2, 'keywords': [
        '겨울', '눈꽃', '눈썰매', '얼음', '빙어', '송어', '썰매', '산천어', '스키', '설경', '빙판',
        '해맞이', '해넘이', '크리스마스', '성탄']},
]

TAG_NAMES = [rule['name'] for rule in TAG_RULES]

# 다른 단어 안에 키워드가 섞여 잘못 걸리는 경우 (태그 pk → 점수 계산 전에 지울 단어)
EXCLUDE_WORDS = {
    3: ['불꽃'],  # '불꽃' 의 '꽃' 이 #꽃·자연 으로 잡히지 않도록
}


def classify(title, overview):
    """축제명·소개글로 태그 pk 목록을 반환한다."""
    pks = []
    for rule in TAG_RULES:
        title_text, overview_text = title or '', overview or ''
        for word in EXCLUDE_WORDS.get(rule['pk'], []):
            title_text = title_text.replace(word, ' ')
            overview_text = overview_text.replace(word, ' ')
        score = 0
        for kw in rule['keywords']:
            if kw in title_text:
                score += 3
            score += overview_text.count(kw)
        if score >= rule['min_score']:
            pks.append(rule['pk'])
    return pks


def tag_fixture_rows():
    """Tag 모델 fixture 행 (축제 fixture 앞부분에 함께 저장)."""
    return [
        {'model': 'festivals.tag', 'pk': rule['pk'], 'fields': {'name': rule['name']}}
        for rule in TAG_RULES
    ]


def apply_tags(rows):
    """fixture 행 목록에 태그를 (다시) 매겨 [Tag 행 + Festival 행] 으로 반환한다."""
    festivals = [row for row in rows if row['model'] == 'festivals.festival']
    for row in festivals:
        fields = row['fields']
        fields['tags'] = classify(fields['title'], fields.get('overview'))
    return tag_fixture_rows() + sorted(festivals, key=lambda r: r['pk'])
