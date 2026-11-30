import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { listLessons } from '../api/client'
import type { Lesson } from '../types'

const SAMPLES = [
  { title: 'Photosynthesis', language: 'en', content: 'Photosynthesis is the process by which green plants use sunlight to make food from carbon dioxide and water.' },
  { title: 'जल चक्र', language: 'hi', content: 'जल चक्र वह प्रक्रिया है जिसमें पानी वाष्प बनकर ऊपर जाता है, बादल बनाता है, और वर्षा के रूप में पृथ्वी पर लौटता है।' },
  { title: 'ಕಂಪ್ಯೂಟರ್ ವಿಜ್ಞಾನ', language: 'kn', content: 'ಕಂಪ್ಯೂಟರ್ ವಿಜ್ಞಾನವು ಗಣನೆ, ಕ್ರಮಾವಳಿಗಳು ಮತ್ತು ಮಾಹಿತಿಯ ಅಧ್ಯಯನವಾಗಿದೆ.' },
]

export default function Dashboard() {
  const [lessons, setLessons] = useState<Lesson[]>([])
  useEffect(() => { listLessons().then((r) => setLessons(r.items)).catch(() => {}) }, [])
  const ready = lessons.filter((l) => l.status === 'ready').length
  return (
    <div className="space-y-8">
      <section className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-8">
        <p className="text-sm font-medium text-[var(--teal)]">AI-powered learning audio</p>
        <h1 className="mt-2 text-3xl font-semibold">Turn study materials into spoken lessons</h1>
        <p className="mt-3 max-w-2xl text-[var(--muted)]">Vachik Classroom uses Swecha's Vachik TTS models to convert educational text into audio lessons for Indian languages and Indian English.</p>
        <Link to="/create" className="mt-5 inline-block rounded-full bg-[var(--teal)] px-5 py-3 text-sm font-medium text-white">Create New Lesson</Link>
      </section>

      <section className="grid gap-4 md:grid-cols-3">
        <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5"><div className="text-sm text-[var(--muted)]">Total lessons</div><div className="mt-2 text-3xl font-semibold">{lessons.length}</div></div>
        <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5"><div className="text-sm text-[var(--muted)]">Audio generated</div><div className="mt-2 text-3xl font-semibold">{ready}</div></div>
        <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5"><div className="text-sm text-[var(--muted)]">Recent activity</div><div className="mt-2 text-3xl font-semibold">{lessons.slice(0,5).length}</div></div>
      </section>

      <section className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-6">
          <h2 className="text-lg font-semibold">Recent lessons</h2>
          <div className="mt-4 space-y-3">
            {lessons.slice(0,5).map((l) => (
              <Link key={l.id} to={`/lessons/${l.id}`} className="block rounded-xl border border-[var(--border)] p-4 hover:bg-[var(--surface-muted)]">
                <div className="flex items-center justify-between"><span className="font-medium">{l.title}</span><span className="text-xs text-[var(--muted)]">{l.status}</span></div>
                <div className="mt-1 text-sm text-[var(--muted)]">{l.language.toUpperCase()} · {new Date(l.created_at).toLocaleString()}</div>
              </Link>
            ))}
            {lessons.length === 0 && <p className="text-sm text-[var(--muted)]">No lessons yet. Create your first lesson.</p>}
          </div>
        </div>
        <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-6">
          <h2 className="text-lg font-semibold">Sample educational lessons</h2>
          <p className="mt-1 text-sm text-[var(--muted)]">Sample text only — audio is generated when you create a lesson.</p>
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
    </div>
  )
}
