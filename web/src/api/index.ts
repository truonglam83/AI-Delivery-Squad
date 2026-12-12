import { createHttpApi } from './httpClient'
import { createMockApi } from './mock/mockClient'
import type { WorkspaceApi } from './types'

export const API_MODE: 'mock' | 'http' = import.meta.env.VITE_API_MODE === 'http' ? 'http' : 'mock'

export const api: WorkspaceApi = API_MODE === 'http' ? createHttpApi() : createMockApi()

export * from './types'
