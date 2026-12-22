<script setup>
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
      get('recommendations/', { limit: 4 }, signal),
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
    }
    list.unshift(rec)
    return list
  },
)
</script>
<template>
  <main>
    <section class="hero" :class="{ me: session.user }">
      <div class="wrap">
        <h1 v-if="session.user">
          <em>{{ session.user.nickname }}</em
          >님,<br />이번 주말 어디로 떠날까요?
        </h1>
        <h1 v-else>이번 주말,<Icon name="spark" /><br />어디로 떠날까요?</h1>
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
          <div v-if="group.items.length" class="grid4">
            <FestivalCard v-for="f in group.items" :key="f.id" :f />
          </div>
          <p v-else class="empty-box">현재 표시할 축제가 없어요.</p>
        </section></LoadState
      >
    </div>
  </main>
</template>
