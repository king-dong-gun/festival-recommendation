<script setup>
import { computed, onBeforeUnmount, ref } from 'vue'

const props = defineProps({
  title: String,
  icon: String,
  value: String,
  options: Array,
  layout: String,
})
const emit = defineEmits(['select'])
const current = computed(() => props.options.find((o) => o.value === props.value) || props.options[0])
const root = ref(null)
const trigger = ref(null)
const open = ref(false)

function outside(event) {
  if (!root.value.contains(event.target)) close()
}
function close() {
  open.value = false
  document.removeEventListener('pointerdown', outside)
  document.removeEventListener('focusin', outside)
}
function toggle() {
  if (open.value) return close()
  open.value = true
  document.addEventListener('pointerdown', outside)
  document.addEventListener('focusin', outside)
}
function select(value) {
  close()
  trigger.value.focus()
  if (value !== props.value) emit('select', value)
}
onBeforeUnmount(close)
</script>

<template>
  <div ref="root" class="filter-pick" @keydown.esc="close(); trigger.focus()">
    <button
      ref="trigger"
      type="button"
      class="sort"
      :class="{ filtered: current.value !== options[0].value }"
      :aria-label="title + ' · ' + current.label"
      aria-haspopup="dialog"
      :aria-expanded="open"
      @click="toggle"
    >
      <Icon :name="icon" />{{ current.label }}<Icon name="down" />
    </button>
    <div v-if="open" class="pick-pop" :class="layout" role="dialog" :aria-label="title">
      <strong class="pick-title">{{ title }}</strong>
      <div class="pick-grid">
        <button
          v-for="option in options"
          :key="option.value"
          type="button"
          :class="{ on: option.value === current.value }"
          :aria-pressed="option.value === current.value"
          @click="select(option.value)"
        >
          {{ option.label }}
        </button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.filter-pick {
  position: relative;
}
.sort {
  white-space: nowrap;
}
.sort[aria-expanded=true] {
  border-color: var(--red);
  color: var(--red);
}
.pick-pop {
  top: calc(100% + 10px);
  right: 0;
  left: auto;
  max-width: calc(100vw - 32px);
  max-height: 55vh;
  overflow-y: auto;
}
.theme .pick-grid {
  grid-template-columns: repeat(3, 1fr);
}
.order {
  width: 164px;
}
.order .pick-grid {
  grid-template-columns: 1fr;
}
@media (max-width: 800px) {
  .filter-pick {
    position: static;
  }
  .sort {
    padding: 8px 10px;
    font-size: 13px;
  }
}
</style>
