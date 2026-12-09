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
  SubHeader,
  tx,
} from '../components/ui'
import { PeriodPicker } from '../components/PeriodPicker'
import { C } from '../theme'
import { fmt } from '../utils'

const EMPTY_FORM = {
  name: '',
  position: '',
  salary_base: '',
  social_personal: '',
  social_company: '',
  special_monthly: '',
  cume_taxable: '',
  cume_tax_paid: '',
}

export default function PayrollScreen() {
  const { tenantId, period, dialog } = useApp()
  const [employees, setEmployees] = useState([])
  const [rows, setRows] = useState([])
  const [loading, setLoading] = useState(false)
  const [showForm, setShowForm] = useState(false)
  const [form, setForm] = useState(EMPTY_FORM)
  const [msg, setMsg] = useState('')
  const [runMsg, setRunMsg] = useState('')
  const [running, setRunning] = useState(false)
  const [submitting, setSubmitting] = useState(false)

  const totalGross = rows.reduce((s, r) => s + r.gross, 0)
  const totalTax = rows.reduce((s, r) => s + r.tax, 0)
  const totalNet = rows.reduce((s, r) => s + r.net, 0)

  async function compute(list) {
    const out = []
    for (const e of list) {
      if (!e.salary_base) continue
      const r = await api.calcPayroll(tenantId, {
        gross_salary: e.salary_base,
        social_personal: e.social_personal || 0,
        provident_personal: 0,
        special_deduct: e.special_monthly || 0,
        prior_cumulative_taxable: e.cume_taxable || 0,
        prior_tax_paid: e.cume_tax_paid || 0,
      })
      out.push({ ...e, gross: r.gross_salary, tax: r.tax, net: r.net_salary })
    }
    setRows(out)
  }

  async function load() {
    setLoading(true)
    try {
      const list = await api.listEmployees(tenantId)
      setEmployees(list)
      await compute(list)
    } catch (e) {
      setRunMsg(e.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tenantId])

  async function submit() {
    setMsg('')
    if (!form.name) {
      setMsg('请填写员工姓名')
      return
    }
    setSubmitting(true)
    try {
      await api.createEmployee(tenantId, {
        tenant_id: tenantId,
        name: form.name,
        position: form.position,
        salary_base: String(Number(form.salary_base || 0).toFixed(2)),
        social_personal: String(Number(form.social_personal || 0).toFixed(2)),
        social_company: String(Number(form.social_company || 0).toFixed(2)),
        special_monthly: String(Number(form.special_monthly || 0).toFixed(2)),
        cume_taxable: String(Number(form.cume_taxable || 0).toFixed(2)),
        cume_tax_paid: String(Number(form.cume_tax_paid || 0).toFixed(2)),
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

  async function run() {
    setRunMsg('')
    setRunning(true)
    try {
      const res = await api.runPayroll(tenantId, period)
      setRunMsg(`已生成工资凭证：${(res.vouchers || []).join('、')}，实发 ${fmt(res.totals.net)}`)
      await load()
    } catch (e) {
      setRunMsg(e.message)
    } finally {
      setRunning(false)
    }
  }

  function exportPayroll() {
    if (!rows.length) return
    const lines = [
      ['姓名', '职位', '应发工资', '个税', '实发工资'],
      ...rows.map((r) => [
        r.name,
        r.position || '',
        Number(r.gross).toFixed(2),
        Number(r.tax).toFixed(2),
        Number(r.net).toFixed(2),
      ]),
    ]
    const csv = lines
      .map((cols) => cols.map((v) => `"${String(v).replace(/"/g, '""')}"`).join(','))
      .join('\n')
    dialog.alert(`工资表-${period}.csv`, csv)
  }

  return (
    <ScreenScroll>
      <SubHeader title="工资薪金" right={<PeriodPicker />} />

      <Card style={{ padding: 18, marginBottom: 12 }}>
        <Text style={tx(12, C.text3)}>本月实发合计</Text>
        <Text
          style={tx(32, C.cyan, '800', {
            fontFamily: C.fontNum,
            letterSpacing: -1,
            marginTop: 7,
          })}
          numberOfLines={1}
          adjustsFontSizeToFit
        >
          {fmt(totalNet)}
        </Text>
        <Text style={tx(12, C.cyan, '400', { marginTop: 6 })}>
          {employees.length} 名员工 · 累计预扣法算个税
        </Text>
      </Card>

      <Card style={{ paddingVertical: 8, paddingHorizontal: 14, marginBottom: 12 }}>
        <RowKV k="应发工资" v={fmt(totalGross)} />
        <RowKV k="个人所得税" v={`− ${fmt(totalTax)}`} />
        <View
          style={{
            borderTopWidth: 1,
            borderTopColor: C.border,
            marginTop: 6,
            paddingTop: 10,
            flexDirection: 'row',
            justifyContent: 'space-between',
          }}
        >
          <Text style={tx(14, C.text, '700')}>实发合计</Text>
          <Text style={tx(14, C.cyan, '700', { fontFamily: C.fontNum })}>{fmt(totalNet)}</Text>
        </View>
      </Card>

      <SectionTitle>员工明细</SectionTitle>
      {loading ? (
        <Loading label="计算中…" />
      ) : rows.length ? (
        rows.map((e) => (
          <Card
            key={e.id}
            style={{
              flexDirection: 'row',
              alignItems: 'center',
              gap: 11,
              paddingVertical: 11,
              paddingHorizontal: 13,
              marginBottom: 8,
              borderRadius: 14,
            }}
          >
            <View
              style={{
                width: 34,
                height: 34,
                borderRadius: 10,
                backgroundColor: C.surface2,
                alignItems: 'center',
                justifyContent: 'center',
              }}
            >
              <Text style={tx(13, C.text2, '700')}>{(e.name || '').slice(0, 1)}</Text>
            </View>
            <View style={{ flex: 1, minWidth: 0 }}>
              <View style={{ flexDirection: 'row', alignItems: 'baseline' }}>
                <Text style={tx(13.5, C.text, '600')}>{e.name}</Text>
                {e.position ? (
                  <Text style={tx(11, C.text3, '400', { marginLeft: 6 })}>· {e.position}</Text>
                ) : null}
              </View>
              <Text style={tx(11, C.text3, '400', { marginTop: 2 })}>个税 {fmt(e.tax)}</Text>
            </View>
            <Text style={tx(14, C.text, '700', { fontFamily: C.fontNum })}>{fmt(e.net)}</Text>
          </Card>
        ))
      ) : (
        <Empty>暂无员工，点击右上角新增</Empty>
      )}

      {showForm ? (
        <Card style={{ padding: 14, marginTop: 14 }}>
          <Field label="姓名">
            <Input
              value={form.name}
              onChangeText={(v) => setForm((f) => ({ ...f, name: v }))}
              placeholder="员工姓名"
            />
          </Field>
          <Field label="职位">
            <Input
              value={form.position}
              onChangeText={(v) => setForm((f) => ({ ...f, position: v }))}
              placeholder="如 设计师"
            />
          </Field>
          <Field label="月薪">
            <Input
              value={form.salary_base}
              onChangeText={(v) => setForm((f) => ({ ...f, salary_base: v }))}
              keyboardType="decimal-pad"
              placeholder="如 20000"
            />
          </Field>
          <Field label="个人社保（月）">
            <Input
              value={form.social_personal}
              onChangeText={(v) => setForm((f) => ({ ...f, social_personal: v }))}
              keyboardType="decimal-pad"
              placeholder="如 2000"
            />
          </Field>
          <Field label="单位社保（月）">
            <Input
              value={form.social_company}
              onChangeText={(v) => setForm((f) => ({ ...f, social_company: v }))}
              keyboardType="decimal-pad"
              placeholder="如 4000"
            />
          </Field>
          <Field label="专项附加扣除（月）">
            <Input
              value={form.special_monthly}
              onChangeText={(v) => setForm((f) => ({ ...f, special_monthly: v }))}
              keyboardType="decimal-pad"
              placeholder="如 1500"
            />
          </Field>
          <Field label="年初至本月前累计应纳税所得额">
            <Input
              value={form.cume_taxable}
              onChangeText={(v) => setForm((f) => ({ ...f, cume_taxable: v }))}
              keyboardType="decimal-pad"
              placeholder="如 120000"
            />
          </Field>
          <Field label="年初至本月前累计已缴个税">
            <Input
              value={form.cume_tax_paid}
              onChangeText={(v) => setForm((f) => ({ ...f, cume_tax_paid: v }))}
              keyboardType="decimal-pad"
              placeholder="如 9480"
            />
          </Field>
          {msg ? (
            <Text style={tx(13, C.danger, '400', { marginTop: 8, marginBottom: 8 })}>{msg}</Text>
          ) : null}
          <Btn onPress={submit} disabled={submitting}>
            {submitting ? '保存中…' : '保存员工'}
          </Btn>
        </Card>
      ) : null}

      {runMsg ? (
        <Card style={{ paddingVertical: 10, paddingHorizontal: 14, marginTop: 10 }}>
          <Text style={tx(13, C.cyan)}>{runMsg}</Text>
        </Card>
      ) : null}

      <Btn onPress={run} disabled={running || !rows.length} style={{ marginTop: 16 }}>
        {running ? '生成中…' : '生成本月工资凭证'}
      </Btn>
      <Btn variant="ghost" onPress={() => setShowForm(!showForm)} style={{ marginTop: 16 }}>
        {showForm ? '取消新增' : '＋ 新增员工'}
      </Btn>
      <Btn onPress={exportPayroll} disabled={!rows.length} style={{ marginTop: 10 }}>
        导出个税工资表
      </Btn>
    </ScreenScroll>
  )
}
