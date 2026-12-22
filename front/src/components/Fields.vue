<script setup>
import { reactive } from 'vue'
import { get, errorText } from '../api'
const model = defineModel()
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
const feedback = reactive({})
async function verify(k) {
  const v = model.value[k]
  try {
    const data = await get('accounts/check/', { [k]: v })
    if (model.value[k] === v) feedback[k] = data
  } catch (e) {
    feedback[k] = { message: errorText(e) }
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
        @input="feedback[key] = null"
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
