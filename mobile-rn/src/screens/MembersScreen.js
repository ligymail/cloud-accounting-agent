import React, { useEffect, useState } from 'react'
import { Text, View } from 'react-native'
import { api } from '../api'
import { useApp } from '../store/AppContext'
import {
  Btn,
  Card,
  Empty,
  Input,
  ScreenScroll,
  Select,
  SubHeader,
  Tag,
  tx,
} from '../components/ui'
import { C } from '../theme'

const ROLE_OPTIONS = [
  { value: 'accountant', label: '会计' },
  { value: 'employee', label: '员工' },
]

export default function MembersScreen() {
  const { tenantId } = useApp()
  const [users, setUsers] = useState([])
  const [showForm, setShowForm] = useState(false)
  const [msg, setMsg] = useState('')
  const [saving, setSaving] = useState(false)
  const [form, setForm] = useState({ name: '', phone: '', password: '', role: 'accountant' })

  async function load() {
    try {
      const list = await api.listUsers(tenantId)
      setUsers(list || [])
    } catch (e) {
      setMsg(e.message)
    }
  }

  useEffect(() => {
    let alive = true
    api
      .listUsers(tenantId)
      .then((list) => alive && setUsers(list || []))
      .catch(() => {})
    return () => {
      alive = false
    }
  }, [tenantId])

  async function submit() {
    setMsg('')
    if (!form.name || !form.phone || form.password.length < 6) {
      setMsg('请填写姓名、手机号，密码至少 6 位')
      return
    }
    setSaving(true)
    try {
      await api.createUser(tenantId, { ...form })
      setForm({ name: '', phone: '', password: '', role: 'accountant' })
      setShowForm(false)
      await load()
    } catch (e) {
      setMsg(e.message)
    } finally {
      setSaving(false)
    }
  }

  async function changeRole(u, role) {
    setMsg('')
    try {
      await api.updateUser(tenantId, u.id, { role })
      await load()
    } catch (e) {
      setMsg(e.message)
      await load()
    }
  }

  return (
    <ScreenScroll>
      <SubHeader
        title="操作员与权限"
        right={
          <Tag tone="info" onPress={() => setShowForm(!showForm)}>
            ＋ 新增操作员
          </Tag>
        }
      />

      <Card style={{ paddingVertical: 10, paddingHorizontal: 14, marginBottom: 12 }}>
        <Text style={tx(12, C.text3, '400', { lineHeight: 19.2 })}>
          管理员：全部权限；会计：记账、审核、结账、附件；员工：仅查看。
        </Text>
      </Card>

      {showForm ? (
        <Card style={{ padding: 14, marginBottom: 12 }}>
          <View style={{ marginBottom: 14 }}>
            <Text style={tx(12, C.text2, '400', { marginBottom: 6 })}>姓名</Text>
            <Input
              value={form.name}
              onChangeText={(v) => setForm({ ...form, name: v })}
              placeholder="操作员姓名"
            />
          </View>
          <View style={{ marginBottom: 14 }}>
            <Text style={tx(12, C.text2, '400', { marginBottom: 6 })}>手机号（登录账号）</Text>
            <Input
              value={form.phone}
              onChangeText={(v) => setForm({ ...form, phone: v })}
              maxLength={11}
              placeholder="手机号"
            />
          </View>
          <View style={{ marginBottom: 14 }}>
            <Text style={tx(12, C.text2, '400', { marginBottom: 6 })}>初始密码</Text>
            <Input
              value={form.password}
              onChangeText={(v) => setForm({ ...form, password: v })}
              secureTextEntry
              placeholder="至少 6 位"
            />
          </View>
          <View style={{ marginBottom: 14 }}>
            <Text style={tx(12, C.text2, '400', { marginBottom: 6 })}>角色</Text>
            <Select
              value={form.role}
              options={ROLE_OPTIONS}
              onChange={(v) => setForm({ ...form, role: v })}
            />
          </View>
          {msg ? <Text style={tx(12, C.danger, '400', { marginVertical: 8 })}>{msg}</Text> : null}
          <Btn onPress={submit} disabled={saving}>
            {saving ? '保存中…' : '保存操作员'}
          </Btn>
        </Card>
      ) : null}

      {msg && !showForm ? (
        <Card style={{ paddingVertical: 10, paddingHorizontal: 14, marginBottom: 12 }}>
          <Text style={tx(13, C.danger)}>{msg}</Text>
        </Card>
      ) : null}

      {users.length ? (
        users.map((u) => (
          <Card
            key={u.id}
            style={{
              paddingVertical: 12,
              paddingHorizontal: 14,
              marginBottom: 8,
              flexDirection: 'row',
              alignItems: 'center',
              justifyContent: 'space-between',
            }}
          >
            <View style={{ flex: 1, minWidth: 0, paddingRight: 10 }}>
              <Text style={tx(14, C.text, '600')}>{u.name}</Text>
              <Text style={tx(12, C.text3, '400', { marginTop: 2 })}>{u.phone || '—'}</Text>
            </View>
            {u.role === 'owner' ? (
              <Tag tone="high">{u.role_label}</Tag>
            ) : (
              <Select
                value={u.role}
                options={ROLE_OPTIONS}
                onChange={(role) => changeRole(u, role)}
                style={{ width: 96 }}
              />
            )}
          </Card>
        ))
      ) : (
        <Empty>暂无操作员</Empty>
      )}
    </ScreenScroll>
  )
}
