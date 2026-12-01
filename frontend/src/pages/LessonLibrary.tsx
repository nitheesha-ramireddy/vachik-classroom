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
  const load = useCallback((nextQ?: string, nextLang?: string) => {
    const query = nextQ ?? q
    const lang = nextLang ?? language
    return listLessons({ q: query || undefined, language: lang || undefined })
      .then((r) => setLessons(r.items))
      .catch((e) => setError(e?.message || 'Failed to load'))
  }, [q, language])
  useEffect(() => { void load() }, [load])
  const onDelete = async (id: string) => { if (!confirm('Delete this lesson?')) return; await deleteLesson(id); await load() }
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div><h1 className="text-2xl font-semibold">Lesson library</h1><p className="text-[var(--muted)]">Search, play, download, or delete saved lessons.</p></div>
        <div className="flex gap-2">
          <input className="rounded-xl border border-[var(--border)] px-4 py-2" placeholder="Search by title" value={q} onChange={(e) => setQ(e.target.value)} />
          <input className="rounded-xl border border-[var(--border)] px-4 py-2 w-28" placeholder="Lang" value={language} onChange={(e) => setLanguage(e.target.value)} />
          <button onClick={() => void load()} className="rounded-full bg-[var(--teal)] px-4 py-2 text-sm text-white">Search</button>
        </div>
      </div>
      {error && <div className="rounded-xl bg-red-50 p-3 text-sm text-red-700">{error}</div>}
      <div className="space-y-4">
        {lessons.map((l) => (
          <div key={l.id} className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <Link to={`/lessons/${l.id}`} className="text-lg font-medium hover:text-[var(--teal)]">{l.title}</Link>
                <div className="text-sm text-[var(--muted)]">{l.language.toUpperCase()} · {l.status} · {new Date(l.created_at).toLocaleString()}</div>
              </div>
              <div className="flex gap-2">
                {l.download_url && <a href={audioUrl(l)} download className="rounded-full border border-[var(--border)] px-3 py-2 text-sm">Download</a>}
                <button onClick={() => onDelete(l.id)} className="rounded-full border border-red-200 px-3 py-2 text-sm text-red-700">Delete</button>
              </div>
            </div>
            {l.audio_url && <div className="mt-4"><AudioPlayer src={audioUrl(l)!} /></div>}
          </div>
        ))}
        {lessons.length === 0 && <p className="text-sm text-[var(--muted)]">No lessons found.</p>}
      </div>
    </div>
  )
}
