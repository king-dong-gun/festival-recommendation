<script setup>
import { useRoute, useRouter } from 'vue-router'
import { ref, watch } from 'vue'
import { useSession } from '../stores/session'
import { months, monthLabel, asArray } from '../composables/data'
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
function submit() {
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
    <label
      ><Icon name="pin" /><select v-model="region" aria-label="지역">
        <option value="">전국 어디든</option>
        <option v-for="r in session.regions" :key="r">{{ r }}</option></select
      ><Icon name="down"
    /></label>
    <label
      ><Icon name="calendar" /><select v-model="month" aria-label="축제 월">
        <option value="">모든 날짜</option>
        <option v-for="m in months" :key="m" :value="m">{{ monthLabel(m) }}</option></select
      ><Icon name="down"
    /></label>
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
