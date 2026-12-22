<script setup>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useSession } from '../stores/session'
import { useData, asArray } from '../composables/data'
import { get } from '../api'
import SearchBar from '../components/SearchBar.vue'
import Themes from '../components/Themes.vue'
const route = useRoute(),
  router = useRouter(),
  session = useSession()
const regions = computed(() => asArray(route.query.region)),
  tags = computed(() => asArray(route.query.tag))
const status = computed(() => route.query.status || 'ongoing')
const page = computed(() => Number(route.query.page) || 1)
const { result, loading, error, reload } = useData(
  () => route.query,
  (q, signal) =>
    get(
      'festivals/',
      {
        region: regions.value,
        tag: tags.value,
        keyword: q.keyword,
        month: q.month,
        bookmarked: q.bookmarked,
        status: status.value === 'all' ? undefined : status.value,
        page: page.value,
      },
      signal,
    ),
)
function set(change) {
  router.push({ query: { ...route.query, page: undefined, ...change } })
}
function toggle(key, val) {
  const arr = asArray(route.query[key])
  set({ [key]: val === '전체' ? [] : arr.includes(val) ? arr.filter((x) => x !== val) : [...arr, val] })
}
</script>
<template>
  <main class="wrap page">
    <div class="page-head">
      <h1>축제 찾기</h1>
      <button class="btn-line" @click="router.replace('/festivals')">필터 초기화</button>
    </div>
    <SearchBar /><Themes :selected="tags" @pick="toggle('tag', $event)" />
    <div v-if="$route.query.bookmarked" class="applied">
      <span>찜한 축제만</span><button @click="set({ bookmarked: undefined })">해제</button>
    </div>
    <div class="chips">
      <button
        class="chip"
        v-for="r in ['전체', ...session.regions]"
        :key="r"
        :aria-pressed="r === '전체' ? !regions.length : regions.includes(r)"
        @click="toggle('region', r)"
      >
        {{ r }}
      </button>
    </div>
    <div class="filter-bar">
      <h2 class="count-t">
        {{ tags.join(' · ') || '전체' }} 축제 <em>{{ result?.count }}</em>
      </h2>
      <div class="seg">
        <button
          v-for="(s, key) in { all: '전체', ongoing: '진행 중', upcoming: '예정', ended: '종료' }"
          :key="key"
          :aria-pressed="status === key"
          @click="set({ status: key })"
        >
          {{ s }}
        </button>
      </div>
    </div>
    <div id="results" :aria-busy="loading">
      <LoadState :loading="loading && !result" :error :empty="!result?.count" @retry="reload"
        ><div class="grid4"><FestivalCard v-for="f in result.results" :key="f.id" :f tags /></div>
        <Pager :data="result" :page :size="12" @change="(p) => set({ page: p })"
      /></LoadState>
    </div>
  </main>
</template>
