<script setup>
import { inject, onMounted, ref } from 'vue'
import { api } from '../api'
import SubHeader from '../components/SubHeader.vue'
import { fmt, currentPeriod, monthLabel } from '../utils'

const tenantId = inject('tenantId')
const period = ref(currentPeriod())
const assets = ref([])
const msg = ref('')
const loading = ref(false)

const depreciation = ref(0)

async function load() {
  assets.value = await api.listAssets(tenantId.value)
  depreciation.value = assets.value.reduce((s, a) => s + a.monthly_depreciation, 0)
}

async function close() {
  loading.value = true
  msg.value = ''
  try {
    await api.runAccruals(tenantId.value, period.value)
    await api.closePeriod(tenantId.value, period.value)
    msg.value = `${monthLabel(period.value)} 已完成月结`
  } catch (e) {
    msg.value = e.message
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div>
    <SubHeader title="月末结账">
      <span class="tag info">{{ monthLabel(period) }}</span>
    </SubHeader>

    <div class="section-title">自动计提 · 结账清单</div>
    <div class="card" style="overflow: hidden">
      <div class="close-item">
        <div class="ck done">✓</div>
        <div><div class="ci-t">计提固定资产折旧 <span class="tag info" style="margin-left: 6px">自动</span></div><div class="ci-s">直线法 · {{ assets.length }} 项资产 · {{ fmt(depreciation) }}</div></div>
      </div>
      <div class="close-item">
        <div class="ck done">✓</div>
        <div><div class="ci-t">计提无形资产摊销 <span class="tag info" style="margin-left: 6px">自动</span></div><div class="ci-s">直线法 · 本月无无形资产</div></div>
      </div>
      <div class="close-item">
        <div class="ck done">✓</div>
        <div><div class="ci-t">计提工资及社保 <span class="tag info" style="margin-left: 6px">自动</span></div><div class="ci-s">从工资模块取数</div></div>
      </div>
      <div class="close-item">
        <div class="ck done">✓</div>
        <div><div class="ci-t">银行对账（余额调节表）</div><div class="ci-s">账面与银行流水核对</div></div>
      </div>
      <div class="close-item">
        <div class="ck done">✓</div>
        <div><div class="ci-t">损益结转 <span class="tag info" style="margin-left: 6px">自动</span></div><div class="ci-s">收入 / 成本 / 费用 → 本年利润</div></div>
      </div>
    </div>

    <div v-if="msg" class="card" style="padding: 14px; text-align: center; color: var(--cyan); margin-top: 12px">{{ msg }}</div>

    <button class="btn btn-primary" style="margin-top: 14px" :disabled="loading" @click="close">{{ loading ? '处理中…' : '完成月结' }}</button>
    <button class="btn btn-ghost" style="margin-top: 10px" @click="alert('已导出月结凭证（演示）')">导出月结凭证</button>
  </div>
</template>
