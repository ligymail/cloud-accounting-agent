<script setup>
import { inject, onMounted, ref } from 'vue'
import { api } from '../api'
import SubHeader from '../components/SubHeader.vue'

const tenantId = inject('tenantId')
const logs = ref([])
const loading = ref(false)
const error = ref('')
const action = ref('')
const targetType = ref('')
const verifyResult = ref(null)
const verifying = ref(false)
const rebuilding = ref(false)

const actionOptions = [
  ['', '全部动作'],
  ['create', '新增'],
  ['confirm', '确认'],
  ['review', '审核'],
  ['unreview', '反审核'],
  ['reverse', '红字冲销'],
  ['delete', '删除'],
  ['update', '修改'],
  ['attach', '上传/关联'],
  ['detach', '解除关联'],
  ['evidence_exception', '登记暂缺依据'],
  ['evidence_clear', '撤销暂缺依据'],
  ['archive', '档案归档'],
]

const targetOptions = [
  ['', '全部对象'],
  ['voucher', '凭证'],
  ['document', '单据'],
  ['bank', '银行流水'],
  ['archive', '凭证档案'],
  ['tenant', '企业档案'],
  ['user', '操作员'],
]

async function load() {
  loading.value = true
  error.value = ''
  try {
    logs.value = await api.listAuditLogs(tenantId.value, {
      action: action.value,
      target_type: targetType.value,
    })
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

async function verifyArchives() {
  verifying.value = true
  error.value = ''
  try {
    verifyResult.value = await api.verifyArchives(tenantId.value)
  } catch (e) {
    error.value = e.message
  } finally {
    verifying.value = false
  }
}

async function rebuildArchives() {
  rebuilding.value = true
  error.value = ''
  try {
    const r = await api.rebuildArchives(tenantId.value)
    verifyResult.value = null
    await load()
    error.value = `已补充 ${r.created} 份凭证档案，当前共 ${r.total} 份`
  } catch (e) {
    error.value = e.message
  } finally {
    rebuilding.value = false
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

    <div class="card" style="padding: 12px 14px; margin-bottom: 10px">
      <div style="display: flex; justify-content: space-between; align-items: center; gap: 8px">
        <div>
          <div style="font-size: 14px; font-weight: 600">凭证档案完整性</div>
          <div style="font-size: 12px; color: var(--text-3); margin-top: 3px">
            校验已入账凭证是否被改动
          </div>
        </div>
        <div style="display: flex; gap: 6px">
          <button class="btn btn-soft btn-sm" :disabled="verifying" @click="verifyArchives">
            {{ verifying ? '校验中…' : '校验' }}
          </button>
          <button class="btn btn-ghost btn-sm" :disabled="rebuilding" @click="rebuildArchives">
            {{ rebuilding ? '补充中…' : '补充档案' }}
          </button>
        </div>
      </div>
      <div v-if="verifyResult" style="margin-top: 8px; font-size: 12px">
        <span :style="{ color: verifyResult.broken_count ? 'var(--danger)' : 'var(--success)' }">
          共 {{ verifyResult.total }} 份，{{ verifyResult.broken_count ? `${verifyResult.broken_count} 份异常` : '全部完整' }}
        </span>
        <div v-for="b in verifyResult.broken" :key="b.seq" style="color: var(--danger); margin-top: 4px">
          {{ b.voucher_no }}：{{ b.issues.join('；') }}
        </div>
      </div>
    </div>

    <div class="card" style="padding: 10px 14px; margin-bottom: 10px; display: flex; gap: 8px">
      <select v-model="action" style="flex: 1; min-width: 0" @change="load">
        <option v-for="[val, label] in actionOptions" :key="val" :value="val">{{ label }}</option>
      </select>
      <select v-model="targetType" style="flex: 1; min-width: 0" @change="load">
        <option v-for="[val, label] in targetOptions" :key="val" :value="val">{{ label }}</option>
      </select>
    </div>

    <div v-if="error" class="card" style="padding: 12px 14px; color: var(--warning); margin-bottom: 8px">{{ error }}</div>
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
