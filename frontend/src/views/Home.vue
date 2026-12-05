<script setup>
import { inject, onMounted, ref } from 'vue'
import { api } from '../api'

const tenantId = inject('tenantId')
const dash = ref({ revenue: 0, expense: 0, net_profit: 0, cashflow: 0, tax_payable: 0 })

const fmt = (n) =>
  '¥' + Number(n || 0).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })

onMounted(async () => {
  if (!tenantId.value) return
  try {
    dash.value = await api.getDashboard(tenantId.value)
  } catch (e) {
    console.error(e)
  }
})

const reminders = [
  { label: '本月增值税申报', sub: '季度内免征，仍需按期申报', tag: 'info' },
  { label: '待确认记账', sub: '暂无待确认凭证', tag: 'success' },
  { label: '税务风险', sub: '暂无风险提示', tag: 'success' },
]
</script>

<template>
  <div>
    <div class="topbar">
      <div>
        <div class="title">云账 · 经营看板</div>
        <div class="sub">本月经营概况</div>
      </div>
      <span class="tag success" style="margin-left:auto">经营良好</span>
    </div>

    <div class="card">
      <div class="label">本月净利润</div>
      <div class="big"><span class="grad">{{ fmt(dash.net_profit) }}</span></div>
    </div>

    <div class="kpi-grid">
      <div class="kpi">
        <div class="l">收入</div>
        <div class="v">{{ fmt(dash.revenue) }}</div>
      </div>
      <div class="kpi">
        <div class="l">支出</div>
        <div class="v">{{ fmt(dash.expense) }}</div>
      </div>
      <div class="kpi">
        <div class="l">净现金流</div>
        <div class="v">{{ fmt(dash.revenue - dash.expense) }}</div>
      </div>
      <div class="kpi">
        <div class="l">待缴税</div>
        <div class="v" style="color: var(--warning)">{{ fmt(dash.tax_payable) }}</div>
      </div>
    </div>

    <div class="section">今日提醒</div>
    <div class="card" style="padding: 6px 16px">
      <div v-for="(r, i) in reminders" :key="i" class="row">
        <div class="grow">
          <div class="t">{{ r.label }}</div>
          <div class="s">{{ r.sub }}</div>
        </div>
        <span class="tag" :class="r.tag">{{ r.tag === 'info' ? '待办' : '正常' }}</span>
      </div>
    </div>
  </div>
</template>
