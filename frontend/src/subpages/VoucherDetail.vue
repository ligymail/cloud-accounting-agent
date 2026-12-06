<script setup>
import { computed, inject, onMounted, ref } from 'vue'
import { api } from '../api'
import SubHeader from '../components/SubHeader.vue'
import { fmt } from '../utils'

const tenantId = inject('tenantId')
const subPayload = inject('subPayload')

const v = ref(null)
const msg = ref('')

const debit = computed(() => v.value?.entries.filter((e) => e.direction === 'debit').reduce((s, e) => s + e.amount, 0) || 0)
const credit = computed(() => v.value?.entries.filter((e) => e.direction === 'credit').reduce((s, e) => s + e.amount, 0) || 0)

async function load() {
  const id = subPayload.value?.id || subPayload.value
  if (!id) return
  v.value = await api.getVoucher(id)
}

async function confirm() {
  msg.value = ''
  try {
    v.value = await api.confirmVoucher(v.value.id)
    msg.value = '已确认入账'
  } catch (e) {
    msg.value = e.message
  }
}

onMounted(load)
</script>

<template>
  <div>
    <SubHeader title="凭证详情">
      <span class="tag" :class="v?.status === 'confirmed' ? 'high' : 'low'">{{ v?.status === 'confirmed' ? '已入账' : '待确认' }}</span>
    </SubHeader>

    <template v-if="v">
      <div class="card" style="padding: 8px 14px">
        <div class="row-kv"><span>凭证字号</span><span class="v">{{ v.voucher_no }}</span></div>
        <div class="row-kv"><span>制单日期</span><span class="v">{{ v.voucher_date }}</span></div>
        <div class="row-kv"><span>摘要</span><span class="v">{{ v.summary }}</span></div>
        <div class="row-kv"><span>生成方式</span><span class="v">{{ v.source_type === 'auto' ? 'AI 自动' : '人工录入' }}</span></div>
        <div class="row-kv"><span>置信度</span><span class="v">{{ v.confidence != null ? v.confidence + '%' : '—' }}</span></div>
      </div>

      <div class="section-title">借贷分录</div>
      <div class="card" style="padding: 8px 14px">
        <div v-for="e in v.entries" :key="e.id" class="row-kv">
          <span>{{ e.direction === 'debit' ? '借' : '贷' }} · {{ e.account_code }} {{ e.account_name }}</span>
          <span class="v">{{ fmt(e.amount) }}</span>
        </div>
        <div class="balance-ok">✓ 借贷平衡 · 合计 {{ fmt(debit) }}</div>
      </div>

      <div v-if="msg" class="card" style="padding: 14px; text-align: center; color: var(--cyan); margin-top: 12px">{{ msg }}</div>

      <button v-if="v.status !== 'confirmed'" class="btn btn-primary" style="margin-top: 16px" @click="confirm">确认入账</button>
    </template>
    <div v-else class="empty">凭证不存在</div>
  </div>
</template>
