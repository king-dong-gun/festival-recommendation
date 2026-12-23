from datetime import timedelta
from unittest import mock

import requests
from django.core.cache import cache, caches
from django.test import SimpleTestCase, override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from accounts.models import User
from festivals.models import Bookmark, Festival, Tag

from . import llm, nearby, search
from . import plan as planner

URL = '/api/assistant/'


def condition(**values):
    """LLM 응답 흉내: 기본은 조건 없는 검색"""
    return {'intent': 'search', 'reset': True, 'regions': [], 'start': None, 'end': None, 'date_label': None,
            'tags': [], 'keyword': None, 'fee': None, 'sort': 'default', 'basis': None,
            'transit': False, 'plan': False, **values}


@override_settings(ODSAY_API_KEY='')  # 길찾기 API 는 ODsay 테스트에서만 켠다
class AssistantAPITest(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.night = Tag.objects.create(name='야경')
        cls.food = Tag.objects.create(name='먹거리')
        today = timezone.localdate()
        cls.today = today

        def make(cid, title, region, start, end, tags=(), **extra):
            festival = Festival.objects.create(content_id=cid, title=title, region=region,
                                               start_date=start, end_date=end, **extra)
            festival.tags.set(tags)
            return festival

        cls.busan_night = make('1', '부산 빛축제', '부산', today - timedelta(days=3), today + timedelta(days=10),
                               [cls.night], fee_type='free', address='부산광역시 해운대구 우동', play_time='17:00~23:00')
        cls.busan_food = make('2', '부산 먹거리 장터', '부산', today + timedelta(days=5), today + timedelta(days=7),
                              [cls.food], fee_type='partial')
        cls.seoul_night = make('3', '서울 빛초롱', '서울', today + timedelta(days=2), today + timedelta(days=20),
                               [cls.night], fee_type='unknown')
        cls.ended = make('4', '부산 지난 빛축제', '부산', today - timedelta(days=20), today - timedelta(days=1),
                         [cls.night], fee_type='free')
        cls.user = User.objects.create_user(username='fan', password='pw123456!', email='fan@example.com',
                                            nickname='팬')
        cls.token = Token.objects.create(user=cls.user)

    def setUp(self):
        cache.clear()  # 요청 횟수 제한 초기화
        # 설명 LLM 은 기본으로 빈 답 (기본 문장 사용). 설명을 확인하는 테스트는 따로 덮어쓴다.
        patcher = mock.patch('assistant.llm.describe', return_value={})
        self.describe = patcher.start()
        self.addCleanup(patcher.stop)

    def make_many(self, count):
        for i in range(count):
            Festival.objects.create(content_id=f'm{i}', title=f'대구 축제 {i}', region='대구',
                                    start_date=self.today, end_date=self.today + timedelta(days=3 + i))

    def ask(self, raw, message='축제 알려줘', filters=None, login=False, location=None):
        if login:
            self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.token.key}')
        body = {'message': message, 'filters': filters, 'location': location}
        with mock.patch('assistant.llm.extract', return_value=raw) as extract:
            response = self.client.post(URL, body, format='json')
        return response, extract

    def titles(self, response):
        return [f['title'] for f in response.data['festivals']]

    def test_search(self):
        response, extract = self.ask(condition(regions=['부산'], tags=['야경'], fee='free'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.titles(response), ['부산 빛축제'])  # 끝난 축제는 빠짐
        card = response.data['festivals'][0]
        for key in ('id', 'image_url', 'fee_type', 'address', 'play_time', 'map_x', 'map_y', 'reasons',
                    'is_bookmarked'):
            self.assertIn(key, card)
        self.assertEqual(card['reasons'], [])  # 진행 중은 상태 배지로 보여 준다
        self.assertEqual(response.data['chips'], ['부산', '무료', '#야경'])
        self.assertIn('부산, 무료, #야경 조건으로 축제 1개', response.data['reply'])
        self.assertEqual(response.data['filters']['regions'], ['부산'])
        self.assertEqual(response.data['filters']['shown'], [self.busan_night.pk])  # "거기", "2번"용
        # LLM 에는 문장·직전 조건·지역·테마 이름만 보낸다 (축제·회원 정보 없음)
        message, previous, regions, tags, today = extract.call_args.args
        self.assertEqual(message, '축제 알려줘')
        self.assertEqual(previous['regions'], [])
        self.assertEqual(set(tags), {'야경', '먹거리'})

    def test_previous_filters_go_to_llm(self):
        previous = {'regions': ['부산', '없는곳'], 'tags': ['야경'], 'sort': 'weird'}
        _, extract = self.ask(condition(), filters=previous)
        sent = extract.call_args.args[1]
        self.assertEqual(sent['regions'], ['부산'])  # 직전 조건도 허용된 값만
        self.assertEqual(sent['sort'], 'default')

    def test_shown_ids_not_sent_to_llm(self):
        _, extract = self.ask(condition(), filters={'shown': [self.busan_night.pk]})
        self.assertNotIn('shown', extract.call_args.args[1])

    def test_invalid_values_from_llm_are_dropped(self):
        response, _ = self.ask(condition(regions=['부산', '화성'], tags=['야경', '없는테마'], start='12월',
                                         sort='random', basis='hack'))
        filters = response.data['filters']
        self.assertEqual(filters['regions'], ['부산'])
        self.assertEqual(filters['tags'], ['야경'])
        self.assertIsNone(filters['start'])
        self.assertEqual(filters['sort'], 'default')
        self.assertIsNone(filters['basis'])

    def test_free_includes_partial_with_note(self):
        response, _ = self.ask(condition(regions=['부산'], fee='free'))
        self.assertEqual(self.titles(response), ['부산 빛축제', '부산 먹거리 장터'])
        self.assertIn(search.NOTE_PARTIAL, response.data['notes'])

    def test_paid_only(self):
        # 유료를 물으면 무료·일부 유료·정보 없음 축제는 빠진다
        Festival.objects.filter(pk=self.seoul_night.pk).update(fee_type='paid')
        response, _ = self.ask(condition(fee='paid'))
        self.assertEqual(self.titles(response), ['서울 빛초롱'])
        self.assertEqual(response.data['chips'], ['유료'])
        self.assertEqual(response.data['filters']['fee'], 'paid')
        self.assertNotIn(search.NOTE_PARTIAL, response.data['notes'])

    def test_partial_only(self):
        # 일부 유료를 물으면 일부 유료만 (무료·유료 제외)
        Festival.objects.filter(pk=self.seoul_night.pk).update(fee_type='paid')
        response, _ = self.ask(condition(fee='partial'))
        self.assertEqual(self.titles(response), ['부산 먹거리 장터'])
        self.assertEqual(response.data['chips'], ['일부 유료'])
        self.assertIn(search.NOTE_PARTIAL, response.data['notes'])

    def test_paid_relaxed_when_none(self):
        response, _ = self.ask(condition(fee='paid', regions=['부산']))
        self.assertIn('유료 조건을 빼고', response.data['reply'])

    def test_old_free_filter(self):
        # 예전 응답의 filters(free: true)를 보내도 무료 조건으로 읽는다
        _, extract = self.ask(condition(), filters={'free': True})
        self.assertEqual(extract.call_args.args[1]['fee'], 'free')

    def test_unknown_fee_note(self):
        response, _ = self.ask(condition(regions=['서울']))
        self.assertIn(search.NOTE_UNKNOWN, response.data['notes'])

    def test_date_range(self):
        day = self.today + timedelta(days=6)
        response, _ = self.ask(condition(start=day.isoformat(), end=day.isoformat(), date_label='이번 주말'))
        self.assertEqual(self.titles(response), ['부산 빛축제', '서울 빛초롱', '부산 먹거리 장터'])
        self.assertIn('이번 주말', response.data['chips'])

    def test_relax_conditions(self):
        response, _ = self.ask(condition(regions=['서울'], tags=['먹거리']))
        self.assertEqual(self.titles(response), ['서울 빛초롱'])
        self.assertIn('#먹거리 조건을 빼고', response.data['reply'])
        self.assertEqual(response.data['filters']['tags'], ['먹거리'])  # 요청한 조건은 그대로 돌려준다

    def test_last_year(self):
        start = self.ended.start_date.replace(year=self.ended.start_date.year + 1)
        response, _ = self.ask(condition(start=start.isoformat(), end=start.isoformat(), regions=['부산'],
                                         tags=['야경']))
        self.assertEqual(self.titles(response), ['부산 지난 빛축제'])
        self.assertIn(search.NOTE_LAST_YEAR, response.data['notes'])

    def test_not_found(self):
        # 지역·키워드를 빼도 그 날짜(와 작년 같은 날짜)에 축제가 없으면 빈 결과
        response, _ = self.ask(condition(regions=['제주'], keyword='없는축제', start='2001-01-01', end='2001-01-02'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['festivals'], [])
        self.assertIn('찾지 못했어요', response.data['reply'])

    def test_sort_soon(self):
        response, _ = self.ask(condition(sort='soon', regions=['부산', '서울']))
        # 곧 시작하는 순 (서울 2일 후 → 부산 먹거리 5일 후), 이미 시작한 축제는 뒤
        self.assertEqual(self.titles(response), ['서울 빛초롱', '부산 먹거리 장터', '부산 빛축제'])
        self.assertIn('부산, 서울 축제를 시작일 순으로 3개 찾았어요', response.data['reply'])

    def test_sort_popular(self):
        Bookmark.objects.create(user=self.user, festival=self.seoul_night)
        response, _ = self.ask(condition(sort='popular'))
        self.assertEqual(self.titles(response)[0], '서울 빛초롱')
        self.assertEqual(response.data['festivals'][0]['reasons'][0], '찜 1개')
        self.assertIn('찜 많은 순으로 축제', response.data['reply'])

    def test_distance_needs_location(self):
        response, _ = self.ask(condition(sort='distance'))
        self.assertTrue(response.data['need_location'])
        self.assertEqual(response.data['reply'], search.NEED_LOCATION)
        self.assertEqual(response.data['filters']['sort'], 'distance')

    def test_distance(self):
        # 부산역 근처에서 물으면 부산 축제가 먼저, 좌표 없는 축제는 빠진다
        Festival.objects.filter(pk=self.busan_food.pk).update(map_y=35.115, map_x=129.041)
        Festival.objects.filter(pk=self.seoul_night.pk).update(map_y=37.570, map_x=126.977)
        response, extract = self.ask(condition(sort='distance'), location={'lat': 35.1152, 'lng': 129.0422})
        self.assertEqual(self.titles(response), ['부산 먹거리 장터', '서울 빛초롱'])
        self.assertEqual(response.data['festivals'][0]['reasons'][0], '0.1km')
        self.assertTrue(response.data['festivals'][1]['reasons'][0].endswith('km'))
        self.assertIn('가까운 순으로 축제 2개', response.data['reply'])
        self.assertIn(search.NOTE_DISTANCE, response.data['notes'])
        self.assertNotIn('need_location', response.data)
        # 위치는 LLM 에 보내지 않는다
        self.assertNotIn('35.1152', str(extract.call_args))
        self.assertNotIn('location', response.data['filters'])

    def test_reuse_skips_llm_and_throttle(self):
        Festival.objects.filter(pk=self.busan_food.pk).update(map_y=35.115, map_x=129.041)
        body = {'message': '가까운 축제', 'filters': {'sort': 'distance', 'regions': ['부산']},
                'location': {'lat': 35.1152, 'lng': 129.0422}, 'reuse': True}
        with mock.patch('assistant.llm.extract') as extract:
            for _ in range(7):  # 비로그인 분당 5번 제한에 걸리지 않는다
                response = self.client.post(URL, body, format='json')
                self.assertEqual(response.status_code, status.HTTP_200_OK)
        extract.assert_not_called()
        self.assertEqual(self.titles(response), ['부산 먹거리 장터'])

    def test_bad_location(self):
        response = self.client.post(URL, {'message': '축제', 'location': {'lat': 200, 'lng': 0}}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_greeting_and_unsupported(self):
        response, _ = self.ask(condition(intent='greeting'), filters={'regions': ['부산']})
        self.assertEqual(response.data['reply'], search.GREETING)
        self.assertEqual(response.data['filters']['regions'], ['부산'])  # 직전 조건 유지
        response, _ = self.ask(condition(intent='unsupported'))
        self.assertEqual(response.data['reply'], search.UNSUPPORTED)
        self.assertEqual(response.data['festivals'], [])

    def test_plan_has_no_note(self):
        response, _ = self.ask(condition(plan=True))  # 지원하지 않는다는 안내는 붙이지 않는다
        self.assertFalse([n for n in response.data['notes'] if '일정' in n])

    def test_basis_needs_login(self):
        response, _ = self.ask(condition(basis='bookmarks'))
        self.assertEqual(response.data['festivals'], [])
        self.assertIn('로그인하면', response.data['reply'])

    def test_basis_bookmarks(self):
        Bookmark.objects.create(user=self.user, festival=self.busan_night)
        response, _ = self.ask(condition(basis='bookmarks'), login=True)
        titles = self.titles(response)
        self.assertNotIn('부산 빛축제', titles)  # 이미 찜한 축제는 뺀다
        self.assertEqual(set(titles), {'부산 먹거리 장터', '서울 빛초롱'})  # 같은 지역 또는 같은 테마
        self.assertNotIn('부산 지난 빛축제', titles)
        self.assertIn('찜한 축제와 비슷한', response.data['reply'])
        self.assertNotIn('내 찜·후기와 비슷해요', response.data['festivals'][0]['reasons'])

    def test_basis_empty_falls_back_to_popular(self):
        response, _ = self.ask(condition(basis='bookmarks'), login=True)
        self.assertTrue(response.data['festivals'])
        self.assertIn('찜 많은 축제를 보여 드려요', response.data['notes'][0])

    def test_validation(self):
        for body in ({}, {'message': '  '}, {'message': '가' * 201}, {'message': '축제', 'filters': [1]}):
            response = self.client.post(URL, body, format='json')
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST, body)

    def test_default_count_is_three(self):
        self.make_many(5)
        response, _ = self.ask(condition(regions=['대구']))
        self.assertEqual(len(response.data['festivals']), search.DEFAULT_COUNT)
        self.assertIsNone(response.data['filters']['count'])

    def test_count_from_question(self):
        self.make_many(8)
        response, _ = self.ask(condition(regions=['대구'], count=5))
        self.assertEqual(len(response.data['festivals']), 5)
        self.assertEqual(response.data['filters']['count'], 5)  # 이어서 물어도 개수 유지
        response, _ = self.ask(condition(regions=['대구'], count=10))
        self.assertEqual(len(response.data['festivals']), search.MAX_COUNT)
        self.assertIn(search.NOTE_MAX_COUNT, response.data['notes'])

    def test_fewer_than_count(self):
        response, _ = self.ask(condition(regions=['부산'], count=5))
        self.assertEqual(len(response.data['festivals']), 2)
        self.assertIn('조건에 맞는 축제가 2개뿐이에요.', response.data['notes'])

    def test_describe_lines(self):
        Festival.objects.filter(pk=self.busan_night.pk).update(overview='부산 바다를 빛으로 수놓는 축제입니다. 둘째 문장.')
        self.describe.return_value = {
            self.busan_night.pk: {'summary': '바다 위 조명을 걷는 축제예요.', 'reason': '부산 야경을 찾으셔서 골랐어요.'},
            999: {'summary': '없는 축제'},
        }
        response, _ = self.ask(condition(regions=['부산'], tags=['야경']), message='부산 야경 축제', login=True)
        card = response.data['festivals'][0]
        self.assertEqual(card['summary'], '바다 위 조명을 걷는 축제예요.')
        self.assertEqual(card['reason'], '부산 야경을 찾으셔서 골랐어요.')
        message, festivals = self.describe.call_args.args
        self.assertEqual(message, '부산 야경 축제')
        sent = festivals[0]
        self.assertEqual(sent['id'], self.busan_night.pk)
        self.assertIn('빛으로 수놓는', sent['overview'])
        self.assertIn('부산', sent['matched'])
        for private in ('fan', '팬', 'fan@example.com'):  # 회원 정보는 보내지 않는다
            self.assertNotIn(private, str(festivals))

    def test_describe_fallback(self):
        Festival.objects.filter(pk=self.busan_night.pk).update(overview='부산 바다를 빛으로 수놓는 축제입니다. 둘째 문장.')
        self.describe.side_effect = llm.LLMError('timeout')
        with self.assertLogs('assistant.views', 'WARNING'):
            response, _ = self.ask(condition(regions=['부산'], tags=['야경']))
        self.assertEqual(response.status_code, status.HTTP_200_OK)  # 설명만 실패하면 503 이 아니다
        card = response.data['festivals'][0]
        self.assertEqual(card['summary'], '부산 바다를 빛으로 수놓는 축제입니다.')
        self.assertEqual(card['reason'], '부산, #야경 조건에 맞아요.')
        food = self.ask(condition(regions=['부산'], tags=['먹거리']))[0].data['festivals'][0]
        self.assertEqual(food['summary'], '부산에서 열리는 축제예요.')  # 소개가 없으면 장소로

    def test_no_describe_without_results(self):
        self.ask(condition(regions=['제주'], start='2020-01-01', end='2020-01-02'))
        self.describe.assert_not_called()

    # ---------- 주변 정보 ----------
    PLACES = [{'name': '바다식당', 'info': '한식', 'distance': '120m', 'address': '부산 해운대구',
               'url': 'https://place.map.kakao.com/1'}]

    def with_coords(self):
        Festival.objects.filter(pk=self.busan_night.pk).update(map_y=35.158, map_x=129.160)

    @override_settings(KAKAO_REST_KEY='kakao-key')
    def test_nearby_food(self):
        self.with_coords()
        with mock.patch('assistant.nearby.places', return_value=self.PLACES) as places:
            response, _ = self.ask(condition(nearby='food', festival='부산 빛축제'), message='부산 빛축제 근처 밥집')
        self.assertEqual(self.titles(response), ['부산 빛축제'])
        self.assertEqual(places.call_args.args, ('food', 35.158, 129.160))
        section = response.data['sections'][0]
        self.assertEqual(section['title'], '주변 음식점 (축제장 1km 안, 가까운 순)')
        self.assertEqual(section['items'], self.PLACES)
        self.assertEqual(response.data['reply'], '부산 빛축제 주변 음식점이에요.')
        self.assertEqual(response.data['notes'], [search.NOTE_PLACES])
        self.assertEqual(response.data['suggestions'], ['가는 방법', '주변 카페', '주변 숙소'])
        self.assertEqual(response.data['filters']['shown'], [self.busan_night.pk])
        self.assertEqual(response.data['festivals'][0]['summary'], '')  # 카드만
        self.describe.assert_not_called()  # 설명 LLM 은 부르지 않는다

    @override_settings(KAKAO_REST_KEY='kakao-key')
    def test_nearby_uses_previous_list(self):
        self.with_coords()
        shown = {'shown': [self.seoul_night.pk, self.busan_night.pk]}
        with mock.patch('assistant.nearby.places', return_value=[]):
            response, _ = self.ask(condition(nearby='stay', pick=2), filters=shown)  # "두 번째 축제 근처 숙소"
            self.assertEqual(self.titles(response), ['부산 빛축제'])
            self.assertEqual(response.data['sections'][0]['empty'], '축제장 3km 안에서 찾지 못했어요.')
            response, _ = self.ask(condition(nearby='cafe'), filters=shown)  # "거기 카페" → 첫 축제
        self.assertEqual(self.titles(response), ['서울 빛초롱'])
        self.assertEqual(response.data['reply'], search.NO_COORDS)  # 좌표 없는 축제

    def test_nearby_needs_festival(self):
        response, _ = self.ask(condition(nearby='food'))
        self.assertEqual(response.data['reply'], search.ASK_FESTIVAL)
        self.assertEqual(response.data['festivals'], [])

    def test_nearby_without_kakao_key(self):
        self.with_coords()
        with override_settings(KAKAO_REST_KEY=''):
            response, _ = self.ask(condition(nearby='food', festival='빛축제'))
        self.assertEqual(response.data['notes'],
                         [search.KAKAO_PROBLEMS[nearby.KEY_MISSING], search.NOTE_PLACES])
        self.assertEqual(response.data['sections'][0]['items'], [])

    @override_settings(KAKAO_REST_KEY='kakao-key')
    def test_nearby_kakao_problems(self):
        """카카오 호출 실패는 원인별 안내: 오류 응답 / 네트워크(시간 초과·연결 실패)."""
        self.with_coords()
        broken = mock.Mock(status_code=500)
        broken.raise_for_status.side_effect = requests.HTTPError('500')
        for error, reason in ((None, nearby.FAILED), (requests.Timeout('slow'), nearby.NETWORK),
                              (requests.ConnectionError('down'), nearby.NETWORK)):
            caches['nearby'].clear()
            patch = (mock.patch('assistant.nearby.requests.get', return_value=broken) if error is None
                     else mock.patch('assistant.nearby.requests.get', side_effect=error))
            with patch, self.assertLogs('assistant.nearby', 'WARNING'):
                response, _ = self.ask(condition(nearby='cafe', festival='빛축제'))
            self.assertEqual(response.data['notes'][0], search.KAKAO_PROBLEMS[reason])

    @override_settings(KAKAO_REST_KEY='kakao-key', ODSAY_API_KEY='odsay-key')
    def test_transit_odsay_problems(self):
        """길찾기(ODsay) 실패는 지하철·버스로 대신 안내한다는 문구 (카카오는 정상)."""
        self.with_coords()
        origin = {'name': '서면역', 'lat': 35.157, 'lng': 129.059}
        for error, reason in ((requests.Timeout('slow'), nearby.NETWORK), (requests.HTTPError('401'), nearby.FAILED)):
            caches['nearby'].clear()
            with mock.patch('assistant.nearby.places', return_value=[]), \
                    mock.patch('assistant.nearby.geocode', return_value=origin), \
                    mock.patch('assistant.nearby._get', side_effect=error), \
                    self.assertLogs('assistant.nearby', 'WARNING'):
                response, _ = self.ask(condition(nearby='transit', festival='부산 빛축제', origin='서면역'))
            self.assertEqual(response.data['notes'], [search.ODSAY_PROBLEMS[reason], search.NOTE_SUBWAY_ONLY])

    @override_settings(KAKAO_REST_KEY='kakao-key')
    def test_transit_with_origin(self):
        self.with_coords()
        Festival.objects.filter(pk=self.busan_night.pk).update(region='대구')  # 버스 정보가 있는 지역
        origin = {'name': '부산역', 'lat': 35.115, 'lng': 129.041}
        stops = [{'name': '해운대해수욕장', 'city': 21, 'node': 'A'}, {'name': '해운대해수욕장', 'city': 21, 'node': 'B'}]
        bus = {'no': '1003', 'type': '급행버스', 'board': '부산역', 'alight': '해운대해수욕장'}
        with mock.patch('assistant.nearby.places', return_value=self.PLACES),                 mock.patch('assistant.nearby.stops', return_value=stops),                 mock.patch('assistant.nearby.geocode', return_value=origin) as geocode,                 mock.patch('assistant.nearby.direct_buses', return_value=[bus]) as buses:
            response, _ = self.ask(condition(nearby='transit', festival='부산 빛축제', origin='부산역'))
        self.assertEqual(geocode.call_args.args, ('부산역', (35.158, 129.160)))  # 축제 근처에서 먼저 찾는다
        self.assertEqual(buses.call_args.kwargs['ends'], stops)  # 축제 근처 정류장은 한 번만 찾는다
        titles = [s['title'] for s in response.data['sections']]
        self.assertEqual(titles, ['부산역에서 한 번에 가는 버스', '가까운 지하철역', '가까운 버스 정류장', '가까운 주차장'])
        first = response.data['sections'][0]['items'][0]
        self.assertEqual(first['name'], '1003번')
        self.assertEqual(first['detail'], '부산역 정류장에서 타서 해운대해수욕장 정류장에서 내려요.')
        self.assertEqual(response.data['sections'][2]['items'], [{'name': '해운대해수욕장', 'info': '버스 정류장'}])
        link = response.data['sections'][-1]['link']
        self.assertIn('/link/from/', link['url'])
        self.assertEqual(link['label'], '카카오맵 길찾기 (부산역 출발)')
        self.assertEqual(response.data['reply'], '부산역에서 부산 빛축제 가는 방법이에요.')

    @override_settings(KAKAO_REST_KEY='kakao-key')
    def test_transit_subway_only_regions(self):
        """서울·부산·인천은 버스(TAGO)를 조회하지 않고 같은 노선 지하철로 안내한다."""
        self.with_coords()  # 부산 빛축제
        near_festival = [{'name': '해운대역', 'info': '부산2호선', 'distance': '548m'},
                         {'name': '중동역', 'info': '부산2호선', 'distance': '1.1km'}]
        near_origin = [{'name': '서면역', 'info': '부산1호선', 'distance': '17m'},
                       {'name': '서면역', 'info': '부산2호선', 'distance': '83m'}]

        def places(kind, lat, lng):
            if kind != 'subway':
                return []
            return near_festival if lat == 35.158 else near_origin

        origin = {'name': '서면역 부산1호선', 'lat': 35.157, 'lng': 129.059}
        with mock.patch('assistant.nearby.places', side_effect=places), \
                mock.patch('assistant.nearby.geocode', return_value=origin), \
                mock.patch('assistant.nearby.stops') as stops, \
                mock.patch('assistant.nearby.direct_buses') as buses:
            response, _ = self.ask(condition(nearby='transit', festival='부산 빛축제', origin='서면역'))
        stops.assert_not_called()
        buses.assert_not_called()
        self.assertEqual(response.data['notes'][0], search.ODSAY_PROBLEMS[nearby.KEY_MISSING])  # 이 테스트는 ODsay 키 없음
        sections = response.data['sections']
        self.assertEqual([s['title'] for s in sections],
                         ['서면역 부산1호선에서 지하철로 한 번에', '가까운 지하철역', '가까운 주차장'])
        self.assertEqual(sections[0]['items'], [{
            'name': '부산2호선', 'info': '지하철',
            'detail': '서면역에서 타서 해운대역에서 내려요. 내려서 축제장까지 548m.'}])
        self.assertEqual(response.data['notes'][1:], [search.NOTE_SUBWAY_ONLY])

    @override_settings(KAKAO_REST_KEY='kakao-key', ODSAY_API_KEY='odsay-key')
    def test_transit_odsay(self):
        self.with_coords()
        origin = {'name': '부산역', 'lat': 35.115, 'lng': 129.041}
        paths = {'kind': 'city', 'end': None, 'items': [
            {'name': '1003번', 'info': '41분 · 2,100원', 'detail': '부산역 → 해운대해수욕장 (37분) · 걷기 4분'}]}
        with mock.patch('assistant.nearby.places', return_value=[]), \
                mock.patch('assistant.nearby.geocode', return_value=origin), \
                mock.patch('assistant.nearby.transit_paths', return_value=paths), \
                mock.patch('assistant.nearby.stops') as stops, \
                mock.patch('assistant.nearby.subway_routes') as subway:
            response, _ = self.ask(condition(nearby='transit', festival='부산 빛축제', origin='부산역'))
        stops.assert_not_called()  # ODsay 가 있으면 TAGO·지하철 노선 비교는 하지 않는다
        subway.assert_not_called()
        section = response.data['sections'][0]
        self.assertEqual(section['title'], '부산역에서 가는 방법 (빠른 순)')
        self.assertEqual(section['items'], paths['items'])
        self.assertEqual(response.data['notes'], [search.NOTE_ODSAY])

    @override_settings(KAKAO_REST_KEY='kakao-key', ODSAY_API_KEY='odsay-key')
    def test_transit_odsay_intercity_and_fallback(self):
        self.with_coords()
        origin = {'name': '서울역', 'lat': 37.55, 'lng': 126.97}
        station = {'name': '부산역', 'lat': 35.115, 'lng': 129.042}
        paths = {'kind': 'intercity', 'end': station,
                 'items': [{'name': '열차', 'info': '138분 · 54,400원', 'detail': '서울역 → 부산역'}]}
        local = {'kind': 'city', 'end': None,
                 'items': [{'name': '1003번', 'info': '42분 · 2,100원', 'detail': '부산역 → 해운대해수욕장 (37분)'}]}
        with mock.patch('assistant.nearby.places', return_value=[]), \
                mock.patch('assistant.nearby.geocode', return_value=origin), \
                mock.patch('assistant.nearby.transit_paths', side_effect=[paths, local]) as transit:
            response, _ = self.ask(condition(nearby='transit', festival='부산 빛축제', origin='서울역'))
            sections = response.data['sections']
            self.assertEqual([s['title'] for s in sections[:2]],
                             ['서울역에서 시외 이동', '부산역에서 축제장까지 (빠른 순)'])  # 도착역에서 축제장까지 이어서
            self.assertEqual(sections[1]['items'], local['items'])
            self.assertEqual(transit.call_args_list[1].args[0], station)
            self.assertEqual(response.data['notes'], [search.NOTE_ODSAY])
        with mock.patch('assistant.nearby.places', return_value=[]), \
                mock.patch('assistant.nearby.geocode', return_value=origin), \
                mock.patch('assistant.nearby.transit_paths', return_value=None):  # ODsay 실패 → 지하철 안내
            response, _ = self.ask(condition(nearby='transit', festival='부산 빛축제', origin='서울역'))
        self.assertEqual(response.data['sections'][0]['title'], '서울역에서 지하철로 한 번에')
        self.assertEqual(response.data['notes'], [search.NOTE_SUBWAY_ONLY])

    @override_settings(KAKAO_REST_KEY='kakao-key')
    def test_transit_without_origin(self):
        self.with_coords()
        with mock.patch('assistant.nearby.places', return_value=[]),                 mock.patch('assistant.nearby.stops', return_value=[]),                 mock.patch('assistant.nearby.geocode', return_value=None):
            response, _ = self.ask(condition(nearby='transit', festival='빛축제', origin='없는역'))
        titles = [s['title'] for s in response.data['sections']]
        self.assertEqual(titles, ['가까운 지하철역', '가까운 주차장'])  # 정류장이 없으면 그 칸은 빼고
        self.assertIn("'없는역' 위치를 찾지 못해서", response.data['notes'][0])
        self.assertIn('/link/to/', response.data['sections'][-1]['link']['url'])

    def test_llm_error(self):
        with mock.patch('assistant.llm.extract', side_effect=llm.LLMError('timeout')), \
                self.assertLogs('assistant.views', 'WARNING'):
            response = self.client.post(URL, {'message': '축제'}, format='json')
        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)

    def test_throttle_anon(self):
        for _ in range(5):
            response, _ = self.ask(condition())
            self.assertEqual(response.status_code, status.HTTP_200_OK)
        response, _ = self.ask(condition())
        self.assertEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_get_not_allowed(self):
        self.assertEqual(self.client.get(URL).status_code, status.HTTP_405_METHOD_NOT_ALLOWED)


@override_settings(GMS_KEY='test-key', GMS_URL='https://gms.test/chat', GMS_MODEL='test-model')
class ExtractTest(SimpleTestCase):
    def call(self, response=None, error=None):
        with mock.patch('assistant.llm.requests.post', return_value=response, side_effect=error) as post:
            result = llm.extract('부산 축제', {'regions': []}, ['부산', '서울'], ['야경'],
                                 timezone.localdate())
        return result, post

    def fake(self, content):
        response = mock.Mock()
        response.json.return_value = {'choices': [{'message': {'content': content}}]}
        return response

    def test_request(self):
        result, post = self.call(self.fake('{"intent": "search", "regions": ["부산"]}'))
        self.assertEqual(result['regions'], ['부산'])
        body = post.call_args.kwargs['json']
        self.assertEqual(body['model'], 'test-model')
        self.assertEqual(body['messages'][1], {'role': 'user', 'content': '부산 축제'})
        self.assertIn('부산, 서울', body['messages'][0]['content'])
        self.assertEqual(post.call_args.kwargs['headers']['Authorization'], 'Bearer test-key')

    def test_bad_json(self):
        with self.assertRaises(llm.LLMError):
            self.call(self.fake('축제를 찾아 드릴게요'))
        with self.assertRaises(llm.LLMError):
            self.call(self.fake('[1, 2]'))

    def test_network_error(self):
        with self.assertRaises(llm.LLMError):
            self.call(error=requests.Timeout())

    @override_settings(GMS_KEY='')
    def test_no_key(self):
        with self.assertRaises(llm.LLMError):
            self.call(self.fake('{}'))

    def test_describe(self):
        festivals = [{'id': 1, 'title': '부산 빛축제'}, {'id': 2, 'title': '서울 빛초롱'}]
        content = ('{"items": [{"id": 1, "summary": "  바다 위   조명 축제예요. ", "reason": "야경이라서요."},'
                   ' {"id": 2, "summary": "", "reason": "' + '가' * 100 + '"}, {"id": 3, "summary": "지어낸 축제"}]}')
        with mock.patch('assistant.llm.requests.post', return_value=self.fake(content)) as post:
            result = llm.describe('야경 축제', festivals)
        self.assertEqual(result[1], {'summary': '바다 위 조명 축제예요.', 'reason': '야경이라서요.'})
        self.assertEqual(result[2], {'reason': '가' * llm.MAX_SUMMARY})  # 빈 설명은 빼고 길면 자른다
        self.assertNotIn(3, result)  # 보내지 않은 축제는 버린다
        self.assertIn('서울 빛초롱', post.call_args.kwargs['json']['messages'][1]['content'])
        with mock.patch('assistant.llm.requests.post', return_value=self.fake('{"answer": "x"}')),                 self.assertRaises(llm.LLMError):
            llm.describe('야경 축제', festivals)


@override_settings(KAKAO_REST_KEY='kakao-key', TAGO_API_KEY='tago%2Bkey', ODSAY_API_KEY='odsay-key')
class NearbyTest(SimpleTestCase):
    def setUp(self):
        caches['nearby'].clear()

    def fake(self, data):
        response = mock.Mock()
        response.json.return_value = data
        return response

    def tago(self, items, code='00'):
        return self.fake({'response': {'header': {'resultCode': code, 'resultMsg': 'x'},
                                       'body': {'items': {'item': items} if items is not None else ''}}})

    def test_places(self):
        doc = {'place_name': '바다식당', 'category_name': '음식점 > 한식 > 육류,고기', 'distance': '1234',
               'road_address_name': '부산 해운대구', 'place_url': 'https://place.map.kakao.com/1',
               'x': '129.16', 'y': '35.16'}
        with mock.patch('assistant.nearby.requests.get', return_value=self.fake({'documents': [doc]})) as get:
            found = nearby.places('food', 35.1, 129.1)
            nearby.places('food', 35.1, 129.1)  # 두 번째는 캐시
        self.assertEqual(found, [{'name': '바다식당', 'info': '한식', 'distance': '1.2km', 'address': '부산 해운대구',
                                  'lat': 35.16, 'lng': 129.16, 'url': 'https://place.map.kakao.com/1'}])
        self.assertEqual(get.call_count, 1)
        params = get.call_args.kwargs['params']
        self.assertEqual((params['category_group_code'], params['radius'], params['sort']), ('FD6', 1000, 'distance'))
        self.assertEqual(get.call_args.kwargs['headers'], {'Authorization': 'KakaoAK kakao-key'})

    def test_places_failure_not_cached(self):
        with mock.patch('assistant.nearby.requests.get', side_effect=requests.ConnectionError('down')),                 self.assertLogs('assistant.nearby', 'WARNING'):
            self.assertEqual(nearby.places('stay', 35.1, 129.1), [])
        with mock.patch('assistant.nearby.requests.get', return_value=self.fake({'documents': []})) as get:
            nearby.places('stay', 35.1, 129.1)
        get.assert_called_once()  # 실패는 캐시하지 않아 다시 묻는다

    def test_tago_retry_and_key(self):
        responses = [self.tago(None, code='99'), self.tago([{'nodenm': '부산역', 'citycode': 21, 'nodeid': 'A'}])]
        with mock.patch('assistant.nearby.requests.get', side_effect=responses) as get,                 self.assertLogs('assistant.nearby', 'WARNING'):
            found = nearby.stops(35.1, 129.0)
        self.assertEqual(found, [{'name': '부산역', 'city': 21, 'node': 'A'}])
        self.assertEqual(get.call_count, 2)  # 세션 부족(99)이면 한 번 더
        self.assertEqual(get.call_args.kwargs['params']['serviceKey'], 'tago+key')  # 인코딩 키는 풀어서 보낸다

    def test_direct_buses(self):
        festival = mock.Mock(map_y=35.87, map_x=128.6)
        starts = [{'name': '동대구역', 'city': 22, 'node': 'S1'}, {'name': '동대구역건너', 'city': 22, 'node': 'S2'}]
        ends = [{'name': '축제장앞', 'city': 22, 'node': 'E1'}]
        lines = {'S1': [{'id': 'R1', 'no': '401', 'type': '간선버스'}, {'id': 'R2', 'no': '818', 'type': '간선버스'}],
                 'S2': [{'id': 'R3', 'no': '급행1', 'type': '급행버스'}],
                 'E1': [{'id': 'R3', 'no': '급행1', 'type': '급행버스'}, {'id': 'R1', 'no': '401', 'type': '간선버스'}]}
        with mock.patch('assistant.nearby.stops', return_value=starts),                 mock.patch('assistant.nearby.routes', side_effect=lambda stop: lines[stop['node']]):
            buses = nearby.direct_buses({'lat': 35.88, 'lng': 128.63}, festival, ends=ends)
        self.assertEqual(buses, [
            {'no': '401', 'type': '간선버스', 'board': '동대구역', 'alight': '축제장앞'},
            {'no': '급행1', 'type': '급행버스', 'board': '동대구역건너', 'alight': '축제장앞'},
        ])

    def test_subway_routes(self):
        near_origin = [{'name': '강남역', 'info': '수도권2호선', 'distance': '120m'},
                       {'name': '강남역', 'info': '신분당선', 'distance': '135m'}]
        stations = [{'name': '삼성역', 'info': '수도권2호선', 'distance': '6m'},
                    {'name': '봉은사역', 'info': '수도권9호선', 'distance': '649m'},
                    {'name': '선릉역', 'info': '수도권2호선', 'distance': '900m'}]
        with mock.patch('assistant.nearby.places', return_value=near_origin):
            found = nearby.subway_routes({'name': '강남역', 'lat': 37.49, 'lng': 127.02}, stations)
        self.assertEqual(found, [{'line': '수도권2호선', 'board': '강남역', 'board_distance': '120m',
                                  'alight': '삼성역', 'alight_distance': '6m'}])  # 같은 노선은 가까운 역 하나만

    def test_subway_place_name(self):
        doc = {'place_name': '강남역 2호선', 'category_name': '교통,수송 > 지하철,전철 > 수도권2호선',
               'category_group_code': 'SW8', 'distance': '40'}
        self.assertEqual(nearby._place(doc, 2)['name'], '강남역')
        self.assertEqual(nearby._place(doc, 2)['info'], '수도권2호선')

    def odsay(self, data):
        festival = mock.Mock(map_y=35.158, map_x=129.160)
        origin = {'name': '부산역', 'lat': 35.115, 'lng': 129.041}
        with mock.patch('assistant.nearby.requests.get', return_value=self.fake(data)) as get:
            found = nearby.transit_paths(origin, festival)
        return found, get

    def test_transit_paths_city(self):
        walk = {'trafficType': 3, 'sectionTime': 2}
        data = {'result': {'searchType': 0, 'path': [
            {'pathType': 2, 'info': {'totalTime': 41, 'payment': 2100},
             'subPath': [walk, {'trafficType': 2, 'sectionTime': 37, 'lane': [{'busNo': '1003'}],
                                'startName': '부산역', 'endName': '해운대해수욕장'}, walk]},
            {'pathType': 3, 'info': {'totalTime': 45, 'payment': 2300},
             'subPath': [{'trafficType': 1, 'sectionTime': 10, 'lane': [{'name': '부산 1호선'}],
                          'startName': '부산역', 'endName': '서면'},
                         {'trafficType': 1, 'sectionTime': 25, 'lane': [{'name': '부산 2호선'}],
                          'startName': '서면', 'endName': '해운대'}, walk]},
            {'pathType': 2, 'info': {'totalTime': 30, 'payment': 1500},
             'subPath': [{'trafficType': 2, 'sectionTime': 21, 'lane': [{'busNo': '8140(출근맞춤버스(평일))'}],
                          'startName': '부산역', 'endName': '해운대'}]},
        ]}}
        found, get = self.odsay(data)
        self.assertEqual(found['kind'], 'city')
        self.assertNotIn('8140', str(found))  # 출근 맞춤버스 경로는 뺀다
        self.assertEqual(found['items'], [
            {'name': '1003번', 'info': '41분 · 2,100원', 'detail': '부산역 → 해운대해수욕장 (37분) · 걷기 4분'},
            {'name': '부산 1호선 → 부산 2호선', 'info': '45분 · 2,300원 · 환승 1번',
             'detail': '부산 1호선 부산역 → 서면역 (10분), 부산 2호선 서면역 → 해운대역 (25분) · 걷기 2분'},
        ])
        params = get.call_args.kwargs['params']
        self.assertEqual((params['SX'], params['SY'], params['EX'], params['EY']), (129.041, 35.115, 129.160, 35.158))
        self.assertEqual(params['apiKey'], 'odsay-key')
        self.assertEqual(nearby.transit_paths({'name': '부산역', 'lat': 35.115, 'lng': 129.041},
                                              mock.Mock(map_y=35.158, map_x=129.160)), found)  # 캐시

    def test_transit_paths_intercity_walk_error(self):
        data = {'result': {'searchType': 1, 'path': [
            {'pathType': 11, 'info': {'totalTime': 138, 'totalPayment': 54400},
             'subPath': [{'trafficType': 4, 'startName': '서울', 'endName': '부산',
                          'endX': 129.042217, 'endY': 35.115209}]},
            {'pathType': 11, 'info': {'totalTime': 150, 'totalPayment': 54400},
             'subPath': [{'trafficType': 4, 'startName': '서울', 'endName': '부산'}]},  # 같은 구간은 하나만
            {'pathType': 20, 'info': {'totalTime': 160, 'totalPayment': 40000},
             'subPath': [{'trafficType': 4, 'startName': '서울', 'endName': '오송'},
                         {'trafficType': 6, 'startName': '오송', 'endName': '부산종합버스터미널'}]},
        ]}}
        found, _ = self.odsay(data)
        self.assertEqual(found, {'kind': 'intercity', 'start': None,  # 출발역 좌표가 없으면 None
                                 'end': {'name': '부산역', 'lat': 35.115209, 'lng': 129.042217},
                                 'items': [{'name': '열차', 'info': '138분 · 54,400원', 'detail': '서울역 → 부산역'},
                                           {'name': '열차 → 시외버스', 'info': '160분 · 40,000원',
                                            'detail': '서울역 → 오송역, 오송 → 부산종합버스터미널'}]})
        caches['nearby'].clear()
        found, _ = self.odsay({'error': {'msg': '출, 도착지가 700m이내입니다.', 'code': '-98'}})
        self.assertEqual(found['kind'], 'walk')
        caches['nearby'].clear()
        with self.assertLogs('assistant.nearby', 'WARNING'):
            found, _ = self.odsay({'error': [{'code': '500', 'message': 'ApiKeyAuthFailed'}]})
        self.assertIsNone(found)  # 키·IP 오류면 예전 방식으로

    def test_night_bus_label(self):
        sub = {'trafficType': 2, 'sectionTime': 34, 'lane': [{'busNo': '1001(심야)'}], 'startName': 'A', 'endName': 'B'}
        self.assertEqual(nearby._leg(sub)[0], '1001번 (심야)')

    def test_route_link(self):
        festival = mock.Mock(title='빛 축제', map_y=35.1, map_x=129.1)
        self.assertEqual(nearby.route_link(festival), 'https://map.kakao.com/link/to/%EB%B9%9B%20%EC%B6%95%EC%A0%9C,35.1,129.1')
        link = nearby.route_link(festival, {'name': '부산역', 'lat': 35.0, 'lng': 129.0})
        self.assertTrue(link.startswith('https://map.kakao.com/link/from/%EB%B6%80%EC%82%B0%EC%97%AD,35.0,129.0/to/'))


class CleanTest(SimpleTestCase):
    def test_count(self):
        for raw, expected in ((5, 5), (9, search.MAX_COUNT), (0, None), (True, None), ('3', None), (None, None)):
            self.assertEqual(search.clean({'count': raw}, set()).count, expected, raw)

    def test_dates(self):
        cond = search.clean({'start': '2026-12-31', 'end': '2026-12-01'}, set())
        self.assertEqual((cond.start.day, cond.end.day), (1, 31))  # 순서가 바뀌면 바로잡는다
        self.assertEqual(search.date_text(cond.start, cond.end), '2026년 12월')
        cond = search.clean({'start': '2026-01-01', 'end': '2028-01-01'}, set())
        self.assertIsNone(cond.start)  # 1년 넘는 기간은 버린다
        cond = search.clean({'end': '2026-12-26'}, set())
        self.assertEqual(cond.start, cond.end)

    def test_text_limits(self):
        cond = search.clean({'keyword': '  강릉   커피 ' + '가' * 50, 'tags': ['a', 'b', 'c']}, {'a', 'b', 'c'})
        self.assertEqual(len(cond.keyword), search.MAX_KEYWORD)
        self.assertEqual(cond.tags, ['a', 'b'])
        self.assertEqual(search.keyword_words('강릉 커피 축제'), ['강릉', '커피'])


def place(name, lat=35.16, lng=129.16, info='한식'):
    return {'name': name, 'info': info, 'distance': '100m', 'address': '부산 해운대구', 'lat': lat, 'lng': lng,
            'url': f'https://place.map.kakao.com/{name}'}


@override_settings(KAKAO_REST_KEY='kakao-key', ODSAY_API_KEY='odsay-key')
class PlanTest(APITestCase):
    """일정 짜기: 서버가 축제·관광명소·식사·숙소·이동으로 하루하루를 채우고 LLM 은 하루 요약만."""

    @classmethod
    def setUpTestData(cls):
        today = timezone.localdate()
        cls.start = today + timedelta(days=3)

        def make(cid, title, play_time, lat, lng, days=10):
            return Festival.objects.create(content_id=cid, title=title, region='부산', start_date=today,
                                           end_date=today + timedelta(days=days), map_y=lat, map_x=lng,
                                           play_time=play_time)

        cls.night = make('p1', '해운대 빛축제', '18:00~23:00', 35.158, 129.160)
        cls.market = make('p2', '광안리 장터', '10:00~18:00', 35.153, 129.118)
        cls.far = make('p3', '기장 축제', '11:00~17:00', 35.244, 129.222)
        Festival.objects.create(content_id='p4', title='서울 축제', region='서울', start_date=today,
                                end_date=today + timedelta(days=10), map_y=37.5, map_x=127.0)

    def setUp(self):
        cache.clear()
        caches['nearby'].clear()
        self.plan_text = self.patch('assistant.llm.plan_text', return_value=['첫날 요약', '둘째 날 요약', '셋째 날 요약'])
        self.patch('assistant.llm.describe', return_value={})
        self.patch('assistant.nearby.places', side_effect=self.places)
        self.patch('assistant.nearby.area_sights', return_value=[place('제주 명소 1', 33.5, 126.5, '오름'),
                                                                  place('제주 명소 2', 33.4, 126.3, '해변')])
        self.patch('assistant.nearby.transit_paths', side_effect=self.transit)
        self.patch('assistant.nearby.geocode',
                   side_effect=lambda name, near=None: {'name': name, 'lat': 37.55, 'lng': 126.97})

    def patch(self, target, **kwargs):
        patcher = mock.patch(target, **kwargs)
        self.addCleanup(patcher.stop)
        return patcher.start()

    @staticmethod
    def places(kind, lat, lng):
        names = {'food': ['식당 A', '식당 B', '식당 C'], 'stay': ['호텔 A', '호텔 B'],
                 'sight': ['동백섬', '해운대해수욕장', '블루라인파크']}[kind]
        return [place(f'{name} {lat:.2f}' if kind != 'sight' else name, lat, lng) for name in names]

    @staticmethod
    def transit(origin, dest):
        if origin['lat'] > 37:  # 서울에서 부산 (시외)
            return {'kind': 'intercity', 'items': [{'name': '열차', 'info': '138분 · 54,400원', 'detail': '서울역 → 부산역'}],
                    'start': {'name': '서울역', 'lat': 37.55, 'lng': 126.97},
                    'end': {'name': '부산역', 'lat': 35.115, 'lng': 129.042}}
        if dest.map_y > 37:  # 부산에서 서울
            return {'kind': 'intercity', 'items': [{'name': '열차', 'info': '140분 · 54,400원', 'detail': '부산역 → 서울역'}],
                    'start': {'name': '부산역', 'lat': 35.115, 'lng': 129.042},
                    'end': {'name': '서울역', 'lat': 37.55, 'lng': 126.97}}
        return {'kind': 'city', 'start': None, 'end': None,
                'items': [{'name': '1003번', 'info': '40분 · 2,100원', 'detail': f"{origin['name']} → {dest.title}"}]}

    def ask(self, raw, message='서울에서 부산 2박 3일 일정 짜줘', filters=None):
        with mock.patch('assistant.llm.extract', return_value=raw):
            return self.client.post(URL, {'message': message, 'filters': filters}, format='json')

    def plan(self, **values):
        return condition(**{'plan': True, 'regions': ['부산'], 'origin': '서울', 'days': 3,
                            'start': self.start.isoformat(), **values})

    @staticmethod
    def titles(data):
        return [f['title'] for f in data['festivals']]

    def test_asks_what_is_missing(self):
        cases = [(dict(regions=[]), search.PLAN_ASK_REGION),
                 (dict(days=None, start=None), search.PLAN_ASK_BOTH),
                 (dict(days=None), search.PLAN_ASK_DAYS),
                 (dict(start=None), search.PLAN_ASK_START),
                 (dict(start=(self.start - timedelta(days=10)).isoformat()), search.PLAN_ASK_START)]  # 지난 날짜
        for values, (reply, suggestions) in cases:
            response = self.ask(self.plan(**values))
            self.assertEqual(response.data['reply'], reply)
            self.assertEqual(response.data['suggestions'], suggestions)
            self.assertEqual(response.data['sections'], [])
            self.assertTrue(response.data['filters']['plan'])  # "2박 3일"처럼 답하면 이어 가도록
        self.plan_text.assert_not_called()
        cache.clear()  # 비로그인 분당 5번
        response = self.ask(self.plan(start=None))
        self.assertEqual((response.data['filters']['days'], response.data['filters']['origin']), (3, '서울'))

    def test_days_from_range(self):
        end = (self.start + timedelta(days=1)).isoformat()
        response = self.ask(self.plan(days=None, end=end))  # "26일부터 27일까지"
        self.assertEqual(len(response.data['sections']), 2)
        self.assertEqual(response.data['filters']['days'], 2)

    def test_two_nights(self):
        response = self.ask(self.plan())
        data = response.data
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(data['reply'], '서울역에서 출발하는 부산 2박 3일 축제 여행 일정이에요.')  # '서울' → 서울역
        self.assertEqual(data['chips'][0], '부산')
        self.assertIn('2박 3일', data['chips'])
        self.assertEqual([s['text'] for s in data['sections']], ['첫날 요약', '둘째 날 요약', '셋째 날 요약'])
        self.assertTrue(data['sections'][1]['title'].startswith('2일 차 · '))
        # 2박 3일은 축제 2개: 가운데 날에, 같은 날 두 번째는 가까운 곳, 저녁 축제는 뒤로
        self.assertEqual(sorted(self.titles(data)), ['광안리 장터', '해운대 빛축제'])
        self.assertEqual(data['filters']['shown'], [f['id'] for f in data['festivals']])
        slots = [[(i['slot'], i['name']) for i in s['items']] for s in data['sections']]
        self.assertEqual(slots[0][:2], [('이동', '열차'), ('이동', '1003번')])  # 서울 → 부산역 → 첫 장소
        self.assertEqual(slots[0][2][0], '오후')  # 도착하는 날은 오후에 관광명소 하나
        self.assertEqual([slot for slot, _ in slots[0][3:]], ['저녁', '숙소'])
        day2 = slots[1]
        # 낮 축제는 오후, 저녁 축제는 저녁을 먹고 나서
        self.assertEqual([slot for slot, _ in day2], ['오후', '이동', '저녁', '저녁', '숙소'])
        self.assertEqual((day2[0][1], day2[3][1]), ('광안리 장터', '해운대 빛축제'))
        self.assertEqual([slot for slot, _ in slots[2]], ['오전', '점심', '이동', '이동'])  # 부산역까지, 열차
        self.assertEqual(slots[2][-1][1], '열차')
        names = [name for day in slots for slot, name in day if slot in ('점심', '저녁', '숙소')]
        self.assertEqual(len(names), len(set(names)))  # 같은 식당·숙소는 두 번 넣지 않는다
        self.assertEqual(data['notes'], [search.NOTE_PLAN_DATA])
        outline = self.plan_text.call_args.args[1]
        self.assertEqual(len(outline), 3)
        self.assertNotIn('이동', [i['slot'] for day in outline for i in day['items']])  # LLM 에는 장소·시간대만

    def test_four_days_and_fill(self):
        response = self.ask(self.plan(days=4))
        data = response.data
        self.assertEqual(len(data['festivals']), 3)  # 3박 4일은 최대 4개, 기간에 열리는 부산 축제는 3개
        self.assertIn(search.NOTE_PLAN_FILLED, data['notes'])
        self.assertEqual(len(data['sections']), 4)
        self.assertEqual([s['text'] for s in data['sections']][3], '')  # LLM 이 3일 치만 답해도 일정은 그대로

    def test_no_festivals_uses_area_sights(self):
        response = self.ask(self.plan(regions=['제주'], origin=None, days=2))
        data = response.data
        self.assertEqual(data['reply'], '제주 1박 2일 여행 일정이에요.')
        self.assertEqual(data['festivals'], [])
        self.assertEqual(data['notes'], [search.NOTE_PLAN_NONE, search.NOTE_PLAN_NO_ORIGIN, search.NOTE_PLAN_DATA])
        self.assertEqual([s['items'][0]['name'] for s in data['sections']], ['제주 명소 1', '제주 명소 2'])
        self.assertNotIn('이동', [i['slot'] for s in data['sections'] for i in s['items']])  # 출발지가 없으면 오가는 길 없음

    def test_day_trip_and_llm_failure(self):
        self.plan_text.side_effect = llm.LLMError('timeout')
        with self.assertLogs('assistant.views', 'WARNING'):
            response = self.ask(self.plan(days=1))
        data = response.data
        self.assertEqual(len(self.titles(data)), 1)  # 당일치기는 축제 1개
        self.assertEqual([s['text'] for s in data['sections']], [''])
        items = data['sections'][0]['items']
        self.assertEqual([items[0]['slot'], items[-1]['slot']], ['이동', '이동'])  # 가고 오는 길

    def test_odsay_problem_note(self):
        nearby._report('odsay', nearby.FAILED)  # 다른 요청의 실패는 섞이지 않는다
        with mock.patch('assistant.nearby.transit_paths', side_effect=lambda *a: nearby._report('odsay', nearby.NETWORK)):
            response = self.ask(self.plan())
        self.assertEqual(response.data['notes'][0], search.PLAN_ODSAY_PROBLEMS[nearby.NETWORK])
        move = response.data['sections'][0]['items'][0]
        self.assertEqual((move['slot'], move['name']), ('이동', '서울역 → 동백섬'))  # 카카오맵 길찾기로 (첫날은 관광명소)
        self.assertIn('map.kakao.com/link/from/', move['url'])


class PlannerTest(SimpleTestCase):
    def test_quota(self):
        self.assertEqual([sum(planner.festival_quota(d)) for d in (1, 2, 3, 4)], [1, 2, 2, 4])
        self.assertEqual(planner.days_text(1), '당일치기')
        self.assertEqual(planner.days_text(3), '2박 3일')

    def test_evening(self):
        self.assertTrue(planner.is_evening(mock.Mock(play_time='18:00~23:00')))
        self.assertTrue(planner.is_evening(mock.Mock(play_time='- 하절기 20:00 / 22:00')))
        self.assertFalse(planner.is_evening(mock.Mock(play_time='10:00~22:00')))
        self.assertFalse(planner.is_evening(mock.Mock(play_time='')))

    def test_slots(self):
        day, night = {'evening': False}, {'evening': True}
        self.assertEqual(planner._slots([day], 0, 3), ['오후'])  # 도착하는 날
        self.assertEqual(planner._slots([day, day], 1, 3), ['오전', '오후'])
        self.assertEqual(planner._slots([day, night, night], 1, 3), ['오후', '저녁', '저녁'])
        self.assertEqual(planner._slots([day], 2, 3), ['오전'])  # 떠나는 날
        self.assertEqual(planner._slots([day], 0, 1), ['오후'])  # 당일치기
