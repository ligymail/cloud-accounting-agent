<script setup>
import { computed, inject, onMounted, ref } from 'vue'
import { api } from '../api'
import { fmt, fmtNum, monthLabel } from '../utils'
import PeriodPicker from '../components/PeriodPicker.vue'

const tenantId = inject('tenantId')
const openSub = inject('openSub')

const vouchers = ref([])
const period = inject('period')
const setPeriod = inject('setPeriod')

const inPeriod = computed(() => vouchers.value.filter((v) => v.period === period.value))

const cash = (v) =>
  v.entries.reduce((s, e) => (e.account_code === '1002' ? s + (e.direction === 'debit' ? e.amount : -e.amount) : s), 0)

const summary = computed(() => {
  let inflow = 0
  let outflow = 0
  for (const v of inPeriod.value) {
    const c = cash(v)
    if (c > 0) inflow += c
    else if (c < 0) outflow += -c
  }
  return { inflow, outflow, net: inflow - outflow }
})

const groups = computed(() => {
  const map = {}
  for (const v of inPeriod.value) {
    const c = cash(v)
    const item = { ...v, cash: c, cls: c > 0 ? 'in' : c < 0 ? 'out' : 'none' }
    if (!map[v.voucher_date]) map[v.voucher_date] = []
    map[v.voucher_date].push(item)
  }
  return Object.entries(map).sort((a, b) => (a[0] < b[0] ? 1 : -1))
})

function shift(dir) {
  const [year, month] = period.value.split('-').map(Number)
  const target = new Date(year, month - 1 + dir, 1)
  const next = `${target.getFullYear()}-${String(target.getMonth() + 1).padStart(2, '0')}`
  const now = new Date()
  const current = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`
  if (next > current) return
  setPeriod(next)
}

onMounted(async () => {
  try {
    vouchers.value = await api.listVouchers(tenantId.value)
  } catch (e) {
    console.error(e)
  }
})
</script>

<template>
  <div>
    <div class="navbar">
      <div class="t">流水</div>
      <div class="spacer"></div>
      <span class="tag info" style="cursor: pointer" @click="openSub('emp-expense')">员工汇总</span>
    </div>

    <div class="month-switch">
      <div class="arrow" @click="shift(-1)">‹</div>
      <div class="m"><PeriodPicker /></div>
      <div class="arrow" @click="shift(1)">›</div>
    </div>

    <div class="flow-sum">
      <div class="fs"><div class="n" style="color: var(--success)">{{ fmt(summary.inflow) }}</div><div class="l">本月收入</div></div>
      <div class="fs"><div class="n">{{ fmt(summary.outflow) }}</div><div class="l">本月支出</div></div>
      <div class="fs"><div class="n" style="color: var(--cyan)">{{ fmt(summary.net) }}</div><div class="l">净流入</div></div>
    </div>

    <template v-if="groups.length">
      <div v-for="[date, items] in groups" :key="date">
        <div class="flow-date">{{ date.slice(5).replace('-', '-') }}</div>
        <div v-for="it in items" :key="it.id" class="flow-item" @click="openSub('voucher', { id: it.id })">
          <div class="f-ic" :style="it.cls === 'in' ? 'background: var(--success-bg); color: var(--success)' : it.cls === 'out' ? 'background: var(--surface-2); color: var(--text-2)' : 'background: var(--info-bg); color: var(--info)'">
            {{ it.cls === 'in' ? '收' : it.cls === 'out' ? '支' : '记' }}
          </div>
          <div class="f-body">
            <div class="f-t">{{ it.summary || it.voucher_no }}</div>
            <div class="f-s">{{ it.voucher_no }} · {{ it.entries.length }} 条分录</div>
          </div>
          <div class="f-amt" :class="it.cls === 'in' ? 'in' : it.cls === 'out' ? '' : ''">
            {{ it.cash > 0 ? '+' : it.cash < 0 ? '-' : '' }}{{ fmtNum(Math.abs(it.cash) || it.entries.filter(e => e.direction === 'debit').reduce((s, e) => s + e.amount, 0)) }}
          </div>
        </div>
      </div>
    </template>
    <div v-else class="empty">暂无流水记录</div>
  </div>
</template>
