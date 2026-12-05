<script setup>
import { onMounted, provide, ref } from 'vue'
import { api } from './api'
import Home from './views/Home.vue'
import Bookkeeping from './views/Bookkeeping.vue'
import Flow from './views/Flow.vue'
import Report from './views/Report.vue'
import Tax from './views/Tax.vue'
import Mine from './views/Mine.vue'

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
const ready = ref(false)

provide('tenantId', tenantId)

onMounted(async () => {
  if (!tenantId.value) {
    try {
      const r = await api.bootstrap()
      tenantId.value = r.tenant_id
      localStorage.setItem('tenant_id', r.tenant_id)
    } catch (e) {
      console.error('初始化失败', e)
    }
  }
  ready.value = true
})

const currentComp = () => tabs.find((t) => t.key === current.value)?.comp
</script>

<template>
  <div class="app">
    <div class="content" v-if="ready">
      <component :is="currentComp()" />
    </div>
    <div class="content empty" v-else>初始化中…</div>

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
  </div>
</template>
