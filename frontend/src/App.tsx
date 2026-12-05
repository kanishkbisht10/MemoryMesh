import { useEffect, useState } from 'react'
import { BrainCircuit, GitBranch, Layers, ShieldCheck } from 'lucide-react'
import { api } from './api'
import { BenchmarkCard } from './components/BenchmarkCard'
import { CaseExplorer } from './components/CaseExplorer'
import { GraphAndReview } from './components/GraphAndReview'
import { Navbar } from './components/Navbar'
import { ArchitectureFlow, SignalTelemetryStrip } from './components/VeritasShowcaseComponents'
import { WorkbenchCard } from './components/WorkbenchCard'
import type {
  AblationRow,
  ConstraintAlert,
  EdgeRecord,
  EvalSystemRow,
  MemoryNode,
  ReliabilityStat,
  ReviewItem,
} from './types'

function StaticContourBackdrop() {
  // Lightweight static obsidian + cyan contour lines (zero animation/cursor tracking)
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 1200 540"
      className="pointer-events-none absolute inset-x-0 top-0 h-[560px] w-full opacity-35"
      preserveAspectRatio="xMidYMid slice"
    >
      <defs>
        <radialGradient id="cyanGlow" cx="50%" cy="35%" r="55%">
          <stop offset="0%" stopColor="#38bdf8" stopOpacity="0.28" />
          <stop offset="65%" stopColor="#0ea5e9" stopOpacity="0.06" />
          <stop offset="100%" stopColor="#050608" stopOpacity="0" />
        </radialGradient>
      </defs>
      <rect width="1200" height="540" fill="url(#cyanGlow)" />
      {[0, 1, 2, 3, 4, 5, 6].map((i) => (
        <path
          key={i}
          d={`M -40 ${120 + i * 44} C 280 ${40 + i * 26}, 540 ${240 + i * 22}, 860 ${110 + i * 30} S 1140 ${190 + i * 25}, 1260 ${130 + i * 20}`}
          fill="none"
          stroke="#38bdf8"
          strokeOpacity={0.14 + (6 - i) * 0.03}
          strokeWidth="1"
        />
      ))}
    </svg>
  )
}

export function App() {
  const [activeSection, setActiveSection] = useState('playground')
  const [apiOnline, setApiOnline] = useState(false)
  const [memories, setMemories] = useState<MemoryNode[]>([])
  const [edges, setEdges] = useState<EdgeRecord[]>([])
  const [reviewItems, setReviewItems] = useState<ReviewItem[]>([])
  const [alerts, setAlerts] = useState<ConstraintAlert[]>([])
  const [reliability, setReliability] = useState<ReliabilityStat[]>([])
  const [evalTestRows, setEvalTestRows] = useState<EvalSystemRow[] | null>(null)
  const [ablationRows, setAblationRows] = useState<AblationRow[] | null>(null)
  const [longmemRows, setLongmemRows] = useState<Array<Record<string, unknown>> | null>(null)

  const syncStore = async () => {
    try {
      await api.health()
      setApiOnline(true)
      const [memRes, revRes, conRes, relRes, repRes] = await Promise.allSettled([
        api.memories(),
        api.reviewAlerts(),
        api.constraints(),
        api.reliability(),
        api.evalReports(),
      ])
      if (memRes.status === 'fulfilled') {
        setMemories(memRes.value.memories)
        setEdges(memRes.value.edges)
      }
      if (revRes.status === 'fulfilled') {
        setReviewItems(revRes.value.review_items)
      }
      if (conRes.status === 'fulfilled') {
        setAlerts(conRes.value.alerts)
      }
      if (relRes.status === 'fulfilled') {
        setReliability(relRes.value.stats)
      }
      if (repRes.status === 'fulfilled') {
        if (Array.isArray(repRes.value.benchmark_v3_test)) {
          setEvalTestRows(repRes.value.benchmark_v3_test as EvalSystemRow[])
        }
        if (Array.isArray(repRes.value.ablations_v3_dev)) {
          setAblationRows(repRes.value.ablations_v3_dev as AblationRow[])
        }
        if (repRes.value.longmemeval && Array.isArray(repRes.value.longmemeval.reports)) {
          setLongmemRows(repRes.value.longmemeval.reports)
        }
      }
    } catch {
      setApiOnline(false)
    }
  }

  useEffect(() => {
    syncStore()
  }, [])

  useEffect(() => {
    const ids = ['playground', 'pipeline', 'graph', 'benchmarks']
    const onScroll = () => {
      const y = window.scrollY + 180
      for (let i = ids.length - 1; i >= 0; i--) {
        const el = document.getElementById(ids[i])
        if (el && el.offsetTop <= y) {
          setActiveSection(ids[i])
          break
        }
      }
    }
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [])

  const pillars = [
    {
      stage: 'STAGE 01 · EXTRACTION & NORMALIZATION',
      title: 'Structured Claim Extraction',
      desc: 'Splits compound updates into atomic claims, canonicalizes units (15m == 900s) and SemVer, and keeps qualified services distinct.',
      glow: 'stage-glow-cyan',
      accent: 'text-cyan-400',
      bullets: [
        'Extraction F1: 0.993 on unseen benchmark_v3/test',
        'Token-Diff Guard isolates ServerEast vs ServerWest',
        'Optional cached Gemini -> Groq router or offline rules',
      ],
      metric: 'EXTRACT · CANONICALIZE',
    },
    {
      stage: 'STAGE 02 · HYBRID RETRIEVAL & NLI',
      title: 'Conflict & Temporal Filtering',
      desc: 'Fuses BM25 lexical matching with SQLite embeddings via RRF, MiniLM cross-encoder reranking, and an entity candidate safety net.',
      glow: 'stage-glow-violet',
      accent: 'text-violet-400',
      bullets: [
        'Hit@5: 87.1% · MRR: 0.856 across 200 test questions',
        '39/40 (97.5%) on 520-message enterprise stress world',
        'Strict valid_from <= as_of < valid_to interval filter',
      ],
      metric: 'BM25 + RRF + MINILM',
    },
    {
      stage: 'STAGE 03 · DETERMINISTIC SYNTHESIS',
      title: 'Grounded Decisions & Abstention',
      desc: 'Routes updates through REPLACE, COEXIST, MODIFY, DISPUTED, or REJECT, checks cross-entity constraints, and refuses to guess.',
      glow: 'stage-glow-amber',
      accent: 'text-amber-400',
      bullets: [
        'Decision Accuracy: 99.3% · Staleness Error: 2.5%',
        'Abstention Accuracy: 97.7% vs 9.1% StrongRAGReader',
        'SQLite WAL concurrency + Beta source reliability priors',
      ],
      metric: 'CITED VERDICT · ZERO GUESS',
    },
  ]

  return (
    <div id="top" className="min-h-screen bg-[#050608] text-slate-100">
      <Navbar activeSection={activeSection} apiOnline={apiOnline} />

      {/* HERO + IMMEDIATE WORKBENCH */}
      <section className="relative overflow-hidden px-4 pb-16 pt-28 text-center sm:px-6 sm:pt-32">
        <StaticContourBackdrop />

        <div className="relative z-10 mx-auto max-w-4xl">
          <div className="font-mono-tech inline-flex items-center gap-2 rounded-full border border-cyan-500/30 bg-cyan-500/10 px-3 py-1 text-[11px] uppercase tracking-widest text-cyan-300">
            CONFLICT-AWARE AI MEMORY · V3.1 HACKATHON CONSOLE
          </div>

          <h1 className="mx-auto mt-5 max-w-[16ch] text-4xl font-extrabold tracking-tight text-white sm:text-6xl">
            See the truth behind changing state.
          </h1>

          <p className="mx-auto mt-4 max-w-2xl text-sm leading-relaxed text-slate-300 sm:text-base">
            Append-only vector stores serve stale configs alongside current facts. MemoryMesh resolves conflicts
            deterministically, answers with inline citations, and abstains cleanly when evidence is missing.
          </p>

          <div className="font-mono-tech mt-6 flex flex-wrap items-center justify-center gap-x-6 gap-y-2 text-[11px] text-slate-400">
            <span className="inline-flex items-center gap-1.5">
              <ShieldCheck className="h-3.5 w-3.5 text-emerald-400" /> 94.0% Locked Test Accuracy
            </span>
            <span className="inline-flex items-center gap-1.5">
              <BrainCircuit className="h-3.5 w-3.5 text-cyan-400" /> 97.7% Abstention Accuracy
            </span>
            <span className="inline-flex items-center gap-1.5">
              <Layers className="h-3.5 w-3.5 text-violet-400" /> 2.5% Staleness Error
            </span>
            <span className="inline-flex items-center gap-1.5">
              <GitBranch className="h-3.5 w-3.5 text-amber-400" /> Local SQLite WAL + MCP
            </span>
          </div>

          <div className="mt-10">
            <WorkbenchCard apiOnline={apiOnline} onDataChanged={syncStore} />
          </div>
        </div>
      </section>

      {/* 6-CARD TELEMETRY PRIMITIVES */}
      <SignalTelemetryStrip />

      {/* 3-STAGE PIPELINE CARDS (Veritas-style three pillars without mouse-tilt JS) */}
      <section id="pipeline" className="mx-auto max-w-6xl px-4 py-12 sm:px-6">
        <div className="mb-10 text-center">
          <p className="font-mono-tech text-[11px] uppercase tracking-[0.2em] text-cyan-400">
            CONFLICT RESOLUTION ENGINE
          </p>
          <h2 className="mt-2 text-2xl font-bold tracking-tight text-white sm:text-4xl">
            Three deterministic pillars of grounded memory.
          </h2>
        </div>

        <div className="grid grid-cols-1 gap-5 md:grid-cols-3">
          {pillars.map((p) => (
            <div key={p.stage} className="v-card relative flex flex-col justify-between overflow-hidden rounded-2xl p-6">
              <div>
                <div className={`font-mono-tech text-[10px] uppercase tracking-widest ${p.accent}`}>
                  {p.stage}
                </div>
                <h3 className="mt-2 text-lg font-bold text-white">{p.title}</h3>
                <p className="mt-2 text-xs leading-relaxed text-slate-400">{p.desc}</p>

                <ul className="mt-5 space-y-2 text-xs text-slate-300">
                  {p.bullets.map((b) => (
                    <li key={b} className="flex items-start gap-2">
                      <span className={`mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-current ${p.accent}`} />
                      <span>{b}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <div className={`${p.glow} -mx-6 -mb-6 mt-8 border-t border-white/10 px-6 py-4`}>
                <div className="font-mono-tech text-[11px] text-slate-300">{p.metric}</div>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* ARCHITECTURE FLOW + AUDITABLE CASE EXPLORER */}
      <ArchitectureFlow />
      <CaseExplorer />

      {/* LIVE MEMORY GRAPH & REVIEW QUEUE */}
      <GraphAndReview
        memories={memories}
        edges={edges}
        reviewItems={reviewItems}
        alerts={alerts}
        reliability={reliability}
        apiOnline={apiOnline}
        onRefresh={syncStore}
      />

      {/* VERIFIED BENCHMARK CARD */}
      <BenchmarkCard
        evalTestRows={evalTestRows}
        ablationRows={ablationRows}
        longmemRows={longmemRows}
      />

      {/* COMPACT FOOTER */}
      <footer className="border-t border-white/10 py-8">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-4 text-xs text-slate-400 sm:px-6">
          <div className="font-mono-tech">
            MemoryMesh v3.1 &middot; SQLite WAL + NetworkX + CrossEncoder &middot;{' '}
            <span className={apiOnline ? 'text-emerald-400' : 'text-slate-500'}>
              {apiOnline ? '● store live' : '● offline mode'}
            </span>
          </div>
          <div className="flex items-center gap-4">
            <a
              href="http://127.0.0.1:8000/docs"
              target="_blank"
              rel="noreferrer"
              className="hover:text-white"
            >
              FastAPI /docs &nearr;
            </a>
            <a
              href="https://github.com/kanishkbisht10/MemoryMesh"
              target="_blank"
              rel="noreferrer"
              className="hover:text-white"
            >
              GitHub &nearr;
            </a>
          </div>
        </div>
      </footer>
    </div>
  )
}

export default App
