<script setup>
import Bookmark from './Bookmark.vue'
import { state, dates, feeLabel } from '../composables/data'
defineProps({ f: Object, compact: Boolean, tags: Boolean })
</script>
<template>
  <article>
    <RouterLink :class="compact ? 'row' : 'card'" :to="'/festivals/' + f.id">
      <span class="cover"
        ><Photo :src="f.image_url" /><span v-if="!compact" class="status" :data-status="state(f)">{{
          state(f)
        }}</span></span
      >
      <span class="card-copy"
        ><strong>{{ f.title }}</strong
        ><span class="meta"><Icon name="pin" />{{ f.region }} {{ f.address?.split(' ')[1] }}</span
        ><span class="meta"><Icon name="calendar" />{{ dates(f) }}</span>
        <span class="reasons" v-if="f.reasons || tags || feeLabel(f)"
          ><span v-if="feeLabel(f)" :class="['reason r', f.fee_type]">{{ feeLabel(f) }}</span
          ><template v-if="f.reasons"
            ><span v-if="f.source === 'seasonal'" class="reason s">지난 행사</span
            ><span class="reason t" v-for="r in f.reasons" :key="r">{{ r }}</span></template
          ><template v-else-if="tags"
            ><span v-for="tag in f.tags" :key="tag" class="reason t">#{{ tag }}</span></template
          ></span
        >
      </span></RouterLink
    ><Bookmark v-if="!compact" :f="f" />
  </article>
</template>
