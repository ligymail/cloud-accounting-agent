<script setup>
import { computed, inject, ref, watch } from 'vue'
import { api } from '../api'
import { fmt, monthLabel } from '../utils'
import PeriodPicker from '../components/PeriodPicker.vue'

const tenantId = inject('tenantId')
const openSub = inject('openSub')
const period = inject('period')
const uiMode = inject('uiMode')

const labels = computed(() =>
  uiMode.value === 'pro'
    ? { title: '报表', income: '利润表', balance: '资产负债表', cash: '现金流量' }
    : { title: '经营报表', income: '赚了多少', balance: '家底', cash: '钱的去向' }
)

const seg = ref('income')
const scope = ref('month')
const loading = ref(false)
const income = ref(null)
const balance = ref(null)
const cash = ref(null)

const range = computed(() => {
  const p = period.value || ''
  const year = Number(p.slice(0, 4))
  const month = Number(p.slice(5, 7))
  if (scope.value === 'year') {
    return { start: `${year}-01`, end: `${year}-12` }
  }
  if (scope.value === 'quarter') {
    const qStart = Math.floor((month - 1) / 3) * 3 + 1
    return { start: `${year}-${String(qStart).padStart(2, '0')}`, end: `${year}-${String(qStart + 2).padStart(2, '0')}` }
  }
  return { start: p, end: p }
})

const scopeLabel = computed(() => {
  if (scope.value === 'year') return `${range.value.start.slice(0, 4)} 年`
  if (scope.value === 'quarter') return `${range.value.start.slice(0, 4)} 年 ${range.value.start.slice(5, 7)}–${range.value.end.slice(5, 7)} 月`
  return monthLabel(period.value)
})

const expenseBreakdown = computed(() => {
  if (!income.value) return []
  const rows = [
    { name: '税金及附加', amount: income.value.tax_surcharge },
    { name: '销售费用', amount: income.value.selling },
    { name: '管理费用', amount: income.value.admin },
    { name: '财务费用', amount: income.value.finance },
  ].filter((r) => r.amount > 0)
  const total = rows.reduce((s, r) => s + r.amount, 0) || 1
  return rows.map((r) => ({ ...r, pct: Math.round((r.amount / total) * 100) }))
})

async function load() {
  loading.value = true
  try {
    const [inc, bal, cf] = await Promise.all([
      api.incomeStatement(tenantId.value, range.value),
      api.balanceSheet(tenantId.value, range.value.end),
      api.cashflow(tenantId.value, range.value),
    ])
    income.value = inc
    balance.value = bal
    cash.value = cf
  } catch (e) {
    console.error(e)
  } finally {
    loading.value = false
  }
}

watch([period, scope], load, { immediate: true })
</script>

<template>
  <div>
    <div class="navbar">
      <div class="t">{{ labels.title }}</div>
      <div class="spacer"></div>
      <span v-if="uiMode === 'pro'" class="tag info" style="cursor: pointer" @click="openSub('close')">月末结账</span>
      <PeriodPicker />
    </div>

    <div class="seg" style="margin-bottom: 8px">
      <div class="s" :class="{ active: scope === 'month' }" @click="scope = 'month'">本月</div>
      <div class="s" :class="{ active: scope === 'quarter' }" @click="scope = 'quarter'">本季</div>
      <div class="s" :class="{ active: scope === 'year' }" @click="scope = 'year'">本年</div>
    </div>

    <div class="seg">
      <div class="s" :class="{ active: seg === 'income' }" @click="seg = 'income'">{{ labels.income }}</div>
      <div class="s" :class="{ active: seg === 'balance' }" @click="seg = 'balance'">{{ labels.balance }}</div>
      <div class="s" :class="{ active: seg === 'cash' }" @click="seg = 'cash'">{{ labels.cash }}</div>
    </div>

    <div style="font-size: 12px; color: var(--text-3); margin: 4px 0 10px">统计范围：{{ scopeLabel }}</div>

    <div v-if="loading" class="empty">加载中…</div>

    <template v-else-if="seg === 'income' && income">
      <div class="big-num" style="margin-bottom: 10px">
        <div class="l">这段时间净赚</div>
        <div class="n"><b>{{ fmt(income.net_profit) }}</b></div>
        <div class="d cyan">收入减去成本、费用和税费</div>
      </div>
      <div class="chart-card">
        <div class="cc-h"><div class="cc-t">钱花在哪了</div><div class="legend"><span><i style="background: var(--cyan)"></i>费用</span></div></div>
        <div v-if="expenseBreakdown.length" style="display: flex; flex-direction: column; gap: 10px">
          <div v-for="e in expenseBreakdown" :key="e.name" style="display: flex; align-items: center; gap: 8px">
            <span style="font-size: 12px; color: var(--text-2); width: 72px">{{ e.name }}</span>
            <div style="flex: 1; height: 10px; background: var(--surface-2); border-radius: 5px; overflow: hidden">
              <div style="height: 100%; background: linear-gradient(90deg, #3b82f6, #22d3ee); border-radius: 5px" :style="{ width: e.pct + '%' }"></div>
            </div>
            <span style="font-size: 11px; color: var(--text-3); font-family: var(--font-num)">{{ fmt(e.amount) }}</span>
          </div>
        </div>
        <div v-else class="s" style="color: var(--text-3)">暂无费用</div>
      </div>

      <details class="acc-details" :open="uiMode === 'pro'">
        <summary>查看会计明细（专业）</summary>
        <div class="report-table">
          <div class="rt-row head"><span>项目</span><span>金额</span></div>
          <div class="rt-row"><span class="k">一、营业收入</span><span class="v">{{ fmt(income.revenue) }}</span></div>
          <div class="rt-row"><span class="k">减：营业成本</span><span class="v">{{ fmt(income.cost) }}</span></div>
          <div class="rt-row"><span class="k">减：税金及附加</span><span class="v">{{ fmt(income.tax_surcharge) }}</span></div>
          <div class="rt-row"><span class="k">减：销售费用</span><span class="v">{{ fmt(income.selling) }}</span></div>
          <div class="rt-row"><span class="k">减：管理费用</span><span class="v">{{ fmt(income.admin) }}</span></div>
          <div class="rt-row"><span class="k">减：财务费用</span><span class="v">{{ fmt(income.finance) }}</span></div>
          <div class="rt-row"><span class="k">二、营业利润</span><span class="v">{{ fmt(income.operating_profit) }}</span></div>
          <div class="rt-row"><span class="k">加：营业外收入</span><span class="v">{{ fmt(income.non_op_income) }}</span></div>
          <div class="rt-row"><span class="k">减：营业外支出</span><span class="v">{{ fmt(income.non_op_expense) }}</span></div>
          <div class="rt-row"><span class="k">三、利润总额</span><span class="v">{{ fmt(income.total_profit) }}</span></div>
          <div class="rt-row"><span class="k">减：所得税费用</span><span class="v">{{ fmt(income.income_tax) }}</span></div>
          <div class="rt-row total"><span>净利润</span><span class="v" style="color: var(--cyan)">{{ fmt(income.net_profit) }}</span></div>
        </div>
      </details>
    </template>

    <template v-else-if="seg === 'balance' && balance">
      <div class="big-num" style="margin-bottom: 10px">
        <div class="l">公司现在有多少家底</div>
        <div class="n"><b>{{ fmt(balance.assets_total) }}</b></div>
        <div class="d cyan">资产合计，减去欠款才是真正属于你的</div>
      </div>
      <details class="acc-details" :open="uiMode === 'pro'">
        <summary>查看家底明细（专业）</summary>
        <div class="report-table">
          <div class="rt-row head"><span>资产</span><span>金额</span></div>
          <div v-for="r in balance.assets" :key="r.code" class="rt-row">
            <span class="k">{{ r.name }}</span><span class="v">{{ fmt(r.closing) }}</span>
          </div>
          <div class="rt-row total"><span>资产合计</span><span class="v">{{ fmt(balance.assets_total) }}</span></div>
        </div>
        <div class="report-table">
          <div class="rt-row head"><span>负债及所有者权益</span><span>金额</span></div>
          <div v-for="r in balance.liabilities" :key="'l' + r.code" class="rt-row">
            <span class="k">{{ r.name }}</span><span class="v">{{ fmt(r.closing) }}</span>
          </div>
          <div class="rt-row"><span class="k">负债合计</span><span class="v">{{ fmt(balance.liabilities_total) }}</span></div>
          <div v-for="r in balance.equity" :key="'e' + r.code" class="rt-row">
            <span class="k">{{ r.name }}</span><span class="v">{{ fmt(r.closing) }}</span>
          </div>
          <div class="rt-row total"><span>负债及权益合计</span><span class="v">{{ fmt(balance.liabilities_equity_total) }}</span></div>
        </div>
        <div class="card" style="padding: 10px 14px; font-size: 12px; color: var(--text-2); display: flex; justify-content: space-between">
          <span>试算平衡</span>
          <span :style="balance.balanced ? 'color: var(--success)' : 'color: var(--danger)'">{{ balance.balanced ? '平衡' : '不平衡' }}</span>
        </div>
      </details>
    </template>

    <template v-else-if="seg === 'cash' && cash">
      <div class="big-num" style="margin-bottom: 10px">
        <div class="l">手头现金变化</div>
        <div class="n"><b>{{ fmt(cash.net_increase) }}</b></div>
        <div class="d cyan">实际收到和付出去的钱</div>
      </div>
      <details class="acc-details" :open="uiMode === 'pro'">
        <summary>查看现金明细（专业）</summary>
        <div class="report-table">
          <div class="rt-row head"><span>项目</span><span>金额</span></div>
          <div class="rt-row"><span class="k">经营活动现金流入</span><span class="v">{{ fmt(cash.operating.inflow) }}</span></div>
          <div class="rt-row"><span class="k">经营活动现金流出</span><span class="v">{{ fmt(cash.operating.outflow) }}</span></div>
          <div class="rt-row total"><span>经营活动净现金流</span><span class="v">{{ fmt(cash.operating.net) }}</span></div>
          <div class="rt-row"><span class="k">投资活动净现金流</span><span class="v">{{ fmt(cash.investing.net) }}</span></div>
          <div class="rt-row"><span class="k">筹资活动净现金流</span><span class="v">{{ fmt(cash.financing.net) }}</span></div>
          <div class="rt-row total"><span>现金净增加额</span><span class="v" style="color: var(--cyan)">{{ fmt(cash.net_increase) }}</span></div>
          <div class="rt-row"><span class="k">期初现金余额</span><span class="v">{{ fmt(cash.opening_cash) }}</span></div>
          <div class="rt-row"><span class="k">期末现金余额</span><span class="v">{{ fmt(cash.closing_cash) }}</span></div>
        </div>
      </details>
      <div class="card" style="padding: 14px; color: var(--text-2); font-size: 13px; line-height: 1.6">
        只统计公司实际收到和实际付出去的钱；账户之间互转不算收支。
      </div>
    </template>

    <div v-else class="empty">暂无数据</div>

    <div class="section-title">员工费用 <span class="more" @click="openSub('emp-expense')">查看汇总</span></div>
    <div class="card" style="padding: 14px; color: var(--text-3); font-size: 13px">按员工维度统计费用，点击查看详情。</div>
  </div>
</template>

<style scoped>
.acc-details {
  margin-bottom: 12px;
}
.acc-details > summary {
  cursor: pointer;
  font-size: 12px;
  color: var(--text-3);
  padding: 10px 2px 6px;
  list-style: none;
}
.acc-details > summary::-webkit-details-marker {
  display: none;
}
.acc-details > summary::before {
  content: '▸ ';
}
.acc-details[open] > summary::before {
  content: '▾ ';
}
</style>
