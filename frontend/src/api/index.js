const BASE = import.meta.env.VITE_API_BASE || '/api'

async function request(path, options = {}) {
  const token = localStorage.getItem('token')
  const headers = { 'Content-Type': 'application/json' }
  if (token) headers['Authorization'] = `Bearer ${token}`
  const res = await fetch(`${BASE}${path}`, {
    ...options,
    headers: { ...headers, ...(options.headers || {}) },
  })
  if (!res.ok) {
    const body = await res.json().catch(() => ({}))
    throw new Error(body.detail || `请求失败 ${res.status}`)
  }
  return res.json()
}

export const api = {
  // 认证
  register: (data) => request('/auth/register', { method: 'POST', body: JSON.stringify(data) }),
  login: (data) => request('/auth/login', { method: 'POST', body: JSON.stringify(data) }),
  // 初始化演示企业
  bootstrap: () => request('/bootstrap', { method: 'POST' }),
  // 租户
  createTenant: (data) => request('/tenants', { method: 'POST', body: JSON.stringify(data) }),
  getTenant: (id) => request(`/tenants/${id}`),
  // 科目
  listAccounts: (tid) => request(`/tenants/${tid}/accounts`),
  createAccount: (tid, data) =>
    request(`/tenants/${tid}/accounts`, { method: 'POST', body: JSON.stringify(data) }),
  // 凭证
  createVoucher: (data) => request('/vouchers', { method: 'POST', body: JSON.stringify(data) }),
  listVouchers: (tid) => request(`/tenants/${tid}/vouchers`),
  getVoucher: (id) => request(`/vouchers/${id}`),
  confirmVoucher: (id) => request(`/vouchers/${id}/confirm`, { method: 'PATCH' }),
  // 原始凭证/OCR/流水
  recognize: () => request('/documents/recognize'),
  listDocuments: (tid) => request(`/tenants/${tid}/documents`),
  createDocument: (data) => request('/documents', { method: 'POST', body: JSON.stringify(data) }),
  listTransactions: (tid, period) =>
    request(`/tenants/${tid}/bank/transactions${period ? `?period=${period}` : ''}`),
  // 员工/工资/资产/往来/税务
  listEmployees: (tid) => request(`/tenants/${tid}/employees`),
  createEmployee: (tid, data) =>
    request(`/tenants/${tid}/employees`, { method: 'POST', body: JSON.stringify(data) }),
  calcPayroll: (tid, data) =>
    request(`/tenants/${tid}/payrolls/calc`, { method: 'POST', body: JSON.stringify(data) }),
  listAssets: (tid) => request(`/tenants/${tid}/assets`),
  runAccruals: (tid, period) =>
    request(`/tenants/${tid}/accruals?period=${period}`, { method: 'POST' }),
  listReceivables: (tid) => request(`/tenants/${tid}/receivables`),
  createCounterparty: (tid, data) =>
    request(`/tenants/${tid}/counterparties`, { method: 'POST', body: JSON.stringify(data) }),
  createReceivable: (tid, data) =>
    request(`/tenants/${tid}/receivables`, { method: 'POST', body: JSON.stringify(data) }),
  calcTax: (data) => request('/tax/calc', { method: 'POST', body: JSON.stringify(data) }),
  listTaxRisks: (tid) => request(`/tenants/${tid}/tax/risks`),
  // 会计期间
  listPeriods: (tid) => request(`/tenants/${tid}/periods`),
  closePeriod: (tid, period) =>
    request(`/tenants/${tid}/periods/close`, { method: 'POST', body: JSON.stringify({ period }) }),
  // 报表
  getDashboard: (tid, period) =>
    request(`/tenants/${tid}/dashboard${period ? `?period=${period}` : ''}`),
  // Agent
  chat: (data) => request('/agent/chat', { method: 'POST', body: JSON.stringify(data) }),
}
