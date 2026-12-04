import type {
  AskResponse,
  ConstraintAlert,
  ConstraintRule,
  DecisionRecord,
  DiffResult,
  EdgeRecord,
  HealthData,
  MemoryNode,
  ReliabilityStat,
  ReviewItem,
} from './types'

declare global {
  interface Window {
    __MEMORYMESH_CONFIG__?: {
      API_BASE_URL?: string
    }
  }
}

function resolveApiBase(): string {
  if (typeof window !== 'undefined' && window.__MEMORYMESH_CONFIG__?.API_BASE_URL) {
    return window.__MEMORYMESH_CONFIG__.API_BASE_URL.replace(/\/+$/, '')
  }
  const envUrl = (import.meta as { env?: Record<string, string | undefined> }).env?.VITE_API_BASE_URL
  if (envUrl && envUrl.trim()) {
    return envUrl.trim().replace(/\/+$/, '')
  }
  if (typeof window !== 'undefined' && window.location.port === '5173') {
    return '/api'
  }
  return ''
}

const API_BASE = resolveApiBase()

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers || {}),
    },
    ...init,
  })
  if (!res.ok) {
    let msg = `${res.status} ${res.statusText}`
    try {
      const body = await res.json()
      if (body?.detail) msg = String(body.detail)
    } catch {
      // ignore non-json error body
    }
    throw new Error(msg)
  }
  return (await res.json()) as T
}

export const api = {
  health: () => request<HealthData>('/health'),

  ask: (params: { question: string; as_of?: string; context?: string; top_k?: number }) => {
    const qs = new URLSearchParams({ question: params.question })
    if (params.as_of) qs.set('as_of', params.as_of)
    if (params.context && params.context !== 'all') qs.set('context', params.context)
    if (params.top_k) qs.set('top_k', String(params.top_k))
    return request<AskResponse>(`/ask?${qs.toString()}`)
  },

  ingest: (payload: {
    text: string
    source: string
    timestamp: string
    context?: string
    message_id?: string
  }) =>
    request<{ decisions: DecisionRecord[] }>('/ingest', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  memories: (status?: string) => {
    const qs = status ? `?status=${encodeURIComponent(status)}` : ''
    return request<{
      memories: MemoryNode[]
      edges: EdgeRecord[]
      graph_health: Record<string, unknown>
    }>(`/memories${qs}`)
  },

  decisions: () => request<{ decisions: DecisionRecord[] }>('/decisions'),

  reviewAlerts: () =>
    request<{
      review_items: ReviewItem[]
      constraint_alerts: ConstraintAlert[]
    }>('/review-alerts'),

  resolveDispute: (payload: {
    item_id: string
    winner_node_id: string
    reviewer: string
    note: string
  }) =>
    request<DecisionRecord>('/review/resolve', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  verifyNode: (payload: { node_id: string; reviewer: string; note: string }) =>
    request<DecisionRecord>('/review/verify', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  constraints: () =>
    request<{ constraints: ConstraintRule[]; alerts: ConstraintAlert[] }>('/constraints'),

  addConstraint: (payload: Partial<ConstraintRule>) =>
    request<{ constraint: ConstraintRule }>('/constraints', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  reliability: () =>
    request<{ stats: ReliabilityStat[]; history: Array<Record<string, unknown>> }>('/reliability'),

  diffBetween: (params: { date_a: string; date_b: string; context?: string }) => {
    const qs = new URLSearchParams({ date_a: params.date_a, date_b: params.date_b })
    if (params.context && params.context !== 'all') qs.set('context', params.context)
    return request<DiffResult>(`/diff?${qs.toString()}`)
  },

  evalReports: () =>
    request<{
      benchmark_v3_test: unknown[] | null
      benchmark_v3_dev: unknown[] | null
      ablations_v3_dev: unknown[] | null
      longmemeval: { total_questions?: number; reports?: Array<Record<string, unknown>> } | null
      legacy_v1: unknown[] | null
    }>('/eval/reports'),
}
