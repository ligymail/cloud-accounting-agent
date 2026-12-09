import { Platform } from 'react-native'

export const C = {
  bg: '#060a14',
  bgElev: '#0b1120',
  surface: 'rgba(148,163,184,0.06)',
  surface2: 'rgba(148,163,184,0.10)',
  border: 'rgba(160,185,235,0.14)',
  border2: 'rgba(160,185,235,0.24)',
  text: '#edf2fc',
  text2: '#a7b2c8',
  text3: '#6c7891',
  brand: '#3b82f6',
  cyan: '#22d3ee',
  success: '#34d399',
  successBg: 'rgba(52,211,153,0.12)',
  warning: '#fbbf24',
  warningBg: 'rgba(251,191,36,0.12)',
  danger: '#fb7185',
  dangerBg: 'rgba(251,113,133,0.12)',
  info: '#38bdf8',
  infoBg: 'rgba(56,189,248,0.12)',
  radius: 16,
  font: Platform.select({ ios: 'PingFang SC', android: 'sans-serif', default: 'System' }),
  fontNum: Platform.select({ ios: 'Menlo', android: 'monospace', default: 'monospace' }),
}

export const GRAD = ['#3b82f6', '#22d3ee']

export const SHADOW = Platform.select({
  ios: {
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 8 },
    shadowOpacity: 0.35,
    shadowRadius: 24,
  },
  android: { elevation: 6 },
  default: {},
})
