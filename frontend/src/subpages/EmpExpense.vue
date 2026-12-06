<script setup>
import { computed, inject, onMounted, ref } from 'vue'
import { api } from '../api'
import SubHeader from '../components/SubHeader.vue'
import { fmt, currentPeriod, monthLabel } from '../utils'

const tenantId = inject('tenantId')
const employees = ref([])
const period = ref(currentPeriod())

const total = computed(() => employees.value.reduce((s, e) => s + (e.salary_base || 0), 0))

const ranked = computed(() =>
  [...employees.value].sort((a, b) => (b.salary_base || 0) - (a.salary_base || 0))
)

onMounted(async () => {
  try {
    employees.value = await api.listEmployees(tenantId.value)
  } catch (e) {
    console.error(e)
  }
})
</script>

<template>
  <div>
    <SubHeader title="员工费用汇总">
      <span class="tag info">{{ monthLabel(period) }}</span>
    </SubHeader>

    <div class="big-num">
      <div class="l">本月员工费用合计</div>
      <div class="n"><b>{{ fmt(total) }}</b></div>
      <div class="d cyan">{{ employees.length }} 名员工 · 工资薪金</div>
    </div>

    <div class="section-title">按员工排行</div>
    <div v-if="ranked.length" class="card" style="overflow: hidden">
      <div v-for="e in ranked" :key="e.id" class="emp-bar">
        <span class="e-name">{{ e.name }}</span>
        <div class="e-track"><div class="e-fill" :style="{ width: total ? Math.round((e.salary_base || 0) / total * 100) + '%' : '0%' }"></div></div>
        <span class="e-amt">{{ fmt(e.salary_base) }}</span>
      </div>
    </div>
    <div v-else class="empty">暂无员工数据，请先在「工资薪金」添加员工</div>
  </div>
</template>
