<script>
// 카카오톡 공유용 JS SDK (지도 SDK 와 다른 파일). 처음 공유할 때 한 번만 불러온다.
const key = (import.meta.env.VITE_KAKAO_JS_KEY || '').trim()
let sdk
function loadKakao() {
  if (sdk) return sdk
  sdk = new Promise((resolve, reject) => {
    if (!key) return reject()
    const tag = document.createElement('script')
    tag.src = 'https://t1.kakaocdn.net/kakao_js_sdk/2.7.4/kakao.min.js'
    tag.crossOrigin = 'anonymous'
    tag.onload = () => {
      const kakao = window.Kakao
      if (!kakao) return reject()
      if (!kakao.isInitialized()) kakao.init(key)
      resolve(kakao)
    }
    tag.onerror = reject
    document.head.append(tag)
  }).catch(() => {
    sdk = null
    throw new Error('카카오톡 공유를 불러오지 못했어요.')
  })
  return sdk
}
// 공유 주소: 배포 주소가 있으면 그 주소, 없으면 지금 접속한 주소
export const siteUrl = () => (import.meta.env.VITE_SITE_URL || location.origin).replace(/\/$/, '')
</script>
<script setup>
import { ref, onMounted, onBeforeUnmount } from 'vue'
import { copy, dates } from '../composables/data'
import { notify } from '../api'
const props = defineProps({ f: Object, label: { type: String, default: '공유' } })
const open = ref(false),
  root = ref()
const canNative = typeof navigator !== 'undefined' && !!navigator.share
const link = () => siteUrl() + '/festivals/' + props.f.id

async function kakao() {
  open.value = false
  try {
    const Kakao = await loadKakao()
    const url = link()
    Kakao.Share.sendDefault({
      objectType: 'feed',
      content: {
        title: props.f.title,
        description: [props.f.region, dates(props.f)].filter(Boolean).join(' · '),
        imageUrl: props.f.image_url || undefined,
        link: { mobileWebUrl: url, webUrl: url },
      },
      buttons: [{ title: '자세히 보기', link: { mobileWebUrl: url, webUrl: url } }],
    })
  } catch (e) {
    notify(e.message || '카카오톡 공유를 열지 못했어요.')
  }
}
function copyLink() {
  open.value = false
  copy(link())
}
async function more() {
  open.value = false
  try {
    await navigator.share({ title: props.f.title, url: link() })
  } catch {
    /* 사용자가 닫은 경우 */
  }
}
function outside(e) {
  if (open.value && !root.value?.contains(e.target)) open.value = false
}
function esc(e) {
  if (e.key === 'Escape') open.value = false
}
onMounted(() => {
  document.addEventListener('pointerdown', outside)
  document.addEventListener('keydown', esc)
})
onBeforeUnmount(() => {
  document.removeEventListener('pointerdown', outside)
  document.removeEventListener('keydown', esc)
})
</script>
<template>
  <div ref="root" class="share">
    <button
      type="button"
      class="share-btn"
      :aria-expanded="open"
      aria-haspopup="menu"
      @click="open = !open"
    >
      <Icon name="share" />{{ label }}
    </button>
    <div v-if="open" class="share-backdrop" @click="open = false"></div>
    <div v-if="open" class="share-pop" role="menu" :aria-label="f.title + ' 공유'">
      <div class="share-head">
        <Photo :src="f.image_url" :alt="f.title" />
        <span
          ><strong>{{ f.title }}</strong><small>{{ dates(f) }} · {{ f.region }}</small></span
        >
      </div>
      <button type="button" role="menuitem" @click="kakao">
        <span class="share-ic kakao"><Icon name="kakao" /></span>카카오톡으로 공유
      </button>
      <button type="button" role="menuitem" @click="copyLink">
        <span class="share-ic"><Icon name="link" /></span>링크 복사
      </button>
      <button v-if="canNative" type="button" role="menuitem" @click="more">
        <span class="share-ic gray"><Icon name="upload" /></span>더보기
      </button>
      <button type="button" class="share-close" @click="open = false">닫기</button>
    </div>
  </div>
</template>
