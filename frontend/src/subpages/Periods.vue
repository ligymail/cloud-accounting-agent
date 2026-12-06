<script setup>
import { inject, onMounted, ref } from 'vue'
import { api } from '../api'
import SubHeader from '../components/SubHeader.vue'
import { monthLabel } from '../utils'
import PeriodPicker from '../components/PeriodPicker.vue'

const tenantId = inject('tenantId')
const periods = ref([])
const period = inject('period')
const msg = ref('')
const loading = ref(false)

async function load() {
  periods.value = await api.listPeriods(tenantId.value)
}

async function close() {
  loading.value = true
  msg.value = ''
  try {
    await api.closePeriod(tenantId.value, period.value)
    msg.value = `${monthLabel(period.value)} 已完成月结`
    await load()
  } catch (e) {
    msg.value = e.message
  } finally {
    loading.value = false
  }
}

async function reopen() {
  loading.value = true
  msg.value = ''
  try {
    const res = await api.reopenPeriod(tenantId.value, period.value)
    msg.value = `${monthLabel(period.value)} 已反结账${res.removed_vouchers?.length ? `，删除结转凭证 ${res.removed_vouchers.join('、')}` : ''}`
    await load()
  } catch (e) {
    msg.value = e.message
  } finally {
    loading.value = false
  }
}

const statusOf = (p) => {
  const found = periods.value.find((x) => x.period === p)
  return found ? found.status : 'open'
}

onMounted(load)
</script>

<template>
  <div>
    <SubHeader title="账簿设置">
      <PeriodPicker />
    </SubHeader>

    <div class="card" style="padding: 14px; margin-bottom: 12px">
      <div class="row-kv"><span>当前会计期间</span><span class="v">{{ monthLabel(period) }}</span></div>
      <div class="row-kv"><span>期间状态</span><span class="v" :style="statusOf(period) === 'closed' ? 'color: var(--success)' : 'color: var(--warning)'">{{ statusOf(period) === 'closed' ? '已结账' : '未结账' }}</span></div>
      <div class="row-kv"><span>会计制度</span><span class="v">小企业会计准则</span></div>
      <div class="row-kv"><span>纳税人类型</span><span class="v">小规模纳税人</span></div>
    </div>

    <div class="section-title">会计期间</div>
    <div class="card" style="padding: 6px 14px">
      <div class="row-kv">
        <span>{{ monthLabel(period) }}</span>
        <span class="v" :style="statusOf(period) === 'closed' ? 'color: var(--success)' : 'color: var(--warning)'">{{ statusOf(period) === 'closed' ? '已结账' : '进行中' }}</span>
      </div>
      <div v-for="p in periods.filter((x) => x.period !== period.value)" :key="p.period" class="row-kv">
        <span>{{ monthLabel(p.period) }}</span>
        <span class="v">{{ p.status === 'closed' ? '已结账' : '进行中' }}</span>
      </div>
    </div>

    <div v-if="msg" class="card" style="padding: 14px; text-align: center; color: var(--cyan); margin-top: 12px">{{ msg }}</div>

    <button class="btn btn-primary" style="margin-top: 16px" :disabled="loading || statusOf(period) === 'closed'" @click="close">
      {{ loading ? '处理中…' : statusOf(period) === 'closed' ? '本期已结账' : '完成月结' }}
    </button>
    <button v-if="statusOf(period) === 'closed'" class="btn btn-ghost" style="margin-top: 10px" :disabled="loading" @click="reopen">
      {{ loading ? '处理中…' : '反结账（删除结转凭证）' }}
    </button>
    <div class="s" style="text-align: center; color: var(--text-3); margin-top: 10px">结账后本期凭证将锁定，不可新增</div>
  </div>
</template>
