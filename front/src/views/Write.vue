<script setup>
import { ref, reactive, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api, get, errorText, notify } from '../api'
import { useData, dates } from '../composables/data'
const route = useRoute(),
  router = useRouter()
const id = route.params.id
const form = reactive({
  category: route.query.category === 'free' ? 'free' : 'review',
  title: '',
  content: '',
  festival: null,
})
const files = ref([]),
  deleted = [],
  saving = ref(false),
  message = ref('')
const dialog = ref(),
  term = ref(''),
  options = ref([]),
  searching = ref(false)
const { loading, error, reload } = useData(
  () => id,
  async (_, signal) => {
    if (id) {
      const p = await get('posts/' + id + '/', {}, signal)
      if (!p.is_mine) {
        router.replace('/community/' + id)
        return
      }
      Object.assign(form, {
        category: p.category,
        title: p.title,
        content: p.content,
        festival: p.festival,
      })
      files.value = p.images.map((x) => ({ id: x.id, url: x.image }))
    } else if (route.query.festival)
      form.festival = await get('festivals/' + Number(route.query.festival) + '/', {}, signal)
  },
)
function openPicker() {
  dialog.value.showModal()
  search()
}
function selectFestival(festival) {
  form.festival = festival
  dialog.value.close()
}
async function search() {
  if (searching.value) return
  searching.value = true
  try {
    options.value = (await get('festivals/', { keyword: term.value, page_size: 50 })).results
  } catch (e) {
    notify(errorText(e))
  } finally {
    searching.value = false
  }
}
function add(e) {
  for (const file of e.target.files) {
    if (files.value.length >= 5 || file.size > 5 * 1024 * 1024 || !file.type.startsWith('image/')) {
      notify('사진은 장당 5MB 이하로 최대 5장까지 가능해요.')
      continue
    }
    files.value.push({ file, url: URL.createObjectURL(file) })
  }
  e.target.value = ''
}
function remove(i) {
  const [img] = files.value.splice(i, 1)
  if (img.id) deleted.push(img.id)
  else URL.revokeObjectURL(img.url)
}
onUnmounted(() => files.value.forEach((x) => x.file && URL.revokeObjectURL(x.url)))
async function save() {
  if (saving.value) return
  if (form.category === 'review' && !form.festival) {
    message.value = '후기를 남길 축제를 선택해 주세요.'
    return
  }
  const data = new FormData()
  for (const k of ['category', 'title', 'content']) data.append(k, form[k])
  data.append('festival', form.category === 'review' ? form.festival.id : '')
  files.value.forEach((img) => img.file && data.append('images', img.file))
  deleted.forEach((n) => data.append('delete_image_ids', n))
  saving.value = true
  try {
    const { data: p } = id ? await api.patch('posts/' + id + '/', data) : await api.post('posts/', data)
    router.replace('/community/' + p.id)
  } catch (e) {
    message.value = errorText(e)
  } finally {
    saving.value = false
  }
}
</script>
<template>
  <main class="wrap page write">
    <div class="page-head">
      <h1>{{ id ? '글 수정' : '글쓰기' }}</h1>
    </div>
    <LoadState :loading :error @retry="reload"
      ><div class="write-card">
        <form class="f" @submit.prevent="save">
          <div class="cat-pick">
            <button
              type="button"
              v-for="(name, k) in { review: '축제 후기', free: '자유글' }"
              :key="k"
              :aria-pressed="form.category === k"
              @click="form.category = k"
            >
              <b>{{ name }}</b
              ><span>{{ k === 'review' ? '다녀온 축제 이야기' : '자유롭게 나눠요' }}</span>
            </button>
          </div>
          <div v-if="form.category === 'review'" class="picked-fest">
            <template v-if="form.festival"
              ><Photo :src="form.festival.image_url" /><strong>{{
                form.festival.title
              }}</strong></template
            >
            <button
              type="button"
              @click="openPicker"
            >
              {{ form.festival ? '축제 변경' : '축제 선택' }}
            </button>
          </div>
          <label
            >제목<input
              v-model.trim="form.title"
              required
              maxlength="100"
              placeholder="제목을 입력해 주세요"
          /></label>
          <label
            >내용<textarea
              class="big"
              v-model="form.content"
              maxlength="5000"
              required
              placeholder="이야기를 들려주세요."
            ></textarea
            ><small>{{ form.content.length }} / 5,000</small></label
          >
          <div class="field-t">사진 {{ files.length }} / 5 <small>한 장당 최대 5MB</small></div>
          <div class="photo-grid">
            <div class="ph" v-for="(img, i) in files" :key="img.url">
              <img :src="img.url" alt="첨부 사진" /><button
                type="button"
                class="x"
                aria-label="사진 삭제"
                @click="remove(i)"
              >
                <Icon name="close" />
              </button>
            </div>
            <button v-if="files.length < 5" class="add" type="button" @click="$refs.upload.click()">
              <Icon name="plus" />사진 추가
            </button>
          </div>
          <input hidden ref="upload" type="file" multiple accept="image/*" @change="add" />
          <p class="err" role="alert">{{ message }}</p>
          <div class="btns">
            <button type="button" class="cancel" @click="router.back()">취소</button
            ><button class="primary" :disabled="saving">{{ id ? '수정하기' : '등록하기' }}</button>
          </div>
        </form>
      </div></LoadState
    >
    <dialog ref="dialog" class="modal">
      <div>
        <button class="close" aria-label="닫기" @click="dialog.close()"><Icon name="close" /></button>
        <h2>후기 쓸 축제 고르기</h2>
        <div class="find-box">
          <input
            type="search"
            placeholder="축제 이름 또는 지역"
            v-model="term"
            @keyup.enter="search"
          /><button @click="search">검색</button>
        </div>
        <div class="pick-list">
          <p v-if="searching">찾는 중…</p>
          <p v-else-if="!options.length">검색 결과가 없어요.</p>
          <button
            class="row"
            v-for="f in options"
            :key="f.id"
            @click="selectFestival(f)"
          >
            <Photo :src="f.image_url" /><span
              ><strong>{{ f.title }}</strong
              ><span class="meta">{{ f.region }} · {{ dates(f) }}</span></span
            >
          </button>
        </div>
      </div>
    </dialog>
  </main>
</template>
