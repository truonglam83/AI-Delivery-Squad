import { createHttpRegistry } from './httpClient'
import { createMockRegistry } from './mock/mockClient'
import type { WorkspaceRegistry } from './types'

export const API_MODE: 'mock' | 'http' = import.meta.env.VITE_API_MODE === 'http' ? 'http' : 'mock'

export const registry: WorkspaceRegistry = API_MODE === 'http' ? createHttpRegistry() : createMockRegistry()

export * from './types'
