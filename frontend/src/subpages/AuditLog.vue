<script setup>
import { inject, onMounted, ref } from 'vue'
import { api } from '../api'
import SubHeader from '../components/SubHeader.vue'

const tenantId = inject('tenantId')
const logs = ref([])
const loading = ref(false)

async function load() {
  loading.value = true
  try {
    logs.value = await api.listAuditLogs(tenantId.value)
  } catch (e) {
    console.error(e)
  } finally {
    loading.value = false
  }
}

function timeText(t) {
  if (!t) return ''
  const d = new Date(t)
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}

onMounted(load)
</script>

<template>
  <div>
    <SubHeader title="操作日志" />
    <div v-if="loading" class="empty">加载中…</div>
    <template v-else-if="logs.length">
      <div v-for="l in logs" :key="l.id" class="card" style="padding: 12px 14px; margin-bottom: 8px">
        <div style="display: flex; justify-content: space-between; align-items: center">
          <div style="font-size: 14px; font-weight: 600">{{ l.action }}{{ l.target_type }}</div>
          <div style="font-size: 11px; color: var(--text-3)">{{ timeText(l.created_at) }}</div>
        </div>
        <div style="font-size: 12px; color: var(--text-2); margin-top: 4px">{{ l.detail || '—' }}</div>
      </div>
    </template>
    <div v-else class="empty">暂无操作记录</div>
  </div>
</template>
