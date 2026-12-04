import { useState } from 'react'
import { ArrowUpRight, CheckCircle2, Clock, FileText, GitCompare, PlusCircle, Search, ShieldAlert } from 'lucide-react'
import { api } from '../api'
import type { AskResponse, DecisionRecord, DiffResult } from '../types'

interface WorkbenchCardProps {
  apiOnline: boolean
  onDataChanged: () => void
}

type BenchTab = 'ask' | 'ingest' | 'diff'

const ASK_PRESETS = [
  { label: 'Current state', q: 'What Python version does ServerA use right now?', asOf: '', ctx: 'all' },
  { label: 'Time-travel (Jan 20)', q: 'What Python version did ServerA use?', asOf: '2026-01-20', ctx: 'all' },
  { label: 'Disputed claim', q: 'Who owns AuthService or is it disputed?', asOf: '', ctx: 'all' },
  { label: 'Abstain test', q: 'What port does QuantumProxy use?', asOf: '', ctx: 'all' },
]

export function WorkbenchCard({ apiOnline, onDataChanged }: WorkbenchCardProps) {
  const [tab, setTab] = useState<BenchTab>('ask')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  // Ask state
  const [question, setQuestion] = useState(ASK_PRESETS[0].q)
  const [asOf, setAsOf] = useState('')
  const [context, setContext] = useState('all')
  const [askRes, setAskRes] = useState<AskResponse | null>(null)

  // Ingest state
  const [ingestText, setIngestText] = useState('OrderQueue port updated to 5679 in prod.')
  const [ingestSource, setIngestSource] = useState('official_doc')
  const [ingestTs, setIngestTs] = useState('2026-06-05T10:00:00')
  const [ingestRes, setIngestRes] = useState<DecisionRecord[] | null>(null)

  // Diff state
  const [dateA, setDateA] = useState('2026-01-15')
  const [dateB, setDateB] = useState('2026-06-01')
  const [diffRes, setDiffRes] = useState<DiffResult | null>(null)

  const runAsk = async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await api.ask({
        question,
        as_of: asOf.trim() || undefined,
        context,
        top_k: 5,
      })
      setAskRes(res)
    } catch (err) {
      setError(
        err instanceof Error
          ? `${err.message} (Run python -m memorymesh.api to query live store)`
          : 'API error',
      )
    } finally {
      setLoading(false)
    }
  }

  const runIngest = async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await api.ingest({
        text: ingestText,
        source: ingestSource,
        timestamp: ingestTs,
      })
      setIngestRes(res.decisions)
      onDataChanged()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Ingest failed')
    } finally {
      setLoading(false)
    }
  }

  const runDiff = async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await api.diffBetween({ date_a: dateA, date_b: dateB })
      setDiffRes(res)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Diff failed')
    } finally {
      setLoading(false)
    }
  }

  const badgeClass = (status: string) => {
    if (status === 'current' || status === 'CREATE' || status === 'REPLACE' || status === 'COEXIST') {
      return 'border-emerald-500/35 bg-emerald-500/10 text-emerald-400'
    }
    if (status === 'disputed' || status === 'DISPUTED' || status === 'historical') {
      return 'border-amber-500/35 bg-amber-500/10 text-amber-400'
    }
    if (status === 'REJECT' || status === 'CYCLE_REJECTED') {
      return 'border-rose-500/35 bg-rose-500/10 text-rose-400'
    }
    return 'border-slate-500/30 bg-slate-500/10 text-slate-300'
  }

  return (
    <div id="playground" className="v-card mx-auto w-full max-w-4xl overflow-hidden rounded-2xl text-left shadow-2xl">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/10 px-5 pt-4 pb-2">
        <span className="text-sm font-semibold text-white">Query &amp; Verify Memory in Seconds</span>
        <span className="font-mono-tech text-[11px] text-slate-400">
          {apiOnline ? '● FastAPI connected (port 8000)' : '○ Offline — start memorymesh.api'}
        </span>
      </div>

      {/* Underline tabs echoing Veritas hero widget */}
      <div className="grid grid-cols-3 border-b border-white/10 px-5">
        {[
          { id: 'ask' as const, label: 'Ask & As-Of', icon: Search },
          { id: 'ingest' as const, label: 'Ingest Claim', icon: PlusCircle },
          { id: 'diff' as const, label: 'Time-Diff', icon: GitCompare },
        ].map((t) => {
          const Icon = t.icon
          const active = tab === t.id
          return (
            <button
              key={t.id}
              type="button"
              onClick={() => {
                setTab(t.id)
                setError(null)
              }}
              className={`flex cursor-pointer items-center justify-center gap-2 border-b-2 py-3 text-xs font-medium transition-colors sm:text-sm ${
                active ? 'border-white text-white' : 'border-transparent text-slate-400 hover:text-slate-200'
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              <span>{t.label}</span>
            </button>
          )
        })}
      </div>

      <div className="space-y-4 p-5 sm:p-6">
        {tab === 'ask' && (
          <>
            <p className="text-xs text-slate-400">
              Retrieves matching nodes via BM25 + SQLite vectors + MiniLM reranker, checks validity intervals, and
              abstains cleanly when evidence is missing.
            </p>

            <div className="flex flex-wrap gap-1.5">
              {ASK_PRESETS.map((p) => (
                <button
                  key={p.label}
                  type="button"
                  onClick={() => {
                    setQuestion(p.q)
                    setAsOf(p.asOf)
                    setContext(p.ctx)
                  }}
                  className="font-mono-tech cursor-pointer rounded-md border border-white/10 bg-white/[0.03] px-2.5 py-1 text-[11px] text-slate-300 transition-colors hover:border-cyan-400/40 hover:text-cyan-300"
                >
                  {p.label}
                </button>
              ))}
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-12">
              <div className="sm:col-span-6">
                <label className="font-mono-tech mb-1 block text-[10px] uppercase tracking-wider text-slate-400">
                  Question
                </label>
                <input
                  type="text"
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  onKeyDown={(e) => e.key === 'Enter' && runAsk()}
                  className="v-card-inner w-full rounded-lg px-3 py-2 text-sm text-white outline-none focus:border-cyan-400/50"
                />
              </div>
              <div className="sm:col-span-3">
                <label className="font-mono-tech mb-1 block text-[10px] uppercase tracking-wider text-slate-400">
                  As-Of Date (opt)
                </label>
                <input
                  type="text"
                  value={asOf}
                  onChange={(e) => setAsOf(e.target.value)}
                  placeholder="2026-01-20"
                  className="font-mono-tech v-card-inner w-full rounded-lg px-3 py-2 text-xs text-white outline-none focus:border-cyan-400/50"
                />
              </div>
              <div className="sm:col-span-3">
                <label className="font-mono-tech mb-1 block text-[10px] uppercase tracking-wider text-slate-400">
                  Scope
                </label>
                <select
                  value={context}
                  onChange={(e) => setContext(e.target.value)}
                  className="v-card-inner w-full rounded-lg px-3 py-2 text-xs text-white outline-none"
                >
                  <option value="all">all</option>
                  <option value="global">global</option>
                  <option value="prod">prod</option>
                  <option value="staging">staging</option>
                </select>
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3">
              <button
                type="button"
                onClick={runAsk}
                disabled={loading || !question.trim()}
                className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg bg-white px-4 py-2 text-xs font-semibold text-[#050608] transition-colors hover:bg-slate-200 disabled:opacity-50"
              >
                {loading ? 'Verifying...' : 'Run check'} <ArrowUpRight className="h-3.5 w-3.5" />
              </button>
              <span className="font-mono-tech text-[11px] text-slate-500">
                Deterministic citations + entity-guarded retrieval
              </span>
            </div>
          </>
        )}

        {tab === 'ingest' && (
          <>
            <p className="text-xs text-slate-400">
              Runs multi-claim extraction, unit canonicalization, token-diff entity guard, and conflict resolution.
            </p>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-12">
              <div className="sm:col-span-6">
                <label className="font-mono-tech mb-1 block text-[10px] uppercase tracking-wider text-slate-400">
                  Statement
                </label>
                <input
                  type="text"
                  value={ingestText}
                  onChange={(e) => setIngestText(e.target.value)}
                  className="v-card-inner w-full rounded-lg px-3 py-2 text-sm text-white outline-none focus:border-cyan-400/50"
                />
              </div>
              <div className="sm:col-span-3">
                <label className="font-mono-tech mb-1 block text-[10px] uppercase tracking-wider text-slate-400">
                  Source Tier
                </label>
                <select
                  value={ingestSource}
                  onChange={(e) => setIngestSource(e.target.value)}
                  className="font-mono-tech v-card-inner w-full rounded-lg px-2.5 py-2 text-xs text-white outline-none"
                >
                  <option value="official_doc">official_doc (0.95)</option>
                  <option value="terraform_state">terraform_state (0.94)</option>
                  <option value="ci_cd_log">ci_cd_log (0.88)</option>
                  <option value="engineering_email">engineering_email (0.82)</option>
                  <option value="slack_message">slack_message (0.52)</option>
                </select>
              </div>
              <div className="sm:col-span-3">
                <label className="font-mono-tech mb-1 block text-[10px] uppercase tracking-wider text-slate-400">
                  Timestamp
                </label>
                <input
                  type="text"
                  value={ingestTs}
                  onChange={(e) => setIngestTs(e.target.value)}
                  className="font-mono-tech v-card-inner w-full rounded-lg px-2.5 py-2 text-xs text-white outline-none"
                />
              </div>
            </div>
            <button
              type="button"
              onClick={runIngest}
              disabled={loading || !ingestText.trim()}
              className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg bg-white px-4 py-2 text-xs font-semibold text-[#050608] hover:bg-slate-200 disabled:opacity-50"
            >
              {loading ? 'Ingesting...' : 'Run 6-Step Pipeline'} <ArrowUpRight className="h-3.5 w-3.5" />
            </button>
          </>
        )}

        {tab === 'diff' && (
          <>
            <p className="text-xs text-slate-400">
              Compares world-time memory snapshots between two ISO dates and lists state transitions cleanly.
            </p>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-12">
              <div className="sm:col-span-4">
                <label className="font-mono-tech mb-1 block text-[10px] uppercase tracking-wider text-slate-400">
                  Date A
                </label>
                <input
                  type="text"
                  value={dateA}
                  onChange={(e) => setDateA(e.target.value)}
                  className="font-mono-tech v-card-inner w-full rounded-lg px-3 py-2 text-xs text-white outline-none"
                />
              </div>
              <div className="sm:col-span-4">
                <label className="font-mono-tech mb-1 block text-[10px] uppercase tracking-wider text-slate-400">
                  Date B
                </label>
                <input
                  type="text"
                  value={dateB}
                  onChange={(e) => setDateB(e.target.value)}
                  className="font-mono-tech v-card-inner w-full rounded-lg px-3 py-2 text-xs text-white outline-none"
                />
              </div>
              <div className="flex items-end sm:col-span-4">
                <button
                  type="button"
                  onClick={runDiff}
                  disabled={loading}
                  className="inline-flex w-full cursor-pointer items-center justify-center gap-1.5 rounded-lg bg-white px-4 py-2 text-xs font-semibold text-[#050608] hover:bg-slate-200"
                >
                  {loading ? 'Comparing...' : 'Compare Dates'} <ArrowUpRight className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          </>
        )}

        {error && (
          <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-3.5 py-2.5 font-mono-tech text-xs text-rose-300">
            {error}
          </div>
        )}

        {/* Veritas-style Auditable Result Box for Ask */}
        {tab === 'ask' && askRes && (
          <div className="v-card-inner space-y-4 rounded-xl p-4">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/10 pb-3">
              <div>
                <div className="font-mono-tech text-[10px] uppercase tracking-wider text-slate-500">
                  GROUNDED VERDICT
                </div>
                <div className="mt-1 flex items-center gap-2.5">
                  <span
                    className={`font-mono-tech rounded border px-2 py-0.5 text-[11px] font-semibold uppercase ${badgeClass(
                      askRes.status,
                    )}`}
                  >
                    {askRes.status}
                  </span>
                  <span className="font-mono-tech text-xs text-slate-300">
                    {Math.round(askRes.confidence * 100)}% confidence
                  </span>
                  {askRes.needs_review && (
                    <span className="font-mono-tech inline-flex items-center gap-1 rounded border border-amber-500/35 bg-amber-500/10 px-2 py-0.5 text-[10px] text-amber-300">
                      <ShieldAlert className="h-3 w-3" /> needs review
                    </span>
                  )}
                </div>
              </div>
              <span className="font-mono-tech text-[11px] text-emerald-400">
                <CheckCircle2 className="mr-1 inline h-3.5 w-3.5" />
                {askRes.citations.length} verified citation(s)
              </span>
            </div>

            <p className="text-sm font-medium leading-relaxed text-white">{askRes.answer}</p>

            <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
              <div className="rounded-lg border border-white/8 bg-[#080a0f] p-3">
                <div className="mb-2 flex items-center justify-between text-xs font-semibold text-slate-300">
                  <span className="inline-flex items-center gap-1.5">
                    <FileText className="h-3.5 w-3.5 text-cyan-400" /> Verified Citations
                  </span>
                </div>
                <div className="space-y-1.5 font-mono-tech text-[11px]">
                  {askRes.citations.length === 0 ? (
                    <div className="text-slate-500">Abstained cleanly — zero matching citations.</div>
                  ) : (
                    askRes.citations.map((c) => (
                      <div key={c.memory_id} className="rounded border border-white/5 bg-white/[0.02] p-2">
                        <div className="text-white">
                          {c.subject}.{c.attribute} = <span className="text-emerald-400">{c.value}</span>
                        </div>
                        <div className="mt-0.5 text-[10px] text-slate-500">
                          {c.source} · [{c.context}] · {c.valid_from.slice(0, 10)}
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </div>

              <div className="rounded-lg border border-white/8 bg-[#080a0f] p-3">
                <div className="mb-2 flex items-center justify-between text-xs font-semibold text-slate-300">
                  <span className="inline-flex items-center gap-1.5">
                    <Clock className="h-3.5 w-3.5 text-violet-400" /> Retrieval Candidates
                  </span>
                </div>
                <div className="space-y-1.5 font-mono-tech text-[11px]">
                  {askRes.hits.slice(0, 3).map((h) => (
                    <div key={h.id} className="flex items-center justify-between gap-2 rounded border border-white/5 bg-white/[0.02] p-2">
                      <span className="truncate text-slate-300">
                        {h.subject}.{h.attribute}: {h.value}
                      </span>
                      <span className="shrink-0 text-cyan-400">{h.score.toFixed(2)}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Ingest Results */}
        {tab === 'ingest' && ingestRes && (
          <div className="v-card-inner space-y-2 rounded-xl p-4">
            {ingestRes.map((d) => (
              <div key={d.id} className="rounded-lg border border-white/8 bg-[#080a0f] p-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className={`font-mono-tech rounded border px-2 py-0.5 text-[11px] font-semibold ${badgeClass(d.decision)}`}>
                    {d.decision} · {d.relation}
                  </span>
                  <span className="font-mono-tech text-[11px] text-slate-500">{d.source}</span>
                </div>
                <div className="mt-2 text-xs font-medium text-white">{d.claim_summary}</div>
                <div className="mt-1 font-mono-tech text-[11px] text-slate-400">{d.explanation}</div>
              </div>
            ))}
          </div>
        )}

        {/* Diff Results */}
        {tab === 'diff' && diffRes && (
          <div className="v-card-inner space-y-2 rounded-xl p-4 font-mono-tech text-xs">
            <div className="text-slate-300">
              {diffRes.entries.length} decisions · {diffRes.snapshot_delta.changed.length} changed ·{' '}
              {diffRes.snapshot_delta.added.length} added
            </div>
            <div className="max-h-48 space-y-1.5 overflow-y-auto">
              {diffRes.snapshot_delta.changed.map((c, idx) => (
                <div key={idx} className="flex items-center justify-between rounded border border-white/8 bg-[#080a0f] px-3 py-2">
                  <span className="text-white">
                    {c.subject}.{c.attribute} [{c.context}]
                  </span>
                  <span className="text-cyan-300">
                    {c.old_value} &rarr; {c.new_value}
                  </span>
                </div>
              ))}
              {diffRes.snapshot_delta.added.map((a) => (
                <div key={a.id} className="flex items-center justify-between rounded border border-white/8 bg-[#080a0f] px-3 py-2">
                  <span className="text-white">
                    {a.subject}.{a.attribute} [{a.context}]
                  </span>
                  <span className="text-emerald-400">+ {a.value}</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
