import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { audioUrl, deleteLesson, listLessons } from '../api/client'
import AudioPlayer from '../components/AudioPlayer'
import type { Lesson } from '../types'

export default function LessonLibrary() {
  const [lessons, setLessons] = useState<Lesson[]>([])
  const [q, setQ] = useState('')
  const [language, setLanguage] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)

  const load = useCallback((nextQ?: string, nextLang?: string) => {
    const query = nextQ ?? q
    const lang = nextLang ?? language
    setLoading(true)
    setError(null)
    return listLessons({ q: query || undefined, language: lang || undefined })
      .then((r) => setLessons(r.items))
      .catch((e) =>
        setError(e?.response?.data?.detail?.message || e?.message || 'Failed to load lessons'),
      )
      .finally(() => setLoading(false))
  }, [q, language])

  useEffect(() => {
    let cancelled = false
    listLessons()
      .then((r) => {
        if (!cancelled) setLessons(r.items)
      })
      .catch((e) => {
        if (!cancelled)
          setError(e?.response?.data?.detail?.message || e?.message || 'Failed to load lessons')
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [])

  const onDelete = async (id: string) => {
    if (!confirm('Delete this lesson?')) return
    try {
      await deleteLesson(id)
      await load()
    } catch (e: any) {
      setError(e?.response?.data?.detail?.message || 'Failed to delete lesson')
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">Lesson library</h1>
          <p className="mt-1 text-sm text-[var(--muted)]">
            Search, play, download, or manage your saved lessons.
          </p>
        </div>
        <div className="flex w-full flex-col gap-2 sm:flex-row lg:w-auto">
          <label className="sr-only" htmlFor="library-search">Search by title</label>
          <input
            id="library-search"
            className="w-full rounded-xl border border-[var(--border)] bg-white px-4 py-2.5 text-sm outline-none focus:border-[var(--teal)] focus:ring-2 focus:ring-[var(--teal-soft)] sm:w-64"
            placeholder="Search by title"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter') void load() }}
          />
          <label className="sr-only" htmlFor="library-lang">Filter by language</label>
          <select
            id="library-lang"
            className="rounded-xl border border-[var(--border)] bg-white px-4 py-2.5 text-sm outline-none focus:border-[var(--teal)] focus:ring-2 focus:ring-[var(--teal-soft)] sm:w-40"
            value={language}
            onChange={(e) => {
              const next = e.target.value
              setLanguage(next)
              void load(q, next)
            }}
          >
            <option value="">All languages</option>
            <option value="en">English</option>
            <option value="te">Telugu</option>
          </select>
          <button
            onClick={() => void load()}
            className="rounded-full bg-[var(--teal)] px-5 py-2.5 text-sm font-medium text-white hover:opacity-95"
          >
            Search
          </button>
        </div>
      </div>

      {error && <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700" role="alert">{error}</div>}

      <div className="grid gap-4">
        {!loading && lessons.length === 0 && (
          <div className="rounded-2xl border border-dashed border-[var(--border)] bg-[var(--surface)] p-8 text-center">
            <p className="text-sm font-medium text-[var(--text)]">No lessons found</p>
            <p className="mt-1 text-sm text-[var(--muted)]">Create a new lesson or adjust your search.</p>
            <Link to="/create" className="mt-4 inline-flex rounded-full bg-[var(--teal)] px-4 py-2 text-sm font-medium text-white">
              Create Lesson
            </Link>
          </div>
        )}

        {lessons.map((l) => (
          <article key={l.id} className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5 sm:p-6">
            <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <Link to={`/lessons/${l.id}`} className="text-lg font-medium hover:text-[var(--teal)]">
                    {l.title}
                  </Link>
                  {l.is_sample && (
                    <span className="rounded-full bg-[var(--teal-soft)] px-2.5 py-0.5 text-xs font-medium text-[var(--teal)]">
                      Sample
                    </span>
                  )}
                </div>
                <div className="mt-1 flex flex-wrap gap-x-3 gap-y-1 text-sm text-[var(--muted)]">
                  <span>{l.language.toUpperCase()}</span>
                  <span>{l.status}</span>
                  <span>{new Date(l.created_at).toLocaleString()}</span>
                </div>
              </div>
              <div className="flex shrink-0 flex-wrap gap-2">
                {l.download_url && (
                  <a
                    href={audioUrl(l)}
                    download
                    className="rounded-full border border-[var(--border)] px-3 py-2 text-sm hover:bg-[var(--surface-muted)]"
                  >
                    Download
                  </a>
                )}
                <button
                  onClick={() => void onDelete(l.id)}
                  className="rounded-full border border-red-200 px-3 py-2 text-sm text-red-700 hover:bg-red-50"
                >
                  Delete
                </button>
              </div>
            </div>
            {l.audio_url && (
              <div className="mt-4">
                <AudioPlayer src={audioUrl(l)!} />
              </div>
            )}
          </article>
        ))}
      </div>
    </div>
  )
}
