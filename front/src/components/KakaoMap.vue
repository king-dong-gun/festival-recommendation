<script>
let sdk
const key = (import.meta.env.VITE_KAKAO_JS_KEY || import.meta.env.VITE_KAKAO_MAP_KEY || '').trim()
function loadMap() {
  if (sdk) return sdk
  const tag = document.createElement('script')
  let timer
  sdk = new Promise((resolve, reject) => {
    timer = setTimeout(reject, 12000)
    tag.src = 'https://dapi.kakao.com/v2/maps/sdk.js?autoload=false&appkey=' + encodeURIComponent(key)
    tag.onload = () => {
      const maps = window.kakao?.maps
      if (!maps?.load) return reject()
      maps.load(() => (maps.Map ? resolve(maps) : reject()))
    }
    tag.onerror = reject
    document.head.append(tag)
  })
    .catch(() => {
      tag.remove()
      sdk = null
      throw new Error('카카오맵을 불러올 수 없습니다.')
    })
    .finally(() => clearTimeout(timer))
  return sdk
}
</script>
<script setup>
import { ref, watch, onMounted, nextTick } from 'vue'
const props = defineProps({ points: Array, query: String })
let map
const el = ref(),
  failed = ref(!key),
  attempt = ref(0),
  selected = ref(null)
onMounted(() =>
  watch(
    [() => props.points, attempt],
    async ([points], old, cleanup) => {
      selected.value = null
      if (!key || !points.length) {
        map = null
        return
      }
      failed.value = false
      let stopped = false
      let observer
      const markers = []
      cleanup(() => {
        stopped = true
        observer?.disconnect()
        for (const { marker, select } of markers) {
          window.kakao.maps.event.removeListener(marker, 'click', select)
          marker.setMap(null)
        }
      })
      try {
        await nextTick()
        const maps = await loadMap()
        if (stopped || !el.value) return
        const first = points[0]
        const center = new maps.LatLng(first.lat, first.lng)
        if (!map) map = new maps.Map(el.value, { center, level: 4 })
        const bounds = new maps.LatLngBounds()
        for (const f of points) {
          const position = new maps.LatLng(f.lat, f.lng)
          const marker = new maps.Marker({ map, position, title: f.title })
          bounds.extend(position)
          const select = () => (selected.value = f)
          maps.event.addListener(marker, 'click', select)
          markers.push({ marker, select })
        }
        if (points.length > 1) map.setBounds(bounds)
        else {
          map.setLevel(4)
          map.setCenter(center)
        }
        observer = new ResizeObserver(() => {
          if (stopped || !map) return
          const center = map.getCenter()
          map.relayout()
          map.setCenter(center)
        })
        observer.observe(el.value)
      } catch {
        if (!stopped) {
          map = null
          failed.value = true
        }
      }
    },
    { immediate: true, flush: 'post' },
  ),
)
</script>
<template>
  <div>
    <div v-if="failed || !points.length" class="map-fallback">
      <Icon name="pin" /><strong>{{ query }}</strong>
      <small>{{ points.length ? '지도를 불러오지 못했어요.' : '표시할 위치가 없어요.' }}</small>
      <button v-if="key && points.length" class="btn-line" @click="attempt++">지도 다시 시도</button>
      <a
        :href="'https://map.kakao.com/link/search/' + encodeURIComponent(query)"
        target="_blank"
        rel="noopener"
        >카카오맵에서 보기 ↗</a
      >
    </div>
    <div v-else ref="el" class="map-canvas" :aria-label="query + ' 지도'"></div>
    <RouterLink v-if="selected" class="ranking" :to="'/festivals/' + selected.id"
      >{{ selected.title }} · 상세 보기 ›</RouterLink
    >
  </div>
</template>
<style scoped>
.map-fallback {
  height: auto;
  min-height: 180px;
}
</style>
