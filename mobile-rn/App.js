import React, { useEffect } from 'react'
import { AppState, Modal, Pressable, StyleSheet, Text, View } from 'react-native'
import { StatusBar } from 'expo-status-bar'
import { SafeAreaProvider, SafeAreaView, useSafeAreaInsets } from 'react-native-safe-area-context'
import { LinearGradient } from 'expo-linear-gradient'
import Svg, { Path } from 'react-native-svg'
import { AppProvider, useApp } from './src/store/AppContext'
import { C, GRAD } from './src/theme'
import { tx } from './src/components/ui'

import LoginScreen from './src/screens/LoginScreen'
import HomeScreen from './src/screens/HomeScreen'
import BookkeepingScreen from './src/screens/BookkeepingScreen'
import FlowScreen from './src/screens/FlowScreen'
import ReportScreen from './src/screens/ReportScreen'
import TaxScreen from './src/screens/TaxScreen'
import MineScreen from './src/screens/MineScreen'

import RiskScreen from './src/screens/RiskScreen'
import PayrollScreen from './src/screens/PayrollScreen'
import KnowledgeBaseScreen from './src/screens/KnowledgeBaseScreen'
import LedgerScreen from './src/screens/LedgerScreen'
import ReceivableScreen from './src/screens/ReceivableScreen'
import InvoiceScreen from './src/screens/InvoiceScreen'
import CloseMonthScreen from './src/screens/CloseMonthScreen'
import AnnualScreen from './src/screens/AnnualScreen'
import EmpExpenseScreen from './src/screens/EmpExpenseScreen'
import AccountsScreen from './src/screens/AccountsScreen'
import PeriodsScreen from './src/screens/PeriodsScreen'
import VoucherDetailScreen from './src/screens/VoucherDetailScreen'
import FixedAssetsScreen from './src/screens/FixedAssetsScreen'
import CompanyProfileScreen from './src/screens/CompanyProfileScreen'
import AccountBalanceScreen from './src/screens/AccountBalanceScreen'
import AuditLogScreen from './src/screens/AuditLogScreen'
import MembersScreen from './src/screens/MembersScreen'
import BankReconScreen from './src/screens/BankReconScreen'
import ReviewScreen from './src/screens/ReviewScreen'

const TABS = [
  { key: 'home', label: '首页', d: 'M3 11l9-8 9 8M5 10v10h14V10M9 20v-6h6v6' },
  { key: 'book', label: '记账', d: 'M21 12a8 8 0 01-8 8H5l-2 2V12a8 8 0 018-8z' },
  { key: 'flow', label: '流水', d: 'M4 6h16M4 12h16M4 18h10' },
  { key: 'report', label: '报表', d: 'M3 3v18h18M7 12h3v6H7zM12 8h3v10h-3zM17 5h3v13h-3z' },
  { key: 'tax', label: '税务', d: 'M12 3l7 3v5c0 5-3.5 8.5-7 10-3.5-1.5-7-5-7-10V6zM9 12l2 2 4-4' },
  { key: 'mine', label: '我的', d: 'M12 8a4 4 0 100-8 4 4 0 000 8zM4 21c0-4 4-6 8-6s8 2 8 6' },
]

const SUBPAGES = {
  risk: RiskScreen,
  payroll: PayrollScreen,
  kb: KnowledgeBaseScreen,
  ledger: LedgerScreen,
  receivable: ReceivableScreen,
  invoice: InvoiceScreen,
  close: CloseMonthScreen,
  annual: AnnualScreen,
  'emp-expense': EmpExpenseScreen,
  accounts: AccountsScreen,
  periods: PeriodsScreen,
  voucher: VoucherDetailScreen,
  assets: FixedAssetsScreen,
  company: CompanyProfileScreen,
  balances: AccountBalanceScreen,
  logs: AuditLogScreen,
  members: MembersScreen,
  bankrecon: BankReconScreen,
  review: ReviewScreen,
}

const PRO_SUBPAGES = ['accounts', 'balances', 'ledger', 'periods', 'close', 'annual']

function TabIcon({ d, active }) {
  return (
    <Svg width={22} height={22} viewBox="0 0 24 24">
      <Path
        d={d}
        stroke={active ? C.cyan : C.text3}
        strokeWidth={active ? 2.2 : 1.8}
        fill="none"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </Svg>
  )
}

function TabBar() {
  const { tab, setTab, uiMode } = useApp()
  const insets = useSafeAreaInsets()
  return (
    <View style={[styles.tabbar, { paddingBottom: Math.max(insets.bottom, 8) }]}>
      {TABS.map((t) => {
        const active = tab === t.key
        const label = t.key === 'book' && uiMode === 'boss' ? '记一笔' : t.label
        return (
          <Pressable key={t.key} onPress={() => setTab(t.key)} style={styles.tab}>
            <TabIcon d={t.d} active={active} />
            <Text style={[styles.tabLabel, active && { color: C.cyan }]}>{label}</Text>
          </Pressable>
        )
      })}
    </View>
  )
}

function SubpageModal() {
  const { sub, closeSub, uiMode, setUiMode } = useApp()
  const insets = useSafeAreaInsets()
  if (!sub) return null
  const Comp = SUBPAGES[sub.key]
  const blocked = uiMode === 'boss' && PRO_SUBPAGES.includes(sub.key)

  return (
    <Modal visible animationType="slide" onRequestClose={closeSub} statusBarTranslucent>
      <SafeAreaView style={styles.subpage} edges={['top', 'left', 'right']}>
        <View style={{ flex: 1, width: '100%', maxWidth: 480, alignSelf: 'center' }}>
          {blocked ? (
            <>
              <View style={styles.navbar}>
                <Text style={tx(17, C.text, '700')}>专业功能</Text>
                <View style={{ flex: 1 }} />
                <Pressable onPress={closeSub} style={styles.smallBtn}>
                  <Text style={tx(13, C.cyan, '600')}>关闭</Text>
                </Pressable>
              </View>
              <View style={styles.blockCard}>
                <Text style={tx(15, C.text, '600', { marginBottom: 8 })}>该功能属于会计模式</Text>
                <Text style={tx(13, C.text3, '400', { lineHeight: 22 })}>
                  老板模式下，借贷、科目、结账等专业操作默认隐藏，避免干扰日常记账。需要查看时切换到会计模式即可。
                </Text>
                <Pressable onPress={() => setUiMode('pro')} style={styles.proBtn}>
                  <LinearGradient
                    colors={GRAD}
                    start={{ x: 0, y: 0 }}
                    end={{ x: 1, y: 1 }}
                    style={[StyleSheet.absoluteFill, { borderRadius: 13 }]}
                  />
                  <Text style={tx(14, '#04101e', '700', { zIndex: 1 })}>切换到会计模式</Text>
                </Pressable>
              </View>
            </>
          ) : Comp ? (
            <Comp payload={sub.payload} />
          ) : null}
        </View>
        <View style={{ height: insets.bottom }} />
      </SafeAreaView>
    </Modal>
  )
}

function Root() {
  const { authed, tab, bumpData } = useApp()

  useEffect(() => {
    const listener = AppState.addEventListener('change', (state) => {
      if (state === 'active') bumpData()
    })
    return () => listener.remove()
  }, [bumpData])

  return (
    <SafeAreaView style={styles.safe} edges={['top', 'left', 'right']}>
      <StatusBar style="light" />
      <LinearGradient
        colors={['rgba(59,130,246,0.16)', 'rgba(6,10,20,0)']}
        style={styles.glow}
        pointerEvents="none"
      />
      {!authed ? (
        <View style={styles.center}>
          <LoginScreen />
        </View>
      ) : (
        <View style={styles.center}>
          <View style={{ flex: 1, width: '100%' }}>
            <View style={[styles.page, { display: tab === 'book' ? 'flex' : 'none' }]}>
              <BookkeepingScreen />
            </View>
            {tab === 'home' ? (
              <View style={styles.page}>
                <HomeScreen />
              </View>
            ) : null}
            {tab === 'flow' ? (
              <View style={styles.page}>
                <FlowScreen />
              </View>
            ) : null}
            {tab === 'report' ? (
              <View style={styles.page}>
                <ReportScreen />
              </View>
            ) : null}
            {tab === 'tax' ? (
              <View style={styles.page}>
                <TaxScreen />
              </View>
            ) : null}
            {tab === 'mine' ? (
              <View style={styles.page}>
                <MineScreen />
              </View>
            ) : null}
          </View>
          <TabBar />
        </View>
      )}
      <SubpageModal />
    </SafeAreaView>
  )
}

export default function App() {
  return (
    <SafeAreaProvider>
      <AppProvider>
        <Root />
      </AppProvider>
    </SafeAreaProvider>
  )
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: C.bg },
  glow: { position: 'absolute', top: 0, left: 0, right: 0, height: 380 },
  center: { flex: 1, width: '100%', maxWidth: 480, alignSelf: 'center' },
  page: { flex: 1 },
  tabbar: {
    backgroundColor: C.bgElev,
    borderTopWidth: 1,
    borderTopColor: C.border,
    flexDirection: 'row',
    alignItems: 'flex-start',
    justifyContent: 'space-around',
    paddingTop: 8,
    minHeight: 68,
  },
  tab: { width: 60, alignItems: 'center', paddingVertical: 4, gap: 4 },
  tabLabel: { fontSize: 10, color: C.text3, fontFamily: C.font },
  subpage: { flex: 1, backgroundColor: C.bg },
  navbar: { flexDirection: 'row', alignItems: 'center', gap: 10, marginTop: 2, marginBottom: 16, paddingHorizontal: 16 },
  smallBtn: {
    paddingVertical: 8,
    paddingHorizontal: 14,
    borderRadius: 10,
    borderWidth: 1,
    borderColor: C.border,
    backgroundColor: C.infoBg,
  },
  blockCard: {
    marginHorizontal: 16,
    padding: 26,
    borderRadius: 16,
    borderWidth: 1,
    borderColor: C.border,
    backgroundColor: C.surface,
    alignItems: 'center',
  },
  proBtn: {
    marginTop: 16,
    borderRadius: 13,
    paddingVertical: 12,
    paddingHorizontal: 20,
    overflow: 'hidden',
    alignItems: 'center',
    justifyContent: 'center',
  },
})
