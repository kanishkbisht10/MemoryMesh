import { useMemo, useState } from 'react'
import { AlertTriangle, CheckCircle2, RefreshCw } from 'lucide-react'
import { api } from '../api'
import type { ConstraintAlert, EdgeRecord, MemoryNode, ReliabilityStat, ReviewItem } from '../types'

interface GraphAndReviewProps {
  memories: MemoryNode[]
  edges: EdgeRecord[]
  reviewItems: ReviewItem[]
  alerts: ConstraintAlert[]
  reliability: ReliabilityStat[]
  apiOnline: boolean
  onRefresh: () => void
}

export function GraphAndReview({
  memories,
  edges,
  reviewItems,
  alerts,
  reliability,
  apiOnline,
  onRefresh,
}: GraphAndReviewProps) {
  const [filter, setFilter] = useState<'all' | 'current' | 'historical' | 'disputed'>('all')
  const [selected, setSelected] = useState<MemoryNode | null>(null)
  const [msg, setMsg] = useState<string | null>(null)

  const filtered = useMemo(
    () => (filter === 'all' ? memories : memories.filter((m) => m.status === filter)),
    [memories, filter],
  )

  const layout = useMemo(() => {
    const visible = filtered.slice(0, 24)
    const subjects = Array.from(new Set(visible.map((m) => m.subject)))
    const pos = new Map<string, { x: number; y: number; node: MemoryNode }>()
    const rowCols = new Map<string, number>()

    for (const node of visible) {
      const row = subjects.indexOf(node.subject)
      const col = rowCols.get(node.subject) ?? 0
      rowCols.set(node.subject, col + 1)
      pos.set(node.id, {
        x: 115 + col * 185,
        y: 48 + row * 74,
        node,
      })
    }
    const width = Math.max(660, ...Array.from(pos.values()).map((p) => p.x + 120))
    const height = Math.max(290, subjects.length * 74 + 45)
    return { pos, width, height }
  }, [filtered])

  const flagged = useMemo(() => memories.filter((m) => m.needs_review), [memories])

  const resolve = async (itemId: string, winnerId: string) => {
    try {
      await api.resolveDispute({
        item_id: itemId,
        winner_node_id: winnerId,
        reviewer: 'hackathon-judge',
        note: 'Resolved via MemoryMesh UI',
      })
      setMsg(`Resolved dispute -> winner ${winnerId}`)
      onRefresh()
    } catch (err) {
      setMsg(err instanceof Error ? err.message : 'Failed to resolve')
    }
  }

  const verify = async (nodeId: string) => {
    try {
      await api.verifyNode({
        node_id: nodeId,
        reviewer: 'hackathon-judge',
        note: 'Verified dependent node',
      })
      setMsg(`Verified dependent node ${nodeId}`)
      onRefresh()
    } catch (err) {
      setMsg(err instanceof Error ? err.message : 'Failed to verify')
    }
  }

  return (
    <section id="graph" className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
      <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="font-mono-tech text-[11px] uppercase tracking-[0.2em] text-cyan-400">
            LIVE KNOWLEDGE GRAPH &amp; HUMAN GOVERNANCE
          </p>
          <h2 className="mt-2 text-2xl font-bold tracking-tight text-white sm:text-3xl">
            Provenance Graph &amp; Review Queue
          </h2>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {(['all', 'current', 'historical', 'disputed'] as const).map((st) => (
            <button
              key={st}
              type="button"
              onClick={() => setFilter(st)}
              className={`font-mono-tech cursor-pointer rounded-full px-3 py-1 text-xs transition-colors ${
                filter === st
                  ? 'bg-white font-semibold text-[#050608]'
                  : 'border border-white/12 text-slate-400 hover:text-white'
              }`}
            >
              {st}
            </button>
          ))}
          <button
            type="button"
            onClick={onRefresh}
            disabled={!apiOnline}
            className="inline-flex cursor-pointer items-center gap-1 rounded-full border border-white/12 px-3 py-1 text-xs text-slate-300 hover:text-white disabled:opacity-40"
          >
            <RefreshCw className="h-3 w-3" /> Sync
          </button>
        </div>
      </div>

      {msg && (
        <div className="font-mono-tech mb-4 rounded-lg border border-cyan-500/35 bg-cyan-500/10 px-3.5 py-2 text-xs text-cyan-200">
          {msg}
        </div>
      )}

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        {/* SVG Provenance Graph */}
        <div className="v-card overflow-hidden rounded-2xl lg:col-span-8">
          <div className="flex items-center justify-between border-b border-white/10 px-4 py-3 text-xs">
            <span className="font-medium text-slate-200">
              Memory Lineage ({filtered.length} nodes · {edges.length} edges)
            </span>
            <div className="font-mono-tech flex gap-3 text-[10px] text-slate-400">
              <span className="text-emerald-400">● current</span>
              <span className="text-amber-400">● disputed</span>
              <span className="text-cyan-400">● selected/review</span>
            </div>
          </div>

          <div className="overflow-x-auto p-3">
            {memories.length === 0 ? (
              <div className="font-mono-tech flex h-64 items-center justify-center text-xs text-slate-500">
                {apiOnline
                  ? 'No memories in SQLite store yet.'
                  : 'Start FastAPI (`python -m memorymesh.api`) to inspect live graph nodes.'}
              </div>
            ) : (
              <svg width={layout.width} height={layout.height} className="min-w-full">
                {edges.map((e) => {
                  const s = layout.pos.get(e.source_id)
                  const t = layout.pos.get(e.target_id)
                  if (!s || !t) return null
                  const stroke =
                    e.edge_type === 'contradicts'
                      ? '#f59e0b'
                      : e.edge_type === 'depends_on'
                        ? '#38bdf8'
                        : 'rgba(148, 163, 184, 0.35)'
                  return (
                    <line
                      key={e.id}
                      x1={s.x}
                      y1={s.y}
                      x2={t.x}
                      y2={t.y}
                      stroke={stroke}
                      strokeWidth={1.4}
                      strokeDasharray={e.edge_type === 'depends_on' ? '4 3' : undefined}
                    />
                  )
                })}
                {Array.from(layout.pos.values()).map(({ x, y, node }) => {
                  const color =
                    selected?.id === node.id || node.needs_review
                      ? '#38bdf8'
                      : node.status === 'current'
                        ? '#10b981'
                        : node.status === 'disputed'
                          ? '#f59e0b'
                          : 'rgba(148, 163, 184, 0.3)'
                  return (
                    <g
                      key={node.id}
                      transform={`translate(${x}, ${y})`}
                      onClick={() => setSelected(node)}
                      className="cursor-pointer"
                    >
                      <rect
                        x={-82}
                        y={-24}
                        width={164}
                        height={48}
                        rx={10}
                        fill="#0e1118"
                        stroke={color}
                        strokeWidth={selected?.id === node.id ? 2 : 1.1}
                      />
                      <text x={-70} y={-5} fill="#f8fafc" className="font-mono-tech text-[10px] font-semibold">
                        {node.subject}.{node.attribute.slice(0, 14)}
                      </text>
                      <text x={-70} y={12} fill="#94a3b8" className="font-mono-tech text-[10px]">
                        {node.value.slice(0, 20)} [{node.context}]
                      </text>
                    </g>
                  )
                })}
              </svg>
            )}
          </div>

          {selected && (
            <div className="font-mono-tech border-t border-white/10 bg-white/[0.02] px-4 py-3 text-xs">
              <span className="font-semibold text-cyan-300">
                {selected.subject}.{selected.attribute}
              </span>{' '}
              = <span className="text-white">{selected.value}</span> · {selected.status} · source:{' '}
              {selected.source} ({selected.source_reliability.toFixed(2)}) · valid{' '}
              {selected.valid_from.slice(0, 10)} &rarr;{' '}
              {selected.valid_to ? selected.valid_to.slice(0, 10) : 'present'}
            </div>
          )}
        </div>

        {/* Review Queue + Reliability */}
        <div className="space-y-4 lg:col-span-4">
          <div className="v-card rounded-2xl p-4">
            <div className="mb-3 flex items-center justify-between">
              <span className="text-sm font-semibold text-white">Open Disputes ({reviewItems.length})</span>
              <span className="font-mono-tech text-[10px] text-amber-400">
                {flagged.length} review flags
              </span>
            </div>

            <div className="space-y-2.5">
              {reviewItems.length === 0 ? (
                <div className="font-mono-tech text-xs text-slate-500">No open disputes queued.</div>
              ) : (
                reviewItems.slice(0, 2).map((item) => {
                  const cands = item.node_ids
                    .map((id) => memories.find((m) => m.id === id))
                    .filter(Boolean) as MemoryNode[]
                  return (
                    <div key={item.id} className="v-card-inner space-y-2 rounded-xl p-3 text-xs">
                      <div className="font-mono-tech text-[10px] text-amber-300">{item.summary}</div>
                      {cands.map((c) => (
                        <div key={c.id} className="flex items-center justify-between gap-2">
                          <span className="truncate font-mono-tech text-[11px] text-slate-300">
                            {c.value} ({c.source})
                          </span>
                          <button
                            type="button"
                            onClick={() => resolve(item.id, c.id)}
                            className="shrink-0 cursor-pointer rounded bg-white px-2 py-0.5 text-[10px] font-semibold text-[#050608]"
                          >
                            Win
                          </button>
                        </div>
                      ))}
                    </div>
                  )
                })
              )}

              {flagged.slice(0, 2).map((f) => (
                <div
                  key={f.id}
                  className="v-card-inner flex items-center justify-between gap-2 rounded-xl p-2.5 text-xs"
                >
                  <div className="min-w-0 font-mono-tech text-[11px]">
                    <div className="truncate text-white">
                      {f.subject}: {f.value}
                    </div>
                    <div className="truncate text-[10px] text-slate-500">{f.review_reason || 'Upstream changed'}</div>
                  </div>
                  <button
                    type="button"
                    onClick={() => verify(f.id)}
                    className="inline-flex shrink-0 cursor-pointer items-center gap-1 rounded border border-emerald-500/35 bg-emerald-500/10 px-2 py-1 text-[10px] text-emerald-300"
                  >
                    <CheckCircle2 className="h-3 w-3" /> Verify
                  </button>
                </div>
              ))}
            </div>
          </div>

          <div className="v-card rounded-2xl p-4">
            <div className="mb-2.5 flex items-center justify-between text-xs font-semibold text-white">
              <span>Alerts &amp; Source Priors</span>
              {alerts.some((a) => a.status === 'open') && (
                <span className="inline-flex items-center gap-1 text-[10px] text-rose-400">
                  <AlertTriangle className="h-3 w-3" /> {alerts.filter((a) => a.status === 'open').length} open
                </span>
              )}
            </div>
            <div className="space-y-1.5 font-mono-tech text-[11px]">
              {reliability.slice(0, 5).map((r) => (
                <div key={r.source_key} className="flex items-center justify-between text-slate-300">
                  <span>{r.source_key}</span>
                  <span className="text-emerald-400">{r.effective_score.toFixed(2)}</span>
                </div>
              ))}
              {reliability.length === 0 && (
                <div className="text-slate-500">Connect API to view live source reliability priors.</div>
              )}
            </div>
          </div>
        </div>
      </div>
    </section>
  )
}
