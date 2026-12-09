// 与服务端 Web 版完全一致的接口地址；可通过 EXPO_PUBLIC_API_BASE 覆盖
export const API_BASE =
  process.env.EXPO_PUBLIC_API_BASE || 'http://117.72.9.215:8007/api'

export const SERVER_BASE = API_BASE.replace(/\/api\/?$/, '')
