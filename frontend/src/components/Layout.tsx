import { useState } from 'react'
import { NavLink, Outlet } from 'react-router-dom'

const nav = [
  { to: '/', label: 'Dashboard' },
  { to: '/create', label: 'Create Lesson' },
  { to: '/library', label: 'Lesson Library' },
]

export default function Layout() {
  const [menuOpen, setMenuOpen] = useState(false)

  return (
    <div className="min-h-screen bg-[var(--bg)] text-[var(--text)]">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-white focus:px-4 focus:py-2 focus:text-[var(--teal)]"
      >
        Skip to content
      </a>
      <header className="sticky top-0 z-40 border-b border-[var(--border)] bg-[var(--surface)]/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-4 sm:px-6 lg:px-8">
          <div className="min-w-0">
            <div className="text-xs font-medium tracking-wide text-[var(--teal)] sm:text-sm">
              Swecha Vachik
            </div>
            <div className="truncate text-lg font-semibold sm:text-xl">Vachik Classroom</div>
          </div>

          <button
            type="button"
            className="inline-flex items-center justify-center rounded-lg border border-[var(--border)] px-3 py-2 text-sm text-[var(--muted)] hover:bg-[var(--surface-muted)] md:hidden"
            aria-expanded={menuOpen}
            aria-controls="primary-nav"
            aria-label="Toggle navigation menu"
            onClick={() => setMenuOpen((v) => !v)}
          >
            <span aria-hidden="true">{menuOpen ? '✕' : '☰'}</span>
          </button>

          <nav
            id="primary-nav"
            aria-label="Primary"
            className={`${menuOpen ? 'flex' : 'hidden'} absolute left-0 right-0 top-full flex-col gap-1 border-b border-[var(--border)] bg-[var(--surface)] p-4 md:static md:flex md:flex-row md:border-0 md:bg-transparent md:p-0`}
          >
            {nav.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === '/'}
                onClick={() => setMenuOpen(false)}
                className={({ isActive }) =>
                  `rounded-full px-4 py-2 text-sm transition ${isActive ? 'bg-[var(--teal-soft)] text-[var(--teal)]' : 'text-[var(--muted)] hover:bg-[var(--surface-muted)] hover:text-[var(--text)]'}`
                }
              >
                {item.label}
              </NavLink>
            ))}
          </nav>
        </div>
      </header>

      <main id="main-content" className="mx-auto w-full max-w-7xl px-4 py-6 sm:px-6 sm:py-8 lg:px-8">
        <Outlet />
      </main>

      <footer className="border-t border-[var(--border)] bg-[var(--surface)]">
        <div className="mx-auto max-w-7xl px-4 py-5 text-xs text-[var(--muted)] sm:px-6 lg:px-8">
          <details>
            <summary className="cursor-pointer font-medium text-[var(--text)]">
              About &amp; credits
            </summary>
            <p className="mt-2 max-w-3xl leading-relaxed">
              Speech is generated using Swecha / VISWAM.AI Vachik Spanda models. English:{' '}
              <span className="text-[var(--text)]">vachik-spanda-english-5M</span> (Apache-2.0).
              Telugu: <span className="text-[var(--text)]">vachik-spanda-telugu-callcentre-5M</span>{' '}
              (CC-BY-4.0). Audio is generated as 16 kHz mono WAV. The app does not translate between
              languages.
            </p>
          </details>
        </div>
      </footer>
    </div>
  )
}
