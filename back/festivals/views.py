import calendar
from datetime import date

from django.db.models import Q
from django.http import Http404
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.generics import ListAPIView
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ReadOnlyModelViewSet

from .models import REGIONS, Festival, Tag
from .serializers import FestivalDetailSerializer, FestivalListSerializer, TagSerializer

STATUSES = ('ongoing', 'upcoming', 'ended')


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


class FestivalViewSet(ReadOnlyModelViewSet):
    """
    GET /api/festivals/       축제 목록
        ?keyword=  축제 이름·주소 검색
        ?region=   시·도 (여러 개: region=서울&region=부산)
        ?tag=      테마 (여러 개: tag=야경&tag=먹거리 → 하나라도 해당)
        ?month=    YYYY-MM, 해당 월에 하루라도 진행되는 축제 (캘린더)
        ?status=   ongoing(진행 중) / upcoming(예정) / ended(종료)
        ?page=, ?page_size=
    GET /api/festivals/<id>/  축제 상세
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

    def get_queryset(self):
        queryset = Festival.objects.prefetch_related('tags').order_by('start_date', 'id')
        if self.action != 'list':
            return queryset

        params = self.request.query_params

        keyword = params.get('keyword', '').strip()
        if keyword:
            queryset = queryset.filter(Q(title__icontains=keyword) | Q(address__icontains=keyword))

        regions = [r for r in params.getlist('region') if r]
        if regions:
            queryset = queryset.filter(region__in=regions)

        tags = [t for t in params.getlist('tag') if t]
        if tags:
            queryset = queryset.filter(tags__name__in=tags).distinct()

        month = params.get('month')
        if month:
            first, last = parse_month(month)
            # 기간이 그 달과 하루라도 겹치면 포함 (시작 ≤ 말일 그리고 종료 ≥ 1일)
            queryset = queryset.filter(start_date__lte=last, end_date__gte=first)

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


class TagListView(ListAPIView):
    """GET /api/tags/ 테마 태그 목록 (선택 칩용)"""

    queryset = Tag.objects.all()
    serializer_class = TagSerializer
    pagination_class = None


class RegionListView(APIView):
    """GET /api/regions/ 시·도 목록 (선택 칩용)"""

    def get(self, request):
        return Response(REGIONS)
