<script setup>
import { computed, inject, onMounted, ref } from 'vue'
import { api } from '../api'
import SubHeader from '../components/SubHeader.vue'

const tenantId = inject('tenantId')
const risks = ref([])

const danger = computed(() => risks.value.filter((r) => r.level === 'danger').length)
const warn = computed(() => risks.value.filter((r) => r.level === 'warn').length)
const info = computed(() => risks.value.filter((r) => r.level === 'info').length)

onMounted(async () => {
  try {
    risks.value = await api.listTaxRisks(tenantId.value)
  } catch (e) {
    console.error(e)
  }
})
</script>

<template>
  <div>
    <SubHeader title="风险中心" />
    <div class="risk-sum">
      <div class="rs" style="border-top: 3px solid var(--danger)"><div class="n" style="color: var(--danger)">{{ danger }}</div><div class="l">严重</div></div>
      <div class="rs" style="border-top: 3px solid var(--warning)"><div class="n" style="color: var(--warning)">{{ warn }}</div><div class="l">警告</div></div>
      <div class="rs" style="border-top: 3px solid var(--info)"><div class="n" style="color: var(--info)">{{ info }}</div><div class="l">提示</div></div>
    </div>

    <div class="card" style="padding: 13px 14px; display: flex; align-items: center; gap: 11px">
      <div class="tr-ic" style="width: 40px; height: 40px; background: var(--success-bg); color: var(--success)">✓</div>
      <div>
        <div style="font-size: 14px; font-weight: 700">整体状态{{ risks.length ? '需关注' : '良好' }}</div>
        <div style="font-size: 12px; color: var(--text-3); margin-top: 2px">共 {{ risks.length }} 项风险提示</div>
      </div>
    </div>

    <div class="section-title">风险提示</div>
    <div v-if="risks.length">
      <div v-for="r in risks" :key="r.id" class="risk-item" :class="'lv-' + (r.level === 'danger' ? 'danger' : r.level === 'warn' ? 'warning' : 'info')">
        <div class="ri-top">
          <span class="tag" :class="r.level === 'danger' ? 'danger' : r.level === 'warn' ? 'low' : 'info'">{{ r.level === 'danger' ? '严重' : r.level === 'warn' ? '警告' : '提示' }}</span>
          <span class="ri-t">{{ r.message }}</span>
        </div>
        <div class="ri-d">{{ r.type }}</div>
      </div>
    </div>
    <div v-else class="empty">暂无风险提示</div>
  </div>
</template>
