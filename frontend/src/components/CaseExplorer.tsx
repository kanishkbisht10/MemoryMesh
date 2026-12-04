import { useState } from 'react'
import { CheckCircle2, ShieldAlert, XCircle } from 'lucide-react'

interface CaseStudy {
  id: string
  tab: string
  title: string
  subtitle: string
  verdict: string
  verdictColor: string
  confidence: string
  metaRight: string
  claims: Array<{ text: string; note: string; source: string; state: 'active' | 'stale' | 'disputed' }>
  signals: Array<{ name: string; detail: string; pill: string; tone: 'emerald' | 'rose' | 'amber' | 'cyan' }>
}

const CASES: CaseStudy[] = [
  {
    id: 'upgrade',
    tab: 'Version Upgrade',
    title: 'ServerA runtime upgrade from Python 3.10 to 3.12',
    subtitle: 'Sequential architecture doc updates with downstream BillingAPI dependency.',
    verdict: 'REPLACED',
    verdictColor: 'text-emerald-400',
    confidence: '97% confidence',
    metaRight: '0 STALE LEAKS',
    claims: [
      {
        text: 'ServerA uses Python 3.10 across global runtime.',
        note: 'Closed cleanly on upgrade (valid_to = 2026-02-01)',
        source: 'official_doc · Jan 10',
        state: 'stale',
      },
      {
        text: 'ServerA upgraded to Python 3.12 in global.',
        note: 'Active current node; BillingAPI flagged needs_review=true',
        source: 'official_doc · Mar 01',
        state: 'active',
      },
    ],
    signals: [
      { name: 'Deterministic SemVer Rule', detail: '3.12 != 3.10 -> classified as UPDATE', pill: 'REPLACE', tone: 'emerald' },
      { name: 'Graph Dependency Propagation', detail: 'BillingAPI depends_on ServerA flagged for verification', pill: 'FLAGGED', tone: 'amber' },
      { name: 'Grounded Answer Check', detail: 'As-Of 2026-01-20 returns 3.10; Latest returns 3.12', pill: 'VERIFIED', tone: 'cyan' },
    ],
  },
  {
    id: 'coexist',
    tab: 'Env Coexist',
    title: 'ServerB runs distinct Python versions across prod & staging',
    subtitle: 'Environment-scoped claims isolated without false contradiction.',
    verdict: 'COEXIST',
    verdictColor: 'text-cyan-300',
    confidence: '96% confidence',
    metaRight: 'CONTEXT ISOLATED',
    claims: [
      {
        text: 'ServerB runs Python 3.11 in production.',
        note: 'Active strictly under [prod] context partition',
        source: 'official_doc · Feb 01',
        state: 'active',
      },
      {
        text: 'ServerB runs Python 3.13 in staging.',
        note: 'Active strictly under [staging] context partition',
        source: 'ci_cd_log · Feb 02',
        state: 'active',
      },
    ],
    signals: [
      { name: 'Context Partitioning', detail: 'prod scope != staging scope before NLI comparison', pill: 'COEXIST', tone: 'cyan' },
      { name: 'Retrieval Filter Alignment', detail: 'Prod queries never leak staging Python 3.13', pill: 'ZERO LEAK', tone: 'emerald' },
      { name: 'Semantic Qualifier Guard', detail: 'ServerEast / ServerWest stay strictly separate', pill: 'ISOLATED', tone: 'cyan' },
    ],
  },
  {
    id: 'rumor',
    tab: 'Slack Rumor',
    title: 'Unverified Slack rumor attempting to downgrade ServerA',
    subtitle: 'Low-reliability chat message contradicting active official documentation.',
    verdict: 'REJECTED',
    verdictColor: 'text-rose-400',
    confidence: '95% protection',
    metaRight: 'RUMOR QUARANTINED',
    claims: [
      {
        text: 'Heard ServerA is still stuck on Python 3.9.',
        note: 'Blocked before entering active state; logged in decision_log',
        source: 'slack_message (0.52)',
        state: 'stale',
      },
      {
        text: 'Active graph truth remains Python 3.12.',
        note: 'Protected by higher source reliability (0.95 >= 0.52)',
        source: 'official_doc (0.95)',
        state: 'active',
      },
    ],
    signals: [
      { name: 'Source Authority Gate', detail: 'slack_message (0.52) cannot override official_doc (0.95)', pill: 'REJECT', tone: 'rose' },
      { name: 'Immutable Decision Log', detail: 'Rejection audit record preserved without mutating graph', pill: 'AUDITED', tone: 'emerald' },
      { name: 'Retrieval Safety', detail: 'Rejected node excluded from vector/BM25 answer candidates', pill: 'PROTECTED', tone: 'emerald' },
    ],
  },
  {
    id: 'dispute',
    tab: 'Equal Dispute',
    title: 'Equal-reliability teams claiming AuthService ownership',
    subtitle: 'Close timestamps and comparable source priors trigger safe human review.',
    verdict: 'DISPUTED',
    verdictColor: 'text-amber-400',
    confidence: 'requires review',
    metaRight: 'CITES BOTH SIDES',
    claims: [
      {
        text: 'Platform Team owns AuthService.',
        note: 'Marked status=disputed with contradicts edge',
        source: 'engineering_email (0.82)',
        state: 'disputed',
      },
      {
        text: 'Security Team owns AuthService.',
        note: 'Queued for human winner selection in Review Queue',
        source: 'jira_ticket (0.80)',
        state: 'disputed',
      },
    ],
    signals: [
      { name: 'Peer Contradiction Check', detail: 'NLI detected mutual exclusion with delta_t < 24h', pill: 'DISPUTED', tone: 'amber' },
      { name: 'Abstention / Disclosure Guard', detail: 'Synthesizer reports both candidates + needs_review=true', pill: 'SAFE ANSWER', tone: 'cyan' },
      { name: 'Beta Reliability Feedback', detail: 'Human resolution updates source Beta(alpha, beta) priors', pill: 'GOVERNED', tone: 'emerald' },
    ],
  },
]

const PILL_TONE: Record<string, string> = {
  emerald: 'border-emerald-500/35 bg-emerald-500/10 text-emerald-400',
  rose: 'border-rose-500/35 bg-rose-500/10 text-rose-400',
  amber: 'border-amber-500/35 bg-amber-500/10 text-amber-400',
  cyan: 'border-cyan-500/35 bg-cyan-500/10 text-cyan-300',
}

export function CaseExplorer() {
  const [activeId, setActiveId] = useState(CASES[0].id)
  const active = CASES.find((c) => c.id === activeId) ?? CASES[0]

  return (
    <section className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
      <div className="v-card overflow-hidden rounded-2xl p-5 sm:p-7">
        <div className="flex flex-wrap items-center justify-between gap-4 border-b border-white/10 pb-5">
          <div>
            <div className="font-mono-tech flex items-center gap-2 text-[10px] uppercase tracking-[0.2em] text-slate-400">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
              AUDITABLE CASE WALKTHROUGH &middot; DETERMINISTIC ENGINE
            </div>
            <h3 className="mt-1.5 text-xl font-bold text-white sm:text-2xl">
              Inspect how MemoryMesh handles real state transitions
            </h3>
          </div>

          <div className="flex flex-wrap gap-1 rounded-full border border-white/10 bg-[#07080c] p-1">
            {CASES.map((c) => (
              <button
                key={c.id}
                type="button"
                onClick={() => setActiveId(c.id)}
                className={`cursor-pointer rounded-full px-3 py-1 text-xs font-medium transition-colors ${
                  c.id === activeId ? 'bg-white text-[#050608]' : 'text-slate-400 hover:text-white'
                }`}
              >
                {c.tab}
              </button>
            ))}
          </div>
        </div>

        {/* Verdict Header */}
        <div className="v-card-inner mt-5 flex flex-wrap items-center justify-between gap-4 rounded-xl p-4 sm:p-5">
          <div>
            <div className="font-mono-tech text-[10px] uppercase tracking-wider text-slate-500">
              SCENARIO TRACE
            </div>
            <div className="mt-1 text-base font-semibold text-white">{active.title}</div>
            <div className="mt-0.5 text-xs text-slate-400">{active.subtitle}</div>
          </div>

          <div className="text-left sm:text-right">
            <div className="font-mono-tech text-[10px] uppercase tracking-wider text-slate-500">
              DECISION VERDICT
            </div>
            <div className="mt-0.5 flex items-baseline gap-2 sm:justify-end">
              <span className={`text-xl font-bold ${active.verdictColor}`}>{active.verdict}</span>
              <span className="font-mono-tech text-xs text-slate-400">{active.confidence}</span>
            </div>
            <div className="font-mono-tech mt-1 text-[10px] text-emerald-400">{active.metaRight}</div>
          </div>
        </div>

        {/* Two-Column Claims & Resolution Signals */}
        <div className="mt-5 grid grid-cols-1 gap-4 lg:grid-cols-2">
          <div className="v-card-inner rounded-xl p-4">
            <div className="mb-3 flex items-center justify-between text-xs font-semibold text-slate-200">
              <span>Timeline Claims &amp; Provenance</span>
              <span className="font-mono-tech text-[10px] text-slate-500">VALIDITY STATE</span>
            </div>
            <div className="space-y-2.5">
              {active.claims.map((cl) => (
                <div
                  key={cl.text}
                  className="flex items-start gap-2.5 rounded-lg border border-white/8 bg-[#080a0f] p-3 text-xs"
                >
                  {cl.state === 'active' ? (
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
                  ) : cl.state === 'disputed' ? (
                    <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
                  ) : (
                    <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
                  )}
                  <div className="min-w-0">
                    <div className="font-medium text-white">{cl.text}</div>
                    <div className="mt-1 text-[11px] text-slate-400">{cl.note}</div>
                    <div className="font-mono-tech mt-1 text-[10px] text-slate-500">{cl.source}</div>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="v-card-inner rounded-xl p-4">
            <div className="mb-3 flex items-center justify-between text-xs font-semibold text-slate-200">
              <span>Decision Engine Signals</span>
              <span className="font-mono-tech text-[10px] text-slate-500">RULE + NLI</span>
            </div>
            <div className="space-y-2.5">
              {active.signals.map((sig) => (
                <div
                  key={sig.name}
                  className="flex items-start justify-between gap-3 rounded-lg border border-white/8 bg-[#080a0f] p-3 text-xs"
                >
                  <div>
                    <div className="font-medium text-white">{sig.name}</div>
                    <div className="mt-1 font-mono-tech text-[11px] text-slate-400">{sig.detail}</div>
                  </div>
                  <span
                    className={`font-mono-tech shrink-0 rounded border px-2 py-0.5 text-[10px] font-medium ${
                      PILL_TONE[sig.tone]
                    }`}
                  >
                    {sig.pill}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </section>
  )
}
