<script setup>
import UserAvatar from '../components/UserAvatar.vue'
import { nextTick, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api, get, post, errorText, notify } from '../api'
import { useSession } from '../stores/session'
import { useData, shortDate, redirectLogin, copy } from '../composables/data'
const id = useRoute().params.id,
  router = useRouter(),
  session = useSession(),
  url = 'posts/' + id + '/'
const {
  result: p,
  error,
  loading,
  reload,
} = useData(
  () => id,
  async (_, signal) => {
    const [item, comments] = await Promise.all([
      get(url, {}, signal),
      get(url + 'comments/', {}, signal),
    ])
    item.comments = comments
    if (item.festival)
      item.related = (
        await get('posts/', { festival: item.festival.id, category: 'review', page_size: 5 }, signal)
      ).results.filter((x) => x.id !== item.id)
    return item
  },
)
const input = ref(null)
const busy = ref(false),
  content = ref(''),
  edit = ref(null),
  reply = ref(null)
function copyPage() {
  copy(location.href)
}
function reset() {
  content.value = ''
  edit.value = reply.value = null
}
async function act(kind, c) {
  if (!session.key) return redirectLogin(router)
  if (busy.value) return
  if (kind === 'delete' && !confirm((c ? '댓글' : '게시글') + '을 삭제할까요?')) return
  busy.value = true
  try {
    if (kind === 'like') {
      const r = await post(url + 'like/')
      p.value.is_liked = r.liked
      p.value.like_count = r.like_count
    } else if (kind === 'delete' && !c) {
      await api.delete(url)
      router.replace('/community')
    } else {
      if (kind === 'delete') await api.delete('comments/' + c.id + '/')
      else if (edit.value) await api.patch('comments/' + edit.value + '/', { content: content.value })
      else await post(url + 'comments/', { content: content.value, parent: reply.value?.id })
      reset()
      p.value.comments = await get(url + 'comments/')
      p.value.comment_count = p.value.comments.reduce(
        (n, x) => n + Number(!x.is_deleted) + x.replies.length,
        0,
      )
    }
  } catch (e) {
    notify(errorText(e))
  } finally {
    busy.value = false
  }
}
async function focus(c, editing) {
  if (busy.value) return
  if (!session.key) return redirectLogin(router)
  reset()
  if (editing) {
    edit.value = c.id
    content.value = c.content
  } else reply.value = c
  await nextTick()
  input.value?.focus()
}
</script>
<template>
  <main class="wrap page">
    <LoadState :loading :error @retry="reload">
      <div class="title">
        <RouterLink class="btn-line" to="/community">목록</RouterLink>
        <div class="d-flex gap-2" v-if="p.is_mine">
          <RouterLink class="btn-line" :to="'/community/' + id + '/edit'">수정</RouterLink
          ><button class="btn-line" @click="act('delete')">삭제</button>
        </div>
      </div>
      <div class="detail-body">
        <section>
          <div class="post-head">
            <span class="cat" :class="p.category">{{
              p.category === 'review' ? '축제 후기' : '자유게시판'
            }}</span>
            <h1>{{ p.title }}</h1>
            <div class="meta">{{ p.author.nickname }} · {{ shortDate(p.created_at) }}</div>
          </div>
          <FestivalCard v-if="p.festival" :f="p.festival" compact />
          <p class="post-content">{{ p.content }}</p>
          <div class="gallery">
            <img v-for="im in p.images" :key="im.id" :src="im.image" alt="게시글 사진" />
          </div>
          <div class="post-actions">
            <button class="like-btn" :aria-pressed="p.is_liked" :disabled="busy" @click="act('like')">
              <Icon name="thumb" />좋아요 {{ p.like_count }}</button
            ><button class="btn-line" @click="copyPage">링크 복사</button>
          </div>
          <section class="comments">
            <h2>
              댓글 <em>{{ p.comment_count }}</em>
            </h2>
            <Teleport :disabled="!reply" :to="reply ? '#comment-' + reply.id : 'body'">
              <form class="f cbox" @submit.prevent="act('send')">
                <div class="box">
                  <div v-if="edit || reply" class="title">
                    {{ edit ? '댓글 수정' : reply.author.nickname + '님에게 답글'
                    }}<button type="button" :disabled="busy" @click="reset">취소</button>
                  </div>
                  <textarea
                    ref="input"
                    id="comment"
                    v-model.trim="content"
                    maxlength="1000"
                    required
                    :placeholder="reply ? '답글을 입력하세요' : '댓글을 입력하세요'"
                  ></textarea>
                  <div class="row-end">
                    <button class="send" :disabled="busy">{{ !session.key ? '로그인' : reply ? '답글 등록' : '등록' }}</button>
                  </div>
                </div>
              </form>
            </Teleport>
            <template v-for="root in p.comments" :key="root.id"
              ><div
                v-for="c in [root, ...root.replies]"
                :key="c.id"
                :id="'comment-' + c.id"
                :class="{ replies: c.parent }"
              >
                <div class="c-item" :class="{ deleted: c.is_deleted }">
                  <span v-if="c.parent" class="visually-hidden">답글</span>
                  <UserAvatar :src="c.author?.profile_image" />
                  <div class="c-body">
                    <div class="c-who">{{ c.author?.nickname }} · {{ shortDate(c.created_at) }}</div>
                    <p>{{ c.content }}</p>
                    <div class="c-tools" v-if="!c.is_deleted">
                      <button v-if="!c.parent && reply?.id !== c.id" @click="focus(c, false)">답글</button
                      ><template v-if="c.is_mine"
                        ><button @click="focus(c, true)">수정</button
                        ><button class="del" @click="act('delete', c)">삭제</button></template
                      >
                    </div>
                  </div>
                </div>
              </div></template
            >
          </section>
        </section>
        <aside class="aside-card" v-if="p.festival">
          <h3>이 축제의 다른 후기</h3>
          <RouterLink
            class="ranking"
            v-for="other in p.related"
            :key="other.id"
            :to="'/community/' + other.id"
            >{{ other.title }}</RouterLink
          ><RouterLink class="more-link" :to="'/community?festival=' + p.festival.id"
            >후기 모두 보기 ›</RouterLink
          >
        </aside>
      </div></LoadState
    >
  </main>
</template>
