<script setup>
import { get, errorText } from '../api'
const model = defineModel()
// 중복 확인 결과 {username: {available, message}, ...} — 회원가입은 부모가 받아서 "다음" 전에 확인
const feedback = defineModel('feedback', { default: () => ({}) })
defineProps({ names: Array, errors: Object, check: Boolean, disabled: Boolean })
const labels = {
  username: '아이디',
  name: '이름',
  email: '이메일',
  nickname: '닉네임',
  password: '비밀번호',
  password1: '비밀번호',
  password2: '비밀번호 확인',
  old_password: '현재 비밀번호',
  new_password1: '새 비밀번호',
  new_password2: '새 비밀번호 확인',
}
function setFeedback(k, data) {
  feedback.value = { ...feedback.value, [k]: data }
}
async function verify(k) {
  const v = model.value[k]
  try {
    const data = await get('accounts/check/', { [k]: v })
    if (model.value[k] === v) setFeedback(k, data)
  } catch (e) {
    setFeedback(k, { message: errorText(e) })
  }
}
</script>
<template>
  <label v-for="key in names" :key="key"
    >{{ labels[key] }}
    <span class="inline"
      ><input
        v-model="model[key]"
        :name="key"
        :disabled="disabled"
        :type="key.includes('password') ? 'password' : key === 'email' ? 'email' : 'text'"
        :placeholder="labels[key] + ' 입력'"
        required
        :maxlength="['name', 'nickname'].includes(key) ? 20 : undefined"
        @input="feedback[key] && setFeedback(key, null)"
      />
      <button
        v-if="check && ['username', 'email', 'nickname'].includes(key)"
        type="button"
        :disabled="disabled || !model[key]"
        @click="verify(key)"
      >
        중복 확인
      </button></span
    >
    <small v-if="feedback[key]" :class="feedback[key].available ? 'ok-msg' : 'err'">{{
      feedback[key].message
    }}</small><small v-else-if="errors?.[key]" class="err">{{ errors[key][0] }}</small></label
  >
</template>
