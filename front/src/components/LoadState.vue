<script setup>
defineProps({
  loading: Boolean,
  error: String,
  empty: Boolean,
  message: { type: String, default: '조건에 맞는 결과가 없어요.' },
})
defineEmits(['retry'])
</script>
<template>
  <div v-if="loading" class="skeleton" role="status">불러오는 중…</div>
  <div v-else-if="error" class="empty-box" role="alert">
    {{ error }} <button @click="$emit('retry')">다시 시도</button>
  </div>
  <div v-else-if="empty" class="empty-box">{{ message }}</div>
  <slot v-else />
</template>
