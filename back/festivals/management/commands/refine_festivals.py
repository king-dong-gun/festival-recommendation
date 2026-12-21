"""
저장된 축제 fixture 를 다시 정리한다 (API 호출 없음).
    - 지역: 주소 기준으로 다시 판정 (광주·전남 분리, 지역 코드 오입력 보정)
    - 이미지: http → https
    - 테마 태그: festivals/tagging.py 키워드 규칙으로 다시 분류

festivals/cleaning.py 나 tagging.py 의 규칙을 고친 뒤 실행:
    python manage.py refine_festivals
"""

import collections
import json
from pathlib import Path

from django.core.management.base import BaseCommand

from festivals.cleaning import normalize_image_url, region_from_address
from festivals.tagging import TAG_RULES, apply_tags

DEFAULT_FIXTURE = Path(__file__).resolve().parents[2] / 'fixtures' / 'festivals.json'


class Command(BaseCommand):
    help = '축제 fixture 의 지역·이미지 주소·테마 태그를 다시 정리합니다.'

    def add_arguments(self, parser):
        parser.add_argument('--fixture', default=str(DEFAULT_FIXTURE))

    def handle(self, *args, **options):
        path = Path(options['fixture'])
        rows = json.loads(path.read_text(encoding='utf-8'))

        region_changes = collections.Counter()
        image_changes = 0
        for row in rows:
            if row['model'] != 'festivals.festival':
                continue
            fields = row['fields']
            region = region_from_address(fields.get('address')) or fields['region']
            if region != fields['region']:
                region_changes[f"{fields['region']} → {region}"] += 1
                fields['region'] = region
            image = normalize_image_url(fields.get('image_url'))
            if image != fields.get('image_url'):
                image_changes += 1
                fields['image_url'] = image

        rows = apply_tags(rows)
        path.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')

        festivals = [r['fields'] for r in rows if r['model'] == 'festivals.festival']
        self.stdout.write(self.style.SUCCESS(f'{path.name}: 축제 {len(festivals)}건 정리 완료'))
        self.stdout.write(f'  지역 변경: {sum(region_changes.values())}건')
        for change, count in region_changes.most_common():
            self.stdout.write(f'    {change}: {count}')
        self.stdout.write(f'  이미지 https 변경: {image_changes}건')

        names = {rule['pk']: rule['name'] for rule in TAG_RULES}
        counter = collections.Counter(names[pk] for f in festivals for pk in f['tags'])
        self.stdout.write('  태그: ' + ', '.join(f'#{n} {c}' for n, c in counter.most_common())
                          + f" / 태그 없음 {sum(1 for f in festivals if not f['tags'])}")
