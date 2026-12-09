import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from 'react'
import { View, ActivityIndicator } from 'react-native'
import { C } from '../theme'
import { currentPeriod } from '../utils'
import { getItem, initStorage, removeItem, setItem } from '../storage'
import { DialogHost } from '../components/Dialog'

const AppContext = createContext(null)

export function useApp() {
  const ctx = useContext(AppContext)
  if (!ctx) throw new Error('useApp must be used inside AppProvider')
  return ctx
}

export function AppProvider({ children }) {
  const [ready, setReady] = useState(false)
  const [authed, setAuthed] = useState(false)
  const [tenantId, setTenantId] = useState('')
  const [userName, setUserName] = useState('管理员')
  const [userPhone, setUserPhone] = useState('')
  const [userRole, setUserRole] = useState('owner')
  const [period, setPeriodState] = useState(currentPeriod())
  const [uiMode, setUiModeState] = useState('boss')
  const [tab, setTab] = useState('home')
  const [sub, setSub] = useState(null)
  const [dataVersion, setDataVersion] = useState(0)
  const [dialogState, setDialogState] = useState(null)
  const resolverRef = useRef(null)

  useEffect(() => {
    ;(async () => {
      await initStorage()
      const token = getItem('token')
      const tid = getItem('tenant_id') || ''
      setTenantId(tid)
      setUserName(getItem('user_name') || '管理员')
      setUserPhone(getItem('user_phone') || '')
      setUserRole(getItem('user_role') || 'owner')
      setUiModeState(getItem('ui_mode') || 'boss')
      setPeriodState(getItem(`period_${tid}`) || currentPeriod())
      setAuthed(!!token || !!tid)
      setReady(true)
    })()
  }, [])

  const openDialog = useCallback((state) => {
    return new Promise((resolve) => {
      resolverRef.current = resolve
      setDialogState(state)
    })
  }, [])

  const closeDialog = useCallback((result) => {
    setDialogState(null)
    const r = resolverRef.current
    resolverRef.current = null
    if (r) r(result)
  }, [])

  const dialog = useMemo(
    () => ({
      alert: (title, message, confirmText = '知道了') =>
        openDialog({ kind: 'alert', title, message, confirmText }),
      confirm: (title, message, opts = {}) =>
        openDialog({ kind: 'confirm', title, message, ...opts }),
      prompt: (title, defaultValue = '', opts = {}) =>
        openDialog({ kind: 'prompt', title, defaultValue, ...opts }),
    }),
    [openDialog]
  )

  const finishLogin = useCallback(async (r, phoneFallback = '') => {
    const role = r.role || 'owner'
    await setItem('token', r.token)
    await setItem('tenant_id', r.tenant_id)
    await setItem('user_name', r.name || '')
    await setItem('user_phone', r.phone || phoneFallback)
    await setItem('user_role', role)
    const mode = role === 'accountant' ? 'pro' : 'boss'
    await setItem('ui_mode', mode)
    setTenantId(r.tenant_id)
    setUserName(r.name || '管理员')
    setUserPhone(r.phone || phoneFallback)
    setUserRole(role)
    setUiModeState(mode)
    setPeriodState(getItem(`period_${r.tenant_id}`) || currentPeriod())
    setAuthed(true)
    setTab('home')
    setSub(null)
  }, [])

  const logout = useCallback(async () => {
    await removeItem('token')
    await removeItem('tenant_id')
    await removeItem('user_name')
    await removeItem('user_phone')
    await removeItem('user_role')
    await removeItem('ui_mode')
    setTenantId('')
    setUserName('管理员')
    setUserPhone('')
    setUserRole('owner')
    setAuthed(false)
    setTab('home')
    setSub(null)
    setUiModeState('boss')
  }, [])

  const setPeriod = useCallback(
    (p) => {
      if (!p) return
      setPeriodState(p)
      setItem(`period_${tenantId}`, p)
    },
    [tenantId]
  )

  const setUiMode = useCallback((mode) => {
    const m = mode === 'pro' ? 'pro' : 'boss'
    setUiModeState(m)
    setItem('ui_mode', m)
  }, [])

  const openSub = useCallback((key, payload = null) => setSub({ key, payload }), [])
  const closeSub = useCallback(() => setSub(null), [])
  const bumpData = useCallback(() => setDataVersion((v) => v + 1), [])
  const goTab = useCallback((key) => {
    setTab(key)
    setSub(null)
  }, [])

  const value = useMemo(
    () => ({
      authed,
      tenantId,
      userName,
      userPhone,
      userRole,
      period,
      uiMode,
      tab,
      sub,
      dataVersion,
      dialog,
      finishLogin,
      logout,
      setPeriod,
      setUiMode,
      openSub,
      closeSub,
      goTab,
      setTab,
      bumpData,
    }),
    [
      authed,
      tenantId,
      userName,
      userPhone,
      userRole,
      period,
      uiMode,
      tab,
      sub,
      dataVersion,
      dialog,
      finishLogin,
      logout,
      setPeriod,
      setUiMode,
      openSub,
      closeSub,
      goTab,
      bumpData,
    ]
  )

  if (!ready) {
    return (
      <View style={{ flex: 1, backgroundColor: C.bg, alignItems: 'center', justifyContent: 'center' }}>
        <ActivityIndicator color={C.cyan} />
      </View>
    )
  }

  return (
    <AppContext.Provider value={value}>
      {children}
      <DialogHost state={dialogState} onClose={closeDialog} />
    </AppContext.Provider>
  )
}
