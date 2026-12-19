import { createContext, useContext, type ReactNode } from 'react'
import type { ProjectApi, ProjectConfig, ProjectInfo } from '../api'

interface Ctx {
  info: ProjectInfo
  project: ProjectConfig
  api: ProjectApi
  /** Nạp lại dự án (sau khi đổi thành viên, role, hoặc kết thúc dự án) */
  refresh: () => Promise<void>
}

export const ProjectCtx = createContext<Ctx | null>(null)

export function ProjectProvider({ value, children }: { value: Ctx; children: ReactNode }) {
  return <ProjectCtx.Provider value={value}>{children}</ProjectCtx.Provider>
}

/** Dự án đang chạy (hệ thống chỉ có một): mọi hook và component lấy api, project từ đây. */
export function useProject() {
  const c = useContext(ProjectCtx)
  if (!c) throw new Error('useProject() ngoài ProjectProvider')
  return c
}
