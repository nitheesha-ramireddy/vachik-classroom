import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { getLanguages, listLessons } from '../api/client'
import type { LanguagesResponse, Lesson } from '../types'

const SAMPLES = [
  {
    title: 'The Solar System',
    language: 'en',
    content:
      'The Sun is at the center of our solar system. Eight planets revolve around it. Earth is the third planet from the Sun and follows its own orbit.',
  },
  {
    title: 'నీటి చక్రం',
    language: 'te',
    content:
      'నీటి చక్రం అంటే నీరు ఆవిరిగా మారి, మేఘాలుగా ఏర్పడి, వర్షంగా తిరిగి భూమికి చేరే ప్రక్రియ. ఇది ప్రకృతిలో నీటి సమతుల్యతను కాపాడుతుంది.',
  },
]

export default function Dashboard() {
  const [lessons, setLessons] = useState<Lesson[]>([])
  const [langs, setLangs] = useState<LanguagesResponse | null>(null)

  useEffect(() => {
    listLessons().then((r) => setLessons(r.items)).catch(() => {})
    getLanguages().then(setLangs).catch(() => {})
  }, [])

  const ready = lessons.filter((l) => l.status === 'ready').length
  const langNames = langs?.items?.map((l) => l.name).join(', ') || 'English, Telugu'

  return (
    <div className="space-y-6 sm:space-y-8">
      <section className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-6 sm:p-8 lg:p-10">
        <p className="text-sm font-medium text-[var(--teal)]">AI-powered learning audio</p>
        <h1 className="mt-2 max-w-3xl text-3xl font-semibold tracking-tight sm:text-4xl">
          Turn study materials into spoken lessons
        </h1>
        <p className="mt-3 max-w-2xl text-sm leading-relaxed text-[var(--muted)] sm:text-base">
          Create lessons, review content, and generate clear audio for learning. Designed for a
          simple, focused study workflow.
        </p>
        <div className="mt-6 flex flex-wrap gap-3">
          <Link
            to="/create"
            className="inline-flex items-center justify-center rounded-full bg-[var(--teal)] px-5 py-3 text-sm font-medium text-white hover:opacity-95"
          >
            Create New Lesson
          </Link>
          <Link
            to="/library"
            className="inline-flex items-center justify-center rounded-full border border-[var(--border)] px-5 py-3 text-sm font-medium text-[var(--text)] hover:bg-[var(--surface-muted)]"
          >
            Open Lesson Library
          </Link>
        </div>
      </section>

      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5">
          <div className="text-sm text-[var(--muted)]">Total lessons</div>
          <div className="mt-2 text-3xl font-semibold">{lessons.length}</div>
        </div>
        <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5">
          <div className="text-sm text-[var(--muted)]">Audio generated</div>
          <div className="mt-2 text-3xl font-semibold">{ready}</div>
        </div>
        <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5 sm:col-span-2 xl:col-span-1">
          <div className="text-sm text-[var(--muted)]">Available languages</div>
          <div className="mt-2 text-xl font-semibold">{langNames}</div>
        </div>
      </section>

      <section className="grid gap-6 xl:grid-cols-2">
        <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5 sm:p-6">
          <div className="flex items-center justify-between gap-3">
            <h2 className="text-lg font-semibold">Recent lessons</h2>
            <Link to="/library" className="text-sm text-[var(--teal)] hover:underline">
              View all
            </Link>
          </div>
          <div className="mt-4 space-y-3">
            {lessons.slice(0, 5).map((l) => (
              <Link
                key={l.id}
                to={`/lessons/${l.id}`}
                className="block rounded-xl border border-[var(--border)] p-4 transition hover:bg-[var(--surface-muted)]"
              >
                <div className="flex items-center justify-between gap-3">
                  <span className="min-w-0 truncate font-medium">{l.title}</span>
                  <span className="shrink-0 rounded-full bg-[var(--surface-muted)] px-2.5 py-1 text-xs text-[var(--muted)]">
                    {l.status}
                  </span>
                </div>
                <div className="mt-1 text-sm text-[var(--muted)]">
                  {l.language.toUpperCase()} · {new Date(l.created_at).toLocaleString()}
                </div>
              </Link>
            ))}
            {lessons.length === 0 && (
              <p className="rounded-xl border border-dashed border-[var(--border)] p-6 text-sm text-[var(--muted)]">
                No lessons yet. Create your first lesson to get started.
              </p>
            )}
          </div>
        </div>

        <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5 sm:p-6">
          <h2 className="text-lg font-semibold">Sample lessons</h2>
          <p className="mt-1 text-sm text-[var(--muted)]">
            Start with a sample, then edit the content to fit your class.
          </p>
          <div className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-1">
            {SAMPLES.map((s) => (
              <div key={s.title} className="rounded-xl border border-[var(--border)] p-4">
                <div className="flex items-center justify-between gap-2">
                  <div className="font-medium">{s.title}</div>
                  <span className="rounded-full bg-[var(--teal-soft)] px-2 py-0.5 text-xs text-[var(--teal)]">
                    {s.language.toUpperCase()}
                  </span>
                </div>
                <p className="mt-2 text-sm leading-relaxed text-[var(--muted)]">{s.content}</p>
              </div>
            ))}
          </div>
        </div>
      </section>
    </div>
  )
}
