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
  ScreenScroll,
  Seg,
  SubHeader,
  Tag,
  tx,
} from '../components/ui'
import { C } from '../theme'
import { fmt, todayStr } from '../utils'

const EMPTY_FORM = { invoice_no: '', amount: '', tax_amount: '', seller: '', issue_date: todayStr() }

export default function InvoiceScreen() {
  const { tenantId } = useApp()
  const [docs, setDocs] = useState([])
  const [duplicates, setDuplicates] = useState({ duplicate_count: 0, groups: [] })
  const [seg, setSeg] = useState('input')
  const [showForm, setShowForm] = useState(false)
  const [form, setForm] = useState(EMPTY_FORM)
  const [msg, setMsg] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [matchDoc, setMatchDoc] = useState('')
  const [candidates, setCandidates] = useState([])
  const [matchLoading, setMatchLoading] = useState(false)
  const [linking, setLinking] = useState('')

  const list = docs.filter((d) => d.type === 'invoice')
  const pending = list.filter((d) => d.verify_status === 'unverified').length
  const verified = list.filter((d) => d.verify_status === 'verified').length

  async function load() {
    try {
      const [items, dup] = await Promise.all([
        api.listDocuments(tenantId),
        api.duplicateDocuments(tenantId),
      ])
      setDocs(items)
      setDuplicates(dup)
    } catch (e) {
      setMsg(e.message)
    }
  }

  useEffect(() => {
    load()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tenantId])

  async function submit() {
    setMsg('')
    if (!form.invoice_no) {
      setMsg('请填写发票号码')
      return
    }
    setSubmitting(true)
    try {
      await api.createDocument({
        tenant_id: tenantId,
        type: 'invoice',
        invoice_no: form.invoice_no,
        amount: String(Number(form.amount || 0).toFixed(2)),
        tax_amount: String(Number(form.tax_amount || 0).toFixed(2)),
        seller: form.seller,
        issue_date: form.issue_date,
      })
      setForm(EMPTY_FORM)
      setShowForm(false)
      await load()
    } catch (e) {
      setMsg(e.message)
    } finally {
      setSubmitting(false)
    }
  }

  async function toggleMatch(d) {
    setMsg('')
    if (matchDoc === d.id) {
      setMatchDoc('')
      setCandidates([])
      return
    }
    setMatchDoc(d.id)
    setCandidates([])
    setMatchLoading(true)
    try {
      const res = await api.documentMatchCandidates(tenantId, d.id)
      setCandidates(res.candidates || [])
    } catch (e) {
      setMsg(e.message)
    } finally {
      setMatchLoading(false)
    }
  }

  async function link(d, c) {
    setMsg('')
    setLinking(c.voucher_id)
    try {
      await api.linkDocument(tenantId, d.id, c.voucher_id)
      setMsg(`已关联到凭证 ${c.voucher_no}`)
      setMatchDoc('')
      setCandidates([])
      await load()
    } catch (e) {
      setMsg(e.message)
    } finally {
      setLinking('')
    }
  }

  async function unlink(d) {
    setMsg('')
    try {
      await api.unlinkDocument(tenantId, d.id)
      setMsg('已解除依据关联')
      await load()
    } catch (e) {
      setMsg(e.message)
    }
  }

  return (
    <ScreenScroll>
      <SubHeader
        title="发票管理"
        right={
          <Tag tone="info" onPress={() => setShowForm(!showForm)}>＋ 登记发票</Tag>
        }
      />

      <Seg
        value={seg}
        onChange={setSeg}
        options={[
          { value: 'input', label: '进项' },
          { value: 'output', label: '销项' },
        ]}
      />

      <View style={{ flexDirection: 'row', gap: 10, marginBottom: 14 }}>
        <Stat n={pending} l="待勾选" color={C.warning} />
        <Stat n={verified} l="已勾选" />
        <Stat n={duplicates.duplicate_count} l="重复发票" color={C.danger} />
      </View>

      {duplicates.duplicate_count ? (
        <Card style={{ paddingVertical: 12, paddingHorizontal: 14, marginBottom: 12 }}>
          <Text style={tx(13, C.warning, '600')}>
            发现 {duplicates.duplicate_count} 组重复发票
          </Text>
          {(duplicates.groups || []).map((g) => (
            <View
              key={g.invoice_no}
              style={{
                flexDirection: 'row',
                justifyContent: 'space-between',
                alignItems: 'center',
                paddingVertical: 6,
                marginTop: 6,
              }}
            >
              <Text style={tx(12, C.text2)}>{g.invoice_no}</Text>
              <Text style={tx(12, C.danger, '400', { fontFamily: C.fontNum })}>{g.count} 张</Text>
            </View>
          ))}
          <Text style={tx(11, C.text3, '400', { marginTop: 6 })}>
            同一发票号被多次登记，请核对后作废重复单据。
          </Text>
        </Card>
      ) : null}

      {showForm ? (
        <Card style={{ padding: 14, marginBottom: 14 }}>
          <Field label="发票号码">
            <Input
              value={form.invoice_no}
              onChangeText={(v) => setForm((f) => ({ ...f, invoice_no: v }))}
              placeholder="数电票号码"
            />
          </Field>
          <View style={{ flexDirection: 'row', gap: 10 }}>
            <Field label="价税合计" style={{ flex: 1 }}>
              <Input
                value={form.amount}
                onChangeText={(v) => setForm((f) => ({ ...f, amount: v }))}
                keyboardType="decimal-pad"
              />
            </Field>
            <Field label="税额" style={{ flex: 1 }}>
              <Input
                value={form.tax_amount}
                onChangeText={(v) => setForm((f) => ({ ...f, tax_amount: v }))}
                keyboardType="decimal-pad"
              />
            </Field>
          </View>
          <Field label="销方">
            <Input
              value={form.seller}
              onChangeText={(v) => setForm((f) => ({ ...f, seller: v }))}
              placeholder="开票方名称"
            />
          </Field>
          <Field label="开票日期">
            <Input
              value={form.issue_date}
              onChangeText={(v) => setForm((f) => ({ ...f, issue_date: v }))}
              placeholder="YYYY-MM-DD"
            />
          </Field>
          {msg ? (
            <Text style={tx(13, C.danger, '400', { marginTop: 8, marginBottom: 8 })}>{msg}</Text>
          ) : null}
          <Btn onPress={submit} disabled={submitting}>
            {submitting ? '保存中…' : '保存发票'}
          </Btn>
        </Card>
      ) : null}

      {msg ? (
        <Card style={{ paddingVertical: 10, paddingHorizontal: 14, marginBottom: 12 }}>
          <Text style={tx(13, C.cyan)}>{msg}</Text>
        </Card>
      ) : null}

      {list.length ? (
        list.map((d) => (
          <Card key={d.id} style={{ paddingVertical: 13, paddingHorizontal: 14, marginBottom: 9 }}>
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
              <Tag tone="info">数电专票</Tag>
              <Text style={tx(13.5, C.text, '600', { flex: 1 })} numberOfLines={1}>
                {d.seller || '采购'}
              </Text>
              <Tag tone={d.verify_status === 'verified' ? 'high' : 'low'}>
                {d.verify_status === 'verified' ? '已勾选' : '待勾选'}
              </Tag>
            </View>

            <Text style={tx(11, C.text3, '400', { marginTop: 6, fontFamily: C.fontNum })}>
              {d.invoice_no} · 税额 {fmt(d.tax_amount)}
            </Text>

            <View
              style={{
                flexDirection: 'row',
                justifyContent: 'space-between',
                alignItems: 'center',
                marginTop: 9,
              }}
            >
              <Text style={tx(12, C.text2)}>{d.issue_date}</Text>
              <Text style={tx(14, C.text, '700', { fontFamily: C.fontNum })}>{fmt(d.amount)}</Text>
            </View>

            <View
              style={{
                flexDirection: 'row',
                justifyContent: 'space-between',
                alignItems: 'center',
                marginTop: 8,
              }}
            >
              <Text style={tx(11, C.text3, '400', { flex: 1, paddingRight: 8 })}>
                {d.voucher_no ? `已关联凭证 ${d.voucher_no}` : '未关联记账凭证'}
              </Text>
              <View style={{ flexDirection: 'row', gap: 8, alignItems: 'center' }}>
                {d.voucher_id ? <Tag onPress={() => unlink(d)}>解除关联</Tag> : null}
                <Tag tone="info" onPress={() => toggleMatch(d)}>
                  {matchDoc === d.id ? '收起' : '匹配凭证'}
                </Tag>
              </View>
            </View>

            {matchDoc === d.id ? (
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
                        onPress={() => link(d, c)}
                        disabled={linking === c.voucher_id || c.already_linked}
                      >
                        {c.already_linked ? '已关联' : linking === c.voucher_id ? '关联中…' : '关联'}
                      </Btn>
                    </View>
                  ))
                ) : (
                  <Text style={tx(12, C.text3)}>没有找到金额或对方单位匹配的凭证</Text>
                )}
              </Card>
            ) : null}
          </Card>
        ))
      ) : (
        <Empty>暂无发票记录</Empty>
      )}
    </ScreenScroll>
  )
}

function Stat({ n, l, color = C.text }) {
  return (
    <Card style={{ flex: 1, padding: 12, alignItems: 'center' }}>
      <Text style={tx(20, color, '800', { fontFamily: C.fontNum })}>{n}</Text>
      <Text style={tx(11, C.text3, '400', { marginTop: 2 })}>{l}</Text>
    </Card>
  )
}
