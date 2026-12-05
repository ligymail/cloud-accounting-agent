<script setup>
import { inject, onMounted, ref } from 'vue'
import { api } from '../api'

const tenantId = inject('tenantId')
const dash = ref({ revenue: 0, expense: 0, net_profit: 0 })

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
</script>

<template>
  <div>
    <div class="topbar">
      <div>
        <div class="title">报表</div>
        <div class="sub">利润表 · 本月</div>
      </div>
    </div>

    <div class="card" style="padding: 6px 16px">
      <div class="row"><div class="grow"><div class="t">营业收入</div></div><div class="amt">{{ fmt(dash.revenue) }}</div></div>
      <div class="row"><div class="grow"><div class="t">成本及费用</div></div><div class="amt neg">{{ fmt(dash.expense) }}</div></div>
      <div class="row" style="border-bottom: none">
        <div class="grow"><div class="t" style="font-weight: 700">净利润</div></div>
        <div class="amt" style="color: var(--cyan)">{{ fmt(dash.net_profit) }}</div>
      </div>
    </div>

    <div class="section">费用构成</div>
    <div class="card">
      <div class="row"><div class="grow"><div class="t">成本及费用合计</div></div><div class="amt">{{ fmt(dash.expense) }}</div></div>
      <div class="bar-track"><div class="bar-fill" style="width: 100%"></div></div>
      <div class="s" style="margin-top: 8px; color: var(--text-2)">详细科目明细可在「分户账」查看</div>
    </div>
  </div>
</template>
