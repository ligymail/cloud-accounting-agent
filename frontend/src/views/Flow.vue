<script setup>
import { computed, inject, onMounted, ref } from 'vue'
import { api } from '../api'

const tenantId = inject('tenantId')
const vouchers = ref([])

const fmt = (n) =>
  '¥' + Number(n || 0).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })

const rows = computed(() =>
  vouchers.value.map((v) => {
    const debit = v.entries.filter((e) => e.direction === 'debit').reduce((s, e) => s + e.amount, 0)
    return { ...v, amount: debit }
  })
)

onMounted(async () => {
  if (!tenantId.value) return
  try {
    vouchers.value = await api.listVouchers(tenantId.value)
  } catch (e) {
    console.error(e)
  }
})
</script>

<template>
  <div>
    <div class="topbar">
      <div>
        <div class="title">流水</div>
        <div class="sub">本月账务明细</div>
      </div>
    </div>

    <div class="card" v-if="rows.length">
      <div v-for="r in rows" :key="r.id" class="row">
        <div class="grow">
          <div class="t">{{ r.summary || r.voucher_no }}</div>
          <div class="s">{{ r.voucher_date }} · {{ r.voucher_no }}</div>
        </div>
        <div class="amt">{{ fmt(r.amount) }}</div>
      </div>
    </div>
    <div class="empty" v-else>暂无流水记录</div>
  </div>
</template>
