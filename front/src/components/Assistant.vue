<script setup>
// 축제 도우미 (LLM 챗봇). 오른쪽 아래 버튼으로 여닫고, 페이지는 뒤에 그대로 둔다.
// POST /api/assistant/ { message, filters, location } → { reply, chips, festivals, notes, suggestions, filters }
// '가까운 순'을 물으면 서버가 need_location 으로 답하고, 그때만 브라우저 위치를 받아 다시 묻는다.
// 위치는 이 화면에서만 들고 있고 서버는 거리 계산에만 쓴다 (LLM 에 보내지 않음).
// 대화(와 창이 열려 있었는지)는 서버에 저장하지 않고 이 탭의 sessionStorage 에만 둔다: 새로고침해도 남고, 탭을 닫거나 로그인·로그아웃하면 지워진다.
import { ref, nextTick, watch } from 'vue'
import { useRoute, RouterLink } from 'vue-router'
import { post } from '../api'
import { useSession } from '../stores/session'
import { dates, state, feeLabel } from '../composables/data'
import ShareButton from './ShareButton.vue'

const MAX = 200
const NO_LOCATION = '위치를 확인하지 못해 가까운 순으로 찾을 수 없어요. 브라우저에서 위치 권한을 허용하거나 지역을 말해 주세요.'
const EXAMPLES = [
  { text: '이번 주말에 갈 만한 무료 축제' },
  { text: '부산 야경 축제 추천해줘' },
  { text: '아이랑 갈 만한 체험 축제' },
  { text: '서울에서 부산으로 1박 2일 축제 여행 일정 짜줘' },
  { text: '내가 찜한 축제와 비슷한 축제', login: true },
]
const session = useSession(),
  route = useRoute()
const open = ref(false),
  input = ref(''),
  loading = ref(false),
  messages = ref([]),
  filters = ref(null),
  location = ref(null),
  body = ref(),
  field = ref()

// 대화 보관 (위치는 담지 않음). owner 는 토큰을 그대로 두지 않으려고 짧게 바꾼 값
const STORE = 'festival-assistant',
  KEEP = 40
function owner() {
  const key = session.key || ''
  let hash = 0
  for (const c of key) hash = (hash * 31 + c.charCodeAt(0)) | 0
  return key ? String(hash) : 'guest'
}
function restore() {
  try {
    const saved = JSON.parse(sessionStorage.getItem(STORE))
    if (saved?.owner !== owner()) return
    const list = saved.messages || []
    if (list[list.length - 1]?.role === 'user') list.pop() // 답을 받기 전에 새로고침한 질문은 뺀다
    messages.value = list
    filters.value = saved.filters || null
    open.value = !!saved.open
    if (open.value) scrollEnd()
  } catch {
    sessionStorage.removeItem(STORE)
  }
}
function save() {
  try {
    const kept = messages.value.slice(-KEEP)
    sessionStorage.setItem(STORE, JSON.stringify({ owner: owner(), open: open.value, messages: kept, filters: filters.value }))
  } catch {
    // 저장 공간이 모자라도 대화는 그대로 이어 간다
  }
}
restore()
watch([messages, filters, open], save, { deep: true })
// 로그인·로그아웃하면 다른 사람의 대화가 보이지 않게 비운다
watch(
  () => session.key,
  () => {
    messages.value = []
    filters.value = null
    sessionStorage.removeItem(STORE)
  },
)

const district = (f) => f.address?.split(' ')[1] || ''
const km = (f) => f.reasons?.find((r) => r.endsWith('km'))  // 가까운 순일 때 접힌 줄에도 거리 표시
const mapLink = (f) =>
  'https://map.kakao.com/link/' +
  (f.map_y != null && f.map_x != null
    ? 'to/' + encodeURIComponent(f.title) + ',' + f.map_y + ',' + f.map_x
    : 'search/' + encodeURIComponent(f.address || f.title))

async function scrollEnd() {
  await nextTick()
  body.value?.scrollTo({ top: body.value.scrollHeight, behavior: 'smooth' })
}
function toggle() {
  open.value = !open.value
  if (open.value) {
    nextTick(() => field.value?.focus())
    if (messages.value.length) scrollEnd() // 이어 온 대화가 있으면 마지막 답으로
  }
}
function reset() {
  messages.value = []
  filters.value = null
  input.value = ''
  field.value?.focus()
}
function myLocation() {
  return new Promise((resolve) => {
    if (!navigator.geolocation) return resolve(null)
    navigator.geolocation.getCurrentPosition(
      (p) => resolve({ lat: p.coords.latitude, lng: p.coords.longitude }),
      () => resolve(null),
      { timeout: 10000, maximumAge: 10 * 60 * 1000 },
    )
  })
}
function failText(e) {
  const status = e.response?.status
  if (status === 429) return '질문이 너무 많아요. 잠시 후 다시 물어봐 주세요.'
  if (status === 400) return Object.values(e.response.data).flat().join(' ')
  if (status === 503) return '도우미가 잠시 쉬고 있어요. 조금 뒤에 다시 물어봐 주세요.'
  return e.response ? '답을 만들지 못했어요. 다시 물어봐 주세요.' : '서버에 연결할 수 없어요.'
}
// 길찾기·일정은 외부 API 를 여러 번 불러서 3초가 지나면 안내를 띄운다
const WAITS = [
  [/일정|코스|여행\s*계획|\d\s*박|당일치기/, '일정을 짜는 중이에요'],
  [/가는\s*(방법|길|법)|버스|교통|지하철|주차|어떻게\s*가/, '길을 찾는 중이에요'],
]
// 일정·주변 정보 항목 링크: 축제는 사이트 안 상세(/festivals/1), 장소는 카카오맵 새 창
const placeTag = (p) => (!p.url ? 'div' : p.url.startsWith('/') ? RouterLink : 'a')
const placeAttrs = (p) =>
  !p.url ? {} : p.url.startsWith('/') ? { to: p.url } : { href: p.url, target: '_blank', rel: 'noopener' }
const waitText = ref('')
let waitTimer
async function ask(text = input.value) {
  const message = text.trim().slice(0, MAX)
  if (!message || loading.value) return
  input.value = ''
  messages.value.push({ role: 'user', text: message })
  loading.value = true
  waitText.value = ''
  const wait = WAITS.find(([words]) => words.test(message))
  if (wait) waitTimer = setTimeout(() => (waitText.value = wait[1]), 3000)
  scrollEnd()
  try {
    let data = await post('assistant/', { message, filters: filters.value, location: location.value })
    if (data.need_location) {
      location.value = await myLocation()
      // 위치를 붙여 같은 조건으로 다시 묻는다 (reuse: 서버가 LLM 을 다시 부르지 않음)
      data = location.value
        ? await post('assistant/', { message, filters: data.filters, location: location.value, reuse: true })
        : { ...data, reply: NO_LOCATION }
    }
    filters.value = data.filters || null
    messages.value.push({ role: 'bot', ...data })
  } catch (e) {
    messages.value.push({ role: 'bot', error: true, reply: failText(e) })
  } finally {
    clearTimeout(waitTimer)
    waitText.value = ''
    loading.value = false
    scrollEnd()
  }
}
// 가장 최근 답의 이어서 물어볼 칩만 입력창 위에 보여 준다
const lastSuggestions = () => {
  const last = messages.value[messages.value.length - 1]
  return !loading.value && last?.role === 'bot' ? last.suggestions || [] : []
}
// 모바일에서는 화면 전체를 덮으므로 다른 페이지로 가면 닫는다
watch(
  () => route.fullPath,
  () => {
    if (open.value && matchMedia('(max-width: 740px), (max-height: 540px)').matches) open.value = false
  },
)
</script>
<template>
  <section
    v-if="open"
    id="assistant"
    class="assistant"
    role="dialog"
    aria-label="축제 도우미"
    @keydown.esc="open = false"
  >
    <div class="as-head">
      <span class="as-avatar"><Icon name="logo" /></span>
      <span class="as-title"
        ><strong>축제 도우미</strong><small>말로 물어보면 축제를 찾아드려요</small></span
      >
      <button v-if="messages.length" type="button" class="as-icon" aria-label="새 대화" @click="reset">
        <Icon name="refresh" />
      </button>
      <button type="button" class="as-icon" aria-label="닫기" @click="open = false">
        <Icon name="close" />
      </button>
    </div>

    <div ref="body" class="as-body" aria-live="polite">
      <div v-if="!messages.length" class="as-welcome">
        <span class="as-avatar big"><Icon name="logo" /></span>
        <strong>어떤 축제를 찾고 있나요?</strong>
        <p>지역, 날짜, 분위기, 요금을 편하게 말해 주세요.<br />축제어때에 있는 축제 중에서 골라 드려요.</p>
        <span class="as-label">이렇게 물어보세요</span>
        <button v-for="ex in EXAMPLES" :key="ex.text" type="button" class="as-example" @click="ask(ex.text)">
          {{ ex.text }}<span v-if="ex.login && !session.key" class="reason r">로그인</span>
        </button>
      </div>

      <template v-for="(m, i) in messages" :key="i">
        <p v-if="m.role === 'user'" class="as-user">{{ m.text }}</p>
        <div v-else class="as-bot" :class="{ error: m.error }">
          <p class="as-reply">{{ m.reply }}</p>
          <div v-if="m.chips?.length" class="as-chips">
            <span v-for="c in m.chips" :key="c">{{ c }}</span>
          </div>
          <!-- 번호·이름·한 줄 설명·추천 이유 다음에 카드. 카드는 처음엔 접힌 줄, 누른 것 하나만 펼친다 -->
          <section v-for="(f, n) in m.festivals || []" :key="f.id" class="as-item">
            <h3 v-if="f.summary || f.reason" class="as-item-title"><b>{{ n + 1 }}.</b> {{ f.title }}</h3>
            <p v-if="f.summary" class="as-item-text">{{ f.summary }}</p>
            <p v-if="f.reason" class="as-item-why"><span>추천 이유</span>{{ f.reason }}</p>
            <article v-if="m.open === f.id" class="as-card">
              <button type="button" class="as-card-top" aria-expanded="true" @click="m.open = null">
                <Photo :src="f.image_url" :alt="f.title" />
                <span class="as-card-copy">
                  <strong>{{ f.title }}</strong>
                  <small>{{ f.region }} {{ district(f) }} · {{ dates(f) }}</small>
                  <small v-if="f.play_time">{{ f.play_time.split('\n')[0] }}</small>
                  <span class="reasons">
                    <span v-if="feeLabel(f)" :class="['reason r', f.fee_type]">{{ feeLabel(f) }}</span>
                    <span class="reason t">{{ state(f) }}</span>
                    <span v-for="r in f.reasons || []" :key="r" class="reason t">{{ r }}</span>
                  </span>
                </span>
                <Icon name="down" class="as-fold" />
              </button>
              <div class="as-actions">
                <RouterLink class="as-go" :to="'/festivals/' + f.id">자세히 보기</RouterLink>
                <a class="as-line" :href="mapLink(f)" target="_blank" rel="noopener"
                  ><Icon name="route" />길찾기</a
                >
                <ShareButton :f="f" />
              </div>
            </article>
            <button v-else type="button" class="as-row" aria-expanded="false" @click="m.open = f.id">
              <Photo :src="f.image_url" :alt="f.title" />
              <span class="as-card-copy"
                ><strong>{{ f.title }}</strong
                ><small>{{ f.region }} {{ district(f) }} · {{ dates(f) }}<template v-if="km(f)"> · {{ km(f) }}</template></small></span
              >
              <span v-if="feeLabel(f)" :class="['reason r', f.fee_type]">{{ feeLabel(f) }}</span>
              <Icon name="down" class="as-fold" />
            </button>
          </section>
          <!-- 주변 정보(가는 방법, 음식점·카페·숙소)와 여행 일정(하루마다 시간대·장소): 카카오·ODsay 실제 데이터 -->
          <section v-for="s in m.sections || []" :key="s.title" class="as-item as-places">
            <h3 class="as-item-title">{{ s.title }}</h3>
            <p v-if="s.text" class="as-item-text">{{ s.text }}</p>
            <p v-if="!s.items.length && s.empty" class="as-item-text">{{ s.empty }}</p>
            <ol v-if="s.items.length">
              <li v-for="(p, k) in s.items" :key="k">
                <component :is="placeTag(p)" class="as-place" :class="{ move: p.slot === '이동' }" v-bind="placeAttrs(p)">
                  <span v-if="p.slot" class="as-slot">{{ p.slot }}</span>
                  <span class="as-place-copy"
                    ><strong>{{ p.name }}</strong
                    ><small v-if="p.info || p.address">{{ [p.info, p.address].filter(Boolean).join(' · ') }}</small
                    ><small v-if="p.detail">{{ p.detail }}</small></span
                  >
                  <em v-if="p.distance">{{ p.distance }}</em>
                </component>
              </li>
            </ol>
            <a v-if="s.link" class="as-line as-route" :href="s.link.url" target="_blank" rel="noopener"
              ><Icon name="route" />{{ s.link.label }}</a
            >
          </section>
          <p v-for="note in m.notes || []" :key="note" class="as-note"><Icon name="info" />{{ note }}</p>
        </div>
      </template>

      <p v-if="loading" class="as-bot as-typing" :aria-label="waitText || '답을 찾고 있어요'">
        <i></i><i></i><i></i><span v-if="waitText" class="as-wait">{{ waitText }}</span>
      </p>
    </div>

    <div v-if="lastSuggestions().length" class="as-suggest">
      <button v-for="s in lastSuggestions()" :key="s" type="button" @click="ask(s)">{{ s }}</button>
    </div>
    <form class="as-form" :class="{ ready: input.trim() }" @submit.prevent="ask()">
      <label for="as-input" class="visually-hidden">축제 도우미에게 질문</label>
      <input
        id="as-input"
        ref="field"
        v-model="input"
        :maxlength="MAX"
        autocomplete="off"
        :placeholder="messages.length ? '이어서 물어보세요' : '예: 이번 주말 아이랑 갈 만한 무료 축제'"
      />
      <button type="submit" aria-label="보내기" :disabled="!input.trim() || loading">
        <Icon name="send" />
      </button>
    </form>
  </section>

  <button
    type="button"
    class="as-fab"
    :class="{ on: open }"
    :aria-expanded="open"
    aria-controls="assistant"
    :aria-label="open ? '축제 도우미 닫기' : '축제 도우미 열기'"
    @click="toggle"
  >
    <Icon :name="open ? 'down' : 'chat'" /><span v-if="!open">축제 도우미</span>
  </button>
</template>
