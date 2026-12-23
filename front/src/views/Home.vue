<script setup>
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'
import { useRouter } from 'vue-router'
import SearchBar from '../components/SearchBar.vue'
import Themes from '../components/Themes.vue'
import { useSession } from '../stores/session'
import { useData } from '../composables/data'
import { get, allFestivals } from '../api'
const router = useRouter(),
  session = useSession()
const { result, loading, error, reload } = useData(
  () => session.key,
  async (_, signal) => {
    const [now, soon, picks] = await Promise.all([
      allFestivals({ status: 'ongoing' }, signal),
      get('festivals/', { status: 'upcoming', page_size: 4 }, signal),
      get('recommendations/', { limit: 12 }, signal),
    ])
    // 상설 행사보다 최근 시작한 축제를 먼저 보여 준다.
    now.sort((a, b) => b.start_date.localeCompare(a.start_date))
    const list = [
      { title: '지금 열리는 축제', status: 'ongoing', items: now.slice(0, 8) },
      { title: '다가오는 축제', status: 'upcoming', items: soon.results },
    ]
    // 추천은 항상 맨 위: 맞춤 추천(로그인 + 선호·찜·후기) 또는 찜 많은 순 인기 추천
    const rec = {
      title: picks.mode === 'personalized' ? '내 취향에 맞는 축제' : '지금 인기 있는 축제',
      items: picks.results,
      slide: true, // 4개씩 보여 주고 옆으로 넘김
    }
    list.unshift(rec)
    return list
  },
)
// 추천 카드 줄: 한 화면(4개)씩 옆으로 넘기고, 끝에 닿으면 처음으로 돌아간다.
// 4초마다 자동으로 넘어가며, 마우스를 올리거나 탭이 가려져 있으면 멈춘다.
const AUTO_MS = 4000
let track = null,
  timer = 0,
  paused = false
function slide(direction) {
  if (!track) return
  const max = track.scrollWidth - track.clientWidth
  let left = track.scrollLeft + direction * track.clientWidth
  if (direction > 0 && track.scrollLeft >= max - 5) left = 0
  else if (direction < 0 && track.scrollLeft <= 5) left = max
  track.scrollTo({ left, behavior: 'smooth' })
}
function startAuto() {
  clearInterval(timer)
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return
  timer = setInterval(() => !paused && !document.hidden && slide(1), AUTO_MS)
}
// 버튼으로 넘기면 타이머를 다시 시작해 바로 또 넘어가지 않게 한다.
function move(direction) {
  slide(direction)
  startAuto()
}
onMounted(startAuto)
onBeforeUnmount(() => clearInterval(timer))

// 메인 그림은 계절(기상청 기준 3개월)마다 바뀐다: assets/theme/hero-spring·summer·autumn·winter
// 그림 파일이 없는 계절은 기본 그림(hero.png)을 그대로 쓴다.
const SEASONS = ['winter', 'winter', 'spring', 'spring', 'spring', 'summer', 'summer', 'summer', 'autumn', 'autumn', 'autumn', 'winter']
const HEROES = import.meta.glob('../assets/theme/hero-*.{webp,png,jpg}', { eager: true, import: 'default' })
const heroOf = (name) => Object.entries(HEROES).find(([path]) => path.includes(`hero-${name}.`))?.[1]
const season = ref(SEASONS[new Date().getMonth()]) // 오늘 날짜는 브라우저(PC) 시계 기준
const heroStyle = computed(() => {
  const file = heroOf(season.value)
  return file ? { '--hero-img': `url(${file})` } : {}
})
// 시연용: 개발 서버(npm run dev)에서만 오른쪽 위에 계절 버튼을 보여 준다. 빌드하면 빠진다.
const SEASON_DEMO = import.meta.env.DEV
const SEASON_NAMES = { spring: '봄', summer: '여름', autumn: '가을', winter: '겨울' }
</script>
<template>
  <main>
    <section class="hero" :class="[season, { me: session.user }]" :style="heroStyle">
      <div v-if="SEASON_DEMO" class="season-demo" role="group" aria-label="시연용 계절 바꾸기">
        <button
          v-for="(name, key) in SEASON_NAMES"
          :key="key"
          type="button"
          :class="{ on: season === key }"
          :aria-pressed="season === key"
          @click="season = key"
        >
          {{ name }}
        </button>
      </div>
      <div class="wrap">
        <h1 v-if="session.user">
          <em>{{ session.user.nickname }}</em
          >님<br />이번에는 어디로 떠날까요?
        </h1>
        <h1 v-else>이번에는<Icon name="spark" /><br />어디로 떠날까요?</h1>
        <p>전국 곳곳에서 열리는 특별한 축제를 만나보세요.</p>
      </div>
    </section>
    <div class="wrap stack">
      <SearchBar /><Themes
        @pick="
          (t) =>
            router.push({
              path: '/festivals',
              query: { tag: t === '전체' ? undefined : t, status: 'all' },
            })
        "
      />
      <LoadState :loading :error @retry="reload">
        <section v-for="group in result" :key="group.title">
          <div class="title">
            <h2>{{ group.title }}</h2>
            <button
              v-if="group.status"
              class="more-link"
              @click="router.push({ path: '/festivals', query: { status: group.status } })"
            >
              전체보기 <Icon name="right" />
            </button>
            <RouterLink v-else class="more-link" :to="session.user ? '/mypage' : '/login'">{{
              session.user ? '취향 설정' : '로그인하고 맞춤 추천 받기'
            }}</RouterLink>
          </div>
          <div
            v-if="group.slide && group.items.length"
            class="slider-wrap"
            @mouseenter="paused = true"
            @mouseleave="paused = false"
            @focusin="paused = true"
            @focusout="paused = false"
          >
            <button class="slider-btn prev" aria-label="이전 추천" @click="move(-1)">
              <Icon name="left" />
            </button>
            <div :ref="(el) => (track = el)" class="slider">
              <FestivalCard v-for="f in group.items" :key="f.id" :f />
            </div>
            <button class="slider-btn next" aria-label="다음 추천" @click="move(1)">
              <Icon name="right" />
            </button>
          </div>
          <div v-else-if="group.items.length" class="grid4">
            <FestivalCard v-for="f in group.items" :key="f.id" :f />
          </div>
          <p v-else class="empty-box">현재 표시할 축제가 없어요.</p>
        </section></LoadState
      >
    </div>
  </main>
</template>
