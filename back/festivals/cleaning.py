"""
TourAPI 응답 → 서비스 데이터 정리 규칙 (지역 판정, 이미지 주소).
collect_festivals(수집)와 refine_festivals(저장된 fixture 재정리)가 함께 사용한다.
"""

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
# 주소 첫 단어 접두어 → 시·도
ADDR_PREFIX_REGION = [
    ('서울', '서울'), ('부산', '부산'), ('대구', '대구'), ('인천', '인천'),
    ('광주', '광주'), ('대전', '대전'), ('울산', '울산'), ('세종', '세종'),
    ('경기', '경기'), ('강원', '강원'), ('충청북', '충북'), ('충북', '충북'),
    ('충청남', '충남'), ('충남', '충남'), ('전라북', '전북'), ('전북', '전북'),
    ('전라남', '전남'), ('전남', '전남'), ('경상북', '경북'), ('경북', '경북'),
    ('경상남', '경남'), ('경남', '경남'), ('제주', '제주'),
]


def region_from_address(address):
    """주소로 시·도를 판정한다. 판정할 수 없으면 None.

    광주·전남은 '전남광주통합특별시'로 통합 표기되므로 다음 단어로 나눈다.
      - 옛 광주광역시: 동구·서구·남구·북구·광산구 (자치구 → '구'로 끝남)
      - 옛 전라남도: 여수시·무안군 등 (전남에는 자치구가 없음)
    """
    words = (address or '').split()
    if not words:
        return None
    first = words[0]
    if first.startswith('전남광주'):
        return '광주' if len(words) > 1 and words[1].endswith('구') else '전남'
    for prefix, name in ADDR_PREFIX_REGION:
        if first.startswith(prefix):
            return name
    return None


def region_for_item(item):
    """TourAPI 목록 항목의 시·도. 주소를 우선하고(코드 오입력 대비), 없으면 지역 코드를 쓴다."""
    return (
        region_from_address(item.get('addr1'))
        or LDONG_REGION.get(str(item.get('lDongRegnCd') or '').strip())
        or AREA_REGION.get(str(item.get('areacode') or '').strip())
    )


def normalize_image_url(url):
    """http 이미지는 https 로 바꾼다 (https 페이지에서 차단되지 않도록)."""
    url = (url or '').strip()
    if not url:
        return None
    if url.startswith('http://'):
        url = 'https://' + url[len('http://'):]
    return url
