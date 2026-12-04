export type ThemeMode = 'dark' | 'light'

export type AppView = 'landing' | 'console'

export type ConsoleTab =
  | 'overview'
  | 'ask'
  | 'ingest'
  | 'graph'
  | 'timeline'
  | 'review'
  | 'benchmarks'

export interface HealthData {
  status: string
  schema_version: number
  memories_count: number
  open_review_items: number
  open_constraint_alerts: number
}

export interface MemoryNode {
  id: string
  subject: string
  attribute: string
  value: string
  context: string
  valid_from: string
  valid_to: string | null
  source: string
  source_reliability: number
  confidence: number
  status: 'current' | 'historical' | 'disputed' | 'rejected' | string
  depends_on: string[]
  corroborated_by: string[]
  needs_review: boolean
  review_state: string
  review_reason: string
  raw_text: string
  message_id: string
  created_at: string
  dependency_keys: string[]
  consolidated_into: string | null
}

export interface EdgeRecord {
  id: string
  source_id: string
  target_id: string
  edge_type: 'supersedes' | 'contradicts' | 'depends_on' | string
  reason: string
  created_at: string
}

export interface DecisionRecord {
  id: string
  timestamp: string
  message_id: string
  source: string
  claim_summary: string
  relation: string
  decision: string
  target_memory_id: string | null
  new_memory_id: string | null
  explanation: string
  flagged_dependents: string[]
}

export interface Citation {
  memory_id: string
  subject: string
  attribute: string
  value: string
  context: string
  source: string
  status: string
  valid_from: string
  valid_to: string | null
  confidence: number
}

export interface RetrieveHit {
  id: string
  subject: string
  attribute: string
  value: string
  context: string
  status: string
  source: string
  source_reliability: number
  confidence: number
  temporal_confidence: number
  score: number
  valid_from: string
  valid_to: string | null
  needs_review: boolean
  review_state: string
  provenance: string
}

export interface AskResponse {
  question: string
  as_of: string | null
  context: string | null
  answer: string
  status: 'current' | 'historical' | 'disputed' | 'unknown' | string
  confidence: number
  needs_review: boolean
  citations: Citation[]
  warnings: string[]
  hits: RetrieveHit[]
}

export interface ReviewItem {
  id: string
  item_type: string
  node_ids: string[]
  status: string
  created_at: string
  resolved_at: string | null
  reviewer: string | null
  note: string | null
  summary: string
}

export interface ConstraintRule {
  id: string
  left_subject: string
  left_attribute: string
  operator: string
  right_subject: string | null
  right_attribute: string | null
  right_literal: string | null
  value_type: string
  context_scope: string
  description: string
  enabled: boolean
}

export interface ConstraintAlert {
  id: string
  constraint_id: string
  status: string
  details: string
  created_at: string
  resolved_at: string | null
}

export interface ReliabilityStat {
  source_key: string
  alpha: number
  beta: number
  prior_alpha: number
  prior_beta: number
  effective_score: number
  updates_count: number
  updated_at: string
}

export interface DiffResult {
  date_a: string
  date_b: string
  total_entries: number
  entries: Array<{
    decision_id: string
    group: string
    decision: string
    subject: string
    attribute: string
    context: string
    old_value: string
    new_value: string
    source: string
    decision_reason: string
    timestamp: string
  }>
  snapshot_delta: {
    added: MemoryNode[]
    removed: MemoryNode[]
    changed: Array<{
      subject: string
      attribute: string
      context: string
      old_value: string
      new_value: string
    }>
  }
}

export interface EvalSystemRow {
  system: string
  dataset: string
  split: string
  metrics: {
    total_questions: number
    qa_correct: number
    qa_accuracy: number
    qa_ci_95?: [number, number]
    abstention_accuracy: number | null
    staleness_error: number
    retrieval: {
      'hit@1'?: number
      'hit@3'?: number
      'hit@5': number
      mrr: number
    }
    extraction?: {
      f1: number
      precision: number
      recall: number
    } | null
    decision?: {
      accuracy: number | null
      correct?: number
      total?: number
    } | null
    latency: {
      median_ms: number
      p95_ms: number
    }
    by_category: Record<string, { total: number; correct: number; stale: number; accuracy: number }>
  }
}

export interface AblationRow {
  variant: string
  qa_correct: number
  total_questions: number
  qa_accuracy: number
  abstention_accuracy: number | null
  staleness_error: number
  hit_at_5: number
  mrr: number
  extraction_f1: number
  decision_accuracy: number
  median_ms: number
}
