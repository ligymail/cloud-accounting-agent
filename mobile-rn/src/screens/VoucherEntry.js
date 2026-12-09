import React, { useEffect, useMemo, useState } from 'react'
import { Pressable, Text, View } from 'react-native'
import { api } from '../api'
import { useApp } from '../store/AppContext'
import {
  Btn,
  Card,
  Field,
  Input,
  ScreenScroll,
  Select,
  Tag,
  tx,
} from '../components/ui'
import { C } from '../theme'
import { todayStr } from '../utils'

const AUX_CODES = ['1122', '1123', '2202', '2203']

const TEMPLATES = [
  { name: '注册资金入账', summary: '收到注册资本', lines: [['1002', 'debit'], ['4001', 'credit']] },
  { name: '预付房租', summary: '预付房租', lines: [['1123', 'debit'], ['1002', 'credit']] },
  { name: '购入固定资产', summary: '购入固定资产', lines: [['1601', 'debit'], ['1002', 'credit']] },
  { name: '确认收入(开发票)', summary: '确认主营业务收入', lines: [['1122', 'debit'], ['6001', 'credit'], ['2221', 'credit']] },
  { name: '收到回款', summary: '收到应收账款回款', lines: [['1002', 'debit'], ['1122', 'credit']] },
  { name: '计提工资', summary: '计提本月工资', lines: [['6602', 'debit'], ['2211', 'credit']] },
  { name: '发放工资', summary: '发放工资', lines: [['2211', 'debit'], ['1002', 'credit'], ['2221', 'credit'], ['2241', 'credit']] },
  { name: '缴纳社保', summary: '缴纳社保公积金', lines: [['6602', 'debit'], ['2241', 'debit'], ['1002', 'credit']] },
  { name: '费用报销', summary: '报销费用', lines: [['6602', 'debit'], ['1002', 'credit']] },
  { name: '摊销房租', summary: '摊销本月房租', lines: [['6602', 'debit'], ['1123', 'credit']] },
]

const emptyLine = () => ({ account_code: '1002', direction: 'debit', amount: '', counterparty: '' })

export default function VoucherEntry({ onBack, onDone }) {
  const { tenantId } = useApp()
  const [accounts, setAccounts] = useState([])
  const [date, setDate] = useState(todayStr())
  const [summary, setSummary] = useState('')
  const [lines, setLines] = useState([
    { account_code: '1002', direction: 'debit', amount: '', counterparty: '' },
    { account_code: '4001', direction: 'credit', amount: '', counterparty: '' },
  ])
  const [submitting, setSubmitting] = useState(false)
  const [msg, setMsg] = useState('')

  useEffect(() => {
    api.listAccounts(tenantId).then(setAccounts).catch(() => {})
  }, [tenantId])

  const debitTotal = lines.filter((l) => l.direction === 'debit').reduce((s, l) => s + Number(l.amount || 0), 0)
  const creditTotal = lines.filter((l) => l.direction === 'credit').reduce((s, l) => s + Number(l.amount || 0), 0)
  const balanced = debitTotal > 0 && Math.abs(debitTotal - creditTotal) < 0.005

  const accountOptions = useMemo(
    () => accounts.map((a) => ({ value: a.code, label: `${a.code} ${a.name}` })),
    [accounts]
  )

  const updateLine = (i, patch) => setLines((ls) => ls.map((l, idx) => (idx === i ? { ...l, ...patch } : l)))

  function applyTemplate(t) {
    setSummary(t.summary)
    setLines(t.lines.map(([account_code, direction]) => ({ account_code, direction, amount: '', counterparty: '' })))
  }

  async function submit() {
    setMsg('')
    if (!balanced) {
      setMsg(`借贷不平衡：借方 ${debitTotal.toFixed(2)} ≠ 贷方 ${creditTotal.toFixed(2)}`)
      return
    }
    setSubmitting(true)
    try {
      const entries = lines.map((l) => ({
        account_id: accounts.find((a) => a.code === l.account_code)?.id,
        direction: l.direction,
        amount: String(Number(l.amount).toFixed(2)),
        aux: AUX_CODES.includes(l.account_code) && l.counterparty ? { counterparty: l.counterparty } : null,
      }))
      const period = date.slice(0, 7)
      const voucher_no = '记-' + date.replace(/-/g, '') + '-' + Date.now().toString().slice(-4)
      await api.createVoucher({
        tenant_id: tenantId,
        voucher_no,
        period,
        voucher_date: date,
        summary,
        entries,
      })
      onDone?.()
    } catch (e) {
      setMsg(e.message)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <ScreenScroll>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10, marginTop: 2, marginBottom: 16 }}>
        <Pressable
          onPress={onBack}
          style={{ width: 34, height: 34, borderRadius: 11, backgroundColor: C.surface2, borderWidth: 1, borderColor: C.border, alignItems: 'center', justifyContent: 'center' }}
        >
          <Text style={{ color: C.text, fontSize: 20 }}>‹</Text>
        </Pressable>
        <Text style={tx(17, C.text, '700')}>记一笔</Text>
        <View style={{ flex: 1 }} />
        <Tag tone="info">凭证录入</Tag>
      </View>

      <Card style={{ padding: 14, marginBottom: 12 }}>
        <Text style={tx(15, C.text, '700', { marginBottom: 10 })}>快捷模板</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
          {TEMPLATES.map((t) => (
            <Pressable key={t.name} onPress={() => applyTemplate(t)} style={{ backgroundColor: C.infoBg, borderRadius: 20, paddingVertical: 6, paddingHorizontal: 11 }}>
              <Text style={tx(12, C.cyan)}>{t.name}</Text>
            </Pressable>
          ))}
        </View>
      </Card>

      <Card style={{ padding: 14 }}>
        <Field label="日期">
          <Input value={date} onChangeText={setDate} placeholder="YYYY-MM-DD" />
        </Field>
        <Field label="摘要">
          <Input value={summary} onChangeText={setSummary} placeholder="业务摘要" />
        </Field>

        <Text style={tx(12, C.text2, '400', { marginBottom: 8 })}>借贷分录</Text>
        {lines.map((l, i) => (
          <View key={i} style={{ marginBottom: 8 }}>
            <View style={{ flexDirection: 'row', gap: 6, alignItems: 'center' }}>
              <View style={{ flex: 1 }}>
                <Select value={l.account_code} options={accountOptions} onChange={(v) => updateLine(i, { account_code: v })} placeholder="科目" />
              </View>
              <View style={{ width: 62 }}>
                <Select
                  value={l.direction}
                  options={[
                    { value: 'debit', label: '借' },
                    { value: 'credit', label: '贷' },
                  ]}
                  onChange={(v) => updateLine(i, { direction: v })}
                  placeholder="方向"
                />
              </View>
              <Input
                value={l.amount}
                onChangeText={(v) => updateLine(i, { amount: v })}
                keyboardType="decimal-pad"
                placeholder="金额"
                style={{ width: 96 }}
              />
              <Pressable onPress={() => lines.length > 2 && setLines((ls) => ls.filter((_, idx) => idx !== i))} style={{ width: 30, height: 30, alignItems: 'center', justifyContent: 'center' }}>
                <Text style={tx(13, C.text3)}>✕</Text>
              </Pressable>
            </View>
            {AUX_CODES.includes(l.account_code) ? (
              <Input
                value={l.counterparty}
                onChangeText={(v) => updateLine(i, { counterparty: v })}
                placeholder="往来单位（辅助核算）"
                style={{ marginTop: 6 }}
              />
            ) : null}
          </View>
        ))}
        <Btn variant="ghost" size="sm" onPress={() => setLines((ls) => [...ls, emptyLine()])} style={{ alignSelf: 'flex-start', marginTop: 4 }}>
          ＋ 加一行
        </Btn>

        <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginTop: 12, paddingTop: 12, borderTopWidth: 1, borderTopColor: C.border }}>
          <Text style={tx(12, C.text2)}>
            借方 <Text style={tx(12, C.text, '700', { fontFamily: C.fontNum })}>{debitTotal.toFixed(2)}</Text>
            {'  '}贷方 <Text style={tx(12, C.text, '700', { fontFamily: C.fontNum })}>{creditTotal.toFixed(2)}</Text>
          </Text>
          <Tag tone={balanced ? 'high' : 'low'}>{balanced ? '借贷平衡' : '不平衡'}</Tag>
        </View>

        {msg ? <Text style={tx(12, C.danger, '400', { marginTop: 8 })}>{msg}</Text> : null}

        <Btn onPress={submit} disabled={submitting || !balanced} style={{ marginTop: 14 }}>
          {submitting ? '保存中…' : '保存凭证'}
        </Btn>
      </Card>
    </ScreenScroll>
  )
}
