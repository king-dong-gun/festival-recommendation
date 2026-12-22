<script setup>
import { shortDate } from '../composables/data'
defineProps({ post: Object })
</script>
<template>
  <RouterLink :to="'/community/' + post.id" class="post-row"
    ><span class="body">
      <span class="labels"
        ><span class="cat" :class="post.category">{{
          post.category === 'review' ? '축제 후기' : '자유'
        }}</span
        ><span class="fest-chip" v-if="post.festival"
          ><Icon name="pin" />{{ post.festival.title }}</span
        ></span
      >
      <strong>{{ post.title }}</strong><span class="ex">{{ post.excerpt }}</span>
      <span class="foot"
        ><b>{{ post.author.nickname }}</b
        >{{ shortDate(post.created_at)
        }}<span class="cnt"><Icon name="thumb" />{{ post.like_count }}</span
        ><span class="cnt"><Icon name="chat" />{{ post.comment_count }}</span></span
      ></span
    >
    <span v-if="post.thumbnail" class="thumb"
      ><Photo :src="post.thumbnail" /><small v-if="post.image_count > 1"
        >+{{ post.image_count - 1 }}</small
      ></span
    ></RouterLink
  >
</template>
