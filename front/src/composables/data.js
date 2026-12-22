import { ref, watch } from 'vue'
import { errorText, notify } from '../api'
export function useData(source, load) {
  const result = ref(null),
    loading = ref(true),
    error = ref(''),
    version = ref(0)
  const multiple = Array.isArray(source)
  watch(
    multiple ? [...source, version] : [source, version],
    async (values, _, cleanup) => {
      const value = multiple ? values.slice(0, -1) : values[0]
      const controller = new AbortController()
      cleanup(() => controller.abort())
      loading.value = true
      error.value = ''
      try {
        const data = await load(value, controller.signal)
        if (!controller.signal.aborted) result.value = data
      } catch (e) {
        if (!controller.signal.aborted) error.value = errorText(e)
      } finally {
        if (!controller.signal.aborted) loading.value = false
      }
    },
    { immediate: true },
  )
  return { result, loading, error, reload: () => version.value++ }
}
export const today = () =>
  new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Seoul' }).format(new Date())
export const currentMonth = () => today().slice(0, 7)
export const months = Array.from({ length: 49 }, (_, i) => {
  const d = new Date(currentMonth() + '-01')
  d.setUTCMonth(d.getUTCMonth() + i - 24)
  return d.toISOString().slice(0, 7)
})
export const monthLabel = (m) => m.slice(0, 4) + '년 ' + Number(m.slice(5)) + '월'
export const dates = (f) =>
  [
    f.start_date,
    f.end_date === f.start_date
      ? ''
      : f.end_date.slice(f.start_date.slice(0, 4) === f.end_date.slice(0, 4) ? 5 : 0),
  ]
    .filter(Boolean)
    .join(' ~ ')
    .replaceAll('-', '.')
// 요금 분류 태그 (unknown·값 없음은 태그를 달지 않음)
export const FEE_LABELS = { free: '무료', partial: '일부 유료', paid: '유료' }
export const feeLabel = (f) => FEE_LABELS[f?.fee_type] || ''
export const state = (f) => (f.end_date < today() ? '종료' : f.start_date > today() ? '예정' : '진행 중')
export const shortDate = (date) => date?.slice(0, 10).replaceAll('-', '.')
export const asArray = (v) => (Array.isArray(v) ? v : v ? [v] : [])
export async function copy(text) {
  try {
    await navigator.clipboard.writeText(text)
    notify('복사했어요.')
  } catch {
    window.prompt('복사할 내용', text)
  }
}
export function redirectLogin(router) {
  router.push({ path: '/login', query: { redirect: router.currentRoute.value.fullPath } })
}
