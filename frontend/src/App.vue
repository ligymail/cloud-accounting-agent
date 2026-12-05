<script setup>
import { provide, ref } from 'vue'
import Home from './views/Home.vue'
import Bookkeeping from './views/Bookkeeping.vue'
import Flow from './views/Flow.vue'
import Report from './views/Report.vue'
import Tax from './views/Tax.vue'
import Mine from './views/Mine.vue'
import Login from './views/Login.vue'

const tabs = [
  { key: 'home', label: '首页', ico: '🏠', comp: Home },
  { key: 'book', label: '记账', ico: '💬', comp: Bookkeeping },
  { key: 'flow', label: '流水', ico: '📋', comp: Flow },
  { key: 'report', label: '报表', ico: '📊', comp: Report },
  { key: 'tax', label: '税务', ico: '🧾', comp: Tax },
  { key: 'mine', label: '我的', ico: '⚙️', comp: Mine },
]

const current = ref('home')
const tenantId = ref(localStorage.getItem('tenant_id') || '')
const authed = ref(!!(localStorage.getItem('token') || localStorage.getItem('tenant_id')))

provide('tenantId', tenantId)
provide('logout', logout)

function onAuthed() {
  tenantId.value = localStorage.getItem('tenant_id') || ''
  authed.value = true
  current.value = 'home'
}

function logout() {
  localStorage.removeItem('token')
  localStorage.removeItem('tenant_id')
  localStorage.removeItem('user_name')
  tenantId.value = ''
  authed.value = false
  current.value = 'home'
}

const currentComp = () => tabs.find((t) => t.key === current.value)?.comp
</script>

<template>
  <div class="app">
    <Login v-if="!authed" @authed="onAuthed" />

    <template v-else>
      <div class="content">
        <component :is="currentComp()" />
      </div>
      <div class="tabbar">
        <button
          v-for="t in tabs"
          :key="t.key"
          class="tab"
          :class="{ active: current === t.key }"
          @click="current = t.key"
        >
          <span class="ico">{{ t.ico }}</span>
          <span>{{ t.label }}</span>
        </button>
      </div>
    </template>
  </div>
</template>
