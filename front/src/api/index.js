import axios from 'axios'
import { ref } from 'vue'

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000/api',
  timeout: 15000,
  paramsSerializer: { indexes: null },
})
export const get = async (path, params, signal) => (await api.get(path, { params, signal })).data
export const post = async (path, data) => (await api.post(path, data)).data
export const toast = ref('')
let timer
export function notify(message) {
  toast.value = message
  clearTimeout(timer)
  timer = setTimeout(() => (toast.value = ''), 3200)
}
export function errorText(e) {
  const data = e.response?.data
  if (data && typeof data === 'object') return Object.values(data).flat().join(' ')
  return e.response
    ? '요청을 처리하지 못했습니다.'
    : '서버에 연결할 수 없어요. 잠시 후 다시 시도해 주세요.'
}
export async function allFestivals(params, signal) {
  const items = []
  for (let page = 1; ; page++) {
    const data = await get('festivals/', { ...params, page_size: 1000, page }, signal)
    items.push(...data.results)
    if (!data.next) return items
  }
}
