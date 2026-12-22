<script setup>
import { useRoute, useRouter } from 'vue-router'
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useSession } from '../stores/session'
import { months, monthLabel, asArray, currentMonth } from '../composables/data'
const session = useSession(),
  route = useRoute(),
  router = useRouter()
const region = ref(''),
  month = ref(''),
  keyword = ref('')
watch(
  () => route.query,
  (q) => {
    region.value = asArray(q.region)[0] || ''
    month.value = q.month || ''
    keyword.value = q.keyword || ''
  },
  { immediate: true },
)

// 지역·월 선택: 기본 select 대신 버튼 + 팝오버(격자)로 고른다. 한 번에 하나만 열린다.
const open = ref(''), // '' | 'region' | 'month'
  fields = { region: ref(null), month: ref(null) }
const regionRef = fields.region,
  monthRef = fields.month
function outside(e) {
  if (!fields[open.value]?.value?.contains(e.target)) close()
}
function toggle(name) {
  if (open.value === name) return close()
  if (name === 'month') year.value = Number((month.value || currentMonth()).slice(0, 4))
  open.value = name
  document.addEventListener('pointerdown', outside)
}
function close() {
  open.value = ''
  document.removeEventListener('pointerdown', outside)
}
onBeforeUnmount(close)

function pickRegion(value) {
  region.value = value
  close()
}

// 축제 월: 날짜가 아니라 달을 고르므로 연도 + 12개월 격자.
// 고를 수 있는 범위는 months(오늘 기준 앞뒤 2년)와 같다.
const year = ref(0)
const minYear = Number(months[0].slice(0, 4)),
  maxYear = Number(months.at(-1).slice(0, 4))
const shift = (m, n) => {
  const d = new Date(m + '-01')
  d.setUTCMonth(d.getUTCMonth() + n)
  return d.toISOString().slice(0, 7)
}
const grid = computed(() =>
  Array.from({ length: 12 }, (_, i) => {
    const value = year.value + '-' + String(i + 1).padStart(2, '0')
    return {
      value,
      label: i + 1 + '월',
      on: value === month.value,
      now: value === currentMonth(),
      off: !months.includes(value),
    }
  }),
)
// 이전 달·다음 달은 고른 달(없으면 이번 달) 기준. 팝오버는 열어 둔 채 연도 화면만 따라간다.
const quick = computed(() => {
  const base = month.value || currentMonth(),
    prev = shift(base, -1),
    next = shift(base, 1)
  return [
    { label: '이전 달', value: prev, stay: true, off: !months.includes(prev) },
    { label: '이번 달', value: currentMonth(), on: month.value === currentMonth() },
    { label: '다음 달', value: next, stay: true, off: !months.includes(next) },
    { label: '초기화', value: '' },
  ]
})
function pickMonth(value, stay = false) {
  month.value = value
  if (stay) year.value = Number(value.slice(0, 4))
  else close()
}

function submit() {
  close()
  const query = {
    ...route.query,
    region: region.value || undefined,
    month: month.value || undefined,
    keyword: keyword.value.trim() || undefined,
    page: undefined,
  }
  if (region.value && asArray(route.query.region)[0] === region.value) query.region = route.query.region
  if (route.path === '/') query.status = 'all'
  router.push({ path: '/festivals', query })
}
</script>
<template>
  <form id="search" @submit.prevent="submit">
    <div ref="regionRef" class="field" @keydown.esc="close">
      <button
        type="button"
        class="field-btn"
        aria-haspopup="dialog"
        :aria-expanded="open === 'region'"
        aria-label="지역 선택"
        @click="toggle('region')"
      >
        <Icon name="pin" /><span class="field-text">{{ region || '전국 어디든' }}</span
        ><Icon name="down" />
      </button>
      <div v-if="open === 'region'" class="pick-pop" role="dialog" aria-label="지역 선택">
        <strong class="pick-title">어디로 갈까요?</strong>
        <div class="pick-grid region-grid">
          <button type="button" :class="{ on: !region }" @click="pickRegion('')">전국</button>
          <button
            v-for="r in session.regions"
            :key="r"
            type="button"
            :class="{ on: r === region }"
            :aria-pressed="r === region"
            @click="pickRegion(r)"
          >
            {{ r }}
          </button>
        </div>
      </div>
    </div>
    <div ref="monthRef" class="field" @keydown.esc="close">
      <button
        type="button"
        class="field-btn"
        aria-haspopup="dialog"
        :aria-expanded="open === 'month'"
        aria-label="축제 월 선택"
        @click="toggle('month')"
      >
        <Icon name="calendar" /><span class="field-text">{{
          month ? monthLabel(month) : '언제 갈까요?'
        }}</span
        ><Icon name="down" />
      </button>
      <div v-if="open === 'month'" class="pick-pop" role="dialog" aria-label="축제 월 선택">
        <div class="month-head">
          <button type="button" aria-label="이전 해" :disabled="year <= minYear" @click="year--">
            <Icon name="left" />
          </button>
          <strong>{{ year }}년</strong>
          <button type="button" aria-label="다음 해" :disabled="year >= maxYear" @click="year++">
            <Icon name="right" />
          </button>
        </div>
        <div class="month-quick">
          <button
            v-for="q in quick"
            :key="q.label"
            type="button"
            :class="{ on: q.on }"
            :disabled="q.off"
            @click="pickMonth(q.value, q.stay)"
          >
            {{ q.label }}
          </button>
        </div>
        <div class="pick-grid">
          <button
            v-for="m in grid"
            :key="m.value"
            type="button"
            :class="{ on: m.on, now: m.now }"
            :disabled="m.off"
            :aria-pressed="m.on"
            @click="pickMonth(m.value)"
          >
            {{ m.label }}
          </button>
        </div>
      </div>
    </div>
    <label class="keyword"
      ><input
        type="search"
        v-model="keyword"
        placeholder="축제명, 지역명으로 검색"
        aria-label="축제명 또는 지역명"
    /></label>
    <button type="submit" aria-label="검색하기"><Icon name="search" />검색하기</button>
  </form>
</template>
