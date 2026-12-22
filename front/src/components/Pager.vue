<script setup>
import { computed } from 'vue'
const props = defineProps({ data: Object, page: Number, size: Number })
defineEmits(['change'])
const pages = computed(() => {
  const count = Math.ceil(props.data.count / props.size)
  const start = Math.max(1, Math.min(props.page - 2, count - 4))
  return Array.from({ length: Math.min(5, count) }, (_, i) => i + start)
})
</script>
<template>
  <div class="pager" v-if="data?.next || data?.previous">
    <button aria-label="이전 페이지" :disabled="!data.previous" @click="$emit('change', page - 1)">
      <Icon name="left" />
    </button>
    <button
      v-for="p in pages"
      :key="p"
      :aria-current="page === p ? 'page' : null"
      @click="$emit('change', p)"
    >
      {{ p }}
    </button>
    <button aria-label="다음 페이지" :disabled="!data.next" @click="$emit('change', page + 1)">
      <Icon name="right" />
    </button>
  </div>
</template>
