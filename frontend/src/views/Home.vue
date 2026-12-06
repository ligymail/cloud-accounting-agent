<script setup>
import { computed, inject, onMounted, ref, watch } from 'vue'
import { api } from '../api'
import { fmt, monthLabel } from '../utils'
import PeriodPicker from '../components/PeriodPicker.vue'

const tenantId = inject('tenantId')
const openSub = inject('openSub')
const goTab = inject('goTab')
const uiMode = inject('uiMode')

const tenant = ref({ name: '我的企业' })
const dash = ref({ revenue: 0, expense: 0, net_profit: 0, cashflow: 0, tax_payable: 0, pending_confirm: 0, tax_risks: 0 })
const period = inject('period')

const expenseBreakdown = ref([])

const EXPENSE_GROUPS = [
  { codes: ['6401'], name: '营业成本', friendly: '进货 / 成本' },
  { codes: ['6601'], name: '销售费用', friendly: '推广销售' },
  { codes: ['6602'], name: '管理费用', friendly: '日常管理' },
  { codes: ['6603'], name: '财务费用', friendly: '利息手续费' },
  { codes: ['6403'], name: '税金及附加', friendly: '税费' },
]

function load() {
  api.getTenant(tenantId.value).then((t) => (tenant.value = t)).catch(() => {})
  api.getDashboard(tenantId.value, period.value).then((d) => (dash.value = d)).catch(() => {})
  api.listVouchers(tenantId.value).then((vs) => {
    const map = {}
    for (const v of vs) {
      if (v.period !== period.value) continue
      for (const e of v.entries) {
        if (e.direction !== 'debit') continue
        const g = EXPENSE_GROUPS.find((x) => x.codes.includes(e.account_code))
        if (!g) continue
        map[g.name] = (map[g.name] || 0) + e.amount
      }
    }
    const total = Object.values(map).reduce((s, x) => s + x, 0) || 1
    expenseBreakdown.value = Object.entries(map)
      .map(([name, amount]) => ({
        name,
        friendly: EXPENSE_GROUPS.find((g) => g.name === name)?.friendly || name,
        amount,
        pct: Math.round((amount / total) * 100),
      }))
      .sort((a, b) => b.amount - a.amount)
  }).catch(() => {})
}

onMounted(load)
watch(period, load)
</script>

<template>
  <div>
    <div class="navbar">
      <div class="t">{{ tenant.name }}</div>
      <div class="spacer"></div>
      <span class="tag high">经营良好</span>
      <PeriodPicker />
    </div>

    <div class="big-num">
      <div class="l">本月净赚</div>
      <div class="n"><b>{{ fmt(dash.net_profit) }}</b></div>
      <div class="d cyan">收入减支出，按实际业务实时计算</div>
    </div>

    <div class="kpi-grid">
      <div class="kpi"><div class="lb">本月收入</div><div class="v">{{ fmt(dash.revenue) }}</div><div class="d up">客户给的钱</div></div>
      <div class="kpi"><div class="lb">本月支出</div><div class="v">{{ fmt(dash.expense) }}</div><div class="d down">花出去的钱</div></div>
      <div class="kpi"><div class="lb">手头现金</div><div class="v" style="color: var(--cyan)">{{ fmt(dash.cashflow) }}</div><div class="d up">银行存款净增减</div></div>
      <div class="kpi"><div class="lb">待缴税</div><div class="v" style="color: var(--warning)">{{ fmt(dash.tax_payable) }}</div><div class="d">估算还要交的税</div></div>
    </div>

    <div class="chart-card">
      <div class="cc-h"><div class="cc-t">收入与支出</div><div class="legend"><span><i style="background: var(--brand)"></i>收入</span><span><i style="background: var(--border-2)"></i>支出</span></div></div>
      <div style="display: flex; flex-direction: column; gap: 10px">
        <div style="display: flex; align-items: center; gap: 8px">
          <span style="font-size: 12px; color: var(--text-2); width: 40px">收入</span>
          <div style="flex: 1; height: 12px; background: var(--surface-2); border-radius: 6px; overflow: hidden">
            <div style="height: 100%; background: linear-gradient(90deg, #22d3ee, #3b82f6); border-radius: 6px" :style="{ width: (dash.revenue > 0 ? 100 : 0) + '%' }"></div>
          </div>
          <span style="font-size: 11px; color: var(--text-3); font-family: var(--font-num)">{{ fmt(dash.revenue) }}</span>
        </div>
        <div style="display: flex; align-items: center; gap: 8px">
          <span style="font-size: 12px; color: var(--text-2); width: 40px">支出</span>
          <div style="flex: 1; height: 12px; background: var(--surface-2); border-radius: 6px; overflow: hidden">
            <div style="height: 100%; background: rgba(148,163,184,.4); border-radius: 6px" :style="{ width: (dash.revenue > 0 ? Math.min(100, dash.expense / dash.revenue * 100) : 0) + '%' }"></div>
          </div>
          <span style="font-size: 11px; color: var(--text-3); font-family: var(--font-num)">{{ fmt(dash.expense) }}</span>
        </div>
      </div>
    </div>

    <div class="chart-card">
      <div class="cc-h"><div class="cc-t">钱花在哪了</div><div class="legend"><span><i style="background: var(--cyan)"></i>本月支出</span></div></div>
      <div v-if="expenseBreakdown.length" style="display: flex; flex-direction: column; gap: 10px">
        <div v-for="e in expenseBreakdown" :key="e.name" style="display: flex; align-items: center; gap: 8px">
          <span style="font-size: 12px; color: var(--text-2); width: 72px">{{ uiMode === 'pro' ? e.name : e.friendly }}</span>
          <div style="flex: 1; height: 10px; background: var(--surface-2); border-radius: 5px; overflow: hidden">
            <div style="height: 100%; background: linear-gradient(90deg, #3b82f6, #22d3ee); border-radius: 5px" :style="{ width: e.pct + '%' }"></div>
          </div>
          <span style="font-size: 11px; color: var(--text-3); font-family: var(--font-num)">{{ fmt(e.amount) }}</span>
        </div>
      </div>
      <div v-else class="s" style="color: var(--text-3)">本月暂无费用发生</div>
    </div>

    <div class="section-title">今日提醒</div>
    <div class="remind" @click="goTab('book')">
      <div class="r-ic" :style="dash.pending_confirm ? 'background: var(--warning-bg); color: var(--warning)' : 'background: var(--success-bg); color: var(--success)'">{{ dash.pending_confirm ? '!' : '✓' }}</div>
      <div>
        <div class="r-t">{{ dash.pending_confirm ? dash.pending_confirm + ' 笔账待确认' : '没有待确认的账' }}</div>
        <div class="r-s">{{ dash.pending_confirm ? '点击核对，确认后自动入账' : '所有账都记好了' }}</div>
      </div>
      <span class="r-arrow">›</span>
    </div>
    <div class="remind" @click="goTab('tax')">
      <div class="r-ic" style="background: var(--danger-bg); color: var(--danger)">税</div>
      <div>
        <div class="r-t">增值税申报</div>
        <div class="r-s">{{ monthLabel(period) }} · 算税后导出申报表</div>
      </div>
      <span class="r-arrow">›</span>
    </div>
    <div class="remind" @click="openSub('risk')">
      <div class="r-ic" :style="dash.tax_risks ? 'background: var(--danger-bg); color: var(--danger)' : 'background: var(--info-bg); color: var(--cyan)'">{{ dash.tax_risks ? '!' : '✓' }}</div>
      <div>
        <div class="r-t">{{ dash.tax_risks ? dash.tax_risks + ' 项税务风险提示' : '暂无税务风险' }}</div>
        <div class="r-s">查看风险中心</div>
      </div>
      <span class="r-arrow">›</span>
    </div>
    <div class="remind" @click="openSub('review')">
      <div class="r-ic" style="background: var(--info-bg); color: var(--cyan)">检</div>
      <div>
        <div class="r-t">会计帮我检查</div>
        <div class="r-s">看看账目有没有要处理的问题</div>
      </div>
      <span class="r-arrow">›</span>
    </div>
  </div>
</template>
