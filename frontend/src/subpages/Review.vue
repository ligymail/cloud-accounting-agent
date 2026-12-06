<script setup>
import { inject, onMounted, ref } from 'vue'
import SubHeader from '../components/SubHeader.vue'
import { api } from '../api'

const tenantId = inject('tenantId')
const period = inject('period')

const data = ref(null)
const loading = ref(true)
const error = ref('')

const LEVEL = {
  high: { label: '优先处理', cls: 'danger' },
  medium: { label: '建议处理', cls: 'warning' },
  info: { label: '小提示', cls: 'info' },
  good: { label: '一切正常', cls: 'success' },
}

function levelMeta(level) {
  return LEVEL[level] || LEVEL.info
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    data.value = await api.reviewBooks(tenantId.value, period.value)
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div>
    <SubHeader title="会计帮我检查" />

    <div v-if="loading" class="empty">正在检查账目…</div>
    <div v-else-if="error" class="empty">{{ error }}</div>

    <template v-else-if="data">
      <div class="card score-card">
        <div class="score-ring">
          <div class="score-num">{{ data.score }}</div>
          <div class="score-unit">分</div>
        </div>
        <div style="flex: 1; min-width: 0">
          <div class="score-title">{{ data.level === 'good' ? '账目很健康' : '账目体检结果' }}</div>
          <div class="score-sub">{{ data.summary }}</div>
          <div class="score-meta">已检查 {{ data.checked_vouchers }} 张凭证 · {{ data.period }}</div>
        </div>
      </div>

      <div v-if="data.findings.length" class="section-title" style="margin-top: 16px">需要留意</div>
      <div v-for="(f, i) in data.findings" :key="i" class="card finding">
        <div class="finding-head">
          <span class="tag" :class="levelMeta(f.level).cls">{{ levelMeta(f.level).label }}</span>
          <span class="finding-title">{{ f.title }}</span>
        </div>
        <div class="finding-detail">{{ f.detail }}</div>
        <div class="finding-tip">建议：{{ f.suggestion }}</div>
      </div>

      <div v-if="!data.findings.length" class="card good-card">
        <div class="good-ic">✓</div>
        <div>
          <div class="good-title">没有发现要处理的问题</div>
          <div class="good-sub">继续保持，记账后我会自动帮你检查。</div>
        </div>
      </div>

      <button class="btn btn-ghost" style="margin-top: 16px" @click="load">重新检查</button>
    </template>
  </div>
</template>

<style scoped>
.score-card {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 18px;
}
.score-ring {
  width: 72px;
  height: 72px;
  border-radius: 50%;
  background: linear-gradient(135deg, rgba(59, 130, 246, 0.18), rgba(34, 211, 238, 0.18));
  border: 1px solid var(--border-2);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.score-num {
  font-family: var(--font-num);
  font-size: 26px;
  font-weight: 700;
  color: var(--cyan);
  line-height: 1;
}
.score-unit {
  font-size: 10px;
  color: var(--text-3);
  margin-top: 3px;
}
.score-title {
  font-size: 15px;
  font-weight: 600;
}
.score-sub {
  font-size: 12.5px;
  color: var(--text-2);
  line-height: 1.6;
  margin-top: 4px;
}
.score-meta {
  font-size: 11px;
  color: var(--text-3);
  margin-top: 6px;
}
.finding {
  padding: 14px;
  margin-bottom: 10px;
}
.finding-head {
  display: flex;
  align-items: center;
  gap: 8px;
}
.finding-title {
  font-size: 14px;
  font-weight: 600;
}
.finding-detail {
  font-size: 13px;
  color: var(--text-2);
  line-height: 1.65;
  margin-top: 8px;
}
.finding-tip {
  font-size: 12.5px;
  color: var(--cyan);
  line-height: 1.6;
  margin-top: 6px;
}
.good-card {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 18px;
}
.good-ic {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  background: var(--success-bg);
  color: var(--success);
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 700;
  flex-shrink: 0;
}
.good-title {
  font-size: 14px;
  font-weight: 600;
}
.good-sub {
  font-size: 12px;
  color: var(--text-3);
  margin-top: 3px;
}
</style>
