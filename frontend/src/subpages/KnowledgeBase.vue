<script setup>
import { computed, ref } from 'vue'
import SubHeader from '../components/SubHeader.vue'

const q = ref('')

const glossary = [
  { t: '应收账款', s: '客户欠你的钱', d: '客户已经拿了货或用了服务，但钱还没付给你。收到钱后，点「记一笔 → 收了钱」登记回款。' },
  { t: '应付账款', s: '你欠供应商的钱', d: '你已经收到货或服务，但钱还没付给供应商。付款后，点「记一笔 → 付了钱 → 供应商货款」。' },
  { t: '营业收入', s: '做生意收到的钱', d: '正常卖货、提供服务收到的钱。给客户开票时，收入就记在这里。' },
  { t: '主营业务成本', s: '进货或直接生产成本', d: '为了做成这些生意，直接花掉的进货或生产费用。有收入却没有成本时，会计复核会提醒你。' },
  { t: '管理费用', s: '日常经营开销', d: '房租、办公、差旅、工资等日常开销，都归到这里。' },
  { t: '净利润', s: '真正赚到的钱', d: '收入扣掉成本、费用和税费后剩下的钱，才是真正赚到的。' },
  { t: '现金流', s: '账上实际进出', d: '公司账上实际收到和付出去的钱。利润不等于现金流，客户欠款没收回时尤其明显。' },
  { t: '增值税', s: '对增值部分交的税', d: '小规模纳税人通常按 1% 征收；季度销售额不超过 30 万一般免征。' },
  { t: '企业所得税', s: '按利润交的税', d: '公司赚了钱后按利润交。小微企业年应纳税所得额 300 万以内，实际税负通常按 5% 计算。' },
  { t: '个人所得税', s: '工资里代扣的税', d: '员工工资达到起征点后，由公司发工资时代扣代缴。' },
  { t: '社保', s: '五险', d: '养老、医疗、失业、工伤、生育五项保险，公司和个人都要交。' },
  { t: '折旧', s: '设备变旧的分摊', d: '电脑、设备等固定资产用久了会变旧，把成本按月分摊到费用里。' },
  { t: '摊销', s: '长期费用的分摊', d: '房租、软件等一次性付了很久的费用，按月分摊到成本里。' },
  { t: '预收账款', s: '客户先付的钱', d: '客户先把钱付给你，但货或服务还没交付，先记预收，交付后再确认收入。' },
  { t: '预付账款', s: '你先付的钱', d: '你先付钱给供应商，但货或服务还没收到。' },
  { t: '计提', s: '先记账后付钱', d: '费用已经发生但还没付钱，先把它记进当月账里，比如月底计提工资。' },
  { t: '结转', s: '月末算总账', d: '月末把收入、费用汇总到利润里，算出这个月赚了多少。' },
  { t: '发票', s: '税务认可的凭证', d: '开给客户叫销项发票，收到供应商叫进项发票。数电票可以直接在记账页导入。' },
]

const policies = [
  { ic: '税', t: '小规模纳税人季度免征标准', s: '季度销售额 ≤ 30 万免征增值税', d: '按季度申报的小规模纳税人，季度销售额不超过 30 万元，通常免征增值税。超过后按征收率计算。' },
  { ic: '抵', t: '哪些进项税额不能抵扣？', s: '集体福利 · 个人消费 · 免税项目等', d: '用于集体福利、个人消费、免税项目等的进项税额不能抵扣，认证前先确认用途。' },
  { ic: '票', t: '数电票如何验真与归档？', s: '税务数字账户 · 电子凭证标准', d: '数电票可在税务数字账户查验，入账后按电子凭证标准归档保存，避免重复报销。' },
  { ic: '工', t: '工资薪金个税怎么算？', s: '累计预扣法 · 7 项专项附加扣除', d: '公司按累计预扣法代扣个税，员工可享受子女教育、住房贷款等 7 项专项附加扣除。' },
  { ic: '企', t: '小微企业所得税优惠', s: '应纳税所得额 ≤ 300 万实际税负 5%', d: '符合条件的小微企业，年应纳税所得额 300 万元以内，实际税负通常按 5% 计算。' },
  { ic: '折', t: '固定资产如何计提折旧？', s: '直线法 · 原值 ×(1−残值率)÷使用月数', d: '常用直线法：月折旧额 = 原值 ×(1−残值率)÷ 使用月数。500 万以内设备可享一次性扣除优惠。' },
]

function hit(item) {
  const key = q.value.trim()
  if (!key) return true
  return (item.t + item.s + item.d).includes(key)
}

const filteredGlossary = computed(() => glossary.filter(hit))
const filteredPolicies = computed(() => policies.filter(hit))
</script>

<template>
  <div>
    <SubHeader title="财务知识库" />

    <div class="field" style="margin-bottom: 14px">
      <input v-model="q" placeholder="搜一个词，比如：应收账款" />
    </div>

    <div class="section-title">老板必懂的词</div>
    <div class="kb-tip">不用背，遇到时点开看一眼就行。</div>
    <details v-for="(item, i) in filteredGlossary" :key="'g' + i" class="kb-card">
      <summary>
        <span class="kb-name">{{ item.t }}</span>
        <span class="kb-sub">{{ item.s }}</span>
      </summary>
      <div class="kb-detail">{{ item.d }}</div>
    </details>

    <div class="section-title" style="margin-top: 16px">财税常识</div>
    <details v-for="(item, i) in filteredPolicies" :key="'p' + i" class="kb-card">
      <summary>
        <span class="kb-ic">{{ item.ic }}</span>
        <span class="kb-name">{{ item.t }}</span>
        <span class="kb-sub">{{ item.s }}</span>
      </summary>
      <div class="kb-detail">{{ item.d }}</div>
    </details>

    <div v-if="!filteredGlossary.length && !filteredPolicies.length" class="empty">
      没有找到「{{ q }}」，换个词试试。
    </div>
  </div>
</template>

<style scoped>
.field input {
  width: 100%;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 11px 12px;
  color: var(--text);
  font-size: 14px;
  outline: none;
}
.field input:focus {
  border-color: var(--cyan);
}
.kb-tip {
  font-size: 12px;
  color: var(--text-3);
  margin: -4px 0 10px;
}
.kb-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 13px 14px;
  margin-bottom: 9px;
}
.kb-card summary {
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  list-style: none;
}
.kb-card summary::-webkit-details-marker {
  display: none;
}
.kb-card summary::after {
  content: '＋';
  margin-left: auto;
  color: var(--text-3);
  font-size: 13px;
}
.kb-card[open] summary::after {
  content: '－';
}
.kb-ic {
  width: 24px;
  height: 24px;
  border-radius: 7px;
  background: var(--info-bg);
  color: var(--cyan);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 11px;
  font-weight: 700;
  flex-shrink: 0;
}
.kb-name {
  font-size: 13.5px;
  font-weight: 600;
}
.kb-sub {
  font-size: 11.5px;
  color: var(--text-3);
}
.kb-detail {
  font-size: 12.5px;
  color: var(--text-2);
  line-height: 1.7;
  margin-top: 10px;
  padding-top: 10px;
  border-top: 1px solid var(--border);
}
</style>
