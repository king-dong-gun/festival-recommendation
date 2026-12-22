<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { get } from '../api'
import { useData } from '../composables/data'
import FilterPick from '../components/FilterPick.vue'
import PostRow from '../components/PostRow.vue'
const route = useRoute(),
  router = useRouter()
const orders = [
  { value: '-created_at', label: '최신순' },
  { value: '-like_count', label: '인기순' },
  { value: '-comment_count', label: '댓글순' },
]
const term = ref('')
watch(
  () => route.query.search,
  (v) => (term.value = v || ''),
  { immediate: true },
)
const category = computed(() => (route.query.category === 'free' ? 'free' : 'review'))
const order = computed(() => route.query.ordering || '-created_at')
const page = computed(() => Number(route.query.page) || 1)
const festivalId = computed(() => route.query.festival)
const {
  result: posts,
  error,
  loading,
  reload,
} = useData(
  [category, festivalId, order, page, () => route.query.search, () => route.query.author],
  ([category, festival, ordering, page, search, author], signal) =>
    get('posts/', { category, festival, ordering, page, search, author }, signal),
)
const {
  result: popular,
  loading: rankingLoading,
  error: rankingError,
  reload: retryRanking,
} = useData([category, festivalId], ([category, festival], signal) =>
  get('posts/', { category, festival, ordering: '-like_count', page_size: 5 }, signal),
)
const { result: festival } = useData(festivalId, (id, signal) =>
  id ? get('festivals/' + Number(id) + '/', {}, signal) : null,
)
function change(query) {
  router.push({ query: { ...route.query, page: undefined, ...query } })
}
</script>
<template>
  <main class="wrap page">
    <div class="page-head">
      <div>
        <h1>커뮤니티</h1>
        <p>다녀온 축제 후기와 축제 이야기를 나눠 보세요.</p>
      </div>
      <RouterLink
        class="btn-red"
        :to="{ path: '/community/write', query: { category, festival: $route.query.festival } }"
        ><Icon name="edit" />글쓰기</RouterLink
      >
    </div>
    <div class="board-tools">
      <div class="seg">
        <button
          v-for="(name, k) in { review: '축제 후기', free: '자유게시판' }"
          :key="k"
          :aria-pressed="category === k"
          @click="change({ category: k, festival: undefined })"
        >
          {{ name }}
        </button>
      </div>
      <div class="find-box">
        <button aria-label="검색" @click="change({ search: term.trim() || undefined })">
          <Icon name="search" /></button
        ><input
          type="search"
          v-model="term"
          @keydown.enter.prevent="change({ search: term.trim() || undefined })"
          @search="!term && change({ search: undefined })"
          placeholder="제목·내용 검색"
        />
      </div>
      <FilterPick
        title="게시글 정렬"
        icon="sort"
        layout="order"
        :value="order"
        :options="orders"
        @select="change({ ordering: $event })"
      />
    </div>
    <div class="applied" v-if="$route.query.festival || $route.query.search || $route.query.author">
      <span
        >{{ $route.query.author ? '내가 쓴 글' : '' }} {{ festivalId && festival?.title }}
        {{ $route.query.search }}</span
      ><button @click="change({ festival: undefined, search: undefined, author: undefined })">
        필터 초기화
      </button>
    </div>
    <div class="board-wrap">
      <div id="results" :aria-busy="loading">
        <LoadState :loading="loading && !posts" :error @retry="reload">
          <div class="post-list">
            <PostRow v-for="p in posts.results" :key="p.id" :post="p" />
            <div v-if="!posts.count" class="empty-box">
              {{
                $route.query.search
                  ? '검색 결과가 없어요.'
                  : category === 'review'
                    ? '아직 후기가 없어요. 첫 축제 후기를 들려주세요!'
                    : '첫 이야기를 남겨보세요.'
              }}
            </div>
          </div>
          <Pager :data="posts" :page :size="10" @change="(p) => change({ page: p })" />
        </LoadState>
      </div>
      <aside class="side-stack">
        <div class="write-cta">
          <strong>다녀온 축제, 어땠나요?</strong>
          <p>후기를 남기면 축제 상세 화면에도 함께 보여요. 사진은 최대 5장까지 올릴 수 있어요.</p>
          <RouterLink
            class="btn-red"
            :to="{ path: '/community/write', query: { festival: $route.query.festival } }"
            ><Icon name="edit" />후기 쓰기</RouterLink
          >
        </div>
        <div class="aside-card">
          <h3>인기 {{ category === 'review' ? '후기' : '게시글' }}</h3>
          <LoadState :loading="rankingLoading && !popular" :error="rankingError" @retry="retryRanking">
            <RouterLink
              class="ranking"
              v-for="(p, i) in popular.results"
              :key="p.id"
              :to="'/community/' + p.id"
              ><em>{{ i + 1 }}</em
              >{{ p.title }}</RouterLink
            >
            <p v-if="!popular.count" class="meta">아직 등록된 글이 없어요.</p>
          </LoadState>
        </div>
      </aside>
    </div>
  </main>
</template>
