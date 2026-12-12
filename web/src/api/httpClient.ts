import type { EngineWorkflowExport, GateDecision, PreviewSession, RunEvent, WorkspaceApi, WorkspaceRegistry } from './types'
import { fromEngineExport } from './workflow'

/**
 * Client thật gọi server/ (FastAPI). Endpoint mô tả trong docs/workspace-api.md.
 * Bật bằng VITE_API_MODE=http (Vite proxy /api sang API_TARGET, mặc định http://localhost:8080).
 */
const BASE = import.meta.env.VITE_API_BASE ?? '/api'

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(BASE + path, {
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    ...init,
  })
  if (!res.ok) throw new Error((await res.text()) || res.statusText)
  return res.status === 204 ? (undefined as T) : res.json()
}

function sse<T>(path: string, cb: (e: T) => void): () => void {
  const es = new EventSource(BASE + path, { withCredentials: true })
  es.onmessage = (m) => cb(JSON.parse(m.data) as T)
  return () => es.close()
}

function workspaceApi(id: string): WorkspaceApi {
  const w = `/workspaces/${encodeURIComponent(id)}`
  return {
    getProject: () => req(`${w}`),
    listIssues: () => req(`${w}/issues`),
    getIssue: (n) => req(`${w}/issues/${n}`),
    getWorkflow: async (wf) => fromEngineExport(await req<EngineWorkflowExport>(`${w}/workflows/${wf}`), wf),
    getRun: (n) => req(`${w}/issues/${n}/run`),
    listActiveRuns: () => req(`${w}/runs?active=1`),
    listProjectRuns: () => req(`${w}/project-runs`),
    startRun: (n, actor) => req(`${w}/issues/${n}/run`, { method: 'POST', body: JSON.stringify({ actor }) }),
    decideGate: (n, nodeId, decision: GateDecision, actor, comment) =>
      req(`${w}/issues/${n}/gates/${nodeId}`, { method: 'POST', body: JSON.stringify({ decision, actor, comment }) }),
    subscribeRun: (n, cb) => sse<RunEvent>(`${w}/issues/${n}/run/events`, cb),
    subscribeIssues: (cb) => sse<unknown>(`${w}/issues/events`, () => cb()),
    startPreview: (n) => req(`${w}/issues/${n}/preview`, { method: 'POST' }),
    stopPreview: (n) => req(`${w}/issues/${n}/preview`, { method: 'DELETE' }),
    getPreview: (n) => req<PreviewSession | undefined>(`${w}/issues/${n}/preview`).catch(() => undefined),
    subscribePreview: (n, cb) => sse<PreviewSession>(`${w}/issues/${n}/preview/events`, cb),
  }
}

export const createHttpRegistry = (): WorkspaceRegistry => {
  const cache = new Map<string, WorkspaceApi>()
  return {
    listWorkspaces: () => req('/workspaces'),
    getWorkspace: (id) => req(`/workspaces/${encodeURIComponent(id)}`),
    generateKey: () => req('/ssh-keys', { method: 'POST' }),
    checkRepo: (repoUrl, key) => req('/repos/check', { method: 'POST', body: JSON.stringify({ repoUrl, ...key }) }),
    createWorkspace: (input) => req('/workspaces', { method: 'POST', body: JSON.stringify(input) }),
    deleteWorkspace: (id) => req(`/workspaces/${encodeURIComponent(id)}`, { method: 'DELETE' }),
    open: (id) => {
      if (!cache.has(id)) cache.set(id, workspaceApi(id))
      return cache.get(id)!
    },
  }
}
