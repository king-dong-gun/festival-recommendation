<script setup>
import { useSession } from '../stores/session'
const model = defineModel()
const session = useSession()
function toggle(key, v) {
  const list = model.value[key]
  if (list.includes(v)) list.splice(list.indexOf(v), 1)
  else if (list.length < 3) list.push(v)
}
</script>
<template>
  <div
    v-for="(title, key) in { preferred_regions: '선호 지역', preferred_tags: '선호 테마' }"
    :key="key"
  >
    <div class="section-t">
      {{ title }} <small>{{ model[key].length }} / 3</small>
    </div>
    <div :class="key === 'preferred_tags' ? 'theme-pick' : 'chips'">
      <button
        v-for="item in key === 'preferred_tags' ? session.tags : session.regions"
        :key="item"
        type="button"
        :class="{ chip: key === 'preferred_regions' }"
        :disabled="model[key].length >= 3 && !model[key].includes(item)"
        :aria-pressed="model[key].includes(item)"
        @click="toggle(key, item)"
      >
        <Icon v-if="key === 'preferred_tags'" :name="item" />{{ item }}
      </button>
    </div>
  </div>
</template>
