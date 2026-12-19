import { useCallback, useEffect, useState } from 'react'
import type { Issue, PreviewSession, ProjectRun, RunState, WorkflowDef } from '../api'
import { useProject } from './project'

export function useWorkflow(id = 'task') {
  const { api } = useProject()
  const [w, setW] = useState<WorkflowDef>()
  useEffect(() => {
    api.getWorkflow(id).then(setW)
  }, [api, id])
  return w
}

/** Danh sách issue + run, tự cập nhật khi có sự kiện. */
export function useIssues() {
  const { api } = useProject()
  const [issues, setIssues] = useState<Issue[]>([])
  const [runs, setRuns] = useState<Record<number, RunState>>({})
  const [projectRuns, setProjectRuns] = useState<ProjectRun[]>([])
  const load = useCallback(async () => {
    const list = await api.listIssues()
    const rs = await Promise.all(list.map((i) => api.getRun(i.number)))
    setIssues(list)
    setRuns(Object.fromEntries(rs.map((r) => [r.issueNumber, r])))
    setProjectRuns(await api.listProjectRuns())
  }, [api])
  useEffect(() => {
    load()
    let pending: ReturnType<typeof setTimeout> | undefined
    const off = api.subscribeIssues(() => {
      clearTimeout(pending)
      pending = setTimeout(load, 150)
    })
    return () => {
      clearTimeout(pending)
      off()
    }
  }, [api, load])
  return { issues, runs, projectRuns, reload: load }
}

export function useRun(n: number) {
  const { api } = useProject()
  const [run, setRun] = useState<RunState>()
  const [issue, setIssue] = useState<Issue>()
  useEffect(() => {
    setRun(undefined)
    setIssue(undefined)
    return api.subscribeRun(n, (e) => {
      if (e.type === 'snapshot') {
        setRun(e.run)
        setIssue(e.issue)
      } else {
        setRun((r) => (r ? { ...r, logs: [...r.logs, e.line] } : r))
      }
    })
  }, [api, n])
  return { run, issue }
}

export function usePreview(n: number) {
  const { api } = useProject()
  const [p, setP] = useState<PreviewSession>()
  useEffect(() => {
    let alive = true
    api.getPreview(n).then((x) => alive && setP(x))
    const off = api.subscribePreview(n, setP)
    return () => {
      alive = false
      off()
    }
  }, [api, n])
  return p
}

/** Thời gian tương đối tiếng Việt. */
export function ago(isoStr?: string) {
  if (!isoStr) return ''
  const s = (Date.now() - new Date(isoStr).getTime()) / 1000
  if (s < 60) return 'vừa xong'
  if (s < 3600) return `${Math.floor(s / 60)} phút trước`
  if (s < 86400) return `${Math.floor(s / 3600)} giờ trước`
  return `${Math.floor(s / 86400)} ngày trước`
}

export function useTick(ms = 30000) {
  const [, set] = useState(0)
  useEffect(() => {
    const t = setInterval(() => set((x) => x + 1), ms)
    return () => clearInterval(t)
  }, [ms])
}
