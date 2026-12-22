import calendar
from datetime import date

from django.db import IntegrityError, transaction
from django.db.models import Count, OuterRef, Q, Subquery
from django.http import Http404
from django.utils import timezone
from rest_framework.decorators import action
from rest_framework.exceptions import NotAuthenticated, NotFound, ValidationError
from rest_framework.generics import ListAPIView
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ReadOnlyModelViewSet

from . import recommendations
from .models import FEE_TYPES, REGIONS, Bookmark, Festival, Tag
from .serializers import (
    FestivalDetailSerializer, FestivalListSerializer, FestivalMapSerializer, RecommendedFestivalSerializer,
    TagSerializer, bookmark_context,
)

STATUSES = ('ongoing', 'upcoming', 'ended')
MAX_RECOMMEND_LIMIT = 50


class FestivalPagination(PageNumberPagination):
    page_size = 12
    page_size_query_param = 'page_size'  # 캘린더는 한 달치를 한 번에 받기 위해 크게 지정
    max_page_size = 1000


def parse_month(value):
    """'YYYY-MM' → (그 달 1일, 그 달 마지막 날)"""
    try:
        year, month = (int(part) for part in value.split('-'))
        first = date(year, month, 1)
    except (ValueError, TypeError):
        raise ValidationError({'month': 'YYYY-MM 형식으로 입력해 주세요. 예: 2026-10'})
    last = date(year, month, calendar.monthrange(year, month)[1])
    return first, last


def parse_limit(request, default):
    value = request.query_params.get('limit')
    if value is None:
        return default
    try:
        limit = int(value)
    except ValueError:
        limit = 0
    if not 1 <= limit <= MAX_RECOMMEND_LIMIT:
        raise ValidationError({'limit': f'1~{MAX_RECOMMEND_LIMIT} 사이의 숫자를 입력해 주세요.'})
    return limit


def filter_festivals(queryset, params, use_region=True):
    """목록·지도·지역 통계가 같이 쓰는 필터 (keyword, region, tag, month, status, fee)."""
    keyword = params.get('keyword', '').strip()
    if keyword:
        queryset = queryset.filter(Q(title__icontains=keyword) | Q(address__icontains=keyword))

    regions = [r for r in params.getlist('region') if r]
    if use_region and regions:
        queryset = queryset.filter(region__in=regions)

    tags = [t for t in params.getlist('tag') if t]
    if tags:
        queryset = queryset.filter(tags__name__in=tags).distinct()

    month = params.get('month')
    if month:
        first, last = parse_month(month)
        # 기간이 그 달과 하루라도 겹치면 포함 (시작 ≤ 말일 그리고 종료 ≥ 1일)
        queryset = queryset.filter(start_date__lte=last, end_date__gte=first)

    fees = [f for f in params.getlist('fee') if f]
    if fees:
        unknown = set(fees) - {key for key, _ in FEE_TYPES}
        if unknown:
            raise ValidationError({'fee': f"{', '.join(key for key, _ in FEE_TYPES)} 중에서 입력해 주세요."})
        queryset = queryset.filter(fee_type__in=fees)

    status = params.get('status')
    if status:
        if status not in STATUSES:
            raise ValidationError({'status': f"{', '.join(STATUSES)} 중 하나를 입력해 주세요."})
        today = timezone.localdate()
        if status == 'ongoing':
            queryset = queryset.filter(start_date__lte=today, end_date__gte=today)
        elif status == 'upcoming':
            queryset = queryset.filter(start_date__gt=today)
        else:
            queryset = queryset.filter(end_date__lt=today).order_by('-end_date', 'id')

    return queryset


class FestivalViewSet(ReadOnlyModelViewSet):
    """
    GET /api/festivals/       축제 목록
        ?keyword=  축제 이름·주소 검색
        ?region=   시·도 (여러 개: region=서울&region=부산)
        ?tag=      테마 (여러 개: tag=야경&tag=먹거리 → 하나라도 해당)
        ?month=    YYYY-MM, 해당 월에 하루라도 진행되는 축제 (캘린더)
        ?status=   ongoing(진행 중) / upcoming(예정) / ended(종료)
        ?fee=      free(무료) / partial(일부 유료) / paid(유료) / unknown (여러 개: fee=free&fee=partial)
        ?bookmarked=me  내가 찜한 축제 (로그인 필요, 최근 찜한 순)
        ?page=, ?page_size=
    GET  /api/festivals/<id>/  축제 상세
    GET  /api/festivals/<id>/similar/?limit=  비슷한 축제 (지역·테마 기준, 기본 6개)
    POST /api/festivals/<id>/bookmark/  찜 / 찜 취소 (토글)
    GET  /api/festivals/map/   지도 마커용 좌표 목록 (목록과 같은 필터, 페이지 없음)
    """

    pagination_class = FestivalPagination

    def get_object(self):
        try:
            return super().get_object()
        except Http404:
            raise NotFound('축제를 찾을 수 없습니다.')

    def get_serializer_class(self):
        if self.action == 'retrieve':
            return FestivalDetailSerializer
        return FestivalListSerializer

    def get_serializer_context(self):
        return {**super().get_serializer_context(), **bookmark_context(self.request)}

    @action(detail=True, methods=['get'])
    def similar(self, request, pk=None):
        festival = self.get_object()
        limit = parse_limit(request, default=6)
        results = recommendations.similar(festival, timezone.localdate(), limit)
        return Response(RecommendedFestivalSerializer(results, many=True, context=bookmark_context(request)).data)

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def bookmark(self, request, pk=None):
        festival = self.get_object()
        deleted, _ = Bookmark.objects.filter(user=request.user, festival=festival).delete()
        if not deleted:
            try:
                with transaction.atomic():
                    Bookmark.objects.create(user=request.user, festival=festival)
            except IntegrityError:  # 동시에 두 번 눌린 경우
                pass
        return Response({
            'bookmarked': not deleted,
            'bookmark_count': festival.bookmarks.count(),
        })

    @action(detail=False, methods=['get'])
    def map(self, request):
        """지도 마커용: 좌표가 있는 축제만, 페이지 없이 가벼운 필드로."""
        queryset = self.get_queryset().filter(map_x__isnull=False, map_y__isnull=False)
        context = {'today': timezone.localdate()}
        return Response(FestivalMapSerializer(queryset, many=True, context=context).data)

    def get_queryset(self):
        queryset = Festival.objects.prefetch_related('tags').order_by('start_date', 'id')
        if self.action in ('list', 'map'):
            queryset = filter_festivals(queryset, self.request.query_params)
            queryset = self.filter_bookmarked(queryset)
        return queryset

    def filter_bookmarked(self, queryset):
        """?bookmarked=me  내가 찜한 축제만, 최근 찜한 순."""
        bookmarked = self.request.query_params.get('bookmarked')
        if not bookmarked:
            return queryset
        if bookmarked != 'me':
            raise ValidationError({'bookmarked': 'me 만 사용할 수 있습니다.'})
        if not self.request.user.is_authenticated:
            raise NotAuthenticated('로그인이 필요합니다.')
        mine = Bookmark.objects.filter(user=self.request.user, festival=OuterRef('pk'))
        # 찜한 시각이 같으면(연속으로 누른 경우) 나중에 찜한 것(찜 id 큰 것)이 먼저
        return (queryset.annotate(bookmarked_at=Subquery(mine.values('created_at')[:1]),
                                  bookmark_id=Subquery(mine.values('id')[:1]))
                .filter(bookmarked_at__isnull=False).order_by('-bookmarked_at', '-bookmark_id'))


class TagListView(ListAPIView):
    """GET /api/tags/ 테마 태그 목록 (선택 칩용)"""

    queryset = Tag.objects.all()
    serializer_class = TagSerializer
    pagination_class = None


class RegionListView(APIView):
    """GET /api/regions/ 시·도 목록 (선택 칩용)"""

    def get(self, request):
        return Response(REGIONS)


class RegionStatsView(APIView):
    """
    GET /api/regions/stats/  시·도별 축제 수 (전국 지도 색칠용)
        목록과 같은 필터(keyword, tag, month, status)를 쓰고, region 필터는 무시한다.
        17개 시·도를 모두 REGIONS 순서로, 축제가 없으면 0.
    """

    def get(self, request):
        queryset = filter_festivals(Festival.objects.all(), request.query_params, use_region=False)
        counts = dict(queryset.order_by().values_list('region').annotate(count=Count('id', distinct=True)))
        return Response([{'region': region, 'count': counts.get(region, 0)} for region in REGIONS])


class RecommendationView(APIView):
    """
    GET /api/recommendations/?limit=  추천 (기본 12개)
        mode = personalized: 로그인 회원의 선호 지역·테마 + 찜·후기한 축제 기준 맞춤 추천
        mode = popular: 비로그인이거나 선호·찜·후기가 없으면 찜 많은 순 인기 추천
        interests: 찜·후기한 축제에서 많이 나온 지역·테마 (비로그인은 빈 목록)
    """

    def get(self, request):
        user = request.user
        pref = (recommendations.build_preference(user) if user.is_authenticated
                else recommendations.Preference())
        limit = parse_limit(request, default=12)
        results = recommendations.recommend(pref, timezone.localdate(), limit)
        personalized = not pref.is_empty
        return Response({
            'mode': 'personalized' if personalized else 'popular',
            'personalized': personalized,
            'interests': pref.interests(),
            'results': RecommendedFestivalSerializer(
                results, many=True, context=bookmark_context(request)).data,
        })
