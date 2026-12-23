<script setup>
import UserAvatar from '../components/UserAvatar.vue'
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useData } from '../composables/data'
import { useSession } from '../stores/session'
import { api, get, post, notify, errorText } from '../api'
import Preferences from '../components/Preferences.vue'
import Fields from '../components/Fields.vue'
import PostRow from '../components/PostRow.vue'
const router = useRouter(),
  s = useSession(),
  modal = ref(),
  mode = ref(''),
  form = ref({}),
  prefs = ref(),
  busy = ref(false),
  msg = ref(''),
  tab = ref('review')
// 내가 쓴 글 탭 (축제 찾기 지역 칩과 같은 모양)
const TABS = { review: '후기', free: '자유글' },
  EMPTY = { review: '아직 작성한 후기가 없어요.', free: '아직 작성한 자유글이 없어요.' }
const {
  result: data,
  loading,
  error,
  reload,
} = useData(
  () => true,
  async (_, signal) => {
    const [, saved, review, free] = await Promise.all([
      s.refresh(),
      get('festivals/', { bookmarked: 'me', page_size: 6 }, signal),
      get('posts/', { category: 'review', author: 'me' }, signal),
      get('posts/', { category: 'free', author: 'me' }, signal),
    ])
    prefs.value = {
      preferred_regions: [...s.user.preferred_regions],
      preferred_tags: [...s.user.preferred_tags],
    }
    return { saved: saved.results, posts: { review, free } }
  },
)
function open(type) {
  mode.value = type
  msg.value = ''
  const { email, name, nickname } = s.user
  form.value = type === '회원정보 수정' ? { email, name, nickname } : {}
  modal.value.showModal()
}
async function save(type) {
  if (busy.value) return
  busy.value = true
  msg.value = ''
  try {
    if (type === '회원 탈퇴') {
      await api.delete('accounts/me/', { data: form.value })
      s.clear()
      router.replace('/')
      notify('회원 탈퇴가 완료됐어요.')
      return
    }
    if (type === '비밀번호 변경') await post('accounts/password/change/', form.value)
    else {
      const f = type === '취향' ? prefs.value : form.value
      if (f.profile_image instanceof File && f.profile_image.size > 5242880) {
        msg.value = '사진은 5MB 이하만 가능해요.'
        return
      }
      const body = f.profile_image instanceof File ? new FormData() : f
      if (body !== f) for (const [k, v] of Object.entries(f)) body.append(k, v)
      s.user = (await api.patch('accounts/me/', body)).data
    }
    modal.value.close()
    notify('저장했습니다.')
  } catch (e) {
    if (type === '취향') notify(errorText(e))
    else msg.value = errorText(e)
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <main class="wrap page">
    <div class="page-head"><h1>마이페이지</h1></div>
    <LoadState :loading :error @retry="reload"
      ><div v-if="s.user" class="mypage">
        <aside class="me-card">
          <UserAvatar class="lg" :src="s.user.profile_image" />
          <strong>{{ s.user.nickname }}</strong><span class="mail">{{ s.user.email }}</span>
          <div class="stats">
            <RouterLink to="/bookmarks"
              ><b>{{ s.user.bookmark_count }}</b
              >찜한 축제</RouterLink
            ><RouterLink to="/community?author=me"
              ><b>{{ s.user.review_count }}</b
              >내 후기</RouterLink
            >
          </div>
          <div class="me-menu">
            <button
              v-for="t in ['회원정보 수정', '비밀번호 변경', '회원 탈퇴']"
              :key="t"
              class="ghost"
              @click="open(t)"
            >
              {{ t }}
            </button>
          </div>
        </aside>
        <div>
          <section class="panel-card">
            <h2>선호 지역·테마</h2>
            <p class="desc">추천에 반영할 취향을 각각 최대 3개 골라 주세요.</p>
            <form class="f" @submit.prevent="save('취향')">
              <Preferences v-model="prefs" /><button class="primary" :disabled="busy">취향 저장</button>
            </form>
          </section>
          <section class="panel-card">
            <div class="title">
              <h2>찜한 축제</h2>
              <RouterLink to="/bookmarks">전체보기 ›</RouterLink>
            </div>
            <div class="mini-cards">
              <FestivalCard v-for="f in data.saved.filter((f) => s.marked(f))" :key="f.id" :f />
            </div>
            <p v-if="!s.user.bookmark_count" class="empty-box">가고 싶은 축제에 하트를 눌러보세요.</p>
          </section>
          <section class="panel-card">
            <div class="title">
              <h2>내가 쓴 글</h2>
              <RouterLink :to="'/community/write?category=' + tab">{{ TABS[tab] }} 쓰기 ›</RouterLink>
            </div>
            <div class="chips my-tabs">
              <button
                v-for="(label, k) in TABS"
                :key="k"
                class="chip"
                :aria-pressed="tab === k"
                @click="tab = k"
              >
                {{ label }} {{ data.posts[k].count }}
              </button>
            </div>
            <PostRow v-for="p in data.posts[tab].results" :key="p.id" :post="p" />
            <p v-if="!data.posts[tab].count" class="empty-box">{{ EMPTY[tab] }}</p>
            <RouterLink
              v-else-if="data.posts[tab].count > data.posts[tab].results.length"
              class="more-link"
              :to="'/community?author=me&category=' + tab"
              >{{ TABS[tab] }} 전체보기 ›</RouterLink
            >
          </section>
        </div>
      </div></LoadState
    >
    <dialog ref="modal" class="modal">
      <div>
        <button class="close" aria-label="닫기" @click="modal.close()"><Icon name="close" /></button>
        <h2>{{ mode }}</h2>
        <form class="f" @submit.prevent="save(mode)">
          <template v-if="mode === '회원정보 수정'"
            ><label>아이디<input readonly :value="s.user?.username" /></label
            ><Fields v-model="form" :names="['name', 'nickname', 'email']" />
            <label
              >프로필 사진<input
                type="file"
                accept="image/*"
                :key="form.profile_image === null"
                @change="form.profile_image = $event.target.files[0]" /></label
            ><button type="button" class="muted" @click="form.profile_image = null">
              프로필 사진 삭제
            </button></template
          >
          <Fields
            v-else-if="mode === '비밀번호 변경'"
            v-model="form"
            :names="['old_password', 'new_password1', 'new_password2']"
          />
          <template v-else
            ><p>탈퇴하면 작성한 글과 찜한 축제가 삭제됩니다.</p>
            <Fields v-model="form" :names="['password']" /><label class="check"
              ><input type="checkbox" required />삭제에 동의합니다.</label
            ></template
          >
          <p class="err">{{ msg }}</p>
          <button class="primary" :disabled="busy">{{ mode }}</button>
        </form>
      </div>
    </dialog>
  </main>
</template>
