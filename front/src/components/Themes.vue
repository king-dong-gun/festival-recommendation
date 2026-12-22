<script setup>
import { useSession } from '../stores/session'
defineProps({ selected: { type: Array, default: () => [] } })
defineEmits(['pick'])
const session = useSession()
</script>
<template>
  <div id="themes" aria-label="테마 선택">
    <button
      v-for="t in ['전체', ...session.tags]"
      :key="t"
      :aria-pressed="t === '전체' ? !selected.length : selected.includes(t)"
      @click="$emit('pick', t)"
    >
      <Icon :name="t" />{{ t }}
    </button>
  </div>
</template>
