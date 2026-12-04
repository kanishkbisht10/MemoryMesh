import { useState } from 'react'
import { ShieldCheck } from 'lucide-react'
import type { AblationRow, EvalSystemRow } from '../types'
import { LONGMEMEVAL_FALLBACK, V31_ABLATIONS_FALLBACK, V31_TEST_FALLBACK } from '../data/benchmarks'

interface BenchmarkCardProps {
  evalTestRows: EvalSystemRow[] | null
  ablationRows: AblationRow[] | null
  longmemRows: Array<Record<string, unknown>> | null
}

export function BenchmarkCard({ evalTestRows, ablationRows, longmemRows }: BenchmarkCardProps) {
  const [tab, setTab] = useState<'test' | 'ablations' | 'longmemeval'>('test')

  const testRows = evalTestRows && evalTestRows.length > 0 ? evalTestRows : V31_TEST_FALLBACK
  const ablations = ablationRows && ablationRows.length > 0 ? ablationRows : V31_ABLATIONS_FALLBACK
  const lme =
    longmemRows && longmemRows.length > 0
      ? longmemRows
      : (LONGMEMEVAL_FALLBACK as Array<Record<string, unknown>>)

  const mmTest = testRows.find((r) => r.system === 'memorymesh') ?? V31_TEST_FALLBACK[0]
  const readerTest = testRows.find((r) => r.system === 'strong_rag_reader') ?? V31_TEST_FALLBACK[1]
  const naiveTest = testRows.find((r) => r.system === 'naive_rag') ?? V31_TEST_FALLBACK[3]
  const bm25Test = testRows.find((r) => r.system === 'bm25') ?? V31_TEST_FALLBACK[5]

  return (
    <section id="benchmarks" className="mx-auto max-w-5xl px-4 py-16 sm:px-6">
      <div className="mb-8 text-center">
        <p className="font-mono-tech text-[11px] uppercase tracking-[0.2em] text-cyan-400">
          EMPIRICAL EVALUATION · ZERO TEST-SET TUNING
        </p>
        <h2 className="mt-2 text-2xl font-bold tracking-tight text-white sm:text-4xl">
          Tested on unseen multi-world benchmarks.
        </h2>
        <p className="mx-auto mt-2 max-w-2xl text-sm text-slate-400">
          Offline deterministic accuracy with 95% Wilson confidence intervals across 200 locked questions, 11
          ablations, and a 50-instance LongMemEval subset.
        </p>
      </div>

      {/* Veritas-style benchmark card with white pill switcher & green vs rose comparison bars */}
      <div className="v-card rounded-2xl p-6 sm:p-8">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="font-mono-tech text-[11px] uppercase tracking-wider text-slate-400">
              BENCHMARK RESULTS · {tab === 'test' ? 'BENCHMARK_V3/TEST' : tab === 'ablations' ? 'ABLATIONS (DEV)' : 'LONGMEMEVAL (OFFLINE)'}
            </div>
            <div className="mt-2 text-xl font-bold text-white sm:text-2xl">
              {tab === 'test'
                ? '94.0% Accuracy vs. 61.5% StrongRAGReader'
                : tab === 'ablations'
                  ? 'Answer Synthesis (-9.0%) & BM25 Only (-8.5%) Drive Gains'
                  : '32.0% StrongRAG vs. 92.0% Clean Abstention (Offline)'}
            </div>
          </div>

          <div className="flex items-center gap-1 rounded-full border border-white/10 bg-[#07080c] p-1">
            {[
              { id: 'test' as const, label: 'Locked Test (200q)' },
              { id: 'ablations' as const, label: 'Ablations' },
              { id: 'longmemeval' as const, label: 'LongMemEval' },
            ].map((b) => (
              <button
                key={b.id}
                type="button"
                onClick={() => setTab(b.id)}
                className={`cursor-pointer rounded-full px-3 py-1 text-xs font-medium transition-colors ${
                  tab === b.id ? 'bg-white text-[#050608]' : 'text-slate-400 hover:text-white'
                }`}
              >
                {b.label}
              </button>
            ))}
          </div>
        </div>

        {tab === 'test' && (
          <div className="mt-8 space-y-6">
            <div className="space-y-4">
              {[
                {
                  name: 'MemoryMesh v3.1 (Graph + Rules + Citations)',
                  pct: mmTest.metrics.qa_accuracy * 100,
                  sub: `95% CI [${((mmTest.metrics.qa_ci_95?.[0] ?? 0.898) * 100).toFixed(1)}%, ${((mmTest.metrics.qa_ci_95?.[1] ?? 0.965) * 100).toFixed(1)}%] · Abstention ${((mmTest.metrics.abstention_accuracy ?? 0.977) * 100).toFixed(1)}% · Staleness ${(mmTest.metrics.staleness_error * 100).toFixed(1)}%`,
                  bar: 'bg-emerald-400',
                  text: 'text-emerald-400',
                },
                {
                  name: 'StrongRAGReader (BM25 + Dense + Rerank + Reader)',
                  pct: readerTest.metrics.qa_accuracy * 100,
                  sub: `Abstention ${((readerTest.metrics.abstention_accuracy ?? 0.091) * 100).toFixed(1)}% · Stress World (520 msgs): 45.0% vs 97.5% MemoryMesh`,
                  bar: 'bg-cyan-400',
                  text: 'text-cyan-300',
                },
                {
                  name: 'Naive Append-Only RAG (Dense)',
                  pct: naiveTest.metrics.qa_accuracy * 100,
                  sub: `Staleness ${(naiveTest.metrics.staleness_error * 100).toFixed(1)}% · Returns obsolete configs alongside current facts`,
                  bar: 'bg-rose-400/80',
                  text: 'text-rose-400',
                },
                {
                  name: 'BM25 Lexical Only',
                  pct: bm25Test.metrics.qa_accuracy * 100,
                  sub: `Staleness ${(bm25Test.metrics.staleness_error * 100).toFixed(1)}% · Fails paraphrases & temporal updates`,
                  bar: 'bg-rose-400/60',
                  text: 'text-rose-400',
                },
              ].map((row) => (
                <div key={row.name}>
                  <div className="flex items-center justify-between text-xs sm:text-sm">
                    <span className="font-medium text-slate-200">{row.name}</span>
                    <span className={`font-mono-tech font-semibold ${row.text}`}>
                      {row.pct.toFixed(1)}% Accuracy
                    </span>
                  </div>
                  <div className="mt-2 h-2.5 w-full overflow-hidden rounded-full bg-white/8">
                    <div className={`h-full rounded-full ${row.bar}`} style={{ width: `${row.pct}%` }} />
                  </div>
                  <div className="font-mono-tech mt-1.5 text-[11px] text-slate-500">{row.sub}</div>
                </div>
              ))}
            </div>

            <div className="v-card-inner rounded-xl p-4">
              <div className="font-mono-tech text-[11px] uppercase tracking-wider text-slate-400">
                FAILURE MODE ANALYSIS · UNSEEN 520-MESSAGE STRESS WORLD
              </div>
              <p className="mt-1.5 text-xs leading-relaxed text-slate-300">
                Even with a timestamp-aware reader over cross-encoder top-5 chunks, distractor chatter pushes
                StrongRAGReader down to <span className="font-mono-tech text-rose-400">45.0%</span> on 520-message
                worlds. MemoryMesh&apos;s entity-indexed safety net + deterministic decision log holds{' '}
                <span className="font-mono-tech text-emerald-400">39/40 (97.5%)</span>.
              </p>
              <div className="mt-3 flex items-center gap-2 font-mono-tech text-xs text-emerald-400">
                <ShieldCheck className="h-4 w-4" /> Every answer carries inline citations or explicit unknown
                abstention.
              </div>
            </div>
          </div>
        )}

        {tab === 'ablations' && (
          <div className="mt-6 space-y-2.5 font-mono-tech text-xs">
            {ablations.map((a, idx) => {
              const base = ablations[0]?.qa_accuracy ?? a.qa_accuracy
              const delta = (a.qa_accuracy - base) * 100
              return (
                <div
                  key={a.variant}
                  className="v-card-inner flex flex-wrap items-center justify-between gap-2 rounded-xl px-4 py-2.5"
                >
                  <span className={idx === 0 ? 'font-semibold text-cyan-300' : 'text-slate-200'}>
                    {a.variant}
                  </span>
                  <div className="flex items-center gap-4">
                    <span className="text-slate-300">
                      {a.qa_correct}/{a.total_questions} ({(a.qa_accuracy * 100).toFixed(1)}%)
                    </span>
                    <span className={delta < 0 ? 'text-rose-400' : 'text-emerald-400'}>
                      {delta >= 0 ? `+${delta.toFixed(1)}%` : `${delta.toFixed(1)}%`}
                    </span>
                  </div>
                </div>
              )
            })}
          </div>
        )}

        {tab === 'longmemeval' && (
          <div className="mt-6 space-y-4">
            <div className="v-card-inner rounded-xl p-4 text-xs leading-relaxed text-slate-300">
              <strong className="text-white">Honest Domain Boundary:</strong> LongMemEval consists of open-domain user
              dialogues rather than engineering state updates. Running offline without Gemini/Groq API keys, MemoryMesh
              cleanly abstains (<span className="font-mono-tech text-emerald-400">92.0% unknown</span>) instead of
              fabricating corrupted graph claims.
            </div>
            <div className="space-y-2 font-mono-tech text-xs">
              {lme.map((r) => (
                <div
                  key={String(r.system)}
                  className="v-card-inner flex items-center justify-between rounded-xl px-4 py-2.5"
                >
                  <span className="text-white">{String(r.system)}</span>
                  <span className="text-slate-300">
                    {String(r.qa_correct)}/{String(r.total_questions)} ({(Number(r.qa_accuracy) * 100).toFixed(1)}%) ·
                    abstention {(Number(r.abstention_rate) * 100).toFixed(1)}%
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </section>
  )
}
