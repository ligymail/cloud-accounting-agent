import React, { useEffect, useMemo, useState } from 'react'
import { Text, View } from 'react-native'
import { api } from '../api'
import { useApp } from '../store/AppContext'
import {
  Btn,
  Card,
  Input,
  Loading,
  ScreenScroll,
  SectionTitle,
  Select,
  SubHeader,
  Tag,
  tx,
} from '../components/ui'
import { C } from '../theme'

const CAT_NAME = { asset: '资产', liability: '负债', equity: '权益', cost: '成本', pnl: '损益' }
const CAT_ORDER = ['asset', 'liability', 'equity', 'cost', 'pnl']
const CAT_OPTIONS = CAT_ORDER.map((v) => ({ value: v, label: CAT_NAME[v] }))
const DIR_OPTIONS = [
  { value: 'debit', label: '借方' },
  { value: 'credit', label: '贷方' },
]

const fmtMoney = (n) =>
  Number(n || 0).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })

function groupRows(list) {
  const map = {}
  for (const a of list) {
    if (!map[a.category]) map[a.category] = []
    map[a.category].push(a)
  }
  return CAT_ORDER.filter((c) => map[c]).map((c) => ({
    category: c,
    name: CAT_NAME[c] || c,
    list: map[c],
  }))
}

export default function AccountsScreen() {
  const { tenantId } = useApp()
  const [accounts, setAccounts] = useState([])
  const [loading, setLoading] = useState(true)
  const [showForm, setShowForm] = useState(false)
  const [form, setForm] = useState({ code: '', name: '', category: 'asset', direction: 'debit' })
  const [msg, setMsg] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [showOpening, setShowOpening] = useState(false)
  const [openingRows, setOpeningRows] = useState([])
  const [openingMsg, setOpeningMsg] = useState('')
  const [openingSaving, setOpeningSaving] = useState(false)

  async function load() {
    try {
      const list = await api.listAccounts(tenantId)
      setAccounts(list || [])
    } catch (e) {
      setMsg(e.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    let alive = true
    setLoading(true)
    api
      .listAccounts(tenantId)
      .then((list) => alive && setAccounts(list || []))
      .catch(() => {})
      .finally(() => alive && setLoading(false))
    return () => {
      alive = false
    }
  }, [tenantId])

  const groups = useMemo(() => groupRows(accounts), [accounts])
  const openingGroups = useMemo(() => groupRows(openingRows), [openingRows])

  const openingTotals = useMemo(() => {
    const debit = openingRows.reduce((s, r) => s + Number(r.debit || 0), 0)
    const credit = openingRows.reduce((s, r) => s + Number(r.credit || 0), 0)
    return { debit, credit, diff: debit - credit }
  }, [openingRows])

  async function openOpening() {
    setOpeningMsg('')
    try {
      const r = await api.getOpeningBalances(tenantId)
      const rows = (r.accounts || []).map((a) => ({
        ...a,
        debit: a.opening_balance > 0 ? a.opening_balance : '',
        credit: a.opening_balance < 0 ? -a.opening_balance : '',
      }))
      setOpeningRows(rows)
      setShowOpening(true)
    } catch (e) {
      setOpeningMsg(e.message)
    }
  }

  function updateOpening(id, key, value) {
    setOpeningRows((rows) => rows.map((r) => (r.id === id ? { ...r, [key]: value } : r)))
  }

  async function saveOpening() {
    setOpeningMsg('')
    if (Math.abs(openingTotals.diff) >= 0.005) {
      setOpeningMsg('借贷不平衡，请检查后保存')
      return
    }
    setOpeningSaving(true)
    try {
      await api.saveOpeningBalances(
        tenantId,
        openingRows.map((r) => ({
          account_id: r.id,
          debit: Number(r.debit || 0),
          credit: Number(r.credit || 0),
        }))
      )
      setOpeningMsg('期初余额已保存')
      await load()
    } catch (e) {
      setOpeningMsg(e.message)
    } finally {
      setOpeningSaving(false)
    }
  }

  async function submit() {
    setMsg('')
    if (!form.code || !form.name) {
      setMsg('请填写科目编码与名称')
      return
    }
    setSubmitting(true)
    try {
      await api.createAccount(tenantId, { ...form })
      setForm({ code: '', name: '', category: 'asset', direction: 'debit' })
      setShowForm(false)
      await load()
    } catch (e) {
      setMsg(e.message)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <ScreenScroll>
      <SubHeader
        title="科目设置"
        right={
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}>
            <Tag tone="info" onPress={openOpening}>
              期初余额
            </Tag>
            <Tag tone="info" onPress={() => setShowForm(!showForm)}>
              ＋ 新增科目
            </Tag>
          </View>
        }
      />

      {showOpening ? (
        <Card style={{ padding: 14, marginBottom: 14 }}>
          <View
            style={{
              flexDirection: 'row',
              justifyContent: 'space-between',
              alignItems: 'center',
              marginBottom: 8,
            }}
          >
            <Text style={tx(14, C.text, '700')}>期初余额录入</Text>
            <Tag tone="info" onPress={() => setShowOpening(false)}>
              收起
            </Tag>
          </View>
          <Text style={tx(12, C.text3, '400', { marginBottom: 10 })}>
            借方余额填左侧，贷方余额填右侧；借贷合计必须相等。
          </Text>

          {openingGroups.map((g) => (
            <View key={g.category} style={{ marginBottom: 10 }}>
              <Text style={tx(15, C.text, '700', { marginTop: 8, marginBottom: 4 })}>{g.name}</Text>
              {g.list.map((a) => (
                <View
                  key={a.id}
                  style={{ flexDirection: 'row', alignItems: 'center', gap: 8, paddingVertical: 4 }}
                >
                  <Text numberOfLines={1} style={tx(12.5, C.text2, '400', { flex: 1 })}>
                    {a.code} {a.name}
                  </Text>
                  <Input
                    value={a.debit === '' ? '' : String(a.debit)}
                    onChangeText={(v) => updateOpening(a.id, 'debit', v)}
                    placeholder="借方"
                    keyboardType="decimal-pad"
                    style={styles.moneyInput}
                  />
                  <Input
                    value={a.credit === '' ? '' : String(a.credit)}
                    onChangeText={(v) => updateOpening(a.id, 'credit', v)}
                    placeholder="贷方"
                    keyboardType="decimal-pad"
                    style={styles.moneyInput}
                  />
                </View>
              ))}
            </View>
          ))}

          <View
            style={{
              flexDirection: 'row',
              justifyContent: 'space-between',
              paddingVertical: 8,
              borderTopWidth: 1,
              borderTopColor: C.border,
              borderStyle: 'dashed',
            }}
          >
            <Text style={tx(12.5, C.text2)}>借方合计 {fmtMoney(openingTotals.debit)}</Text>
            <Text style={tx(12.5, C.text2)}>贷方合计 {fmtMoney(openingTotals.credit)}</Text>
            <Text
              style={tx(
                12.5,
                Math.abs(openingTotals.diff) < 0.005 ? C.success : C.danger,
                '400'
              )}
            >
              {Math.abs(openingTotals.diff) < 0.005
                ? '借贷平衡'
                : '差额 ' + fmtMoney(openingTotals.diff)}
            </Text>
          </View>

          {openingMsg ? (
            <Text
              style={tx(12, openingMsg.includes('已保存') ? C.success : C.danger, '400', {
                marginVertical: 6,
              })}
            >
              {openingMsg}
            </Text>
          ) : null}

          <Btn onPress={saveOpening} disabled={openingSaving} style={{ marginTop: 6 }}>
            {openingSaving ? '保存中…' : '保存期初余额'}
          </Btn>
        </Card>
      ) : null}

      {showForm ? (
        <Card style={{ padding: 14, marginBottom: 14 }}>
          <View style={{ marginBottom: 14 }}>
            <Text style={tx(12, C.text2, '400', { marginBottom: 6 })}>科目编码</Text>
            <Input
              value={form.code}
              onChangeText={(v) => setForm({ ...form, code: v })}
              placeholder="如 1003"
            />
          </View>
          <View style={{ marginBottom: 14 }}>
            <Text style={tx(12, C.text2, '400', { marginBottom: 6 })}>科目名称</Text>
            <Input
              value={form.name}
              onChangeText={(v) => setForm({ ...form, name: v })}
              placeholder="如 其他货币资金"
            />
          </View>
          <View style={{ flexDirection: 'row', gap: 10 }}>
            <View style={{ flex: 1, marginBottom: 14 }}>
              <Text style={tx(12, C.text2, '400', { marginBottom: 6 })}>类别</Text>
              <Select
                value={form.category}
                options={CAT_OPTIONS}
                onChange={(v) => setForm({ ...form, category: v })}
              />
            </View>
            <View style={{ flex: 1, marginBottom: 14 }}>
              <Text style={tx(12, C.text2, '400', { marginBottom: 6 })}>余额方向</Text>
              <Select
                value={form.direction}
                options={DIR_OPTIONS}
                onChange={(v) => setForm({ ...form, direction: v })}
              />
            </View>
          </View>
          {msg ? <Text style={tx(12, C.danger, '400', { marginVertical: 8 })}>{msg}</Text> : null}
          <Btn onPress={submit} disabled={submitting} style={{ marginTop: 10 }}>
            {submitting ? '保存中…' : '保存科目'}
          </Btn>
        </Card>
      ) : null}

      {loading && !accounts.length ? <Loading /> : null}

      {groups.map((g) => (
        <View key={g.category}>
          <SectionTitle right={<Text style={tx(12, C.cyan, '600')}>{g.list.length} 个</Text>}>
            {g.name}
          </SectionTitle>
          <Card style={{ paddingVertical: 6, paddingHorizontal: 14 }}>
            {g.list.map((a) => (
              <View key={a.id} style={styles.row}>
                <View
                  style={{
                    flexDirection: 'row',
                    alignItems: 'center',
                    flex: 1,
                    paddingRight: 10,
                    flexWrap: 'wrap',
                  }}
                >
                  <Text style={tx(13, C.text2)}>
                    {a.code} {a.name}
                  </Text>
                  {a.is_system ? (
                    <Tag tone="mute" style={{ marginLeft: 6 }}>
                      系统
                    </Tag>
                  ) : null}
                </View>
                <Text style={tx(13, C.text, '400', { fontFamily: C.fontNum })}>
                  {a.direction === 'debit' ? '借' : '贷'}
                </Text>
              </View>
            ))}
          </Card>
        </View>
      ))}
    </ScreenScroll>
  )
}

const styles = {
  row: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingVertical: 6,
  },
  moneyInput: {
    width: 96,
    paddingVertical: 5,
    paddingHorizontal: 7,
    borderRadius: 7,
    backgroundColor: C.surface2,
    fontSize: 12.5,
  },
}
