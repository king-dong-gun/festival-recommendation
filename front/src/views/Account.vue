<script setup>
import { ref, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useSession } from '../stores/session'
import { errorText, post, notify } from '../api'
import Fields from '../components/Fields.vue'
import Preferences from '../components/Preferences.vue'
const route = useRoute(),
  router = useRouter(),
  session = useSession()
const signup = route.path === '/signup',
  step = ref(1),
  busy = ref(false),
  errors = ref({}),
  message = ref(''),
  checked = ref({}) // 아이디·닉네임·이메일 중복 확인 결과 (값을 바꾸면 지워짐)
const UNIQUE = ['username', 'nickname', 'email']
const values = ref({
  preferred_regions: [],
  preferred_tags: [],
  terms_agreed: false,
  privacy_agreed: false,
})
const names = ['username', 'password1', 'password2', 'email', 'name', 'nickname']
const dialog = ref(),
  mode = ref(''),
  find = ref({}),
  answer = ref('')
const redirect = computed(() =>
  typeof route.query.redirect === 'string' && /^\/(?![\/\\])/.test(route.query.redirect)
    ? route.query.redirect
    : '/',
)
function clearFieldError({ target }) {
  if (!signup || step.value !== 2) return
  delete errors.value[target.name]
  if (target.name === 'password1') delete errors.value.password2
  message.value = ''
}
async function submit() {
  if (busy.value) return
  message.value = ''
  errors.value = {}
  busy.value = true
  try {
    if (signup && step.value === 1) {
      step.value++
      return
    }
    if (signup && step.value === 2) {
      if (values.value.password1 !== values.value.password2) {
        errors.value.password2 = ['비밀번호가 일치하지 않아요.']
        return
      }
      // 중복 확인 버튼을 눌러 사용 가능이 나온 칸만 통과
      const unchecked = UNIQUE.filter((key) => !checked.value[key])
      for (const key of unchecked) errors.value[key] = ['중복 확인을 눌러 주세요.']
      if (unchecked.length || UNIQUE.some((key) => !checked.value[key].available)) {
        message.value = '아이디·닉네임·이메일 중복 확인을 마쳐 주세요.'
        return
      }
      const password = await post('accounts/check/password/', { password: values.value.password1 })
      if (!password.valid) {
        errors.value.password1 = [password.messages.join(' ')]
        return
      }
      step.value++
      return
    }
    await session.login(
      signup ? 'signup' : 'login',
      signup ? values.value : { username: values.value.username, password: values.value.password },
    )
    router.replace(redirect.value)
  } catch (e) {
    errors.value = e.response?.data || {}
    if (signup && step.value === 2 && errors.value.password) {
      errors.value = { password1: errors.value.password }
      return
    }
    if (signup && names.some((k) => errors.value[k])) {
      // 가입 직전에 누가 먼저 쓴 값이면 그 칸은 다시 확인하게
      for (const k of UNIQUE) if (errors.value[k]) delete checked.value[k]
      step.value = 2
    }
    message.value =
      Object.keys(errors.value).some((k) => names.includes(k)) && signup
        ? '입력한 회원정보를 확인해 주세요.'
        : errorText(e)
  } finally {
    busy.value = false
  }
}
function previousStep() {
  step.value--
  message.value = ''
  errors.value = {}
}
function open(type) {
  mode.value = type
  answer.value = ''
  find.value = {}
  dialog.value.showModal()
}
async function recover() {
  busy.value = true
  try {
    const r = await post('accounts/find/' + mode.value + '/', find.value)
    if (mode.value === 'username') answer.value = '가입한 아이디는 ' + r.username + ' 입니다.'
    else if (mode.value === 'password') {
      find.value = { uid: r.uid, token: r.token }
      mode.value = 'password/reset'
      answer.value = ''
    } else {
      dialog.value.close()
      notify('새 비밀번호로 로그인해 주세요.')
    }
  } catch (e) {
    answer.value = errorText(e)
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <main class="auth" :class="{ wide: signup }">
    <section class="art">
      <h2>
        {{ signup ? '좋아하는 지역과 테마를 고르면' : '다시 만나서 반가워요!' }}<br />{{
          signup ? '딱 맞는 축제를 골라 드려요' : '내 취향 축제를 이어서 볼까요?'
        }}
      </h2>
    </section>
    <section class="panel">
      <div class="box">
        <h1>{{ signup ? '회원가입' : '로그인' }}</h1>
        <p class="lead">
          {{
            signup
              ? '축제어때에서 나만의 축제를 찾아보세요.'
              : '나만의 축제와 후기를 한곳에서 만나보세요.'
          }}
        </p>
        <ol class="steps" v-if="signup">
          <li
            v-for="(t, i) in ['약관 동의', '회원정보', '취향 선택']"
            :key="t"
            :class="{ on: step === i + 1, done: step > i + 1 }"
          >
            {{ t }}
          </li>
        </ol>
        <form class="f" @submit.prevent="submit" @input="clearFieldError">
          <p role="alert" v-if="message" class="err">{{ message }}</p>
          <Fields v-if="!signup" :names="['username', 'password']" v-model="values" :errors />
          <div v-else-if="step === 1" class="agree">
            <label class="all"
              ><input
                type="checkbox"
                :checked="values.terms_agreed && values.privacy_agreed"
                @change="values.terms_agreed = values.privacy_agreed = $event.target.checked"
              />전체 동의</label
            >
            <label
              ><input type="checkbox" required v-model="values.terms_agreed" />이용약관 동의
              (필수)</label
            >
            <label
              ><input type="checkbox" required v-model="values.privacy_agreed" />개인정보 수집 및 이용
              동의 (필수)</label
            >
          </div>
          <Fields
            v-else-if="step === 2"
            :names
            v-model="values"
            v-model:feedback="checked"
            :errors
            :disabled="busy"
            check
          />
          <template v-else
            ><p>선택 사항이에요. 지역과 테마를 각각 최대 3개 골라 주세요.</p>
            <Preferences v-model="values"
          /></template>
          <button class="primary" :disabled="busy">
            {{ signup ? (step === 3 ? '가입하기' : '다음') : '로그인' }}
          </button>
          <button
            v-if="signup && step > 1"
            :disabled="busy"
            type="button"
            class="muted"
            @click="previousStep"
          >
            이전 단계
          </button>
        </form>
        <div class="find-links" v-if="!signup">
          <button @click="open('username')">아이디 찾기</button
          ><button @click="open('password')">비밀번호 찾기</button>
        </div>
        <div class="sub-link">
          {{ signup ? '이미 회원이신가요?' : '아직 회원이 아니신가요?' }}
          <RouterLink :to="{ path: signup ? '/login' : '/signup', query: route.query }">{{
            signup ? '로그인' : '회원가입'
          }}</RouterLink>
        </div>
      </div>
    </section>
    <dialog ref="dialog" class="modal">
      <div>
        <button class="close" aria-label="닫기" @click="dialog.close()"><Icon name="close" /></button>
        <h2>{{ mode === 'username' ? '아이디 찾기' : '비밀번호 재설정' }}</h2>
        <form class="f" @submit.prevent="recover">
          <Fields
            :names="
              mode === 'username'
                ? ['name', 'email']
                : mode === 'password'
                  ? ['username', 'name', 'email']
                  : ['new_password1', 'new_password2']
            "
            v-model="find"
          />
          <p v-if="answer">{{ answer }}</p>
          <button :disabled="busy" class="primary">확인</button>
        </form>
      </div>
    </dialog>
  </main>
</template>
