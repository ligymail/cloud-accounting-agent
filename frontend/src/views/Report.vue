<script setup>
import { computed, inject, onMounted, ref } from 'vue'
import { api } from '../api'
import { fmt, currentPeriod, monthLabel } from '../utils'

const tenantId = inject('tenantId')
const openSub = inject('openSub')

const vouchers = ref([])
const period = ref(currentPeriod())
const seg = ref('income')

const inPeriod = computed(() => vouchers.value.filter((v) => v.period === period.value))

const entries = computed(() => inPeriod.value.flatMap((v) => v.entries.map((e) => ({ ...e, date: v.voucher_date, no: v.voucher_no }))))

const REVENUE_CODES = ['6001', '6051', '6301']
const COST_CODES = ['6401']
const EXPENSE_CODES = ['6601', '6602', '6603', '6403']

const sumCode = (codes, dir) =>
  entries.value.filter((e) => codes.includes(e.account_code) && e.direction === dir).reduce((s, e) => s + e.amount, 0)

const income = computed(() => sumCode(REVENUE_CODES, 'credit'))
const cost = computed(() => sumCode(COST_CODES, 'debit'))
const expenses = computed(() => sumCode(EXPENSE_CODES, 'debit'))
const netProfit = computed(() => income.value - cost.value - expenses.value)

// 资产负债表：按科目类别汇总余额
const ASSET_CODES = ['1001', '1002', '1122', '1123', '1221', '1405', '1601', '1701']
const LIABILITY_CODES = ['2001', '2202', '2203', '2211', '2221', '2241']
const EQUITY_CODES = ['4001', '4103', '4104']

function bal(code) {
  let d = 0, c = 0
  for (const e of entries.value) {
    if (e.account_code !== code) continue
    if (e.direction === 'debit') d += e.amount
    else c += e.amount
  }
  return d - c
}

const assets = computed(() => ASSET_CODES.reduce((s, c) => s + bal(c), 0))
const liabilities = computed(() => LIABILITY_CODES.reduce((s, c) => s + (bal(c) < 0 ? -bal(c) : 0), 0))
const equity = computed(() => EQUITY_CODES.reduce((s, c) => s + (bal(c) < 0 ? -bal(c) : 0), 0) + netProfit.value)

const cashflow = computed(() => bal('1002'))

const expenseBreakdown = computed(() => {
  const map = {}
  for (const e of entries.value) {
    if (e.direction !== 'debit' || ![...COST_CODES, ...EXPENSE_CODES].includes(e.account_code)) continue
    map[e.account_name] = (map[e.account_name] || 0) + e.amount
  }
  const total = Object.values(map).reduce((s, x) => s + x, 0) || 1
  return Object.entries(map).map(([name, amount]) => ({ name, amount, pct: Math.round((amount / total) * 100) })).sort((a, b) => b.amount - a.amount)
})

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
      <div class="t">报表</div>
      <div class="spacer"></div>
      <span class="tag info" style="cursor: pointer" @click="openSub('close')">月末结账</span>
      <span class="tag info">{{ Number(period.split('-')[1]) }} 月</span>
    </div>

    <div class="seg">
      <div class="s" :class="{ active: seg === 'income' }" @click="seg = 'income'">利润表</div>
      <div class="s" :class="{ active: seg === 'balance' }" @click="seg = 'balance'">资产负债表</div>
      <div class="s" :class="{ active: seg === 'cash' }" @click="seg = 'cash'">现金流量</div>
    </div>

    <template v-if="seg === 'income'">
      <div class="chart-card">
        <div class="cc-h"><div class="cc-t">费用构成</div><div class="legend"><span><i style="background: var(--cyan)"></i>费用</span></div></div>
        <div v-if="expenseBreakdown.length" style="display: flex; flex-direction: column; gap: 10px">
          <div v-for="e in expenseBreakdown" :key="e.name" style="display: flex; align-items: center; gap: 8px">
            <span style="font-size: 12px; color: var(--text-2); width: 56px">{{ e.name }}</span>
            <div style="flex: 1; height: 10px; background: var(--surface-2); border-radius: 5px; overflow: hidden">
              <div style="height: 100%; background: linear-gradient(90deg, #3b82f6, #22d3ee); border-radius: 5px" :style="{ width: e.pct + '%' }"></div>
            </div>
            <span style="font-size: 11px; color: var(--text-3); font-family: var(--font-num)">{{ fmt(e.amount) }}</span>
          </div>
        </div>
        <div v-else class="s" style="color: var(--text-3)">暂无费用</div>
      </div>

      <div class="report-table">
        <div class="rt-row head"><span>项目</span><span>金额</span></div>
        <div class="rt-row"><span class="k">营业收入</span><span class="v">{{ fmt(income) }}</span></div>
        <div class="rt-row"><span class="k">营业成本</span><span class="v">{{ fmt(cost) }}</span></div>
        <div class="rt-row"><span class="k">费用合计</span><span class="v">{{ fmt(expenses) }}</span></div>
        <div class="rt-row total"><span>净利润</span><span class="v" style="color: var(--cyan)">{{ fmt(netProfit) }}</span></div>
      </div>
    </template>

    <template v-else-if="seg === 'balance'">
      <div class="report-table">
        <div class="rt-row head"><span>资产</span><span>金额</span></div>
        <div class="rt-row"><span class="k">货币资金</span><span class="v">{{ fmt(bal('1001') + bal('1002')) }}</span></div>
        <div class="rt-row"><span class="k">应收账款</span><span class="v">{{ fmt(bal('1122')) }}</span></div>
        <div class="rt-row"><span class="k">预付账款</span><span class="v">{{ fmt(bal('1123')) }}</span></div>
        <div class="rt-row"><span class="k">固定资产</span><span class="v">{{ fmt(bal('1601')) }}</span></div>
        <div class="rt-row total"><span>资产合计</span><span class="v">{{ fmt(assets) }}</span></div>
      </div>
      <div class="report-table">
        <div class="rt-row head"><span>负债及所有者权益</span><span>金额</span></div>
        <div class="rt-row"><span class="k">应付职工薪酬</span><span class="v">{{ fmt(bal('2211') < 0 ? -bal('2211') : 0) }}</span></div>
        <div class="rt-row"><span class="k">应交税费</span><span class="v">{{ fmt(bal('2221') < 0 ? -bal('2221') : 0) }}</span></div>
        <div class="rt-row"><span class="k">负债合计</span><span class="v">{{ fmt(liabilities) }}</span></div>
        <div class="rt-row"><span class="k">实收资本</span><span class="v">{{ fmt(bal('4001') < 0 ? -bal('4001') : 0) }}</span></div>
        <div class="rt-row"><span class="k">未分配利润</span><span class="v">{{ fmt(netProfit) }}</span></div>
        <div class="rt-row total"><span>负债及权益合计</span><span class="v">{{ fmt(liabilities + equity) }}</span></div>
      </div>
    </template>

    <template v-else>
      <div class="report-table">
        <div class="rt-row head"><span>项目</span><span>金额</span></div>
        <div class="rt-row"><span class="k">经营活动净现金流</span><span class="v" style="color: var(--cyan)">{{ fmt(cashflow) }}</span></div>
        <div class="rt-row"><span class="k">银行存款期末余额</span><span class="v">{{ fmt(bal('1002')) }}</span></div>
      </div>
      <div class="card" style="padding: 14px; color: var(--text-2); font-size: 13px; line-height: 1.6">
        净现金流 = 银行存款（1002）借方 − 贷方净额，反映 {{ monthLabel(period) }} 的真实资金净流入。
      </div>
    </template>

    <div class="section-title">员工费用 <span class="more" @click="openSub('emp-expense')">查看汇总</span></div>
    <div class="card" style="padding: 14px; color: var(--text-3); font-size: 13px">按员工维度统计费用，点击查看详情。</div>
  </div>
</template>
