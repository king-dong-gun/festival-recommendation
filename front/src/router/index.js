import { createRouter, createWebHistory } from 'vue-router'
import { useSession } from '../stores/session'
const pages = import.meta.glob('../views/*.vue')
const view = (path, name, title, auth = false) => ({
  path,
  component: pages['../views/' + name + '.vue'],
  meta: { title, auth, name },
})
const router = createRouter({
  history: createWebHistory(),
  scrollBehavior(to, from, pos) {
    if (pos) return pos
    if (to.path !== from.path) return { top: 0 }
    // 필터는 위치를 유지하고, 페이지 번호를 누른 경우만 목록 시작점으로 이동한다.
    if (to.query.page && to.query.page !== from.query.page) {
      return { el: '#results', top: 16 }
    }
    return false
  },
  routes: [
    view('/', 'Home', '홈'),
    view('/login', 'Account', '로그인'),
    view('/signup', 'Account', '회원가입'),
    view('/festivals', 'Search', '축제 찾기'),
    view('/festivals/:id(\\d+)', 'Detail', '축제 상세'),
    view('/explore', 'Explore', '축제 둘러보기'),
    view('/bookmarks', 'Bookmarks', '찜한 축제', true),
    view('/community', 'Community', '커뮤니티'),
    view('/community/write', 'Write', '글쓰기', true),
    view('/community/:id(\\d+)', 'Post', '게시글'),
    view('/community/:id(\\d+)/edit', 'Write', '글 수정', true),
    view('/mypage', 'MyPage', '마이페이지', true),
    view('/:pathMatch(.*)*', 'NotFound', '페이지 없음'),
  ],
})
router.beforeEach((to) => {
  if (to.meta.auth && !useSession().key) return { path: '/login', query: { redirect: to.fullPath } }
})
router.afterEach((to) => {
  document.title = to.meta.title + ' | 축제어때'
  document.body.dataset.view = to.meta.name.toLowerCase()
  document.body.classList.toggle('subpage', to.path !== '/')
})
export default router
