<script setup>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import svg from '../assets/korea-regions.svg?raw'
import { useSession } from '../stores/session'
import { get, allFestivals } from '../api'
import { monthLabel, currentMonth, today, useData, redirectLogin } from '../composables/data'
import FilterPick from '../components/FilterPick.vue'
import KakaoMap from '../components/KakaoMap.vue'
const regions = Array.from(
  new DOMParser().parseFromString(svg, 'image/svg+xml').querySelectorAll('path'),
  (p) => ({
    name: p.id,
    x: +p.getAttribute('data-cx'),
    y: +p.getAttribute('data-cy'),
    path: p.getAttribute('d'),
  }),
)
const route = useRoute(),
  router = useRouter(),
  session = useSession()
const calendar = computed(() => route.query.view === 'calendar')
const saved = computed(() => session.key && route.query.saved === '1')
const month = computed(() =>
  /^\d{4}-(0[1-9]|1[012])$/.test(route.query.month) ? route.query.month : currentMonth(),
)
const calendarRegion = computed(() =>
  regions.some((r) => r.name === route.query.region) ? route.query.region : '',
)
const region = computed(() => calendarRegion.value || '서울')
const options = (all, names) => [
  { value: '', label: all },
  ...names.map((name) => ({ value: name, label: name })),
]
const picked = computed(() => route.query.day || '')
function set(q) {
  router.replace({ query: { ...route.query, day: undefined, ...q } })
}
function shift(diff) {
  const d = new Date(month.value + '-01')
  d.setUTCMonth(d.getUTCMonth() + diff)
  set({ month: d.toISOString().slice(0, 7) })
}
const {
  result: data,
  loading,
  error,
  reload,
} = useData([month, saved, () => route.query.tag], async ([m, mine, tag], signal) => {
  const params = { month: m, bookmarked: mine ? 'me' : undefined, tag }
  // 달력과 지도 모두 같은 월의 전체 목록을 이용한다.
  const items = await allFestivals(params, signal)
  const counts = {}
  for (const f of items) counts[f.region] = (counts[f.region] || 0) + 1
  const now = today()
  const rank = (f) => (f.end_date < now ? 2 : f.start_date > now ? 1 : 0)
  items.sort((a, b) => rank(a) - rank(b) || a.start_date.localeCompare(b.start_date))
  return { counts, items, month: m }
})
const schedule = computed(() => {
  const { month: m, items } = data.value
  const filtered = calendarRegion.value
    ? items.filter((f) => f.region === calendarRegion.value)
    : items
  const long = filtered.filter(
    (f) => (Date.parse(f.end_date) - Date.parse(f.start_date)) / 86400000 + 1 > 31,
  )
  const short = filtered.filter((f) => !long.includes(f))
  const d = new Date(m + '-01')
  const offset = d.getUTCDay()
  d.setUTCMonth(d.getUTCMonth() + 1, 0)
  const days = Array.from({ length: d.getUTCDate() }, (_, i) => {
    const date = m + '-' + String(i + 1).padStart(2, '0')
    return { date, items: short.filter((f) => f.start_date <= date && f.end_date >= date) }
  })
  return { offset, days, long, short }
})
// 마커 좌표만 별도로 받아 월/테마가 같으면 시도 변경 시에도 재사용한다.
const {
  result: markers,
  loading: loadingMap,
  error: mapError,
  reload: retryMap,
} = useData([month, saved, () => route.query.tag], ([m, mine, tag], signal) =>
  get('festivals/map/', { month: m, bookmarked: mine ? 'me' : undefined, tag }, signal),
)
const points = computed(() => markers.value?.filter((p) => p.region === region.value) ?? [])
const list = computed(() =>
  calendar.value
    ? schedule.value.days.find((d) => d.date === picked.value)?.items || schedule.value.short
    : data.value.items.filter((f) => f.region === region.value),
)
function toggleSaved() {
  if (!session.key) return redirectLogin(router)
  set({ saved: saved.value ? undefined : 1 })
}
function color(v) {
  return !v ? '#f1f2f5' : v < 3 ? '#ffdecb' : v < 7 ? '#ffb28d' : v < 15 ? '#ff9065' : '#ff6839'
}
</script>
<template>
  <main class="wrap page">
    <div class="page-head">
      <h1>축제 둘러보기</h1>
      <div class="view-toggle">
        <button :aria-pressed="!calendar" @click="set({ view: undefined })">
          <Icon name="map" />지도로 보기</button
        ><button :aria-pressed="calendar" @click="set({ view: 'calendar' })">
          <Icon name="calendar" />달력으로 보기
        </button>
      </div>
    </div>
    <div class="explore-filters">
      <div class="d-flex align-items-center gap-2">
        <button aria-label="이전 달" @click="shift(-1)"><Icon name="left" /></button
        ><button @click="set({ month: currentMonth() })">{{ monthLabel(month) }}</button
        ><button aria-label="다음 달" @click="shift(1)"><Icon name="right" /></button>
      </div>
      <FilterPick
        v-if="calendar"
        title="지역 선택"
        icon="pin"
        :value="calendarRegion"
        :options="options('전체 지역', session.regions)"
        @select="set({ region: $event || undefined, day: picked || undefined })"
      />
      <FilterPick
        title="테마 선택"
        icon="tag"
        layout="theme"
        :value="$route.query.tag || ''"
        :options="options('전체 테마', session.tags)"
        @select="set({ tag: $event || undefined, day: picked || undefined })"
      />
      <button class="toggle-chip" :aria-pressed="!!saved" @click="toggleSaved">
        <Icon name="heart" />찜한 축제만
      </button>
    </div>
    <LoadState :loading="loading && !data" :error @retry="reload"
      ><div class="explore" :aria-busy="loading">
        <section class="board">
          <template v-if="!calendar"
            ><div class="map">
              <svg viewBox="0 0 440 406" aria-label="전국 시도별 축제 수">
                <path
                  v-for="r in regions"
                  :key="r.name"
                  :d="r.path"
                  :class="{ on: r.name === region }"
                  :style="{ '--c': color(data.counts[r.name]) }"
                  @click="set({ region: r.name })"
                >
                  <title>{{ r.name }} {{ data.counts[r.name] || 0 }}개</title>
                </path>
              </svg>
              <span
                v-for="r in regions"
                :key="'label' + r.name"
                class="pin"
                :data-region="r.name"
                :class="{ on: region === r.name }"
                :style="{ left: (r.x / 440) * 100 + '%', top: (r.y / 406) * 100 + '%' }"
                >{{ r.name }}<b>{{ data.counts[r.name] || 0 }}</b></span
              >
            </div>
            <div class="chips">
              <button
                v-for="r in session.regions"
                :key="r"
                class="chip"
                :aria-pressed="region === r"
                @click="set({ region: r })"
              >
                {{ r }} {{ data.counts[r] || 0 }}
              </button>
            </div>
            <div class="marker-block">
              <h2>{{ region }} 축제 지도</h2>
              <LoadState :loading="loadingMap && !markers" :error="mapError" @retry="retryMap">
                <KakaoMap :query="region + ' 축제'" :points="points" />
              </LoadState></div
          ></template>
          <template v-else
            ><div class="cal-head">
              <h2>{{ monthLabel(data.month) }}</h2>
              <button @click="set({ month: currentMonth(), day: today() })">오늘</button>
            </div>
            <div class="cal">
              <b v-for="day in '일월화수목금토'" :key="day">{{ day }}</b><span
                v-for="n in schedule.offset"
                :key="'x' + n"
              ></span
              ><button
                v-for="(d, i) in schedule.days"
                :key="d.date"
                :class="{ today: d.date === today(), dim: d.date < today() }"
                :aria-pressed="picked === d.date"
                @click="set({ day: picked === d.date ? undefined : d.date })"
              >
                {{ i + 1 }}<small v-if="d.items.length">{{ d.items.length }}개</small>
              </button>
            </div>
            <details v-if="schedule.long.length" class="permanent">
              <summary>
                <Icon name="calendar" />
                <span class="permanent-copy">
                  <strong>상시 행사 <span>{{ schedule.long.length }}개</span></strong>
                  <small>31일 넘게 진행되는 축제예요.</small>
                </span>
                <Icon name="down" />
              </summary>
              <div class="side-items" role="region" aria-label="상시 행사 목록" tabindex="0">
                <FestivalCard v-for="f in schedule.long" :key="f.id" :f compact />
              </div>
            </details>
          </template>
        </section>
        <section class="side">
          <div class="side-head">
            <h2>
              {{ calendar ? picked || '이달의' : region }} 축제 <em>{{ list.length }}</em>
            </h2>
          </div>
          <div class="side-items"><FestivalCard v-for="f in list" :key="f.id" :f compact /></div>
          <p v-if="!list.length" class="empty-box">해당 조건의 축제가 없어요.</p>
          <RouterLink
            class="more"
            :to="{
              path: '/festivals',
              query: {
                month,
                region: calendar ? calendarRegion || undefined : region,
                status: 'all',
                tag: $route.query.tag,
                bookmarked: saved ? 'me' : undefined,
              },
            }"
            >목록으로 보기 ›</RouterLink
          >
        </section>
      </div></LoadState
    >
  </main>
</template>
