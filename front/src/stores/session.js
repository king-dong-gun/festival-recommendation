import { defineStore } from 'pinia'
import { api, get, post, notify, errorText } from '../api'
export const useSession = defineStore('session', {
  state: () => ({
    key: localStorage.getItem('festival-token'),
    user: null,
    marks: {},
    busy: {},
    regions: [],
    tags: [],
  }),
  actions: {
    async catalog() {
      try {
        const [regions, tags] = await Promise.all([get('regions/'), get('tags/')])
        this.regions = regions
        this.tags = tags.map((t) => t.name)
      } catch (e) {
        notify(errorText(e))
      }
    },
    async refresh() {
      const key = this.key
      const user = await get('accounts/me/')
      if (key === this.key) this.user = user
    },
    async login(path, form) {
      const { key } = await post('accounts/' + path + '/', form)
      this.key = key
      localStorage.setItem('festival-token', key)
      await this.refresh()
    },
    clear() {
      this.key = null
      this.user = null
      this.marks = {}
      localStorage.removeItem('festival-token')
    },
    marked(f) {
      return this.marks[f.id]?.bookmarked ?? f.is_bookmarked ?? false
    },
    async toggle(f) {
      if (this.busy[f.id]) return
      this.busy[f.id] = true
      const old = this.marked(f)
      try {
        const result = await post('festivals/' + f.id + '/bookmark/')
        this.marks[f.id] = result
        if (this.user) this.user.bookmark_count += Number(result.bookmarked) - Number(old)
        notify(result.bookmarked ? '찜한 축제에 추가했어요.' : '찜을 해제했어요.')
      } catch (e) {
        notify(errorText(e))
      } finally {
        delete this.busy[f.id]
      }
    },
  },
})
export function installAuth(router) {
  const session = useSession()
  api.interceptors.request.use((config) => {
    if (session.key) config.headers.Authorization = 'Token ' + session.key
    return config
  })
  api.interceptors.response.use(
    (r) => r,
    (e) => {
      if (
        e.response?.status === 401 &&
        session.key &&
        e.config.headers.Authorization === 'Token ' + session.key
      ) {
        session.clear()
        const current = router.currentRoute.value
        if (current.path != '/login')
          router.replace({ path: '/login', query: { redirect: current.fullPath } })
      }
      return Promise.reject(e)
    },
  )
}
