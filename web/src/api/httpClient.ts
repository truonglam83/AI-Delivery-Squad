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
    startProject: async (files, actor) => {
      const enc = async (f: File) => {
        const bytes = new Uint8Array(await f.arrayBuffer())
        let bin = ''
        for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode(...bytes.subarray(i, i + 0x8000))
        return { name: f.name, contentBase64: btoa(bin) }
      }
      return req(`${w}/project-runs`, { method: 'POST', body: JSON.stringify({ files: await Promise.all(files.map(enc)), actor }) })
    },
    getProjectData: (id, key) => req(`${w}/project-runs/${encodeURIComponent(id)}/data/${encodeURIComponent(key)}`),
    decideProjectGate: (id, gate, decision, actor, comment) =>
      req(`${w}/project-runs/${encodeURIComponent(id)}/gates/${gate}`, { method: 'POST', body: JSON.stringify({ decision, actor, comment }) }),
    startRun: (n, actor) => req(`${w}/issues/${n}/run`, { method: 'POST', body: JSON.stringify({ actor }) }),
    decideGate: (n, nodeId, decision: GateDecision, actor, comment) =>
      req(`${w}/issues/${n}/gates/${nodeId}`, { method: 'POST', body: JSON.stringify({ decision, actor, comment }) }),
    subscribeRun: (n, cb) => sse<RunEvent>(`${w}/issues/${n}/run/events`, cb),
    subscribeIssues: (cb) => sse<unknown>(`${w}/issues/events`, () => cb()),
    setReviewer: (n, reviewer, actor) => req(`${w}/issues/${n}/reviewer`, { method: 'PUT', body: JSON.stringify({ reviewer, actor }) }),
    startPreview: (n) => req(`${w}/issues/${n}/preview`, { method: 'POST' }),
    stopPreview: (n) => req(`${w}/issues/${n}/preview`, { method: 'DELETE' }),
    getPreview: (n) => req<PreviewSession | undefined>(`${w}/issues/${n}/preview`).catch(() => undefined),
    subscribePreview: (n, cb) => sse<PreviewSession>(`${w}/issues/${n}/preview/events`, cb),
  }
}

export const createHttpRegistry = (): WorkspaceRegistry => {
  const cache = new Map<string, WorkspaceApi>()
  return {
    getConnection: () => req('/git/connection'),
    generateKey: () => req('/ssh-keys', { method: 'POST' }),
    connect: (input) => req('/git/connection', { method: 'PUT', body: JSON.stringify(input) }),
    syncRepos: () => req('/git/repos/sync', { method: 'POST' }),
    listRepos: (login) => req(`/git/repos?user=${encodeURIComponent(login)}`),
    listWorkspaces: (login) => req(`/workspaces?user=${encodeURIComponent(login)}`),
    getWorkspace: (id) => req(`/workspaces/${encodeURIComponent(id)}`),
    enableRepo: (input, actor) => req('/workspaces', { method: 'POST', body: JSON.stringify({ ...input, actor }) }),
    updateMembers: (id, members, actor) => req(`/workspaces/${id}/members`, { method: 'PUT', body: JSON.stringify({ members, actor }) }),
    disableWorkspace: (id) => req(`/workspaces/${encodeURIComponent(id)}`, { method: 'DELETE' }),
    listPeople: () => req('/people'),
    open: (id) => {
      if (!cache.has(id)) cache.set(id, workspaceApi(id))
      return cache.get(id)!
    },
  }
}
