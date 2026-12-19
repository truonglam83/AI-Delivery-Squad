import { createHttpApi } from './httpClient'
import { createMockApi } from './mock/mockClient'
import type { SystemApi } from './types'

// Bản thật gọi server (đăng nhập GitHub). Bản demo (`--mode demo`, hoặc VITE_API_MODE=mock) dùng mock trong trình duyệt.
export const API_MODE: 'mock' | 'http' = import.meta.env.VITE_API_MODE === 'mock' || import.meta.env.MODE === 'demo' ? 'mock' : 'http'

export const system: SystemApi = API_MODE === 'http' ? createHttpApi() : createMockApi()

export * from './types'
