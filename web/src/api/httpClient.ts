import type { GateDecision, PreviewSession, RunEvent, WorkspaceApi } from './types'

/**
 * Client thật gọi server/ (FastAPI). Endpoint mô tả trong docs/workspace-api.md.
 * Bật bằng VITE_API_MODE=http (mặc định Vite proxy /api sang http://localhost:8080).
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

export const createHttpApi = (): WorkspaceApi => ({
  getProject: () => req('/project'),
  listIssues: () => req('/issues'),
  getIssue: (n) => req(`/issues/${n}`),
  getWorkflow: (id) => req(`/workflows/${id}`),
  getRun: (n) => req(`/issues/${n}/run`),
  listActiveRuns: () => req('/runs?active=1'),
  listProjectRuns: () => req('/project-runs'),
  startRun: (n, actor) => req(`/issues/${n}/run`, { method: 'POST', body: JSON.stringify({ actor }) }),
  decideGate: (n, nodeId, decision: GateDecision, actor, comment) =>
    req(`/issues/${n}/gates/${nodeId}`, { method: 'POST', body: JSON.stringify({ decision, actor, comment }) }),
  subscribeRun: (n, cb) => sse<RunEvent>(`/issues/${n}/run/events`, cb),
  subscribeIssues: (cb) => sse<unknown>('/issues/events', () => cb()),
  startPreview: (n) => req(`/issues/${n}/preview`, { method: 'POST' }),
  stopPreview: (n) => req(`/issues/${n}/preview`, { method: 'DELETE' }),
  getPreview: (n) => req<PreviewSession | undefined>(`/issues/${n}/preview`).catch(() => undefined),
  subscribePreview: (n, cb) => sse<PreviewSession>(`/issues/${n}/preview/events`, cb),
})
