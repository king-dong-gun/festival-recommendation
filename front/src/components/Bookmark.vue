<script setup>
import { useSession } from '../stores/session'
import { useRouter } from 'vue-router'
import { redirectLogin } from '../composables/data'
defineProps({ f: Object, detail: Boolean })
const session = useSession(),
  router = useRouter()
</script>
<template>
  <button
    :class="detail ? 'line' : 'heart'"
    :aria-label="f.title + ' 찜'"
    :aria-pressed="session.marked(f)"
    :disabled="session.busy[f.id]"
    @click="session.key ? session.toggle(f) : redirectLogin(router)"
  >
    <Icon name="heart" /><template v-if="detail"
      >찜 {{ session.marks[f.id]?.bookmark_count ?? f.bookmark_count }}</template
    >
  </button>
</template>
