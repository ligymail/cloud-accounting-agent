<script setup>
import { inject, onMounted, ref, watch } from 'vue'
import { api } from '../api'
import PeriodPicker from '../components/PeriodPicker.vue'
import { fmt } from '../utils'

const tenantId = inject('tenantId')
const period = inject('period')
const rows = ref([])
const loading = ref(false)

function show(v) {
  const n = Number(v || 0)
  if (!n) return '0.00'
  return n > 0 ? `借 ${fmt(n)}` : `贷 ${fmt(-n)}`
}

async function load() {
  if (!tenantId.value) return
  loading.value = true
  try {
    const res = await api.accountBalances(tenantId.value, period.value)
    rows.value = res.rows || []
  } catch (e) {
    console.error(e)
  } finally {
    loading.value = false
  }
}

onMounted(load)
watch(period, load)
</script>

<template>
  <div>
    <div class="navbar">
      <div class="t">科目余额表</div>
      <div class="spacer"></div>
      <PeriodPicker />
    </div>

    <div class="card" style="padding: 10px 14px; margin-bottom: 12px; color: var(--text-3); font-size: 12px">
      期初 = 期初余额 + 以前期间累计发生额；期末 = 期初 + 本期借方 − 本期贷方。
    </div>

    <div v-if="loading" class="empty">加载中…</div>
    <template v-else-if="rows.length">
      <div v-for="r in rows" :key="r.code" class="card" style="padding: 12px 14px; margin-bottom: 8px">
        <div style="display: flex; justify-content: space-between; align-items: baseline">
          <div style="font-size: 14px; font-weight: 600">{{ r.name }}</div>
          <div style="font-size: 11px; color: var(--text-3); font-family: var(--font-num)">{{ r.code }}</div>
        </div>
        <div style="display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-top: 8px; font-size: 12px">
          <div><div style="color: var(--text-3)">期初</div><div style="font-family: var(--font-num)">{{ show(r.opening) }}</div></div>
          <div><div style="color: var(--text-3)">本期借方</div><div style="font-family: var(--font-num)">{{ fmt(r.debit) }}</div></div>
          <div><div style="color: var(--text-3)">本期贷方</div><div style="font-family: var(--font-num)">{{ fmt(r.credit) }}</div></div>
        </div>
        <div style="display: flex; justify-content: space-between; margin-top: 8px; padding-top: 8px; border-top: 1px dashed var(--border)">
          <span style="font-size: 12px; color: var(--text-3)">期末余额</span>
          <span style="font-size: 14px; font-weight: 600; font-family: var(--font-num)">{{ show(r.closing) }}</span>
        </div>
      </div>
    </template>
    <div v-else class="empty">本期暂无发生额</div>
  </div>
</template>
