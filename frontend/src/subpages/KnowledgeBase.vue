<script setup>
import SubHeader from '../components/SubHeader.vue'

const items = [
  { ic: '税', t: '小规模纳税人季度免征标准', s: '季度销售额 ≤ 30 万免征增值税' },
  { ic: '抵', t: '哪些进项税额不能抵扣？', s: '集体福利 · 个人消费 · 免税项目等' },
  { ic: '票', t: '数电票如何验真与归档？', s: '税务数字账户 · 电子凭证标准' },
  { ic: '工', t: '工资薪金个税怎么算？', s: '累计预扣法 · 7 项专项附加扣除' },
  { ic: '企', t: '小微企业所得税优惠', s: '应纳税所得额 ≤ 300 万实际税负 5%' },
  { ic: '折', t: '固定资产如何计提折旧？', s: '直线法 · 原值 ×(1−残值率)÷使用月数' },
]
</script>

<template>
  <div>
    <SubHeader title="财务知识库" />
    <div class="kb-item" v-for="(k, i) in items" :key="i">
      <div class="k-ic">{{ k.ic }}</div>
      <div><div class="k-t">{{ k.t }}</div><div class="k-s">{{ k.s }}</div></div>
    </div>
  </div>
</template>
