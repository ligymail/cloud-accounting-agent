<script setup>
import { inject, onMounted, ref, watch } from 'vue'
import { api } from '../api'
import SubHeader from '../components/SubHeader.vue'
import { monthLabel, fmt } from '../utils'
import PeriodPicker from '../components/PeriodPicker.vue'

const tenantId = inject('tenantId')
const openSub = inject('openSub')
const periods = ref([])
const period = inject('period')
const tenant = ref(null)
const comp = ref(null)
const missing = ref(null)
const msg = ref('')
const loading = ref(false)

async function load() {
  const [list, info, completeness, missingReport] = await Promise.all([
    api.listPeriods(tenantId.value),
    api.getTenant(tenantId.value),
    api.evidenceCompleteness(tenantId.value, period.value),
    api.missingInvoices(tenantId.value, period.value),
  ])
  periods.value = list
  tenant.value = info
  comp.value = completeness
  missing.value = missingReport
}

const taxpayerText = () => {
  const map = { small: '小规模纳税人', general: '一般纳税人' }
  return map[tenant.value?.tax_type] || '未设置'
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
watch(period, load)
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
      <div class="row-kv"><span>纳税人类型</span><span class="v">{{ taxpayerText() }}</span></div>
    </div>

    <div class="section-title">
      记账依据
      <span v-if="comp" class="evidence-badge" :class="comp.unresolved_count ? 'warn' : 'ok'">
        {{ comp.unresolved_count ? `${comp.unresolved_count} 张待补` : '已齐全' }}
      </span>
    </div>
    <div v-if="comp" class="card" style="padding: 8px 14px">
      <div class="row-kv"><span>本期凭证</span><span class="v">{{ comp.total }} 张</span></div>
      <div class="row-kv"><span>依据齐全</span><span class="v">{{ comp.counts.complete }} 张</span></div>
      <div class="row-kv"><span>缺依据 / 部分缺失</span><span class="v" :style="comp.unresolved_count ? 'color: var(--warning)' : 'color: var(--success)'">{{ comp.unresolved_count }} 张</span></div>
      <div
        v-for="it in comp.unresolved"
        :key="it.voucher_id"
        class="row-kv"
        style="cursor: pointer"
        @click="openSub('voucher', { id: it.voucher_id })"
      >
        <span>{{ it.voucher_no }} · {{ it.summary }}</span>
        <span class="v" style="font-size: 11px; color: var(--warning)">缺 {{ it.missing.join('、') || '依据' }}</span>
      </div>
      <div v-if="comp.unresolved_count" style="font-size: 11px; color: var(--text-3); margin-top: 6px">
        点击缺依据凭证可补传发票/回单，或登记暂缺原因。
      </div>
    </div>

    <div class="section-title">缺票 / 无票支出</div>
    <div v-if="missing" class="card" style="padding: 8px 14px">
      <div class="row-kv">
        <span>缺票笔数</span>
        <span class="v" :style="missing.count ? 'color: var(--warning)' : 'color: var(--success)'">{{ missing.count }} 笔</span>
      </div>
      <div class="row-kv"><span>涉及金额</span><span class="v">{{ fmt(missing.amount_total) }}</span></div>
      <div v-if="missing.no_evidence_count" class="row-kv">
        <span>其中无任何依据</span>
        <span class="v" style="color: var(--danger)">{{ missing.no_evidence_count }} 笔 · {{ fmt(missing.no_evidence_amount) }}</span>
      </div>
      <div
        v-for="it in missing.items"
        :key="it.voucher_id"
        class="row-kv"
        style="cursor: pointer"
        @click="openSub('voucher', { id: it.voucher_id })"
      >
        <span>{{ it.voucher_no }} · {{ it.summary }}</span>
        <span class="v" style="font-size: 11px; color: var(--warning)">{{ it.kind_label }} · {{ fmt(it.amount) }}</span>
      </div>
      <div v-if="!missing.count" style="font-size: 11px; color: var(--text-3); margin-top: 6px">本期费用凭证均已取得发票依据。</div>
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
