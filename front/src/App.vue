<script setup>
import { ref } from 'vue'
import { useSession } from './stores/session'
import { useRouter } from 'vue-router'
import { post, toast, notify, errorText } from './api'
const session = useSession(),
  router = useRouter(),
  menu = ref(false)
const links = {
  '/': '홈',
  '/festivals': '축제 찾기',
  '/explore': '축제 둘러보기',
  '/community': '커뮤니티',
}
router.afterEach(() => (menu.value = false))
async function logout() {
  try {
    await post('accounts/logout/')
  } catch (e) {
    notify(errorText(e))
  }
  session.clear()
  menu.value = false
  router.replace('/')
}
</script>
<template>
  <header>
    <div class="wrap bar">
      <button class="brand" @click="router.push('/')"><Icon name="logo" />축제어때</button>
      <nav aria-label="메인 메뉴">
        <button
          v-for="(label, path) in links"
          :key="path"
          :aria-current="$route.path === path || $route.path.startsWith(path + '/') ? 'page' : null"
          @click="router.push(path)"
        >
          {{ label }}
        </button>
      </nav>
      <div class="acct">
        <button class="saved" aria-label="찜한 축제" @click="router.push('/bookmarks')">
          <Icon name="heart" /><span>찜한 축제</span
          ><b v-if="session.user?.bookmark_count">{{ session.user.bookmark_count }}</b>
        </button>
        <div
          v-if="session.user"
          class="profile-wrap"
          @keydown.esc="menu = false"
          @focusout="!$event.currentTarget.contains($event.relatedTarget) && (menu = false)"
        >
          <button class="profile" :aria-expanded="menu" @click="menu = !menu">
            <span class="avatar"
              ><img
                v-if="session.user.profile_image"
                :src="session.user.profile_image"
                alt=""
              /><template v-else>{{ session.user.nickname[0] }}</template></span
            ><span class="nick">{{ session.user.nickname }}</span
            ><Icon name="down" />
          </button>
          <div v-if="menu" class="dropdown">
            <RouterLink to="/mypage">마이페이지</RouterLink><button @click="logout">로그아웃</button>
          </div>
        </div>
        <button
          v-else
          class="login-btn"
          @click="
            router.push({
              path: '/login',
              query: { redirect: $route.meta.name === 'Account' ? undefined : $route.fullPath },
            })
          "
        >
          로그인
        </button>
      </div>
    </div>
  </header>
  <RouterView v-if="!$route.meta.auth || session.key" :key="$route.path + '-' + !!session.key" />
  <footer class="wrap">축제어때 · 전국 지역 축제 가이드<span>출처: 한국관광공사 TourAPI</span></footer>
  <div v-if="toast" role="status" class="notice">{{ toast }}</div>
</template>
