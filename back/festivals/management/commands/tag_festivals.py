"""
축제 fixture 에 테마 태그를 다시 매긴다 (API 호출 없음).
festivals/tagging.py 의 키워드 규칙을 고친 뒤 실행:
    python manage.py tag_festivals
"""

import collections
import json
from pathlib import Path

from django.core.management.base import BaseCommand

from festivals.tagging import TAG_RULES, apply_tags

DEFAULT_FIXTURE = Path(__file__).resolve().parents[2] / 'fixtures' / 'festivals.json'


class Command(BaseCommand):
    help = '축제 fixture 의 테마 태그를 키워드 규칙으로 다시 분류합니다.'

    def add_arguments(self, parser):
        parser.add_argument('--fixture', default=str(DEFAULT_FIXTURE))

    def handle(self, *args, **options):
        path = Path(options['fixture'])
        rows = apply_tags(json.loads(path.read_text(encoding='utf-8')))
        path.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')

        names = {rule['pk']: rule['name'] for rule in TAG_RULES}
        festivals = [r['fields'] for r in rows if r['model'] == 'festivals.festival']
        counter = collections.Counter(names[pk] for f in festivals for pk in f['tags'])
        untagged = sum(1 for f in festivals if not f['tags'])
        self.stdout.write(self.style.SUCCESS(f'{path.name}: 축제 {len(festivals)}건 태그 갱신'))
        for name, count in counter.most_common():
            self.stdout.write(f'  #{name}: {count}')
        self.stdout.write(f'  태그 없음: {untagged}')
