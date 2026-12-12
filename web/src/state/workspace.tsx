import { createContext, useContext, type ReactNode } from 'react'
import type { ProjectConfig, Workspace, WorkspaceApi } from '../api'

interface Ctx {
  ws: Workspace
  project: ProjectConfig
  api: WorkspaceApi
  /** Nạp lại workspace + project (sau khi đổi thành viên, role) */
  refresh: () => Promise<void>
}

export const WsCtx = createContext<Ctx | null>(null)

export function WorkspaceProvider({ value, children }: { value: Ctx; children: ReactNode }) {
  return <WsCtx.Provider value={value}>{children}</WsCtx.Provider>
}

/** Workspace đang mở: mọi hook và component lấy api, project từ đây. */
export function useWs() {
  const c = useContext(WsCtx)
  if (!c) throw new Error('useWs() ngoài WorkspaceProvider')
  return c
}

/** Đường dẫn gốc của workspace đang mở, ví dụ /w/tax-calculator */
export function useBase() {
  return `/w/${useWs().ws.id}`
}
