import React, { useEffect, useState } from 'react'
import { Text, View } from 'react-native'
import { api } from '../api'
import { useApp } from '../store/AppContext'
import {
  Btn,
  Card,
  Empty,
  Loading,
  ScreenScroll,
  Select,
  SubHeader,
  tx,
} from '../components/ui'
import { C } from '../theme'
import { timeText } from '../utils'

const ACTION_OPTIONS = [
  { value: '', label: '全部动作' },
  { value: 'create', label: '新增' },
  { value: 'confirm', label: '确认' },
  { value: 'review', label: '审核' },
  { value: 'unreview', label: '反审核' },
  { value: 'reverse', label: '红字冲销' },
  { value: 'delete', label: '删除' },
  { value: 'update', label: '修改' },
  { value: 'attach', label: '上传/关联' },
  { value: 'detach', label: '解除关联' },
  { value: 'evidence_exception', label: '登记暂缺依据' },
  { value: 'evidence_clear', label: '撤销暂缺依据' },
  { value: 'archive', label: '档案归档' },
]

const TARGET_OPTIONS = [
  { value: '', label: '全部对象' },
  { value: 'voucher', label: '凭证' },
  { value: 'document', label: '单据' },
  { value: 'bank', label: '银行流水' },
  { value: 'archive', label: '凭证档案' },
  { value: 'tenant', label: '企业档案' },
  { value: 'user', label: '操作员' },
]

export default function AuditLogScreen() {
  const { tenantId } = useApp()
  const [logs, setLogs] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [action, setAction] = useState('')
  const [targetType, setTargetType] = useState('')
  const [verifyResult, setVerifyResult] = useState(null)
  const [verifying, setVerifying] = useState(false)
  const [rebuilding, setRebuilding] = useState(false)

  async function load() {
    setLoading(true)
    setError('')
    try {
      const r = await api.listAuditLogs(tenantId, { action, target_type: targetType })
      setLogs(r || [])
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (!tenantId) return
    let alive = true
    setLoading(true)
    setError('')
    api
      .listAuditLogs(tenantId, { action, target_type: targetType })
      .then((r) => alive && setLogs(r || []))
      .catch((e) => alive && setError(e.message))
      .finally(() => alive && setLoading(false))
    return () => {
      alive = false
    }
  }, [tenantId, action, targetType])

  async function verifyArchives() {
    setVerifying(true)
    setError('')
    try {
      const r = await api.verifyArchives(tenantId)
      setVerifyResult(r)
    } catch (e) {
      setError(e.message)
    } finally {
      setVerifying(false)
    }
  }

  async function rebuildArchives() {
    setRebuilding(true)
    setError('')
    try {
      const r = await api.rebuildArchives(tenantId)
      setVerifyResult(null)
      await load()
      setError(`已补充 ${r.created} 份凭证档案，当前共 ${r.total} 份`)
    } catch (e) {
      setError(e.message)
    } finally {
      setRebuilding(false)
    }
  }

  return (
    <ScreenScroll>
      <SubHeader title="操作日志" />

      <Card style={{ paddingVertical: 12, paddingHorizontal: 14, marginBottom: 10 }}>
        <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
          <View style={{ flex: 1, minWidth: 0 }}>
            <Text style={tx(14, C.text, '600')}>凭证档案完整性</Text>
            <Text style={tx(12, C.text3, '400', { marginTop: 3 })}>校验已入账凭证是否被改动</Text>
          </View>
          <View style={{ flexDirection: 'row', gap: 6 }}>
            <Btn size="sm" variant="soft" onPress={verifyArchives} disabled={verifying}>
              {verifying ? '校验中…' : '校验'}
            </Btn>
            <Btn size="sm" variant="ghost" onPress={rebuildArchives} disabled={rebuilding}>
              {rebuilding ? '补充中…' : '补充档案'}
            </Btn>
          </View>
        </View>
        {verifyResult ? (
          <View style={{ marginTop: 8 }}>
            <Text
              style={tx(
                12,
                verifyResult.broken_count ? C.danger : C.success,
                '400'
              )}
            >
              共 {verifyResult.total} 份，
              {verifyResult.broken_count
                ? `${verifyResult.broken_count} 份异常`
                : '全部完整'}
            </Text>
            {(verifyResult.broken || []).map((b) => (
              <Text key={b.seq} style={tx(12, C.danger, '400', { marginTop: 4 })}>
                {b.voucher_no}：{(b.issues || []).join('；')}
              </Text>
            ))}
          </View>
        ) : null}
      </Card>

      <Card
        style={{
          paddingVertical: 10,
          paddingHorizontal: 14,
          marginBottom: 10,
          flexDirection: 'row',
          gap: 8,
        }}
      >
        <Select value={action} options={ACTION_OPTIONS} onChange={setAction} style={{ flex: 1 }} />
        <Select
          value={targetType}
          options={TARGET_OPTIONS}
          onChange={setTargetType}
          style={{ flex: 1 }}
        />
      </Card>

      {error ? (
        <Card style={{ paddingVertical: 12, paddingHorizontal: 14, marginBottom: 8 }}>
          <Text style={tx(12, C.warning)}>{error}</Text>
        </Card>
      ) : null}

      {loading ? (
        <Loading />
      ) : logs.length ? (
        logs.map((l) => (
          <Card
            key={l.id}
            style={{ paddingVertical: 12, paddingHorizontal: 14, marginBottom: 8 }}
          >
            <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}>
              <Text style={tx(14, C.text, '600')}>
                {l.action}
                {l.target_type}
              </Text>
              <Text style={tx(11, C.text3)}>{timeText(l.created_at)}</Text>
            </View>
            <Text style={tx(12, C.text2, '400', { marginTop: 4 })}>{l.detail || '—'}</Text>
          </Card>
        ))
      ) : (
        <Empty>暂无操作记录</Empty>
      )}
    </ScreenScroll>
  )
}
