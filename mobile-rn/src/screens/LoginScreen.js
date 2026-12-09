import React, { useEffect, useRef, useState } from 'react'
import {
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native'
import { LinearGradient } from 'expo-linear-gradient'
import { api } from '../api'
import { C, GRAD, SHADOW } from '../theme'
import { tx } from '../components/ui'
import { useApp } from '../store/AppContext'

export default function LoginScreen() {
  const { finishLogin } = useApp()
  const [mode, setMode] = useState('login')
  const [form, setForm] = useState({
    company_name: '',
    name: '',
    phone: '',
    password: '',
    sms_code: '',
    new_password: '',
  })
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [loading, setLoading] = useState(false)
  const [sending, setSending] = useState(false)
  const [countdown, setCountdown] = useState(0)
  const [showPassword, setShowPassword] = useState(false)
  const timer = useRef(null)

  useEffect(() => () => clearInterval(timer.current), [])

  const set = (key, value) => setForm((f) => ({ ...f, [key]: value }))
  const phoneValid = /^1\d{10}$/.test(form.phone)

  const title = mode === 'register' ? '创建企业账套' : mode === 'reset' ? '找回密码' : '欢迎回来'
  const subtitle =
    mode === 'register'
      ? '填写企业信息，立即开始智能记账'
      : mode === 'reset'
      ? '验证手机号后设置新密码'
      : '登录后继续管理你的生意'

  function startCountdown() {
    setCountdown(60)
    clearInterval(timer.current)
    timer.current = setInterval(() => {
      setCountdown((v) => {
        if (v <= 1) {
          clearInterval(timer.current)
          return 0
        }
        return v - 1
      })
    }, 1000)
  }

  function switchMode(m) {
    setMode(m)
    setError('')
    setNotice('')
  }

  async function sendCode() {
    setError('')
    setNotice('')
    if (!phoneValid) {
      setError('请输入正确的 11 位手机号')
      return
    }
    setSending(true)
    try {
      const r = await api.sendSms({ phone: form.phone, scene: mode === 'register' ? 'register' : 'reset' })
      setNotice(r.mock_code ? `验证码已发送（联调模式验证码：${r.mock_code}）` : '验证码已发送，请注意查收')
      startCountdown()
    } catch (e) {
      setError(e.message)
    } finally {
      setSending(false)
    }
  }

  async function submit() {
    setError('')
    setNotice('')
    if (!phoneValid) {
      setError('请输入正确的 11 位手机号')
      return
    }
    if (mode === 'register') {
      if (!form.company_name.trim()) return setError('请输入企业名称')
      if (!form.name.trim()) return setError('请输入用户姓名')
    }
    if (mode !== 'login' && !form.sms_code.trim()) return setError('请输入短信验证码')
    const pwd = mode === 'reset' ? form.new_password : form.password
    if (!pwd || pwd.length < 6) return setError('密码至少 6 位')

    setLoading(true)
    try {
      if (mode === 'login') {
        const r = await api.login({ identifier: form.phone, password: form.password })
        await finishLogin(r, form.phone)
      } else if (mode === 'register') {
        const r = await api.register({
          company_name: form.company_name.trim(),
          name: form.name.trim(),
          phone: form.phone,
          sms_code: form.sms_code.trim(),
          password: form.password,
        })
        await finishLogin(r, form.phone)
      } else {
        await api.resetPassword({
          phone: form.phone,
          sms_code: form.sms_code.trim(),
          new_password: form.new_password,
        })
        setNotice('密码已重置，请使用新密码登录')
        setMode('login')
        set('password', '')
      }
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <ScrollView
        style={{ flex: 1 }}
        contentContainerStyle={styles.wrap}
        keyboardShouldPersistTaps="handled"
        showsVerticalScrollIndicator={false}
      >
        <View style={{ width: '100%', maxWidth: 430 }}>
          <View style={styles.brand}>
            <LinearGradient colors={GRAD} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={styles.logo}>
              <Text style={tx(21, '#fff', '800')}>云</Text>
            </LinearGradient>
            <View>
              <Text style={tx(19, C.text, '700', { letterSpacing: 0.5 })}>云账</Text>
              <Text style={tx(11.5, C.text3, '400', { marginTop: 2 })}>小企业的 AI 好会计</Text>
            </View>
          </View>

          <Text style={tx(24, C.text, '800', { lineHeight: 34, letterSpacing: 0.2 })}>
            老板不懂会计，也能把账记明白
          </Text>
          <Text style={tx(13, C.text2, '400', { lineHeight: 22, marginTop: 8 })}>
            说句话就能记账，算税、报税、账目体检都交给 AI。
          </Text>
          <View style={styles.heroTags}>
            <Text style={tx(11.5, C.text3)}>AI 记账</Text>
            <View style={styles.dot} />
            <Text style={tx(11.5, C.text3)}>自动算税</Text>
            <View style={styles.dot} />
            <Text style={tx(11.5, C.text3)}>账目体检</Text>
          </View>

          <View style={styles.card}>
            {mode !== 'reset' ? (
              <View style={styles.tabs}>
                {[
                  ['login', '登录'],
                  ['register', '注册企业'],
                ].map(([k, label]) => (
                  <Pressable key={k} onPress={() => switchMode(k)} style={{ flex: 1 }}>
                    <View style={[styles.tab, mode === k && styles.tabActive]}>
                      <Text style={tx(13, mode === k ? C.text : C.text3, '600')}>{label}</Text>
                    </View>
                  </Pressable>
                ))}
              </View>
            ) : null}

            <Text style={tx(17, C.text, '700')}>{title}</Text>
            <Text style={tx(12, C.text3, '400', { marginTop: 4, marginBottom: 14 })}>{subtitle}</Text>

            {mode === 'register' ? (
              <>
                <Field label="企业名称">
                  <Input value={form.company_name} onChangeText={(v) => set('company_name', v)} placeholder="如：杭州星辰科技有限公司" />
                </Field>
                <Field label="你的姓名">
                  <Input value={form.name} onChangeText={(v) => set('name', v)} placeholder="请输入姓名" />
                </Field>
              </>
            ) : null}

            <Field label="手机号">
              <View style={styles.inputWrap}>
                <Text style={tx(13, C.text3, '400', { paddingRight: 9, marginRight: 9, borderRightWidth: 1, borderRightColor: C.border })}>
                  +86
                </Text>
                <TextInput
                  value={form.phone}
                  onChangeText={(v) => set('phone', v.replace(/\D/g, ''))}
                  keyboardType="number-pad"
                  maxLength={11}
                  placeholder="请输入 11 位手机号"
                  placeholderTextColor={C.text3}
                  style={styles.plainInput}
                />
              </View>
            </Field>

            {mode !== 'login' ? (
              <Field label="短信验证码">
                <View style={{ flexDirection: 'row', gap: 8 }}>
                  <View style={[styles.inputWrap, { flex: 1 }]}>
                    <TextInput
                      value={form.sms_code}
                      onChangeText={(v) => set('sms_code', v.replace(/\D/g, ''))}
                      keyboardType="number-pad"
                      maxLength={6}
                      placeholder="请输入验证码"
                      placeholderTextColor={C.text3}
                      style={styles.plainInput}
                    />
                  </View>
                  <Pressable
                    onPress={sendCode}
                    disabled={sending || countdown > 0}
                    style={[styles.codeBtn, (sending || countdown > 0) && { opacity: 0.55 }]}
                  >
                    <Text style={tx(12, countdown > 0 ? C.text3 : C.cyan, '600')}>
                      {countdown > 0 ? `${countdown}s 后重发` : sending ? '发送中…' : '获取验证码'}
                    </Text>
                  </Pressable>
                </View>
              </Field>
            ) : null}

            {mode !== 'reset' ? (
              <Field label={mode === 'register' ? '设置密码' : '密码'}>
                <View style={styles.inputWrap}>
                  <TextInput
                    value={form.password}
                    onChangeText={(v) => set('password', v)}
                    secureTextEntry={!showPassword}
                    placeholder="至少 6 位"
                    placeholderTextColor={C.text3}
                    style={styles.plainInput}
                  />
                  <Pressable onPress={() => setShowPassword(!showPassword)} hitSlop={8}>
                    <Text style={tx(12, C.text3)}>{showPassword ? '隐藏' : '显示'}</Text>
                  </Pressable>
                </View>
              </Field>
            ) : (
              <Field label="新密码">
                <View style={styles.inputWrap}>
                  <TextInput
                    value={form.new_password}
                    onChangeText={(v) => set('new_password', v)}
                    secureTextEntry={!showPassword}
                    placeholder="至少 6 位"
                    placeholderTextColor={C.text3}
                    style={styles.plainInput}
                  />
                  <Pressable onPress={() => setShowPassword(!showPassword)} hitSlop={8}>
                    <Text style={tx(12, C.text3)}>{showPassword ? '隐藏' : '显示'}</Text>
                  </Pressable>
                </View>
              </Field>
            )}

            {error ? <Text style={tx(12.5, C.danger, '400', { marginBottom: 10 })}>{error}</Text> : null}
            {notice ? <Text style={tx(12.5, C.success, '400', { marginBottom: 10 })}>{notice}</Text> : null}

            <Pressable onPress={submit} disabled={loading} style={[styles.submit, loading && { opacity: 0.65 }]}>
              <LinearGradient colors={GRAD} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={[StyleSheet.absoluteFill, { borderRadius: 12 }]} />
              <Text style={tx(15, '#fff', '700', { letterSpacing: 0.5, zIndex: 1 })}>
                {loading ? '处理中…' : mode === 'login' ? '登录' : mode === 'register' ? '注册并创建企业' : '重置密码'}
              </Text>
            </Pressable>

            <View style={{ flexDirection: 'row', justifyContent: 'space-between', marginTop: 14 }}>
              {mode === 'login' ? (
                <Pressable onPress={() => switchMode('reset')}>
                  <Text style={tx(12, C.cyan)}>忘记密码</Text>
                </Pressable>
              ) : mode === 'reset' ? (
                <Pressable onPress={() => switchMode('login')}>
                  <Text style={tx(12, C.cyan)}>返回登录</Text>
                </Pressable>
              ) : (
                <Pressable onPress={() => switchMode('login')}>
                  <Text style={tx(12, C.cyan)}>已有账号，去登录</Text>
                </Pressable>
              )}
              {mode === 'login' ? (
                <Pressable onPress={() => switchMode('register')}>
                  <Text style={tx(12, C.cyan)}>注册企业</Text>
                </Pressable>
              ) : null}
            </View>
          </View>

          <Text style={tx(10.5, C.text3, '400', { textAlign: 'center', marginTop: 16, lineHeight: 17 })}>
            登录即表示同意《用户协议》和《隐私政策》
          </Text>
        </View>
      </ScrollView>
    </KeyboardAvoidingView>
  )
}

function Field({ label, children }) {
  return (
    <View style={{ marginBottom: 12 }}>
      <Text style={tx(12, C.text2, '400', { marginBottom: 6 })}>{label}</Text>
      {children}
    </View>
  )
}

function Input(props) {
  return (
    <TextInput
      placeholderTextColor={C.text3}
      {...props}
      style={{
        height: 44,
        backgroundColor: C.surface,
        borderColor: C.border,
        borderWidth: 1,
        borderRadius: 11,
        paddingHorizontal: 12,
        color: C.text,
        fontSize: 14,
        fontFamily: C.font,
      }}
    />
  )
}

const styles = StyleSheet.create({
  wrap: {
    flexGrow: 1,
    paddingHorizontal: 18,
    paddingTop: 30,
    paddingBottom: 28,
    alignItems: 'center',
  },
  brand: { flexDirection: 'row', alignItems: 'center', gap: 11, marginBottom: 22 },
  logo: { width: 46, height: 46, borderRadius: 14, alignItems: 'center', justifyContent: 'center', ...SHADOW },
  heroTags: { flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: 12 },
  dot: { width: 3, height: 3, borderRadius: 2, backgroundColor: C.text3, opacity: 0.6 },
  card: {
    backgroundColor: C.bgElev,
    borderWidth: 1,
    borderColor: 'rgba(160,185,235,0.18)',
    borderRadius: 18,
    padding: 16,
    marginTop: 30,
    ...SHADOW,
  },
  tabs: {
    flexDirection: 'row',
    gap: 4,
    backgroundColor: 'rgba(148,163,184,0.1)',
    borderRadius: 11,
    padding: 3,
    marginBottom: 16,
  },
  tab: { paddingVertical: 8, alignItems: 'center', borderRadius: 9 },
  tabActive: { backgroundColor: C.bgElev },
  inputWrap: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: C.surface,
    borderColor: C.border,
    borderWidth: 1,
    borderRadius: 11,
    paddingHorizontal: 12,
    height: 44,
  },
  plainInput: { flex: 1, color: C.text, fontSize: 14, fontFamily: C.font, paddingVertical: 0 },
  codeBtn: {
    borderWidth: 1,
    borderColor: C.border2,
    backgroundColor: C.surface2,
    borderRadius: 11,
    paddingHorizontal: 12,
    alignItems: 'center',
    justifyContent: 'center',
    minHeight: 44,
  },
  submit: {
    height: 46,
    borderRadius: 12,
    overflow: 'hidden',
    alignItems: 'center',
    justifyContent: 'center',
    marginTop: 4,
  },
})
