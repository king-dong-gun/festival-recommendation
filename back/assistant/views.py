import logging

from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle
from rest_framework.views import APIView

from festivals.models import REGIONS, Tag
from festivals.serializers import bookmark_context

from . import llm, search
from .serializers import AssistantFestivalSerializer, AssistantRequestSerializer

logger = logging.getLogger(__name__)


class ReuseFreeMixin:
    """위치를 붙여 다시 묻는 요청(reuse)은 LLM 을 부르지 않으므로 횟수에 넣지 않는다."""

    def allow_request(self, request, view):
        if request.data.get('reuse') is True:
            return True
        return super().allow_request(request, view)


class AssistantAnonThrottle(ReuseFreeMixin, AnonRateThrottle):
    scope = 'assistant_anon'


class AssistantUserThrottle(ReuseFreeMixin, UserRateThrottle):
    scope = 'assistant_user'


class AssistantView(APIView):
    """
    POST /api/assistant/  축제 도우미 (비로그인도 사용 가능)
        요청 { message: 질문(200자까지), filters: 직전 답의 filters 또는 null, location: {lat, lng} 또는 null }
        응답 { reply, chips[], festivals[], notes[], suggestions[], filters{} }
             festivals 는 기본 3개 (질문에서 개수를 말하면 그 개수, 최대 6개)
             축제마다 summary(한 줄 설명)·reason(추천 이유): 찾은 축제의 공개 정보만 LLM 에 다시 보내 쓰게 하고,
             실패하면 소개 첫 문장·맞은 조건으로 대신한다 (이때는 503 을 내지 않는다)
             주변 정보("○○축제 근처 음식점", "동대구역에서 가는 방법")면 축제 1개 + sections[]
               sections[] { title, items[{ name, info, distance?, address?, url?, detail? }], empty, link? }
               카카오 로컬·ODsay·TAGO 실제 데이터만 쓴다 (LLM 은 질문 해석만)
             일정 짜기("서울에서 부산 2박 3일 일정 짜줘")면 지역·기간·출발일이 빠졌을 때 되묻고,
               다 있으면 넣은 축제 + 하루마다 section { title: '1일 차 · 12/26(토)', text: 하루 요약(LLM), items[] }
               items[] 에 slot(오전·점심·오후·저녁·숙소·이동) 이 붙는다. 장소·경로는 서버가 실제 데이터로 정한다
             filters.shown: 직전에 보여 준 축제 id ("거기", "2번"을 알아듣는 데 쓰고 LLM 에는 보내지 않는다)
             가까운 순인데 location 이 없으면 need_location: true
             → 프론트가 위치를 받아 { message, filters: 그 답의 filters, location, reuse: true } 로 다시 요청 (LLM 생략)
        위치는 거리 계산에만 쓰고 LLM 에 보내거나 저장하지 않는다.
        LLM 은 문장에서 검색 조건만 뽑고, 축제는 우리 DB 에서 찾는다. 대화 내용은 저장하지 않는다.
        429 요청이 너무 많음 (비로그인 분당 5번, 회원 분당 15번) / 503 LLM 호출 실패
    """

    throttle_classes = [AssistantAnonThrottle, AssistantUserThrottle]

    def post(self, request):
        serializer = AssistantRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        message = serializer.validated_data['message']
        tag_names = list(Tag.objects.values_list('name', flat=True))
        previous = search.clean(serializer.validated_data.get('filters'), set(tag_names))
        today = timezone.localdate()
        if serializer.validated_data['reuse']:
            raw = {**previous.to_json(), 'intent': 'search'}
        else:
            try:
                raw = llm.extract(message, previous.for_llm(), REGIONS, tag_names, today)
            except llm.LLMError as error:
                logger.warning('축제 도우미 LLM 호출 실패: %s', error)
                return Response({'detail': '도우미가 잠시 답할 수 없어요. 조금 뒤에 다시 물어봐 주세요.'},
                                status=status.HTTP_503_SERVICE_UNAVAILABLE)
        location = serializer.validated_data.get('location')
        location = (location['lat'], location['lng']) if location else None
        result = search.answer(raw, previous, request.user, today, location)
        cond = result.pop('conditions', None)
        outline = result.pop('plan_input', None)
        if outline:
            self.plan_text(message, result['sections'], outline)
        if result.pop('describe', True) and result['festivals']:
            self.describe(message, result['festivals'], cond)
        result['festivals'] = AssistantFestivalSerializer(
            result['festivals'], many=True, context=bookmark_context(request)).data
        return Response(result)

    @staticmethod
    def plan_text(message, sections, outline):
        """하루마다 요약 문장 (LLM). 실패하면 요약 없이 일정만 보여 준다."""
        try:
            lines = llm.plan_text(message, outline)
        except llm.LLMError as error:
            logger.warning('축제 도우미 일정 LLM 호출 실패: %s', error)
            return
        for section, line in zip(sections, lines):
            section['text'] = line

    @staticmethod
    def describe(message, festivals, cond):
        """LLM 한 줄 설명·추천 이유로 덮어쓴다. 실패하면 search 가 붙인 기본 문장을 그대로 둔다."""
        try:
            lines = llm.describe(message, search.describe_input(festivals, cond))
        except llm.LLMError as error:
            logger.warning('축제 도우미 설명 LLM 호출 실패: %s', error)
            return
        for festival in festivals:
            line = lines.get(festival.pk, {})
            festival.summary = line.get('summary', festival.summary)
            festival.reason = line.get('reason', festival.reason)
