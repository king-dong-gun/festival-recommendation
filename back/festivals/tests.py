from datetime import date, timedelta

from django.test import SimpleTestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from .models import REGIONS, Festival, Tag

LIST_URL = '/api/festivals/'


def detail_url(pk):
    return f'/api/festivals/{pk}/'


class FestivalAPITest(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.night = Tag.objects.create(name='야경')
        cls.food = Tag.objects.create(name='먹거리')
        today = timezone.localdate()

        def make(cid, title, region, start, end, tags=(), **extra):
            festival = Festival.objects.create(
                content_id=cid, title=title, region=region, start_date=start, end_date=end,
                address=f'{region} 어딘가', map_x=127.0, map_y=37.5, overview=f'{title} 소개', **extra)
            festival.tags.set(tags)
            return festival

        # 진행 중 / 예정 / 종료
        cls.ongoing = make('1', '서울 빛초롱 축제', '서울', today - timedelta(days=3),
                           today + timedelta(days=3), [cls.night])
        cls.upcoming = make('2', '부산 어묵 축제', '부산', today + timedelta(days=10),
                            today + timedelta(days=12), [cls.food])
        cls.ended = make('3', '강릉 커피 축제', '강원', today - timedelta(days=30),
                         today - timedelta(days=28), [cls.food, cls.night])
        # 캘린더(월 겹침) 확인용: 9/28 ~ 10/3
        cls.cross_month = make('4', '가을 달빛 축제', '경기', date(2025, 9, 28), date(2025, 10, 3))
        cls.october = make('5', '시월 국화 축제', '경기', date(2025, 10, 10), date(2025, 10, 20))
        cls.november = make('6', '십일월 김장 축제', '전남', date(2025, 11, 1), date(2025, 11, 2))

    def titles(self, res):
        return {item['title'] for item in res.data['results']}

    # ------------------------------------------------------------------ 목록
    def test_list_paginated_light_response(self):
        res = self.client.get(LIST_URL)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['count'], 6)
        item = res.data['results'][0]
        self.assertEqual(set(item), {'id', 'title', 'region', 'start_date', 'end_date', 'image_url', 'tags'})

    def test_page_size(self):
        res = self.client.get(LIST_URL, {'page_size': 2})
        self.assertEqual(len(res.data['results']), 2)
        self.assertIsNotNone(res.data['next'])

    def test_keyword_searches_title_and_address(self):
        self.assertEqual(self.titles(self.client.get(LIST_URL, {'keyword': '어묵'})), {'부산 어묵 축제'})
        res = self.client.get(LIST_URL, {'keyword': '전남'})  # 주소로 검색
        self.assertEqual(self.titles(res), {'십일월 김장 축제'})

    def test_filter_region_multiple(self):
        res = self.client.get(LIST_URL, {'region': ['서울', '부산']})
        self.assertEqual(self.titles(res), {'서울 빛초롱 축제', '부산 어묵 축제'})

    def test_filter_tag_without_duplicates(self):
        res = self.client.get(LIST_URL, {'tag': ['야경', '먹거리']})
        # 강릉 커피 축제는 두 태그를 모두 가지지만 한 번만 나와야 한다
        self.assertEqual(res.data['count'], 3)
        self.assertEqual(self.titles(res), {'서울 빛초롱 축제', '부산 어묵 축제', '강릉 커피 축제'})

    def test_filter_month_includes_overlapping(self):
        res = self.client.get(LIST_URL, {'month': '2025-10'})
        self.assertEqual(self.titles(res), {'가을 달빛 축제', '시월 국화 축제'})

    def test_filter_month_invalid(self):
        for bad in ('2025-13', '202510', 'abc'):
            res = self.client.get(LIST_URL, {'month': bad})
            self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST, bad)
            self.assertIn('month', res.data)

    def test_filter_status(self):
        self.assertEqual(self.titles(self.client.get(LIST_URL, {'status': 'ongoing'})), {'서울 빛초롱 축제'})
        self.assertEqual(self.titles(self.client.get(LIST_URL, {'status': 'upcoming'})), {'부산 어묵 축제'})
        ended = self.client.get(LIST_URL, {'status': 'ended'})
        self.assertIn('강릉 커피 축제', self.titles(ended))
        self.assertNotIn('서울 빛초롱 축제', self.titles(ended))

    def test_filter_status_invalid(self):
        res = self.client.get(LIST_URL, {'status': 'soon'})
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_filters_combine(self):
        res = self.client.get(LIST_URL, {'region': '강원', 'tag': '야경', 'status': 'ended'})
        self.assertEqual(self.titles(res), {'강릉 커피 축제'})

    # ------------------------------------------------------------------ 상세
    def test_detail(self):
        res = self.client.get(detail_url(self.ended.pk))
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['title'], '강릉 커피 축제')
        self.assertEqual(res.data['map_x'], 127.0)
        self.assertEqual(res.data['overview'], '강릉 커피 축제 소개')
        self.assertEqual(sorted(res.data['tags']), ['먹거리', '야경'])

    def test_detail_not_found(self):
        res = self.client.get(detail_url(99999))
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(res.data['detail'], '축제를 찾을 수 없습니다.')

    # -------------------------------------------------------------- 조회 전용
    def test_read_only(self):
        self.assertEqual(self.client.post(LIST_URL, {}).status_code, status.HTTP_405_METHOD_NOT_ALLOWED)
        url = detail_url(self.ongoing.pk)
        self.assertEqual(self.client.put(url, {}).status_code, status.HTTP_405_METHOD_NOT_ALLOWED)
        self.assertEqual(self.client.delete(url).status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

    # ------------------------------------------------------------- 선택지 목록
    def test_tags(self):
        res = self.client.get('/api/tags/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data, [{'id': self.night.pk, 'name': '야경'},
                                    {'id': self.food.pk, 'name': '먹거리'}])

    def test_regions(self):
        res = self.client.get('/api/regions/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data, REGIONS)


class CleaningRuleTest(SimpleTestCase):
    def test_region_from_address(self):
        from .cleaning import region_from_address
        cases = {
            '전남광주통합특별시 동구 중앙로160번길 16-7': '광주',
            '전남광주통합특별시 광산구 어등대로 1': '광주',
            '전남광주통합특별시 여수시 오동도로 222': '전남',
            '전남광주통합특별시 무안군 무안읍': '전남',
            '경상북도 경주시 황남동 104-1': '경북',
            '서울특별시 중구 세종대로 110': '서울',
            '강원특별자치도 강릉시 창해로 14': '강원',
            '경기도 광주시 남한산성면': '경기',  # 경기도 광주시는 광주가 아님
            '': None,
            None: None,
        }
        for address, expected in cases.items():
            self.assertEqual(region_from_address(address), expected, address)

    def test_region_prefers_address_over_code(self):
        from .cleaning import region_for_item
        item = {'addr1': '경상북도 경주시 황남동', 'lDongRegnCd': '41'}  # 코드는 경기(오입력)
        self.assertEqual(region_for_item(item), '경북')
        self.assertEqual(region_for_item({'addr1': '', 'lDongRegnCd': '41'}), '경기')

    def test_normalize_image_url(self):
        from .cleaning import normalize_image_url
        self.assertEqual(normalize_image_url('http://tong.visitkorea.or.kr/a.png'),
                         'https://tong.visitkorea.or.kr/a.png')
        self.assertEqual(normalize_image_url('https://x/a.jpg'), 'https://x/a.jpg')
        self.assertIsNone(normalize_image_url(''))
