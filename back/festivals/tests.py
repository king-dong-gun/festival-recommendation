from datetime import date, timedelta

from django.test import SimpleTestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from accounts.models import User
from community.models import Post

from .models import REGIONS, Bookmark, Festival, Tag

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
        self.assertEqual(set(item), {'id', 'title', 'region', 'start_date', 'end_date', 'image_url', 'tags', 'is_bookmarked'})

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

    # ----------------------------------------------------------------- 지도
    def test_region_stats_all_regions_in_order(self):
        res = self.client.get('/api/regions/stats/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual([row['region'] for row in res.data], REGIONS)  # 축제 없는 지역도 0으로
        counts = {row['region']: row['count'] for row in res.data}
        self.assertEqual(counts['경기'], 2)
        self.assertEqual(counts['서울'], 1)
        self.assertEqual(counts['제주'], 0)
        self.assertEqual(sum(counts.values()), 6)

    def test_region_stats_filters(self):
        def counts(params):
            res = self.client.get('/api/regions/stats/', params)
            return {row['region']: row['count'] for row in res.data if row['count']}

        self.assertEqual(counts({'status': 'ongoing'}), {'서울': 1})
        self.assertEqual(counts({'month': '2025-10'}), {'경기': 2})
        # 태그 두 개를 다 가진 축제도 한 번만 센다
        self.assertEqual(counts({'tag': ['야경', '먹거리']}), {'서울': 1, '부산': 1, '강원': 1})
        # region 필터는 무시 (지도는 항상 전국)
        self.assertEqual(sum(counts({'region': '서울'}).values()), 6)
        self.assertEqual(self.client.get('/api/regions/stats/', {'status': 'soon'}).status_code,
                         status.HTTP_400_BAD_REQUEST)

    def test_map_markers(self):
        Festival.objects.create(content_id='99', title='좌표 없는 축제', region='서울',
                                start_date=date(2025, 1, 1), end_date=date(2025, 1, 2))
        res = self.client.get(f'{LIST_URL}map/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIsInstance(res.data, list)  # 페이지 없이 전부
        self.assertEqual(len(res.data), 6)  # 좌표 없는 축제는 제외
        marker = next(m for m in res.data if m['id'] == self.ongoing.pk)
        self.assertEqual(set(marker), {'id', 'title', 'region', 'start_date', 'end_date', 'lat', 'lng', 'status'})
        self.assertEqual((marker['lat'], marker['lng']), (37.5, 127.0))
        statuses = {m['id']: m['status'] for m in res.data}
        self.assertEqual(statuses[self.ongoing.pk], 'ongoing')
        self.assertEqual(statuses[self.upcoming.pk], 'upcoming')
        self.assertEqual(statuses[self.ended.pk], 'ended')

    def test_map_markers_use_list_filters(self):
        res = self.client.get(f'{LIST_URL}map/', {'region': '경기', 'month': '2025-10'})
        self.assertEqual({m['title'] for m in res.data}, {'가을 달빛 축제', '시월 국화 축제'})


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


class RecommendationAPITest(APITestCase):
    URL = '/api/recommendations/'

    @classmethod
    def setUpTestData(cls):
        from accounts.models import User

        cls.today = today = timezone.localdate()
        cls.night = Tag.objects.create(name='야경')
        cls.food = Tag.objects.create(name='먹거리')
        cls.flower = Tag.objects.create(name='꽃·자연')

        def make(cid, title, region, start, end, tags=()):
            festival = Festival.objects.create(
                content_id=cid, title=title, region=region, start_date=start, end_date=end)
            festival.tags.set(tags)
            return festival

        d = timedelta
        # 진행 중·예정
        cls.seoul_night = make('1', '서울 빛 축제', '서울', today - d(days=1), today + d(days=5), [cls.night])
        cls.seoul_food_far = make('2', '서울 맛 축제', '서울', today + d(days=40), today + d(days=42), [cls.food])
        cls.busan_night_soon = make('3', '부산 불빛 축제', '부산', today + d(days=3), today + d(days=4), [cls.night])
        cls.jeju_flower = make('4', '제주 유채 축제', '제주', today + d(days=20), today + d(days=25), [cls.flower])
        cls.daegu_long = make('5', '대구 상설 공연', '대구', today - d(days=100), today + d(days=100))
        # 지난해 같은 달에 열린 축제 ('매년 이맘때' 보충용)
        last_year = date(today.year - 1, today.month, 10)
        cls.sejong_last_year = make('6', '2025 세종 겨울 축제', '세종', last_year, last_year + d(days=2), [cls.flower])
        # 같은 축제의 다른 해 개최분 (중복 제거 확인용)
        cls.sejong_older = make('7', '2024 세종 겨울 축제', '세종',
                                date(today.year - 2, today.month, 10), date(today.year - 2, today.month, 12))

        cls.user = User.objects.create_user(
            username='rec01', password='festival!2026', email='rec01@example.com',
            name='추천', nickname='추천러', preferred_regions=['서울'])
        cls.user.preferred_tags.set([cls.night])

    def titles(self, res):
        return [item['title'] for item in res.data['results']]

    def test_anonymous_uses_date_only(self):
        res = self.client.get(self.URL)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertFalse(res.data['personalized'])
        titles = self.titles(res)
        scores = {item['title']: item['score'] for item in res.data['results']}
        # 진행 중·7일 내 시작(+2)이 먼저
        self.assertEqual(titles[:2], ['서울 빛 축제', '부산 불빛 축제'])
        # 진행 중이지만 60일 넘는 상설 행사는 감점(+2 -1)되어 진행 중인 일반 축제보다 뒤
        self.assertEqual(scores['대구 상설 공연'], 1)
        self.assertLess(titles.index('서울 빛 축제'), titles.index('대구 상설 공연'))
        self.assertEqual(scores['서울 맛 축제'], 0)  # 40일 뒤 시작은 날짜 점수 없음
        # 진행·예정 축제 5건 뒤에 '이맘때' 축제가 보충됨 (다른 해 같은 축제는 1건만)
        sources = [item['source'] for item in res.data['results']]
        self.assertEqual(sources, ['upcoming'] * 5 + ['seasonal'])
        self.assertEqual(titles[4], '서울 맛 축제')

    def test_personalized_ranks_preference_matches_first(self):
        self.client.force_authenticate(self.user)
        res = self.client.get(self.URL)
        self.assertTrue(res.data['personalized'])
        first = res.data['results'][0]
        self.assertEqual(first['title'], '서울 빛 축제')  # 지역 + 테마 + 진행 중
        self.assertEqual(first['score'], 3 + 2 + 2)
        self.assertEqual(first['reasons'], ['서울', '#야경', '진행 중'])
        self.assertEqual(first['source'], 'upcoming')
        titles = self.titles(res)
        # 선호와 맞는 축제(서울 맛 축제: 지역, 부산 불빛 축제: 테마)가 맞지 않는 축제보다 앞
        for matched in ('서울 맛 축제', '부산 불빛 축제'):
            self.assertLess(titles.index(matched), titles.index('제주 유채 축제'))

    def test_seasonal_fill_and_dedup(self):
        self.user.preferred_regions = ['세종']
        self.user.save()
        self.user.preferred_tags.clear()
        self.client.force_authenticate(self.user)
        res = self.client.get(self.URL)
        results = res.data['results']
        # 세종에는 진행·예정 축제가 없으므로 '이맘때' 축제가 맨 앞에 보충됨
        self.assertEqual(results[0]['title'], '2025 세종 겨울 축제')
        self.assertEqual(results[0]['source'], 'seasonal')
        self.assertIn(f'{self.today.year - 1}년 {self.today.month}월 개최', results[0]['reasons'])
        # 같은 축제의 2024년 개최분은 중복으로 빠짐
        self.assertNotIn('2024 세종 겨울 축제', self.titles(res))
        # 그다음은 선호와 무관한 가까운 축제로 채움
        self.assertEqual(results[1]['source'], 'upcoming')

    def test_user_without_preferences_is_not_personalized(self):
        self.user.preferred_regions = []
        self.user.save()
        self.user.preferred_tags.clear()
        self.client.force_authenticate(self.user)
        self.assertFalse(self.client.get(self.URL).data['personalized'])

    def test_limit(self):
        self.assertEqual(len(self.client.get(self.URL, {'limit': 2}).data['results']), 2)
        for bad in ('0', '51', 'abc'):
            res = self.client.get(self.URL, {'limit': bad})
            self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST, bad)
            self.assertIn('limit', res.data)

    def test_read_only(self):
        self.assertEqual(self.client.post(self.URL, {}).status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

    # ---------------------------------------------------------------- 비슷한 축제
    def test_similar_matches_region_or_tag_and_excludes_self(self):
        res = self.client.get(f'/api/festivals/{self.seoul_night.pk}/similar/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        titles = [item['title'] for item in res.data]
        self.assertNotIn('서울 빛 축제', titles)
        self.assertEqual(set(titles), {'서울 맛 축제', '부산 불빛 축제'})  # 같은 지역 / 같은 테마
        self.assertNotIn('제주 유채 축제', titles)  # 겹치는 것이 없으면 제외

    def test_similar_excludes_other_years_of_same_festival(self):
        res = self.client.get(f'/api/festivals/{self.sejong_last_year.pk}/similar/')
        self.assertNotIn('2024 세종 겨울 축제', [item['title'] for item in res.data])

    def test_similar_not_found(self):
        res = self.client.get('/api/festivals/99999/similar/')
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)


class BookmarkAPITest(APITestCase):
    """찜: 토글, 목록·상세·추천의 is_bookmarked, 내가 찜한 축제, 마이페이지 개수"""

    @classmethod
    def setUpTestData(cls):
        today = timezone.localdate()
        cls.f1 = Festival.objects.create(content_id='b1', title='빛초롱축제', region='서울',
                                         start_date=today, end_date=today + timedelta(days=10))
        cls.f2 = Festival.objects.create(content_id='b2', title='해맞이축제', region='서울',
                                         start_date=today + timedelta(days=5), end_date=today + timedelta(days=6))
        cls.f3 = Festival.objects.create(content_id='b3', title='지난축제', region='부산',
                                         start_date=today - timedelta(days=30), end_date=today - timedelta(days=20))
        cls.user = User.objects.create_user(username='saver01', password='pw!2026festa',
                                            email='s@example.com', name='찜러', nickname='찜러')
        cls.other = User.objects.create_user(username='saver02', password='pw!2026festa',
                                             email='t@example.com', name='다른', nickname='다른')

    def login(self, user=None):
        token, _ = Token.objects.get_or_create(user=user or self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')

    def toggle(self, festival):
        return self.client.post(f'/api/festivals/{festival.id}/bookmark/')

    def test_toggle(self):
        self.login()
        res = self.toggle(self.f1)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data, {'bookmarked': True, 'bookmark_count': 1})

        self.login(self.other)
        self.assertEqual(self.toggle(self.f1).data, {'bookmarked': True, 'bookmark_count': 2})

        self.login()
        self.assertEqual(self.toggle(self.f1).data, {'bookmarked': False, 'bookmark_count': 1})
        self.assertFalse(Bookmark.objects.filter(user=self.user).exists())

    def test_toggle_requires_login_and_existing_festival(self):
        self.assertEqual(self.toggle(self.f1).status_code, status.HTTP_401_UNAUTHORIZED)
        self.login()
        res = self.client.post('/api/festivals/99999/bookmark/')
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

    def test_is_bookmarked_in_list_detail_similar_and_recommendations(self):
        Bookmark.objects.create(user=self.user, festival=self.f1)
        Bookmark.objects.create(user=self.other, festival=self.f1)

        # 비로그인: 모두 false
        res = self.client.get('/api/festivals/')
        self.assertTrue(all(item['is_bookmarked'] is False for item in res.data['results']))

        self.login()
        res = self.client.get('/api/festivals/')
        marks = {item['id']: item['is_bookmarked'] for item in res.data['results']}
        self.assertEqual(marks, {self.f1.id: True, self.f2.id: False, self.f3.id: False})

        res = self.client.get(f'/api/festivals/{self.f1.id}/')
        self.assertTrue(res.data['is_bookmarked'])
        self.assertEqual(res.data['bookmark_count'], 2)

        res = self.client.get(f'/api/festivals/{self.f2.id}/similar/')  # 같은 서울 축제 f1 이 나온다
        marks = {item['id']: item['is_bookmarked'] for item in res.data}
        self.assertTrue(marks[self.f1.id])

        res = self.client.get('/api/recommendations/')
        marks = {item['id']: item['is_bookmarked'] for item in res.data['results']}
        self.assertTrue(marks[self.f1.id])

    def test_my_bookmarks_list(self):
        self.assertEqual(self.client.get('/api/festivals/?bookmarked=me').status_code,
                         status.HTTP_401_UNAUTHORIZED)
        self.login()
        self.toggle(self.f3)
        self.toggle(self.f1)
        Bookmark.objects.create(user=self.other, festival=self.f2)

        res = self.client.get('/api/festivals/?bookmarked=me')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual([f['id'] for f in res.data['results']], [self.f1.id, self.f3.id])  # 최근 찜한 순

        # 다른 필터와 함께 사용
        res = self.client.get('/api/festivals/?bookmarked=me&status=ended')
        self.assertEqual([f['id'] for f in res.data['results']], [self.f3.id])

        self.assertEqual(self.client.get('/api/festivals/?bookmarked=all').status_code,
                         status.HTTP_400_BAD_REQUEST)

        # 지도 마커도 같은 필터 사용 (내가 찜한 축제를 지도에서 보기)
        Festival.objects.filter(pk__in=[self.f1.pk, self.f3.pk]).update(map_x=127.0, map_y=37.5)
        res = self.client.get('/api/festivals/map/?bookmarked=me')
        self.assertEqual([m['id'] for m in res.data], [self.f1.id, self.f3.id])

    def test_me_counts(self):
        Bookmark.objects.create(user=self.user, festival=self.f1)
        Bookmark.objects.create(user=self.user, festival=self.f2)
        Post.objects.create(author=self.user, category=Post.REVIEW, festival=self.f1, title='후기', content='좋아요')
        Post.objects.create(author=self.user, category=Post.FREE, title='자유', content='글')

        self.login()
        res = self.client.get('/api/accounts/me/')
        self.assertEqual(res.data['bookmark_count'], 2)
        self.assertEqual(res.data['review_count'], 1)  # 자유글은 빼고 후기만

    def test_festival_delete_removes_bookmarks(self):
        Bookmark.objects.create(user=self.user, festival=self.f3)
        self.f3.delete()
        self.assertFalse(Bookmark.objects.exists())
