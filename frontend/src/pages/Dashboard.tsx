import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { getLanguages, listLessons } from '../api/client'
import type { LanguagesResponse, Lesson } from '../types'

const SAMPLES = [
  {
    title: 'The Solar System',
    language: 'en',
    content:
      'The Sun is at the center of the solar system. Eight planets revolve around it, including Earth. Each planet follows its own orbit.',
  },
  {
    title: 'నీటి చక్రం',
    language: 'te',
    content:
      'నీటి చక్రం అంటే నీరు ఆవిరిగా మారి, మేఘాలుగా ఏర్పడి, వర్షంగా తిరిగి భూమికి చేరే ప్రక్రియ. ఇది ప్రకృతిలో నీటి సమతుల్యతను కాపాడుతుంది.',
  },
  {
    title: 'Photosynthesis',
    language: 'en',
    content:
      'Photosynthesis is the process by which green plants use sunlight, carbon dioxide, and water to make food and release oxygen.',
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
    <div className="space-y-8">
      <section className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-8">
        <p className="text-sm font-medium text-[var(--teal)]">AI-powered learning audio</p>
        <h1 className="mt-2 text-3xl font-semibold">Turn study materials into spoken lessons</h1>
        <p className="mt-3 max-w-2xl text-[var(--muted)]">
          Vachik Classroom uses Swecha&apos;s official Vachik Spanda TTS models to convert educational
          text into speech. English and Telugu are supported with their own Spanda models. The app does
          not translate between languages.
        </p>
        <div className="mt-5 flex flex-wrap gap-3">
          <Link
            to="/create"
            className="inline-block rounded-full bg-[var(--teal)] px-5 py-3 text-sm font-medium text-white"
          >
            Create New Lesson
          </Link>
          <Link
            to="/library"
            className="inline-block rounded-full border border-[var(--border)] px-5 py-3 text-sm font-medium"
          >
            Open Lesson Library
          </Link>
        </div>
      </section>

      <section className="grid gap-4 md:grid-cols-3">
        <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5">
          <div className="text-sm text-[var(--muted)]">Total lessons</div>
          <div className="mt-2 text-3xl font-semibold">{lessons.length}</div>
        </div>
        <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5">
          <div className="text-sm text-[var(--muted)]">Audio generated</div>
          <div className="mt-2 text-3xl font-semibold">{ready}</div>
        </div>
        <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5">
          <div className="text-sm text-[var(--muted)]">Supported languages</div>
          <div className="mt-2 text-xl font-semibold">{langNames}</div>
          <div className="mt-1 text-xs text-[var(--muted)]">
            {langs?.provider ? `Provider: ${langs.provider}` : 'Provider: vachik-spanda'}
          </div>
        </div>
      </section>

      <section className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-6">
          <h2 className="text-lg font-semibold">Recent lessons</h2>
          <div className="mt-4 space-y-3">
            {lessons.slice(0, 5).map((l) => (
              <Link
                key={l.id}
                to={`/lessons/${l.id}`}
                className="block rounded-xl border border-[var(--border)] p-4 hover:bg-[var(--surface-muted)]"
              >
                <div className="flex items-center justify-between">
                  <span className="font-medium">{l.title}</span>
                  <span className="text-xs text-[var(--muted)]">{l.status}</span>
                </div>
                <div className="mt-1 text-sm text-[var(--muted)]">
                  {l.language.toUpperCase()} · {new Date(l.created_at).toLocaleString()}
                </div>
              </Link>
            ))}
            {lessons.length === 0 && (
              <p className="text-sm text-[var(--muted)]">No lessons yet. Create your first lesson.</p>
            )}
          </div>
        </div>
        <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-6">
          <h2 className="text-lg font-semibold">Sample lessons</h2>
          <p className="mt-1 text-sm text-[var(--muted)]">
            Sample text only — audio is generated when you create a lesson.
          </p>
          <div className="mt-4 space-y-3">
            {SAMPLES.map((s) => (
              <div key={s.title} className="rounded-xl border border-[var(--border)] p-4">
                <div className="font-medium">{s.title}</div>
                <div className="text-xs text-[var(--muted)]">{s.language.toUpperCase()}</div>
                <p className="mt-2 text-sm text-[var(--muted)]">{s.content}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-6 text-sm text-[var(--muted)]">
        <h2 className="text-base font-semibold text-[var(--text)]">Model attribution</h2>
        <p className="mt-2">
          Speech generation is powered by Swecha&apos;s official Vachik Spanda models:
        </p>
        <ul className="mt-2 list-disc space-y-1 pl-5">
          <li>
            <span className="font-medium text-[var(--text)]">English</span>: viswamaicoe/vachik-spanda-english-5M (Apache-2.0)
          </li>
          <li>
            <span className="font-medium text-[var(--text)]">Telugu</span>: viswamaicoe/vachik-spanda-telugu-callcentre-5M (CC-BY-4.0)
          </li>
        </ul>
        <p className="mt-2">Both produce 16 kHz mono WAV audio. The app does not translate between languages.</p>
      </section>
    </div>
  )
}
