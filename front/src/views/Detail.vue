<script setup>
import { useRoute } from 'vue-router'
import { get } from '../api'
import { useData, dates, state, copy, feeLabel } from '../composables/data'
import Bookmark from '../components/Bookmark.vue'
import PostRow from '../components/PostRow.vue'
import KakaoMap from '../components/KakaoMap.vue'
const id = useRoute().params.id
const {
  result: f,
  loading,
  error,
  reload,
} = useData(
  () => id,
  async (_, signal) => {
    const [item, reviews, similar] = await Promise.all([
      get('festivals/' + id + '/', {}, signal),
      get('posts/', { category: 'review', festival: id, page_size: 3 }, signal),
      get('festivals/' + id + '/similar/', {}, signal),
    ])
    const points =
      item.map_y != null && item.map_x != null ? [{ ...item, lat: item.map_y, lng: item.map_x }] : []
    const link =
      'https://map.kakao.com/link/' +
      (points.length
        ? 'to/' + encodeURIComponent(item.title) + ',' + item.map_y + ',' + item.map_x
        : 'search/' + encodeURIComponent(item.address))
    return { ...item, reviews, similar, points, link }
  },
)
function share() {
  copy(location.href)
}
</script>
<template>
  <main class="wrap page">
    <LoadState :loading :error @retry="reload">
      <div class="crumb">
        <RouterLink to="/festivals">축제 찾기</RouterLink><Icon name="right" />{{ f.region
        }}<Icon name="right" />{{ f.title }}
      </div>
      <section class="detail-top">
        <div class="photo"><Photo :src="f.image_url" :alt="f.title" /></div>
        <div class="detail-info">
          <span class="status" :data-status="state(f)">{{ state(f) }}</span>
          <h1>{{ f.title }}</h1>
          <div class="tag-row">
            <RouterLink
              v-for="tag in f.tags"
              :key="tag"
              :to="{ path: '/festivals', query: { tag, status: 'all' } }"
              ><span>#{{ tag }}</span></RouterLink
            >
          </div>
          <dl class="info-list">
            <div>
              <dt><Icon name="calendar" />기간</dt>
              <dd>{{ dates(f) }}</dd>
            </div>
            <div v-if="f.play_time">
              <dt><Icon name="clock" />시간</dt>
              <dd class="pre">{{ f.play_time }}</dd>
            </div>
            <div v-if="f.fee">
              <dt><Icon name="ticket" />요금</dt>
              <dd class="pre">
                <!-- 원문이 태그와 같으면("무료") 같은 말이 두 번 보이지 않게 태그 생략 -->
                <span v-if="feeLabel(f) && f.fee.replace(/\s/g, '') !== feeLabel(f).replace(/\s/g, '')"
                  :class="['reason r', f.fee_type]"
                  >{{ feeLabel(f) }}</span
                >{{ f.fee }}
              </dd>
            </div>
            <div v-if="f.event_place">
              <dt><Icon name="flag" />장소</dt>
              <dd>{{ f.event_place }}</dd>
            </div>
            <div>
              <dt><Icon name="pin" />주소</dt>
              <dd>{{ f.address }}</dd>
            </div>
            <div v-if="f.tel">
              <dt><Icon name="phone" />문의</dt>
              <dd>
                <a :href="'tel:' + f.tel.replace(/[^0-9+]/g, '')">{{ f.tel }}</a>
              </dd>
            </div>
          </dl>
          <div class="detail-actions">
            <Bookmark :f detail /><button class="line" @click="share"><Icon name="share" />공유</button
            ><a class="solid" :href="f.link" target="_blank" rel="noopener"
              ><Icon name="route" />카카오맵 길찾기</a
            >
          </div>
        </div>
      </section>
      <div class="detail-body">
        <div>
          <section class="block">
            <h2>축제 소개</h2>
            <p class="overview">{{ f.overview || '등록된 소개가 없어요.' }}</p>
            <p class="meta">출처: 한국관광공사</p>
          </section>
          <section v-if="f.program" class="block">
            <h2>프로그램</h2>
            <p class="overview">{{ f.program }}</p>
          </section>
          <section class="block">
            <h2>위치</h2>
            <KakaoMap :points="f.points" :query="f.address || f.title" />
            <div class="map-addr">
              {{ f.address }}<button @click="copy(f.address)">주소 복사</button>
            </div>
          </section>
          <section class="block">
            <div class="block-head">
              <h2>
                축제 후기 <small>{{ f.reviews.count }}</small>
              </h2>
              <RouterLink class="btn-red" :to="'/community/write?festival=' + id">후기 쓰기</RouterLink>
            </div>
            <PostRow v-for="p in f.reviews.results" :key="p.id" :post="p" />
            <p class="empty-box" v-if="!f.reviews.count">첫 후기를 남겨주세요.</p>
            <RouterLink class="more-link" :to="'/community?festival=' + id">후기 모두 보기 ›</RouterLink>
          </section>
        </div>
        <aside class="aside-card">
          <h3>비슷한 축제</h3>
          <FestivalCard v-for="other in f.similar" :key="other.id" :f="other" compact />
          <p v-if="!f.similar.length">비슷한 축제가 아직 없어요.</p>
        </aside>
      </div></LoadState
    >
  </main>
</template>
