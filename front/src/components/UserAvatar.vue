<script setup>
import { ref, watch } from 'vue'

const props = defineProps({ src: String })
const failed = ref(false)
watch(() => props.src, () => { failed.value = false })
</script>
<template>
  <span class="avatar">
    <img v-if="src && !failed" :src alt="" @error="failed = true" />
    <Icon v-else name="user" />
  </span>
</template>
