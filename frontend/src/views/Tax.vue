<script setup>
import { inject, onMounted, ref } from 'vue'
import { api } from '../api'

const tenantId = inject('tenantId')
const tax = ref(null)
const risks = ref([])

const fmt = (n) =>
  '¥' + Number(n || 0).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })

const taxName = { vat: '增值税', surcharge: '附加税', cit: '企业所得税' }

onMounted(async () => {
  if (!tenantId.value) return
  try {
    tax.value = await api.calcTax({ tenant_id: tenantId.value, period: '2026-12' })
    risks.value = await api.listTaxRisks(tenantId.value)
  } catch (e) {
    console.error(e)
  }
})
</script>

<template>
  <div>
    <div class="topbar">
      <div>
        <div class="title">税务</div>
        <div class="sub">{{ tax ? (tax.tax_type === 'small' ? '小规模纳税人' : '一般纳税人') : '' }}</div>
      </div>
    </div>

    <div class="card" v-if="tax">
      <div class="label">本月应缴税额</div>
      <div class="big"><span class="grad">{{ fmt(tax.taxes.total) }}</span></div>
      <div class="kpi-grid" style="margin-top: 14px">
        <div v-for="(name, key) in taxName" :key="key" class="kpi">
          <div class="l">{{ name }}</div>
          <div class="v">{{ fmt(tax.taxes[key]) }}</div>
        </div>
      </div>
      <button class="btn btn-primary" style="margin-top: 14px">生成申报表（导入税局）</button>
    </div>
    <div class="empty" v-else>税务数据加载中…</div>

    <div class="section">税务预警</div>
    <div class="card" v-if="risks.length" style="padding: 6px 16px">
      <div v-for="r in risks" :key="r.id" class="row">
        <div class="grow">
          <div class="t">{{ r.message }}</div>
          <div class="s">{{ r.type }}</div>
        </div>
        <span class="tag" :class="r.level === 'danger' ? 'danger' : 'warning'">{{ r.level }}</span>
      </div>
    </div>
    <div class="card" v-else style="padding: 16px; text-align: center; color: var(--success)">✓ 暂无税务风险</div>
  </div>
</template>
