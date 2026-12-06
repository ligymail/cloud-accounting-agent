<script setup>
import SubHeader from '../components/SubHeader.vue'

const items = [
  { ic: '汇', bg: 'var(--warning-bg)', fg: 'var(--warning)', t: '企业所得税汇算清缴', s: '次年 1 月 1 日 – 5 月 31 日', tag: '待办', cls: 'low' },
  { ic: '年', bg: 'var(--warning-bg)', fg: 'var(--warning)', t: '工商年报公示', s: '次年 1 月 1 日 – 6 月 30 日', tag: '待办', cls: 'low' },
  { ic: '盘', bg: 'var(--info-bg)', fg: 'var(--info)', t: '年终盘点', s: '现金 · 存货 · 固定资产账实核对', tag: '12 月底', cls: 'mute' },
  { ic: '档', bg: 'var(--info-bg)', fg: 'var(--info)', t: '会计档案归档', s: '凭证 · 账簿 · 报表按年限封存', tag: '结账后', cls: 'mute' },
  { ic: '预', bg: 'var(--surface-2)', fg: 'var(--text-2)', t: '下年建账与预算', s: '年初建账 · 年度预算', tag: '1 月', cls: 'mute' },
]
</script>

<template>
  <div>
    <SubHeader title="年度事项" />
    <div class="tax-row" v-for="(it, i) in items" :key="i">
      <div class="tr-ic" :style="{ background: it.bg, color: it.fg }">{{ it.ic }}</div>
      <div class="tr-body"><div class="tr-t">{{ it.t }}</div><div class="tr-s">{{ it.s }}</div></div>
      <span class="tag" :class="it.cls">{{ it.tag }}</span>
    </div>
  </div>
</template>
