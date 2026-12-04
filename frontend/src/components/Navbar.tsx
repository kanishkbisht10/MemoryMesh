import { ArrowUpRight } from 'lucide-react'

interface NavbarProps {
  activeSection: string
  apiOnline: boolean
}

export function MemoryMeshIcon() {
  return (
    <span className="inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-full border border-cyan-400/40 bg-cyan-500/10">
      <svg width="15" height="15" viewBox="0 0 24 24" fill="none" aria-hidden="true">
        <path
          d="M12 3L20 7V13C20 17.5 16.6 20.8 12 22C7.4 20.8 4 17.5 4 13V7L12 3Z"
          stroke="#38bdf8"
          strokeWidth="1.8"
          strokeLinejoin="round"
        />
        <circle cx="9" cy="11.5" r="1.6" fill="#f8fafc" />
        <circle cx="15" cy="11.5" r="1.6" fill="#38bdf8" />
        <circle cx="12" cy="15.5" r="1.6" fill="#10b981" />
        <line x1="9" y1="11.5" x2="15" y2="11.5" stroke="#94a3b8" strokeWidth="1.2" />
        <line x1="9" y1="11.5" x2="12" y2="15.5" stroke="#94a3b8" strokeWidth="1.2" />
        <line x1="15" y1="11.5" x2="12" y2="15.5" stroke="#94a3b8" strokeWidth="1.2" />
      </svg>
    </span>
  )
}

export function Navbar({ activeSection, apiOnline }: NavbarProps) {
  const links = [
    { id: 'playground', label: 'Workbench' },
    { id: 'pipeline', label: 'Pipeline' },
    { id: 'graph', label: 'Graph' },
    { id: 'benchmarks', label: 'Benchmarks' },
  ]

  return (
    <header className="fixed inset-x-0 top-4 z-40 flex justify-center px-4">
      <div className="flex w-full max-w-4xl items-center justify-between gap-3 rounded-full border border-white/12 bg-[#090b10]/85 px-3 py-1.5 backdrop-blur-xl sm:px-4">
        <a href="#top" className="flex shrink-0 items-center gap-2 text-sm font-semibold tracking-tight text-white">
          <MemoryMeshIcon />
          <span>MemoryMesh</span>
          <span
            className={`hidden h-1.5 w-1.5 rounded-full sm:inline-block ${
              apiOnline ? 'bg-emerald-400' : 'bg-amber-400'
            }`}
            title={apiOnline ? 'FastAPI live' : 'Offline preview'}
          />
        </a>

        <nav className="hidden items-center gap-1 sm:flex">
          {links.map((item) => {
            const active = activeSection === item.id
            return (
              <a
                key={item.id}
                href={`#${item.id}`}
                className={`font-mono-tech rounded-full px-3 py-1 text-xs transition-colors ${
                  active
                    ? 'border border-cyan-400/40 bg-cyan-500/10 text-cyan-300'
                    : 'border border-transparent text-slate-400 hover:text-white'
                }`}
              >
                {item.label}
              </a>
            )
          })}
        </nav>

        <a
          href="#playground"
          className="inline-flex shrink-0 items-center gap-1 rounded-full bg-white px-3.5 py-1.5 text-xs font-semibold text-[#050608] transition-colors hover:bg-slate-200"
        >
          Live Demo <ArrowUpRight className="h-3.5 w-3.5" />
        </a>
      </div>
    </header>
  )
}
