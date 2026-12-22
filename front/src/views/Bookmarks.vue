<script setup>
import { computed } from 'vue'
import { allFestivals } from '../api'
import { useData } from '../composables/data'
import { useSession } from '../stores/session'
const session = useSession()
const { result, error, loading, reload } = useData(
  () => true,
  (_, signal) => allFestivals({ bookmarked: 'me' }, signal),
)
const items = computed(() => result.value?.filter((f) => session.marked(f)))
</script>
<template>
  <main class="wrap page">
    <div class="page-head">
      <h1>찜한 축제</h1>
      <RouterLink to="/explore?saved=1" class="btn-line">지도로 보기</RouterLink>
    </div>
    <LoadState
      :loading
      :error
      :empty="!items?.length"
      message="축제 카드에서 하트를 눌러 가고 싶은 곳을 모아보세요."
      @retry="reload"
      ><div class="grid4"><FestivalCard v-for="f in items" :key="f.id" :f /></div
    ></LoadState>
  </main>
</template>
