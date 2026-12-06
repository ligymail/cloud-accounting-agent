<script setup>
import { computed, inject, onMounted, ref, watch } from 'vue'
import { api } from '../api'
import SubHeader from '../components/SubHeader.vue'
import { fmt } from '../utils'

const tenantId = inject('tenantId')
const year = ref(new Date().getFullYear())
const data = ref(null)
const loading = ref(false)
const error = ref('')

const years = computed(() => {
  const cur = new Date().getFullYear()
  return [cur, cur - 1, cur - 2]
})

const items = [
  { ic: '汇', bg: 'var(--warning-bg)', fg: 'var(--warning)', t: '企业所得税汇算清缴', s: '次年 1 月 1 日 – 5 月 31 日', tag: '待办', cls: 'low' },
  { ic: '年', bg: 'var(--warning-bg)', fg: 'var(--warning)', t: '工商年报公示', s: '次年 1 月 1 日 – 6 月 30 日', tag: '待办', cls: 'low' },
  { ic: '盘', bg: 'var(--info-bg)', fg: 'var(--info)', t: '年终盘点', s: '现金 · 存货 · 固定资产账实核对', tag: '12 月底', cls: 'mute' },
  { ic: '档', bg: 'var(--info-bg)', fg: 'var(--info)', t: '会计档案归档', s: '凭证 · 账簿 · 报表按年限封存', tag: '结账后', cls: 'mute' },
  { ic: '预', bg: 'var(--surface-2)', fg: 'var(--text-2)', t: '下年建账与预算', s: '年初建账 · 年度预算', tag: '1 月', cls: 'mute' },
]

async function load() {
  loading.value = true
  error.value = ''
  try {
    data.value = await api.citSettlement(tenantId.value, year.value)
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

onMounted(load)
watch(year, load)
</script>

<template>
  <div>
    <SubHeader title="年度事项 · 汇算清缴" />

    <div class="card" style="padding: 10px 14px; margin-bottom: 12px">
      <div style="display: flex; align-items: center; justify-content: space-between">
        <div style="font-size: 13px; font-weight: 600">企业所得税年度申报（A 类简化）</div>
        <select v-model.number="year" style="width: 96px">
          <option v-for="y in years" :key="y" :value="y">{{ y }} 年</option>
        </select>
      </div>
      <div style="font-size: 11px; color: var(--text-3); margin-top: 4px">
        按年度损益类科目自动汇总，含业务招待费纳税调整，结果仅供申报参考。
      </div>
    </div>

    <div v-if="loading" class="empty">计算中…</div>
    <div v-else-if="error" class="card" style="padding: 10px 14px; color: var(--danger); font-size: 13px">{{ error }}</div>
    <template v-else-if="data">
      <div v-for="r in data.rows" :key="r.key" class="tax-row" :style="(r.key === 'profit' || r.key === 'taxable' || r.key === 'payable') ? 'border-left: 3px solid var(--cyan)' : ''">
        <div class="tr-body" style="flex: 1">
          <div class="tr-t">{{ r.label }}</div>
        </div>
        <div class="f-amt" style="font-family: var(--font-num)">{{ fmt(r.value) }}</div>
      </div>

      <div class="card" style="padding: 12px 14px; margin-top: 12px">
        <div class="row-kv"><span>适用税率</span><span class="v">{{ (data.rate * 100).toFixed(0) }}%</span></div>
        <div class="row-kv"><span>业务招待费发生额</span><span class="v">{{ fmt(data.adjustments.entertainment) }}</span></div>
        <div class="row-kv"><span>招待费扣除限额</span><span class="v">{{ fmt(data.adjustments.entertainment_limit) }}</span></div>
        <div class="row-kv"><span>纳税调增额</span><span class="v">{{ fmt(data.adjustments.entertainment_addback) }}</span></div>
        <div style="border-top: 1px solid var(--border); margin-top: 6px; padding-top: 10px; display: flex; justify-content: space-between; font-size: 14px; font-weight: 700">
          <span>应补（退）所得税额</span>
          <span class="v cyan">{{ fmt(data.summary.payable) }}</span>
        </div>
      </div>
    </template>

    <div class="section-title">其他年度事项</div>
    <div class="tax-row" v-for="(it, i) in items" :key="i">
      <div class="tr-ic" :style="{ background: it.bg, color: it.fg }">{{ it.ic }}</div>
      <div class="tr-body"><div class="tr-t">{{ it.t }}</div><div class="tr-s">{{ it.s }}</div></div>
      <span class="tag" :class="it.cls">{{ it.tag }}</span>
    </div>
  </div>
</template>
