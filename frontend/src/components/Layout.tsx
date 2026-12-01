import { NavLink, Outlet } from 'react-router-dom'

const nav = [
  { to: '/', label: 'Dashboard' },
  { to: '/create', label: 'Create Lesson' },
  { to: '/library', label: 'Lesson Library' },
]

export default function Layout() {
  return (
    <div className="min-h-screen bg-[var(--bg)] text-[var(--text)]">
      <header className="border-b border-[var(--border)] bg-[var(--surface)]/90 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
          <div>
            <div className="text-sm font-medium tracking-wide text-[var(--teal)]">Swecha Vachik</div>
            <div className="text-xl font-semibold">Vachik Classroom</div>
          </div>
          <nav className="flex gap-2">
            {nav.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === '/'}
                className={({ isActive }) =>
                  `rounded-full px-4 py-2 text-sm transition ${isActive ? 'bg-[var(--teal-soft)] text-[var(--teal)]' : 'text-[var(--muted)] hover:bg-[var(--surface-muted)]'}`
                }
              >
                {item.label}
              </NavLink>
            ))}
          </nav>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-6 py-8">
        <Outlet />
      </main>
      <footer className="border-t border-[var(--border)] bg-[var(--surface)]">
        <div className="mx-auto max-w-6xl px-6 py-6 text-sm text-[var(--muted)]">
          <div className="font-medium text-[var(--text)]">Vachik Spanda by Swecha / VISWAM.AI</div>
          <div className="mt-1">
            English: <span className="text-[var(--text)]">vachik-spanda-english-5M</span> (Apache-2.0) ·
            Telugu: <span className="text-[var(--text)]">vachik-spanda-telugu-callcentre-5M</span> (CC-BY-4.0).
            16 kHz mono WAV. No translation between languages.
          </div>
        </div>
      </footer>
    </div>
  )
}
