export const fmt = (n) =>
  '¥' +
  Number(n || 0).toLocaleString('zh-CN', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })

export const fmtNum = (n) =>
  Number(n || 0).toLocaleString('zh-CN', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })

const pad = (n) => String(n).padStart(2, '0')

export const todayStr = () => {
  const d = new Date()
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

export const currentPeriod = () => todayStr().slice(0, 7)

export const monthLabel = (period) => {
  if (!period) return ''
  const [y, m] = period.split('-')
  return `${y} 年 ${Number(m)} 月`
}

export const monthDay = (date) => (date || '').slice(5)

export const timeText = (t) => {
  if (!t) return ''
  const d = new Date(t)
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(
    d.getHours()
  )}:${pad(d.getMinutes())}`
}

export const prevPeriod = (p) => {
  const [y, m] = p.split('-').map(Number)
  const d = new Date(y, m - 2, 1)
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}`
}

export const nextPeriod = (p) => {
  const [y, m] = p.split('-').map(Number)
  const d = new Date(y, m, 1)
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}`
}

export const diffDays = (a, b) => Math.ceil((new Date(a) - new Date(b)) / 86400000)
