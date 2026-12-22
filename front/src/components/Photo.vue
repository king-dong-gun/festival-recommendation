<script setup>
import fallback from '../assets/theme/hero.png'
defineProps({ src: String, alt: { type: String, default: '' } })
function replace(e) {
  if (e.target.src !== fallback) e.target.src = fallback
}
</script>
<template><img :src="src || fallback" :alt="alt" loading="lazy" @error="replace" /></template>
