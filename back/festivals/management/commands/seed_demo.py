"""
시연용 예시 회원·찜·후기를 만든다. (인기 추천과 찜·후기 기반 맞춤 추천이 화면에서 보이도록)

    python manage.py seed_demo            # 이미 있으면 건너뜀
    python manage.py seed_demo --reset    # 예시 회원(demo01~06)과 그 데이터를 지우고 다시 만듦

축제는 실행하는 날 기준으로 진행 중·예정인 축제에서 고르므로, 언제 실행해도 추천에 반영된다.
예시 회원 비밀번호는 모두 DEMO_PASSWORD.
"""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import DurationField, ExpressionWrapper, F, Q
from django.utils import timezone

from community.models import Comment, Post
from community.services import remove_user_content
from festivals.models import Bookmark, Festival, Tag
from festivals.recommendations import LONG_DAYS

DEMO_PASSWORD = 'festa2026!'

# username, nickname, 선호 지역, 선호 테마, 찜할 축제 조건(지역, 테마) 목록
PERSONAS = [
    ('demo01', '축제러버', ['서울'], ['야경', '음악·공연'], [('서울', '야경'), ('부산', None)]),
    ('demo02', '겨울여행자', ['강원'], ['겨울'], [(None, '겨울')]),
    ('demo03', '부산갈매기', ['부산'], ['바다·물', '먹거리'], [('부산', None), (None, '먹거리')]),
    ('demo04', '맛집탐방러', [], [], [(None, '먹거리')]),  # 선호 없이 찜만으로 맞춤 추천되는 예
    ('demo05', '가족나들이', ['경기'], ['체험·가족'], [(None, '체험·가족')]),
    ('demo06', '서울토박이', ['서울'], [], [('서울', None)]),
]
BOOKMARKS_PER_RULE = 3

REVIEW_TEXT = (
    '생각보다 볼거리가 많아서 시간 가는 줄 몰랐어요. 저녁에 가니 분위기가 훨씬 좋았고, '
    '주말에는 사람이 많으니 조금 일찍 가는 걸 추천해요. 내년에도 또 가고 싶어요!'
)
COMMENTS = ['저도 가 보고 싶었는데 후기 감사해요!', '주차는 어디에 하셨어요?', '사진 보니 꼭 가야겠네요.']


class Command(BaseCommand):
    help = '시연용 예시 회원(demo01~06)과 찜·후기·댓글·좋아요를 만듭니다.'

    def add_arguments(self, parser):
        parser.add_argument('--reset', action='store_true', help='예시 회원과 그 데이터를 지우고 다시 만듭니다.')

    @transaction.atomic
    def handle(self, *args, **options):
        User = get_user_model()
        usernames = [p[0] for p in PERSONAS]
        existing = User.objects.filter(username__in=usernames)
        if existing.exists():
            if not options['reset']:
                self.stdout.write('예시 회원이 이미 있어요. 다시 만들려면 --reset 을 붙여 주세요.')
                return
            for user in existing:
                remove_user_content(user)
                user.delete()

        today = timezone.localdate()
        upcoming = Festival.objects.filter(end_date__gte=today).order_by('start_date', 'pk')
        ended = Festival.objects.filter(end_date__lt=today).order_by('-end_date', 'pk')
        tags = {tag.name: tag for tag in Tag.objects.all()}

        def pick(queryset, region, tag, count):
            if region:
                queryset = queryset.filter(region=region)
            if tag:
                queryset = queryset.filter(tags=tags[tag])
            return list(queryset.distinct()[:count])

        # 여러 회원이 함께 찜하는 '인기' 축제 (진행 중·예정인 야경·겨울 축제, 상설 행사 제외)
        length = ExpressionWrapper(F('end_date') - F('start_date'), output_field=DurationField())
        hot = list(upcoming.annotate(length=length).filter(length__lte=timedelta(days=LONG_DAYS))
                   .filter(Q(tags=tags['야경']) | Q(tags=tags['겨울'])).distinct()[:2])

        users, reviews = [], []
        for i, (username, nickname, regions, tag_names, rules) in enumerate(PERSONAS, start=1):
            user = User.objects.create_user(
                username=username, password=DEMO_PASSWORD, email=f'{username}@example.com',
                name=nickname, nickname=nickname, preferred_regions=regions,
                terms_agreed_at=timezone.now(), privacy_agreed_at=timezone.now(),
            )
            user.preferred_tags.set([tags[name] for name in tag_names])
            users.append(user)

            festivals = [f for region, tag in rules for f in pick(upcoming, region, tag, BOOKMARKS_PER_RULE)]
            if username != 'demo04':  # demo04 는 먹거리 찜만 있는 회원으로 둔다
                festivals += hot[:1] if i % 2 else hot
            for festival in dict.fromkeys(festivals):  # 순서 유지 중복 제거
                Bookmark.objects.get_or_create(user=user, festival=festival)

            # 취향에 맞는 지난 축제 후기 1개
            region, tag = rules[0]
            past = pick(ended, region, tag, 1) or pick(ended, None, None, 1)
            if past:
                reviews.append(Post.objects.create(
                    author=user, category=Post.REVIEW, festival=past[0],
                    title=f'{past[0].title} 다녀왔어요', content=REVIEW_TEXT))

        Post.objects.create(author=users[0], category=Post.FREE, title='이번 주말 같이 갈 만한 축제 추천해 주세요',
                            content='서울 근처에서 야경 보기 좋은 축제 있으면 알려 주세요!')

        # 후기마다 다른 회원의 좋아요·댓글
        for n, post in enumerate(reviews):
            others = [u for u in users if u.pk != post.author_id]
            post.like_users.set(others[: (n % 4) + 1])
            Comment.objects.create(post=post, author=others[0], content=COMMENTS[n % len(COMMENTS)])

        self.stdout.write(self.style.SUCCESS(
            f'예시 회원 {len(users)}명, 찜 {Bookmark.objects.filter(user__in=users).count()}개, '
            f'후기 {len(reviews)}개를 만들었어요. 비밀번호: {DEMO_PASSWORD}'))
