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

async function requestForm(path, formData) {
  const token = localStorage.getItem('token')
  const headers = {}
  if (token) headers['Authorization'] = `Bearer ${token}`
  const res = await fetch(`${BASE}${path}`, { method: 'POST', headers, body: formData })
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
  sendSms: (data) => request('/auth/sms/send', { method: 'POST', body: JSON.stringify(data) }),
  resetPassword: (data) =>
    request('/auth/password/reset', { method: 'POST', body: JSON.stringify(data) }),
  // 数电票导入（XML/PDF/图片）：返回待确认卡，确认后才入账
  importInvoice: (file, conversationId) => {
    const fd = new FormData()
    fd.append('file', file)
    if (conversationId) fd.append('conversation_id', conversationId)
    return requestForm('/documents/import-invoice', fd)
  },
  // 上传记账依据（发票/回单/合同等），返回单据 ID
  uploadEvidence: (file, docType = 'other', note = '') => {
    const fd = new FormData()
    fd.append('file', file)
    fd.append('doc_type', docType)
    if (note) fd.append('note', note)
    return requestForm('/documents/evidence', fd)
  },
  getVoucherEvidence: (id) => request(`/vouchers/${id}/evidence`),
  setEvidenceException: (id, reason) =>
    request(`/vouchers/${id}/evidence/exception`, {
      method: 'POST',
      body: JSON.stringify({ reason }),
    }),
  clearEvidenceException: (id) =>
    request(`/vouchers/${id}/evidence/exception`, { method: 'DELETE' }),
  evidenceCompleteness: (tid, period) =>
    request(`/tenants/${tid}/evidence/completeness?period=${period}`),
  // 对话记账确认/取消
  confirmAgentAction: (data) =>
    request('/agent/confirm', { method: 'POST', body: JSON.stringify(data) }),
  // 租户
  createTenant: (data) => request('/tenants', { method: 'POST', body: JSON.stringify(data) }),
  getTenant: (id) => request(`/tenants/${id}`),
  updateTenant: (id, data) =>
    request(`/tenants/${id}`, { method: 'PUT', body: JSON.stringify(data) }),
  // 科目
  listAccounts: (tid) => request(`/tenants/${tid}/accounts`),
  accountBalances: (tid, period) =>
    request(`/tenants/${tid}/account-balances?period=${period}`),
  listAuditLogs: (tid, params = {}) => {
    const qs = new URLSearchParams(
      Object.entries(params).filter(([, v]) => v)
    ).toString()
    return request(`/tenants/${tid}/audit-logs${qs ? `?${qs}` : ''}`)
  },
  listArchives: (tid) => request(`/tenants/${tid}/archives`),
  verifyArchives: (tid) => request(`/tenants/${tid}/archives/verify`),
  rebuildArchives: (tid) =>
    request(`/tenants/${tid}/archives/rebuild`, { method: 'POST' }),
  listUsers: (tid) => request(`/tenants/${tid}/users`),
  createUser: (tid, data) =>
    request(`/tenants/${tid}/users`, { method: 'POST', body: JSON.stringify(data) }),
  updateUser: (tid, id, data) =>
    request(`/tenants/${tid}/users/${id}`, { method: 'PUT', body: JSON.stringify(data) }),
  createAccount: (tid, data) =>
    request(`/tenants/${tid}/accounts`, { method: 'POST', body: JSON.stringify(data) }),
  getOpeningBalances: (tid) => request(`/tenants/${tid}/opening-balances`),
  saveOpeningBalances: (tid, balances) =>
    request(`/tenants/${tid}/opening-balances`, {
      method: 'PUT',
      body: JSON.stringify({ balances }),
    }),
  // 凭证
  createVoucher: (data) => request('/vouchers', { method: 'POST', body: JSON.stringify(data) }),
  listVouchers: (tid) => request(`/tenants/${tid}/vouchers`),
  getVoucher: (id) => request(`/vouchers/${id}`),
  confirmVoucher: (id) => request(`/vouchers/${id}/confirm`, { method: 'PATCH' }),
  reviewVoucher: (id) => request(`/vouchers/${id}/review`, { method: 'POST' }),
  unreviewVoucher: (id) => request(`/vouchers/${id}/unreview`, { method: 'POST' }),
  reverseVoucher: (id) => request(`/vouchers/${id}/reverse`, { method: 'POST' }),
  deleteVoucher: (id) => request(`/vouchers/${id}`, { method: 'DELETE' }),
  listAttachments: (id) => request(`/vouchers/${id}/attachments`),
  uploadAttachment: (id, file, docType = 'other') => {
    const fd = new FormData()
    fd.append('file', file)
    fd.append('doc_type', docType)
    return requestForm(`/vouchers/${id}/attachments`, fd)
  },
  // 原始凭证/流水
  listDocuments: (tid) => request(`/tenants/${tid}/documents`),
  createDocument: (data) => request('/documents', { method: 'POST', body: JSON.stringify(data) }),
  documentMatchCandidates: (tid, id, period) =>
    request(
      `/tenants/${tid}/documents/${id}/match-candidates${period ? `?period=${period}` : ''}`
    ),
  linkDocument: (tid, id, voucherId) =>
    request(`/tenants/${tid}/documents/${id}/link`, {
      method: 'POST',
      body: JSON.stringify({ voucher_id: voucherId }),
    }),
  unlinkDocument: (tid, id) =>
    request(`/tenants/${tid}/documents/${id}/link`, { method: 'DELETE' }),
  duplicateDocuments: (tid) => request(`/tenants/${tid}/documents/duplicates`),
  missingInvoices: (tid, period) =>
    request(`/tenants/${tid}/evidence/missing-invoices?period=${period}`),
  listTransactions: (tid, period) =>
    request(`/tenants/${tid}/bank/transactions${period ? `?period=${period}` : ''}`),
  bankMatchCandidates: (tid, id) =>
    request(`/tenants/${tid}/bank/transactions/${id}/match-candidates`),
  matchBankTransaction: (tid, id, voucherId) =>
    request(`/tenants/${tid}/bank/transactions/${id}/match`, {
      method: 'POST',
      body: JSON.stringify({ voucher_id: voucherId }),
    }),
  unmatchBankTransaction: (tid, id) =>
    request(`/tenants/${tid}/bank/transactions/${id}/match`, { method: 'DELETE' }),
  autoMatchBank: (tid, period) =>
    request(`/tenants/${tid}/bank/auto-match?period=${period}`, { method: 'POST' }),
  // 员工/工资/资产/往来/税务
  listEmployees: (tid) => request(`/tenants/${tid}/employees`),
  createEmployee: (tid, data) =>
    request(`/tenants/${tid}/employees`, { method: 'POST', body: JSON.stringify(data) }),
  calcPayroll: (tid, data) =>
    request(`/tenants/${tid}/payrolls/calc`, { method: 'POST', body: JSON.stringify(data) }),
  listAssets: (tid) => request(`/tenants/${tid}/assets`),
  createAsset: (tid, data) =>
    request(`/tenants/${tid}/assets`, { method: 'POST', body: JSON.stringify(data) }),
  runAccruals: (tid, period) =>
    request(`/tenants/${tid}/accruals?period=${period}`, { method: 'POST' }),
  listReceivables: (tid) => request(`/tenants/${tid}/receivables`),
  createCounterparty: (tid, data) =>
    request(`/tenants/${tid}/counterparties`, { method: 'POST', body: JSON.stringify(data) }),
  createReceivable: (tid, data) =>
    request(`/tenants/${tid}/receivables`, { method: 'POST', body: JSON.stringify(data) }),
  settleReceivable: (tid, id, amount) =>
    request(`/tenants/${tid}/receivables/${id}/settle`, {
      method: 'POST',
      body: JSON.stringify({ amount }),
    }),
  // 第三阶段：往来单位辅助核算 / 银行对账 / 汇算清缴 / 收付款单据
  auxSummary: (tid, period) => request(`/tenants/${tid}/aux/summary?period=${period}`),
  auxLedger: (tid, params) =>
    request(
      `/tenants/${tid}/aux/ledger?account_code=${encodeURIComponent(params.account_code)}&counterparty=${encodeURIComponent(params.counterparty)}&period=${params.period}`
    ),
  listCounterparties: (tid) => request(`/tenants/${tid}/aux/counterparties`),
  createBankTransaction: (tid, data) =>
    request(`/tenants/${tid}/bank/transactions`, {
      method: 'POST',
      body: JSON.stringify(data),
    }),
  postBankTransaction: (tid, id, data) =>
    request(`/tenants/${tid}/bank/transactions/${id}/post`, {
      method: 'POST',
      body: JSON.stringify(data),
    }),
  citSettlement: (tid, year) => request(`/tenants/${tid}/cit-settlement?year=${year}`),
  incomeStatement: (tid, range) =>
    request(`/tenants/${tid}/reports/income-statement?start=${range.start}&end=${range.end}`),
  balanceSheet: (tid, period) => request(`/tenants/${tid}/reports/balance-sheet?period=${period}`),
  cashflow: (tid, range) =>
    request(`/tenants/${tid}/reports/cashflow?start=${range.start}&end=${range.end}`),
  reviewBooks: (tid, period) => request(`/tenants/${tid}/review?period=${period}`),
  runPayroll: (tid, period) =>
    request(`/tenants/${tid}/payrolls/run`, {
      method: 'POST',
      body: JSON.stringify({ period }),
    }),
  reopenPeriod: (tid, period) =>
    request(`/tenants/${tid}/periods/reopen`, {
      method: 'POST',
      body: JSON.stringify({ period }),
    }),
  collectReceivable: (tid, id, amount) =>
    request(`/tenants/${tid}/receivables/${id}/collect`, {
      method: 'POST',
      body: JSON.stringify({ amount }),
    }),
  payPayable: (tid, id, amount) =>
    request(`/tenants/${tid}/receivables/${id}/pay`, {
      method: 'POST',
      body: JSON.stringify({ amount }),
    }),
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
