<script setup>
import { inject, onMounted, ref, watch } from 'vue'
import { api } from '../api'
import { fmt } from '../utils'
import PeriodPicker from '../components/PeriodPicker.vue'

const tenantId = inject('tenantId')
const openSub = inject('openSub')

const tax = ref(null)
const risks = ref([])
const period = inject('period')

const taxName = { vat: '增值税', surcharge: '附加税', stamp: '印花税', cit: '企业所得税' }

async function load() {
  try {
    tax.value = await api.calcTax({ tenant_id: tenantId.value, period: period.value })
    risks.value = await api.listTaxRisks(tenantId.value)
  } catch (e) {
    console.error(e)
  }
}

onMounted(load)
watch(period, load)
</script>

<template>
  <div>
    <div class="navbar">
      <div class="t">税务</div>
      <div class="spacer"></div>
      <span class="tag info" style="cursor: pointer" @click="openSub('invoice')">发票管理</span>
      <PeriodPicker />
      <span class="tag info">{{ tax ? (tax.tax_type === 'small' ? '小规模纳税人' : '一般纳税人') : '' }}</span>
    </div>

    <div v-if="tax" class="due-banner">
      <div class="d-ic">增</div>
      <div>
        <div class="d-t">增值税 · 次月 15 日前截止</div>
        <div class="d-s">已算税 · 待导出申报</div>
      </div>
      <div class="d-amt">
        <div class="a" style="color: var(--warning)">{{ fmt(tax.taxes.vat + tax.taxes.surcharge) }}</div>
        <div class="l">应缴</div>
      </div>
    </div>

    <div class="section-title">税务状态</div>
    <div class="tax-row">
      <div class="tr-ic" style="background: var(--warning-bg); color: var(--warning)">增</div>
      <div class="tr-body"><div class="tr-t">增值税</div><div class="tr-s">销项 − 进项 · 待申报</div></div>
      <span class="tag low">待申报</span>
    </div>
    <div class="tax-row">
      <div class="tr-ic" style="background: var(--info-bg); color: var(--info)">附</div>
      <div class="tr-body"><div class="tr-t">附加税</div><div class="tr-s">城建 + 教育 + 地方教育</div></div>
      <span class="tag low">待申报</span>
    </div>
    <div class="tax-row">
      <div class="tr-ic" style="background: var(--info-bg); color: var(--info)">企</div>
      <div class="tr-body"><div class="tr-t">企业所得税</div><div class="tr-s">季报 · 预缴</div></div>
      <span class="tag mute">未到期</span>
    </div>
    <div class="tax-row">
      <div class="tr-ic" style="background: var(--surface-2); color: var(--text-2)">印</div>
      <div class="tr-body"><div class="tr-t">印花税</div><div class="tr-s">购销合同 · 收入万分之三测算</div></div>
      <span class="tag" :class="tax && tax.taxes.stamp > 0 ? 'low' : 'mute'">{{ tax && tax.taxes.stamp > 0 ? '待申报' : '无' }}</span>
    </div>

    <div class="section-title">本月应缴税额</div>
    <div class="card" style="padding: 14px">
      <div v-for="(name, key) in taxName" :key="key" class="row-kv">
        <span>{{ name }}</span>
        <span class="v">{{ fmt(tax.taxes[key]) }}</span>
      </div>
      <div style="border-top: 1px solid var(--border); margin-top: 8px; padding-top: 10px; display: flex; justify-content: space-between; font-size: 14px; font-weight: 700">
        <span>合计</span><span class="v cyan">{{ fmt(tax.taxes.total) }}</span>
      </div>
      <button class="btn btn-primary" style="margin-top: 14px">导出增值税申报表</button>
    </div>

    <template v-if="tax && tax.adjustments">
      <div class="section-title">企业所得税纳税调整</div>
      <div class="card" style="padding: 14px">
        <div class="row-kv"><span>利润总额</span><span class="v">{{ fmt(tax.adjustments.profit_before_tax) }}</span></div>
        <div class="row-kv"><span>业务招待费发生额</span><span class="v">{{ fmt(tax.adjustments.entertainment) }}</span></div>
        <div class="row-kv"><span>可扣除限额</span><span class="v">{{ fmt(tax.adjustments.entertainment_limit) }}</span></div>
        <div class="row-kv"><span>纳税调增额</span><span class="v">{{ fmt(tax.adjustments.entertainment_addback) }}</span></div>
        <div class="row-kv"><span>固定资产一次性扣除</span><span class="v">{{ fmt(tax.adjustments.one_time_deduction) }}</span></div>
        <div class="row-kv"><span>印花税计税依据</span><span class="v">{{ fmt(tax.adjustments.stamp_base) }}</span></div>
        <div class="row-kv"><span>调整后应纳税所得额</span><span class="v cyan">{{ fmt(tax.adjustments.taxable_profit) }}</span></div>
      </div>
    </template>

    <div class="section-title">申报日历</div>
    <div class="cal-row"><span class="dot pending"></span><div><div class="c-t">增值税 + 附加税</div><div class="c-s">次月 15 日前</div></div><span class="c-tag" style="background: var(--warning-bg); color: var(--warning)">待申报</span></div>
    <div class="cal-row"><span class="dot todo"></span><div><div class="c-t">企业所得税（季报）</div><div class="c-s">季度终了 15 日内</div></div><span class="c-tag" style="background: var(--surface-2); color: var(--text-3)">未到期</span></div>
    <div class="cal-row"><span class="dot todo"></span><div><div class="c-t">个人所得税（工资薪金）</div><div class="c-s">次月 15 日前</div></div><span class="c-tag" style="background: var(--surface-2); color: var(--text-3)">未到期</span></div>

    <div class="section-title">税务预警 <span class="more" @click="openSub('risk')">查看全部</span></div>
    <div v-if="risks.length">
      <div v-for="r in risks" :key="r.id" class="tax-row" style="cursor: pointer" @click="openSub('risk')">
        <div class="tr-ic" :style="r.level === 'danger' ? 'background: var(--danger-bg); color: var(--danger)' : 'background: var(--warning-bg); color: var(--warning)'">!</div>
        <div class="tr-body"><div class="tr-t">{{ r.message }}</div><div class="tr-s">{{ r.type }}</div></div>
        <span class="tag" :class="r.level === 'danger' ? 'danger' : 'low'">{{ r.level }}</span>
      </div>
    </div>
    <div v-else class="card" style="padding: 16px; text-align: center; color: var(--success)">✓ 暂无税务风险</div>

    <div class="section-title">年度事项 <span class="more" @click="openSub('annual')">查看全部</span></div>
    <div class="tax-row" style="cursor: pointer" @click="openSub('annual')">
      <div class="tr-ic" style="background: var(--warning-bg); color: var(--warning)">年</div>
      <div class="tr-body"><div class="tr-t">年度事项</div><div class="tr-s">汇算清缴 · 工商年报 · 年终盘点</div></div>
      <span class="r-arrow">›</span>
    </div>
  </div>
</template>
