const SIGNALS = [
  {
    tag: 'MULTI-CLAIM SPLITTER',
    badge: '0.993 F1',
    badgeClass: 'border-emerald-500/35 bg-emerald-500/10 text-emerald-400',
    title: 'Compound Update Decomposition',
    desc: 'Splits chained engineering updates into atomic claims while rejecting noisy distractor text.',
    footerLeft: 'BENCHMARK_V3/TEST',
    footerRight: 'F1 0.993',
    bars: [55, 80, 68, 95, 88, 100, 92, 99],
  },
  {
    tag: 'ENTITY ISOLATION',
    badge: 'TOKEN_DIFF',
    badgeClass: 'border-cyan-500/35 bg-cyan-500/10 text-cyan-300',
    title: 'Qualified Name Safety',
    desc: 'Keeps ServerEast / ServerWest and AuthAlpha / AuthBeta strictly distinct across merges.',
    footerLeft: 'QUALIFIER GUARD',
    footerRight: '100% EXACT',
    bars: [90, 40, 92, 35, 95, 42, 98, 96],
  },
  {
    tag: 'VALUE CANONICALIZER',
    badge: 'NORMALIZED',
    badgeClass: 'border-violet-500/35 bg-violet-500/10 text-violet-300',
    title: 'Units & SemVer Equivalence',
    desc: 'Maps "15 minutes" to "900 seconds" and "Python v3.12" to "Python 3.12" before matching.',
    footerLeft: 'DETERMINISTIC',
    footerRight: '15m == 900s',
    bars: [60, 60, 85, 85, 92, 92, 100, 100],
  },
  {
    tag: 'TEMPORAL GRAPH',
    badge: 'AS-OF SAFE',
    badgeClass: 'border-amber-500/35 bg-amber-500/10 text-amber-400',
    title: 'Bounded Validity Windows',
    desc: 'Closes valid_to on superseded facts and traverses historical snapshots deterministically.',
    footerLeft: 'STALENESS',
    footerRight: '2.5% ERROR',
    bars: [100, 75, 50, 30, 22, 15, 10, 8],
  },
  {
    tag: 'ABSTENTION GUARD',
    badge: 'VERIFIED',
    badgeClass: 'border-emerald-500/35 bg-emerald-500/10 text-emerald-400',
    title: 'Zero-Guess Citation Policy',
    desc: 'Verifies answer entities & numbers against retrieved citations or explicitly returns unknown.',
    footerLeft: 'ABSTENTION',
    footerRight: '97.7% ACC',
    bars: [72, 78, 84, 89, 93, 96, 97, 98],
  },
  {
    tag: 'STRESS SCALE',
    badge: '520 MSGS',
    badgeClass: 'border-cyan-500/35 bg-cyan-500/10 text-cyan-300',
    title: 'Entity-Indexed Safety Net',
    desc: 'Preserves matching subject nodes cleanly even when distractor chatter fills vector top-30.',
    footerLeft: 'STRESS WORLD',
    footerRight: '39/40 (97.5%)',
    bars: [45, 52, 61, 74, 88, 94, 96, 98],
  },
]

export function SignalTelemetryStrip() {
  return (
    <section className="mx-auto max-w-6xl px-4 py-12 sm:px-6">
      <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="font-mono-tech text-[11px] uppercase tracking-[0.2em] text-cyan-400">
            VERIFICATION SIGNALS &middot; 6 GUARANTEES
          </p>
          <h2 className="mt-1.5 text-2xl font-bold tracking-tight text-white sm:text-3xl">
            Lightweight primitives behind every verdict
          </h2>
        </div>
        <span className="font-mono-tech text-[11px] text-slate-500">
          Zero runtime LLM calls required for deterministic pipeline
        </span>
      </div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
        {SIGNALS.map((s) => (
          <div key={s.tag} className="v-card flex flex-col justify-between rounded-2xl p-5">
            <div>
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono-tech rounded border border-white/10 bg-white/[0.03] px-2 py-0.5 text-[10px] text-slate-300">
                  {s.tag}
                </span>
                <span className={`font-mono-tech rounded border px-2 py-0.5 text-[10px] ${s.badgeClass}`}>
                  {s.badge}
                </span>
              </div>

              {/* Crisp minimal SVG telemetry bars */}
              <div className="my-4 flex h-12 items-end gap-1.5 rounded-lg border border-white/6 bg-[#07090e] px-3 py-2">
                {s.bars.map((h, i) => (
                  <div
                    key={i}
                    className="flex-1 rounded-t bg-cyan-400/55"
                    style={{ height: `${Math.max(12, h)}%`, opacity: 0.45 + i * 0.07 }}
                  />
                ))}
              </div>

              <h3 className="text-sm font-semibold text-white">{s.title}</h3>
              <p className="mt-1 text-xs leading-relaxed text-slate-400">{s.desc}</p>
            </div>

            <div className="font-mono-tech mt-4 flex items-center justify-between border-t border-white/8 pt-3 text-[10px] text-slate-500">
              <span>{s.footerLeft}</span>
              <span className="text-slate-300">{s.footerRight}</span>
            </div>
          </div>
        ))}
      </div>
    </section>
  )
}

export function ArchitectureFlow() {
  const nodes = [
    {
      step: 'INGEST · 01',
      title: 'Claim Extractor',
      sub: 'Rules + FreeLLMRouter',
      accent: 'border-cyan-500/40',
      bar: 'bg-cyan-400',
      stat: 'F1 0.993',
    },
    {
      step: 'NORMALIZE · 02',
      title: 'Token-Diff & Units',
      sub: 'MiniLM + Canonicalizer',
      accent: 'border-violet-500/40',
      bar: 'bg-violet-400',
      stat: 'Isolated',
    },
    {
      step: 'DECIDE · 03',
      title: 'Policy & NLI Engine',
      sub: 'DeBERTa + Constraints',
      accent: 'border-amber-500/40',
      bar: 'bg-amber-400',
      stat: 'Acc 99.3%',
    },
    {
      step: 'ANSWER · 04',
      title: 'Grounded Synthesizer',
      sub: 'RRF + Cross-Encoder',
      accent: 'border-emerald-500/40',
      bar: 'bg-emerald-400',
      stat: 'Abstain 97.7%',
    },
  ]

  return (
    <section className="mx-auto max-w-6xl px-4 py-12 sm:px-6">
      <div className="v-card rounded-2xl p-6">
        <div className="mb-6 flex flex-wrap items-center justify-between gap-2">
          <div>
            <div className="font-mono-tech text-[10px] uppercase tracking-[0.2em] text-cyan-400">
              SYSTEM ARCHITECTURE FLOW
            </div>
            <h3 className="mt-1 text-xl font-bold text-white">End-to-End Deterministic DAG</h3>
          </div>
          <span className="font-mono-tech rounded border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-1 text-[10px] text-emerald-400">
            SQLite WAL Schema v6 &middot; NetworkX MultiDiGraph
          </span>
        </div>

        <div className="grid grid-cols-1 items-center gap-3 md:grid-cols-4">
          {nodes.map((n, idx) => (
            <div key={n.step} className="relative flex items-center gap-2">
              <div className={`v-card-inner w-full rounded-xl border p-4 ${n.accent}`}>
                <div className="flex items-center justify-between font-mono-tech text-[10px] text-slate-400">
                  <span>{n.step}</span>
                  <span className="text-emerald-400">● active</span>
                </div>
                <div className="mt-1.5 text-sm font-semibold text-white">{n.title}</div>
                <div className="font-mono-tech text-[11px] text-slate-400">{n.sub}</div>
                <div className="mt-3 h-1.5 w-full overflow-hidden rounded-full bg-white/8">
                  <div className={`h-full w-4/5 rounded-full ${n.bar}`} />
                </div>
                <div className="font-mono-tech mt-2 text-right text-[10px] text-slate-300">{n.stat}</div>
              </div>
              {idx < nodes.length - 1 && (
                <span className="font-mono-tech hidden shrink-0 text-sm text-cyan-400/70 md:inline">
                  &rarr;
                </span>
              )}
            </div>
          ))}
        </div>
      </div>
    </section>
  )
}
