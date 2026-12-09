import { API_BASE } from '../config'
import { getItem } from '../storage'

function authHeaders(extra = {}) {
  const token = getItem('token')
  const headers = { ...extra }
  if (token) headers.Authorization = `Bearer ${token}`
  return headers
}

function detailMessage(body, status) {
  const d = body && body.detail
  if (!d) return `请求失败 ${status}`
  if (typeof d === 'string') return d
  if (Array.isArray(d)) {
    return d.map((x) => x.msg || JSON.stringify(x)).join('；')
  }
  return JSON.stringify(d)
}

async function request(path, options = {}) {
  const headers = authHeaders({
    'Content-Type': 'application/json',
    ...(options.headers || {}),
  })
  const res = await fetch(`${API_BASE}${path}`, { ...options, headers })
  if (!res.ok) {
    const body = await res.json().catch(() => ({}))
    throw new Error(detailMessage(body, res.status))
  }
  return res.json()
}

export function filePart(asset, fallbackName = 'file') {
  if (!asset) return null
  const type = asset.mimeType || asset.type || 'application/octet-stream'
  let name = asset.name || asset.fileName || fallbackName
  if (!/\.[a-z0-9]+$/i.test(name)) {
    const ext =
      {
        'image/jpeg': '.jpg',
        'image/jpg': '.jpg',
        'image/png': '.png',
        'image/webp': '.webp',
        'image/heic': '.heic',
        'image/heif': '.heif',
        'application/pdf': '.pdf',
        'text/xml': '.xml',
        'application/xml': '.xml',
      }[type] || ''
    name += ext
  }
  return {
    uri: asset.uri,
    name,
    type,
    file: asset.file,
  }
}

function appendFile(fd, field, f) {
  if (!f) return
  // Web 端 expo 选择器会返回真实 File 对象
  if (f.file) fd.append(field, f.file, f.name)
  else fd.append(field, { uri: f.uri, name: f.name, type: f.type })
}

async function requestForm(path, fd) {
  // Expo SDK 58 的全局 fetch 不支持 React Native 的 { uri, name, type } 文件分段，
  // 这里改用原生 XHR 发送 multipart，保证拍照/选图上传可用。
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open('POST', `${API_BASE}${path}`)
    const token = getItem('token')
    if (token) xhr.setRequestHeader('Authorization', `Bearer ${token}`)
    xhr.timeout = 120000
    xhr.onload = () => {
      let body = null
      try {
        body = JSON.parse(xhr.responseText)
      } catch (e) {
        body = null
      }
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(body)
      } else {
        reject(new Error(detailMessage(body, xhr.status)))
      }
    }
    xhr.onerror = () => reject(new Error('网络请求失败，请检查网络后重试'))
    xhr.ontimeout = () => reject(new Error('上传超时，请重试'))
    xhr.send(fd)
  })
}

export const api = {
  // 认证
  register: (data) => request('/auth/register', { method: 'POST', body: JSON.stringify(data) }),
  login: (data) => request('/auth/login', { method: 'POST', body: JSON.stringify(data) }),
  sendSms: (data) => request('/auth/sms/send', { method: 'POST', body: JSON.stringify(data) }),
  resetPassword: (data) =>
    request('/auth/password/reset', { method: 'POST', body: JSON.stringify(data) }),

  // 数电票导入（XML/PDF/图片）
  importInvoice: (file, conversationId) => {
    const fd = new FormData()
    appendFile(fd, 'file', file)
    if (conversationId) fd.append('conversation_id', conversationId)
    return requestForm('/documents/import-invoice', fd)
  },
  uploadEvidence: (file, docType = 'other', note = '') => {
    const fd = new FormData()
    appendFile(fd, 'file', file)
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
  confirmAgentAction: (data) =>
    request('/agent/confirm', { method: 'POST', body: JSON.stringify(data) }),

  // 租户
  createTenant: (data) => request('/tenants', { method: 'POST', body: JSON.stringify(data) }),
  getTenant: (id) => request(`/tenants/${id}`),
  updateTenant: (id, data) =>
    request(`/tenants/${id}`, { method: 'PUT', body: JSON.stringify(data) }),

  // 科目 / 档案 / 操作员
  listAccounts: (tid) => request(`/tenants/${tid}/accounts`),
  accountBalances: (tid, period) => request(`/tenants/${tid}/account-balances?period=${period}`),
  listAuditLogs: (tid, params = {}) => {
    const qs = Object.entries(params)
      .filter(([, v]) => v)
      .map(([k, v]) => `${k}=${encodeURIComponent(v)}`)
      .join('&')
    return request(`/tenants/${tid}/audit-logs${qs ? `?${qs}` : ''}`)
  },
  listArchives: (tid) => request(`/tenants/${tid}/archives`),
  verifyArchives: (tid) => request(`/tenants/${tid}/archives/verify`),
  rebuildArchives: (tid) => request(`/tenants/${tid}/archives/rebuild`, { method: 'POST' }),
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
    appendFile(fd, 'file', file)
    fd.append('doc_type', docType)
    return requestForm(`/vouchers/${id}/attachments`, fd)
  },

  // 原始凭证 / 流水 / 银行
  listDocuments: (tid) => request(`/tenants/${tid}/documents`),
  createDocument: (data) => request('/documents', { method: 'POST', body: JSON.stringify(data) }),
  documentMatchCandidates: (tid, id, period) =>
    request(`/tenants/${tid}/documents/${id}/match-candidates${period ? `?period=${period}` : ''}`),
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

  // 员工 / 工资 / 资产 / 往来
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

  // 辅助核算 / 银行 / 汇算 / 报表
  auxSummary: (tid, period) => request(`/tenants/${tid}/aux/summary?period=${period}`),
  auxLedger: (tid, params) =>
    request(
      `/tenants/${tid}/aux/ledger?account_code=${encodeURIComponent(
        params.account_code
      )}&counterparty=${encodeURIComponent(params.counterparty)}&period=${params.period}`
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
  balanceSheet: (tid, period) =>
    request(`/tenants/${tid}/reports/balance-sheet?period=${period}`),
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
  calcTax: (data) => request('/tax/calc', { method: 'POST', body: JSON.stringify(data) }),
  listTaxRisks: (tid) => request(`/tenants/${tid}/tax/risks`),

  // 会计期间
  listPeriods: (tid) => request(`/tenants/${tid}/periods`),
  closePeriod: (tid, period) =>
    request(`/tenants/${tid}/periods/close`, {
      method: 'POST',
      body: JSON.stringify({ period }),
    }),

  // 首页
  getDashboard: (tid, period) =>
    request(`/tenants/${tid}/dashboard${period ? `?period=${period}` : ''}`),

  // AI 对话
  chat: (data) => request('/agent/chat', { method: 'POST', body: JSON.stringify(data) }),
}
