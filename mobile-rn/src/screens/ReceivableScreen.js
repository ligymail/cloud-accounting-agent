import React, { useEffect, useMemo, useState } from 'react'
import { Text, View } from 'react-native'
import { api } from '../api'
import { useApp } from '../store/AppContext'
import {
  Bar,
  Btn,
  Card,
  Empty,
  Field,
  Input,
  Loading,
  ScreenScroll,
  SectionTitle,
  Seg,
  SubHeader,
  Tag,
  tx,
} from '../components/ui'
import { C } from '../theme'
import { fmt, todayStr } from '../utils'

const AGING = [
  ['30天内', 0, C.success],
  ['31-60天', 31, C.warning],
  ['61-90天', 61, C.warning],
  ['90天以上', 90, C.danger],
]

export default function ReceivableScreen() {
  const { tenantId, dialog } = useApp()
  const [items, setItems] = useState([])
  const [seg, setSeg] = useState('receivable')
  const [showForm, setShowForm] = useState(false)
  const [form, setForm] = useState({ name: '', amount: '', due_date: todayStr() })
  const [msg, setMsg] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [loading, setLoading] = useState(true)

  const list = useMemo(() => items.filter((x) => x.direction === seg), [items, seg])

  const total = useMemo(() => list.reduce((s, x) => s + Number(x.balance || 0), 0), [list])

  const overdue = useMemo(() => {
    const today = todayStr()
    return list
      .filter((x) => x.due_date < today && Number(x.balance || 0) > 0)
      .reduce((s, x) => s + Number(x.balance || 0), 0)
  }, [list])

  function aging(days) {
    return list
      .filter((x) => {
        const d =
          todayStr() > x.due_date
            ? Math.ceil((new Date(todayStr()) - new Date(x.due_date)) / 86400000)
            : 0
        return d >= days
      })
      .reduce((s, x) => s + Number(x.balance || 0), 0)
  }

  async function load() {
    try {
      const res = await api.listReceivables(tenantId)
      setItems(res || [])
    } catch (e) {
      setMsg(e.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [tenantId])

  async function submit() {
    setMsg('')
    if (!form.name || !form.amount) {
      setMsg('请填写单位名称与金额')
      return
    }
    setSubmitting(true)
    try {
      const cp = await api.createCounterparty(tenantId, {
        tenant_id: tenantId,
        name: form.name,
        type: seg === 'payable' ? 'supplier' : 'customer',
      })
      await api.createReceivable(tenantId, {
        tenant_id: tenantId,
        counterparty_id: cp.id,
        direction: seg,
        amount: String(form.amount),
        balance: String(form.amount),
        due_date: form.due_date,
      })
      setForm({ name: '', amount: '', due_date: todayStr() })
      setShowForm(false)
      await load()
    } catch (e) {
      setMsg(e.message)
    } finally {
      setSubmitting(false)
    }
  }

  async function settle(x) {
    const input = await dialog.prompt(`核销金额（未结 ${fmt(x.balance)}）`, String(x.balance), {
      placeholder: '核销金额',
      keyboardType: 'decimal-pad',
    })
    if (input === null) return
    const amount = Number(input)
    if (!amount || amount <= 0) {
      await dialog.alert('请输入有效的核销金额')
      return
    }
    try {
      await api.settleReceivable(tenantId, x.id, String(amount))
      await load()
    } catch (e) {
      await dialog.alert(e.message)
    }
  }

  async function postSettle(x) {
    const label = x.direction === 'payable' ? '付款' : '收款'
    const input = await dialog.prompt(
      `${label}入账金额（未结 ${fmt(x.balance)}），将生成凭证`,
      String(x.balance),
      { placeholder: '入账金额', keyboardType: 'decimal-pad' }
    )
    if (input === null) return
    const amount = Number(input)
    if (!amount || amount <= 0) {
      await dialog.alert('请输入有效的金额')
      return
    }
    try {
      const res =
        x.direction === 'payable'
          ? await api.payPayable(tenantId, x.id, String(amount))
          : await api.collectReceivable(tenantId, x.id, String(amount))
      await dialog.alert(`${label}已入账，凭证 ${res.voucher_no}`)
      await load()
    } catch (e) {
      await dialog.alert(e.message)
    }
  }

  const today = todayStr()

  return (
    <ScreenScroll>
      <SubHeader
        title="往来款"
        right={
          <Tag tone="info" onPress={() => setShowForm(!showForm)}>
            ＋ 新增往来
          </Tag>
        }
      />

      <Seg
        options={[
          { value: 'receivable', label: '应收账款' },
          { value: 'payable', label: '应付账款' },
        ]}
        value={seg}
        onChange={setSeg}
      />

      <Card style={{ padding: 18, marginBottom: 12 }}>
        <Text style={tx(12, C.text3)}>{seg === 'receivable' ? '应收合计' : '应付合计'}</Text>
        <Text
          style={tx(32, C.cyan, '800', { fontFamily: C.fontNum, marginTop: 7, letterSpacing: -1 })}
          numberOfLines={1}
          adjustsFontSizeToFit
        >
          {fmt(total)}
        </Text>
        <Text style={tx(12, overdue > 0 ? C.danger : C.success, '400', { marginTop: 6 })}>
          {overdue > 0 ? '逾期 ' + fmt(overdue) : '无逾期款项'}
        </Text>
      </Card>

      {showForm ? (
        <Card style={{ padding: 14, marginBottom: 14 }}>
          <Field label="往来单位">
            <Input
              value={form.name}
              onChangeText={(v) => setForm({ ...form, name: v })}
              placeholder="如 中科院"
            />
          </Field>
          <Field label="金额">
            <Input
              value={form.amount}
              onChangeText={(v) => setForm({ ...form, amount: v })}
              keyboardType="decimal-pad"
              placeholder={seg === 'payable' ? '应付金额' : '应收金额'}
            />
          </Field>
          <Field label="到期日">
            <Input
              value={form.due_date}
              onChangeText={(v) => setForm({ ...form, due_date: v })}
              placeholder="YYYY-MM-DD"
            />
          </Field>
          {msg ? <Text style={tx(13, C.danger, '400', { marginVertical: 8 })}>{msg}</Text> : null}
          <Btn onPress={submit} disabled={submitting}>
            {submitting ? '保存中…' : '保存往来款'}
          </Btn>
        </Card>
      ) : null}

      <SectionTitle>账龄分布</SectionTitle>
      {loading ? (
        <Loading />
      ) : (
        <Card style={{ overflow: 'hidden' }}>
          {AGING.map(([label, days, color], i) => (
            <View
              key={label}
              style={{
                flexDirection: 'row',
                alignItems: 'center',
                gap: 10,
                paddingVertical: 11,
                paddingHorizontal: 13,
                borderBottomWidth: i === AGING.length - 1 ? 0 : 1,
                borderBottomColor: C.border,
              }}
            >
              <Text style={tx(13, C.text, '600', { width: 64 })}>{label}</Text>
              <Bar pct={total ? Math.min(100, (aging(days) / total) * 100) : 0} color={color} height={12} />
              <Text style={tx(13, C.text, '700', { width: 80, textAlign: 'right', fontFamily: C.fontNum })}>
                {fmt(aging(days))}
              </Text>
            </View>
          ))}
        </Card>
      )}

      <SectionTitle>催收提醒</SectionTitle>
      {list.length ? (
        list.map((x) => {
          const over = x.due_date < today
          return (
            <Card
              key={x.id}
              style={{
                flexDirection: 'row',
                alignItems: 'center',
                gap: 8,
                paddingVertical: 12,
                paddingHorizontal: 14,
                marginBottom: 9,
                borderLeftWidth: 3,
                borderLeftColor: over ? C.danger : C.warning,
              }}
            >
              <View
                style={{
                  width: 36,
                  height: 36,
                  borderRadius: 11,
                  backgroundColor: over ? C.dangerBg : C.warningBg,
                  alignItems: 'center',
                  justifyContent: 'center',
                }}
              >
                <Text style={tx(13, over ? C.danger : C.warning, '700')}>{over ? '催' : '提'}</Text>
              </View>
              <View style={{ flex: 1, minWidth: 0 }}>
                <Text style={tx(13.5, C.text, '600')} numberOfLines={1}>
                  {x.counterparty} · {x.due_date}
                </Text>
                <Text style={tx(11.5, C.text3, '400', { marginTop: 2 })} numberOfLines={1}>
                  {fmt(x.balance)} · {over ? '已逾期，建议立即催收' : '临期，提前提醒'}
                </Text>
              </View>
              <Tag tone={over ? 'danger' : 'low'} style={{ alignSelf: 'center' }}>
                {over ? '逾期' : '临期'}
              </Tag>
              {Number(x.balance) > 0 ? (
                <Tag tone="info" onPress={() => postSettle(x)} style={{ alignSelf: 'center' }}>
                  {seg === 'payable' ? '付款入账' : '收款入账'}
                </Tag>
              ) : null}
              {Number(x.balance) > 0 ? (
                <Tag onPress={() => settle(x)} style={{ alignSelf: 'center' }}>
                  核销
                </Tag>
              ) : null}
            </Card>
          )
        })
      ) : (
        <Empty>暂无往来款项</Empty>
      )}
    </ScreenScroll>
  )
}
