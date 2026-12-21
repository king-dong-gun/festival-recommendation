from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import FestivalViewSet, RecommendationView, RegionListView, TagListView

router = DefaultRouter()
router.include_root_view = False
router.register('festivals', FestivalViewSet, basename='festival')

urlpatterns = [
    path('', include(router.urls)),
    path('tags/', TagListView.as_view(), name='tag-list'),
    path('regions/', RegionListView.as_view(), name='region-list'),
    path('recommendations/', RecommendationView.as_view(), name='recommendations'),
]
