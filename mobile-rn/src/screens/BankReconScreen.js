import React, { useEffect, useState } from 'react'
import { Text, View } from 'react-native'
import { api } from '../api'
import { useApp } from '../store/AppContext'
import {
  Btn,
  Card,
  Empty,
  Field,
  Input,
  Loading,
  RowKV,
  ScreenScroll,
  SectionTitle,
  Select,
  SubHeader,
  Tag,
  tx,
} from '../components/ui'
import { C } from '../theme'
import { fmt, todayStr } from '../utils'

const EMPTY_FORM = { trans_date: todayStr(), direction: 'income', amount: '', counterparty: '', summary: '' }

export default function BankReconScreen() {
  const { tenantId, period } = useApp()
  const [txns, setTxns] = useState([])
  const [accounts, setAccounts] = useState([])
  const [selected, setSelected] = useState({})
  const [msg, setMsg] = useState('')
  const [loading, setLoading] = useState(false)
  const [posting, setPosting] = useState('')
  const [showForm, setShowForm] = useState(false)
  const [form, setForm] = useState(EMPTY_FORM)
  const [autoMatching, setAutoMatching] = useState(false)
  const [matchTxn, setMatchTxn] = useState('')
  const [candidates, setCandidates] = useState([])
  const [matchLoading, setMatchLoading] = useState(false)
  const [linking, setLinking] = useState('')

  const accountName = (code) => {
    const a = accounts.find((x) => x.code === code)
    return a ? `${a.code} ${a.name}` : code
  }

  const pendingCount = txns.filter((t) => t.status !== 'posted').length

  const defaultAccount = (t) => (t.direction === 'income' ? '1122' : '6602')

  async function load() {
    setLoading(true)
    try {
      const [list, accs] = await Promise.all([
        api.listTransactions(tenantId, period),
        api.listAccounts(tenantId),
      ])
      setTxns(list)
      setAccounts(accs)
      setSelected((prev) => {
        const next = {}
        for (const t of list) next[t.id] = prev[t.id] || defaultAccount(t)
        return next
      })
    } catch (e) {
      // 忽略加载失败
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tenantId, period])

  async function post(t) {
    setMsg('')
    setPosting(t.id)
    try {
      const res = await api.postBankTransaction(tenantId, t.id, {
        account_code: selected[t.id],
        counterparty: t.counterparty || '',
      })
      setMsg(`已生成凭证 ${res.voucher_no}`)
      await load()
    } catch (e) {
      setMsg(e.message)
    } finally {
      setPosting('')
    }
  }

  async function submit() {
    setMsg('')
    if (!form.amount || Number(form.amount) <= 0) {
      setMsg('请填写有效金额')
      return
    }
    try {
      await api.createBankTransaction(tenantId, {
        trans_date: form.trans_date,
        direction: form.direction,
        amount: Number(form.amount).toFixed(2),
        counterparty: form.counterparty,
        summary: form.summary,
      })
      setForm(EMPTY_FORM)
      setShowForm(false)
      await load()
    } catch (e) {
      setMsg(e.message)
    }
  }

  async function autoMatch() {
    if (autoMatching) return
    setMsg('')
    setAutoMatching(true)
    try {
      const res = await api.autoMatchBank(tenantId, period)
      const skipped = res.skipped || []
      setMsg(`自动匹配 ${res.matched_count} 笔${skipped.length ? `，${skipped.length} 笔需手工处理` : ''}`)
      await load()
    } catch (e) {
      setMsg(e.message)
    } finally {
      setAutoMatching(false)
    }
  }

  async function toggleMatch(t) {
    setMsg('')
    if (matchTxn === t.id) {
      setMatchTxn('')
      setCandidates([])
      return
    }
    setMatchTxn(t.id)
    setCandidates([])
    setMatchLoading(true)
    try {
      const res = await api.bankMatchCandidates(tenantId, t.id)
      setCandidates(res.candidates || [])
    } catch (e) {
      setMsg(e.message)
    } finally {
      setMatchLoading(false)
    }
  }

  async function match(t, c) {
    setMsg('')
    setLinking(c.voucher_id)
    try {
      await api.matchBankTransaction(tenantId, t.id, c.voucher_id)
      setMsg(`已匹配凭证 ${c.voucher_no}`)
      setMatchTxn('')
      setCandidates([])
      await load()
    } catch (e) {
      setMsg(e.message)
    } finally {
      setLinking('')
    }
  }

  async function unmatch(t) {
    setMsg('')
    try {
      await api.unmatchBankTransaction(tenantId, t.id)
      setMsg('已取消匹配')
      await load()
    } catch (e) {
      setMsg(e.message)
    }
  }

  const statusLabel = (s) => (s === 'posted' ? '已入账' : s === 'matched' ? '已匹配凭证' : '待对账')
  const statusColor = (s) => (s === 'posted' ? C.success : s === 'matched' ? C.cyan : C.warning)

  return (
    <ScreenScroll>
      <SubHeader
        title="银行对账"
        right={
          <View style={{ flexDirection: 'row', gap: 8, alignItems: 'center' }}>
            <Tag tone="info" onPress={autoMatch}>
              {autoMatching ? '匹配中…' : '自动匹配'}
            </Tag>
            <Tag tone="info" onPress={() => setShowForm(!showForm)}>＋ 录入流水</Tag>
          </View>
        }
      />

      <Card style={{ paddingVertical: 8, paddingHorizontal: 14, marginBottom: 12 }}>
        <RowKV k="待处理流水" v={`${pendingCount} 笔`} />
        <RowKV k="期间" v={period} />
      </Card>

      {msg ? (
        <Card style={{ paddingVertical: 10, paddingHorizontal: 14, marginBottom: 12 }}>
          <Text style={tx(13, C.cyan)}>{msg}</Text>
        </Card>
      ) : null}

      {showForm ? (
        <Card style={{ padding: 14, marginBottom: 14 }}>
          <Field label="日期">
            <Input
              value={form.trans_date}
              onChangeText={(v) => setForm((f) => ({ ...f, trans_date: v }))}
              placeholder="YYYY-MM-DD"
            />
          </Field>
          <Field label="收支方向">
            <Select
              value={form.direction}
              options={[
                { value: 'income', label: '收入' },
                { value: 'expense', label: '支出' },
              ]}
              onChange={(v) => setForm((f) => ({ ...f, direction: v }))}
            />
          </Field>
          <Field label="金额">
            <Input
              value={form.amount}
              onChangeText={(v) => setForm((f) => ({ ...f, amount: v }))}
              keyboardType="decimal-pad"
              placeholder="流水金额"
            />
          </Field>
          <Field label="对方单位">
            <Input
              value={form.counterparty}
              onChangeText={(v) => setForm((f) => ({ ...f, counterparty: v }))}
              placeholder="如 某某客户"
            />
          </Field>
          <Field label="摘要">
            <Input
              value={form.summary}
              onChangeText={(v) => setForm((f) => ({ ...f, summary: v }))}
              placeholder="如 货款、服务费"
            />
          </Field>
          <Btn onPress={submit}>保存流水</Btn>
        </Card>
      ) : null}

      <SectionTitle>待对账流水</SectionTitle>
      {loading ? (
        <Loading />
      ) : txns.length ? (
        txns.map((t) => (
          <Card key={t.id} style={{ paddingVertical: 12, paddingHorizontal: 14, marginBottom: 10 }}>
            <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'baseline' }}>
              <Text style={tx(14, C.text, '600', { flex: 1, paddingRight: 8 })} numberOfLines={1}>
                {t.counterparty || t.summary || '银行流水'}
              </Text>
              <Text
                style={tx(14, t.direction === 'income' ? C.success : C.text, '700', {
                  fontFamily: C.fontNum,
                })}
              >
                {t.direction === 'income' ? '+' : '-'}
                {fmt(t.amount)}
              </Text>
            </View>
            <Text style={tx(12, C.text3, '400', { marginTop: 4 })}>
              {t.trans_date} · {t.summary || '无摘要'} ·{' '}
              <Text style={{ color: statusColor(t.status) }}>{statusLabel(t.status)}</Text>
            </Text>

            {t.status === 'matched' ? (
              <View
                style={{
                  flexDirection: 'row',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  marginTop: 8,
                }}
              >
                <Text style={tx(12, C.text3)}>匹配凭证：{t.voucher_no || '—'}</Text>
                <Tag onPress={() => unmatch(t)}>取消匹配</Tag>
              </View>
            ) : t.status !== 'posted' ? (
              <View
                style={{
                  flexDirection: 'row',
                  gap: 8,
                  marginTop: 10,
                  alignItems: 'center',
                  flexWrap: 'wrap',
                }}
              >
                <Select
                  value={selected[t.id]}
                  options={accounts.map((a) => ({ value: a.code, label: `${a.code} ${a.name}` }))}
                  onChange={(v) => setSelected((s) => ({ ...s, [t.id]: v }))}
                  style={{ flex: 1, minWidth: 140 }}
                />
                <Btn size="sm" onPress={() => post(t)} disabled={posting === t.id}>
                  {posting === t.id ? '生成中…' : '生成凭证'}
                </Btn>
                <Btn size="sm" variant="ghost" onPress={() => toggleMatch(t)}>
                  {matchTxn === t.id ? '收起' : '匹配已有凭证'}
                </Btn>
              </View>
            ) : (
              <Text style={tx(12, C.text3, '400', { marginTop: 6 })}>
                对账科目：{accountName(selected[t.id])}
              </Text>
            )}

            {matchTxn === t.id ? (
              <Card style={{ padding: 10, marginTop: 8, backgroundColor: C.surface2 }}>
                {matchLoading ? (
                  <Text style={tx(12, C.text3)}>正在匹配…</Text>
                ) : candidates.length ? (
                  candidates.map((c) => (
                    <View
                      key={c.voucher_id}
                      style={{
                        flexDirection: 'row',
                        justifyContent: 'space-between',
                        alignItems: 'center',
                        paddingVertical: 6,
                        borderBottomWidth: 1,
                        borderBottomColor: C.border,
                      }}
                    >
                      <View style={{ flex: 1, paddingRight: 8 }}>
                        <Text style={tx(12, C.text)}>
                          {c.voucher_no} · {c.summary}
                        </Text>
                        <Text style={tx(11, C.text3, '400', { marginTop: 2 })}>
                          {c.voucher_date} · {fmt(c.amount)} · {(c.reasons || []).join('、')}
                        </Text>
                      </View>
                      <Btn
                        size="sm"
                        onPress={() => match(t, c)}
                        disabled={linking === c.voucher_id}
                      >
                        {linking === c.voucher_id ? '匹配中…' : '匹配'}
                      </Btn>
                    </View>
                  ))
                ) : (
                  <Text style={tx(12, C.text3)}>没有找到金额一致的凭证，可直接生成新凭证</Text>
                )}
              </Card>
            ) : null}
          </Card>
        ))
      ) : (
        <Empty>本期暂无银行流水</Empty>
      )}
    </ScreenScroll>
  )
}
