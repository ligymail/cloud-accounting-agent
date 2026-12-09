import React, { useEffect, useState } from 'react'
import { Text } from 'react-native'
import { api } from '../api'
import { useApp } from '../store/AppContext'
import { Btn, Card, Field, Input, ScreenScroll, Select, SubHeader, tx } from '../components/ui'
import { C } from '../theme'

const TAX_OPTIONS = [
  { value: 'small', label: '小规模纳税人' },
  { value: 'general', label: '一般纳税人' },
]

const STANDARD_OPTIONS = [
  { value: 'small_business', label: '小企业会计准则' },
  { value: 'enterprise', label: '企业会计准则' },
]

export default function CompanyProfileScreen() {
  const { tenantId } = useApp()
  const [form, setForm] = useState({
    name: '',
    unified_credit_code: '',
    industry: '',
    tax_type: 'small',
    accounting_standard: 'small_business',
  })
  const [msg, setMsg] = useState('')
  const [saving, setSaving] = useState(false)

  async function load() {
    try {
      const t = await api.getTenant(tenantId)
      setForm({
        name: t.name || '',
        unified_credit_code: t.unified_credit_code || '',
        industry: t.industry || '',
        tax_type: t.tax_type || 'small',
        accounting_standard: t.accounting_standard || 'small_business',
      })
    } catch (e) {
      setMsg(e.message)
    }
  }

  useEffect(() => {
    load()
  }, [tenantId])

  async function save() {
    setMsg('')
    if (!form.name) {
      setMsg('企业名称不能为空')
      return
    }
    setSaving(true)
    try {
      await api.updateTenant(tenantId, {
        name: form.name,
        unified_credit_code: form.unified_credit_code || null,
        industry: form.industry || null,
        tax_type: form.tax_type,
        accounting_standard: form.accounting_standard,
      })
      setMsg('企业档案已保存')
      await load()
    } catch (e) {
      setMsg(e.message)
    } finally {
      setSaving(false)
    }
  }

  return (
    <ScreenScroll>
      <SubHeader title="企业档案" />

      <Card style={{ padding: 14 }}>
        <Field label="企业名称">
          <Input
            value={form.name}
            onChangeText={(v) => setForm({ ...form, name: v })}
            placeholder="企业全称"
          />
        </Field>
        <Field label="统一社会信用代码">
          <Input
            value={form.unified_credit_code}
            onChangeText={(v) => setForm({ ...form, unified_credit_code: v })}
            placeholder="18 位税号"
            maxLength={18}
          />
        </Field>
        <Field label="所属行业">
          <Input
            value={form.industry}
            onChangeText={(v) => setForm({ ...form, industry: v })}
            placeholder="如 信息技术"
          />
        </Field>
        <Field label="纳税人类型">
          <Select
            value={form.tax_type}
            options={TAX_OPTIONS}
            onChange={(v) => setForm({ ...form, tax_type: v })}
            placeholder="选择纳税人类型"
          />
        </Field>
        <Field label="会计准则" style={{ marginBottom: 0 }}>
          <Select
            value={form.accounting_standard}
            options={STANDARD_OPTIONS}
            onChange={(v) => setForm({ ...form, accounting_standard: v })}
            placeholder="选择会计准则"
          />
        </Field>
        {msg ? <Text style={tx(13, C.cyan, '400', { marginVertical: 8 })}>{msg}</Text> : null}
        <Btn onPress={save} disabled={saving} style={{ marginTop: 14 }}>
          {saving ? '保存中…' : '保存企业档案'}
        </Btn>
      </Card>
    </ScreenScroll>
  )
}
