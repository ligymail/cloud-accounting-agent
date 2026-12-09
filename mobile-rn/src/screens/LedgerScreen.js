import React, { useEffect, useMemo, useState } from 'react'
import { Pressable, Text, View } from 'react-native'
import { api } from '../api'
import { useApp } from '../store/AppContext'
import {
  Card,
  Empty,
  Loading,
  RowKV,
  ScreenScroll,
  SectionTitle,
  Select,
  SubHeader,
  tx,
} from '../components/ui'
import { C } from '../theme'
import { fmtNum } from '../utils'

const AUX_CODES = ['1122', '1123', '2202', '2203']

export default function LedgerScreen() {
  const { tenantId, period } = useApp()
  const [accounts, setAccounts] = useState([])
  const [vouchers, setVouchers] = useState([])
  const [counterparties, setCounterparties] = useState([])
  const [auxRows, setAuxRows] = useState([])
  const [code, setCode] = useState('1002')
  const [counterparty, setCounterparty] = useState('')
  const [loading, setLoading] = useState(true)

  const isAux = AUX_CODES.includes(code)
  const account = useMemo(() => accounts.find((a) => a.code === code), [accounts, code])
  const opening = Number((account && account.opening_balance) || 0)

  useEffect(() => {
    if (!tenantId) return
    let alive = true
    setLoading(true)
    Promise.all([
      api.listAccounts(tenantId),
      api.listVouchers(tenantId),
      api.listCounterparties(tenantId),
    ])
      .then(([accs, vs, cps]) => {
        if (!alive) return
        setAccounts(accs || [])
        setVouchers(vs || [])
        setCounterparties((cps && cps.items) || [])
      })
      .catch(() => {})
      .finally(() => alive && setLoading(false))
    return () => {
      alive = false
    }
  }, [tenantId])

  useEffect(() => {
    if (!tenantId) return
    if (!AUX_CODES.includes(code)) {
      setAuxRows([])
      return
    }
    let alive = true
    api
      .auxSummary(tenantId, period)
      .then((res) => {
        if (!alive) return
        setAuxRows(((res && res.rows) || []).filter((r) => r.account_code === code))
      })
      .catch(() => {})
    return () => {
      alive = false
    }
  }, [tenantId, code, period])

  const rows = useMemo(() => {
    const out = []
    for (const v of vouchers) {
      for (const e of v.entries || []) {
        if (e.account_code !== code) continue
        if (counterparty && ((e.aux && e.aux.counterparty) || '') !== counterparty) continue
        out.push({
          date: v.voucher_date,
          no: v.voucher_no,
          summary: v.summary || e.summary || '',
          debit: e.direction === 'debit' ? e.amount : 0,
          credit: e.direction === 'credit' ? e.amount : 0,
        })
      }
    }
    out.sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : 0))
    const dir = (account && account.direction) || 'debit'
    let bal = dir === 'debit' ? opening : -opening
    return out.map((r) => {
      bal += dir === 'debit' ? r.debit - r.credit : r.credit - r.debit
      return { ...r, balance: bal }
    })
  }, [vouchers, code, counterparty, account, opening])

  const debitTotal = rows.reduce((s, r) => s + r.debit, 0)
  const creditTotal = rows.reduce((s, r) => s + r.credit, 0)
  const ending = useMemo(() => {
    const dir = (account && account.direction) || 'debit'
    const base = dir === 'debit' ? opening : -opening
    return base + (dir === 'debit' ? debitTotal - creditTotal : creditTotal - debitTotal)
  }, [account, opening, debitTotal, creditTotal])

  const accountOptions = accounts.map((a) => ({ value: a.code, label: `${a.code} ${a.name}` }))
  const counterpartyOptions = [
    { value: '', label: '全部往来单位' },
    ...counterparties.map((name) => ({ value: name, label: name })),
  ]

  function pickCode(v) {
    setCode(v)
    if (!AUX_CODES.includes(v)) setCounterparty('')
  }

  return (
    <ScreenScroll>
      <SubHeader title="分户账" />

      <Text style={tx(12, C.text2, '400', { marginBottom: 6 })}>选择科目</Text>
      <Select
        value={code}
        options={accountOptions}
        onChange={pickCode}
        style={{ marginBottom: 14 }}
      />

      {isAux ? (
        <>
          <Text style={tx(12, C.text2, '400', { marginBottom: 6 })}>往来单位（辅助核算）</Text>
          <Select
            value={counterparty}
            options={counterpartyOptions}
            onChange={setCounterparty}
            style={{ marginBottom: 14 }}
          />
        </>
      ) : null}

      <Card style={{ paddingVertical: 8, paddingHorizontal: 14, marginBottom: 12 }}>
        <RowKV k="账户" v={account ? `${account.code} — ${account.name}` : '—'} />
        <RowKV k="期初余额" v={fmtNum(opening)} />
        <RowKV k="本期借方" v={fmtNum(debitTotal)} />
        <RowKV k="本期贷方" v={fmtNum(creditTotal)} vColor={C.success} />
        <View
          style={{
            borderTopWidth: 1,
            borderTopColor: C.border,
            marginTop: 6,
            paddingTop: 10,
            flexDirection: 'row',
            justifyContent: 'space-between',
            alignItems: 'center',
          }}
        >
          <Text style={tx(14, C.text, '700')}>期末余额</Text>
          <Text style={tx(14, C.cyan, '700', { fontFamily: C.fontNum })}>¥{fmtNum(ending)}</Text>
        </View>
      </Card>

      {isAux && !counterparty ? (
        <>
          <SectionTitle>往来单位余额（{period}）</SectionTitle>
          {auxRows.length ? (
            auxRows.map((r) => (
              <Pressable
                key={`${r.counterparty}${r.account_code}`}
                onPress={() => setCounterparty(r.counterparty)}
              >
                <Card
                  style={{
                    flexDirection: 'row',
                    alignItems: 'center',
                    gap: 10,
                    paddingVertical: 12,
                    paddingHorizontal: 14,
                    marginBottom: 9,
                  }}
                >
                  <View style={{ flex: 1, minWidth: 0 }}>
                    <Text style={tx(13.5, C.text, '600')} numberOfLines={1}>
                      {r.counterparty}
                    </Text>
                    <Text style={tx(11.5, C.text3, '400', { marginTop: 2 })}>
                      本期借 {fmtNum(r.debit)} · 贷 {fmtNum(r.credit)}
                    </Text>
                  </View>
                  <Text style={tx(14, C.text, '700', { fontFamily: C.fontNum })}>
                    {fmtNum(Math.abs(r.closing))}
                  </Text>
                </Card>
              </Pressable>
            ))
          ) : (
            <Empty>本期暂无往来单位辅助核算</Empty>
          )}
        </>
      ) : null}

      <SectionTitle>明细账</SectionTitle>
      {loading ? (
        <Loading />
      ) : rows.length ? (
        <Card style={{ padding: 0, overflow: 'hidden' }}>
          <View style={styles.head}>
            <Text style={[styles.headCell, { width: 40 }]}>日期</Text>
            <Text style={[styles.headCell, { width: 44 }]}>凭证号</Text>
            <Text style={[styles.headCell, { flex: 1 }]}>摘要</Text>
            <Text style={[styles.headCell, { width: 56, textAlign: 'right' }]}>借方</Text>
            <Text style={[styles.headCell, { width: 56, textAlign: 'right' }]}>贷方</Text>
            <Text style={[styles.headCell, { width: 64, textAlign: 'right' }]}>余额</Text>
          </View>
          {rows.map((r, i) => (
            <View key={i} style={styles.row}>
              <Text style={styles.dateCell}>{(r.date || '').slice(5)}</Text>
              <Text style={styles.noCell}>{(r.no || '').slice(-4)}</Text>
              <Text style={styles.descCell} numberOfLines={1}>
                {r.summary}
              </Text>
              <Text style={styles.amtCell}>{r.debit ? fmtNum(r.debit) : '—'}</Text>
              <Text style={styles.amtCell}>{r.credit ? fmtNum(r.credit) : '—'}</Text>
              <Text style={styles.balCell}>{fmtNum(r.balance)}</Text>
            </View>
          ))}
        </Card>
      ) : (
        <Empty>该科目本期无明细</Empty>
      )}
    </ScreenScroll>
  )
}

const styles = {
  head: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    paddingVertical: 10,
    paddingHorizontal: 12,
    backgroundColor: C.surface2,
  },
  headCell: {
    fontSize: 11,
    color: C.text3,
    fontFamily: C.font,
    fontWeight: '600',
  },
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    paddingVertical: 11,
    paddingHorizontal: 12,
    borderTopWidth: 1,
    borderTopColor: C.border,
  },
  dateCell: { width: 40, fontSize: 11, color: C.text3, fontFamily: C.fontNum },
  noCell: { width: 44, fontSize: 11, color: C.text2, fontFamily: C.fontNum },
  descCell: { flex: 1, minWidth: 0, fontSize: 12, color: C.text, fontFamily: C.font },
  amtCell: {
    width: 56,
    fontSize: 12,
    color: C.text2,
    fontFamily: C.fontNum,
    textAlign: 'right',
  },
  balCell: {
    width: 64,
    fontSize: 12,
    color: C.text,
    fontFamily: C.fontNum,
    fontWeight: '700',
    textAlign: 'right',
  },
}
