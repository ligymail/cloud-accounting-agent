export const fmt = (n) =>
  '¥' + Number(n || 0).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })

export const fmtNum = (n) =>
  Number(n || 0).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })

export const todayStr = () => {
  const d = new Date()
  const m = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  return `${d.getFullYear()}-${m}-${day}`
}

export const currentPeriod = () => todayStr().slice(0, 7)

export const monthLabel = (period) => {
  if (!period) return ''
  const [y, m] = period.split('-')
  return `${y} 年 ${Number(m)} 月`
}
