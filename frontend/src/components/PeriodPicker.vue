<script setup>
import { inject } from 'vue'
import { monthLabel } from '../utils'

const period = inject('period')
const setPeriod = inject('setPeriod')

function onChange(e) {
  if (e.target.value) setPeriod(e.target.value)
}
</script>

<template>
  <label class="period-picker" :title="monthLabel(period)">
    <input type="month" :value="period" @change="onChange" />
  </label>
</template>

<style scoped>
.period-picker {
  display: inline-flex;
  align-items: center;
  background: var(--info-bg);
  color: var(--info);
  border-radius: 99px;
  padding: 3px 9px;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
}
.period-picker input {
  border: 0;
  background: transparent;
  color: inherit;
  font: inherit;
  outline: none;
  cursor: pointer;
  width: 98px;
  padding: 0;
}
.period-picker input::-webkit-calendar-picker-indicator {
  opacity: 0.55;
  cursor: pointer;
}
</style>
