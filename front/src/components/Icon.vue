<script setup>
import { icon } from '../assets/icons'
defineProps({ name: String })
</script>
<template><span :data-icon="name" v-html="icon(name)" aria-hidden="true"></span></template>
