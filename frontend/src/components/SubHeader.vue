<script setup>
import { inject } from 'vue'
defineProps({ title: { type: String, default: '' } })
const closeSub = inject('closeSub')
</script>

<template>
  <div class="navbar">
    <div class="back" @click="closeSub()">‹</div>
    <div class="t">{{ title }}</div>
    <div class="spacer"></div>
    <slot />
  </div>
</template>
