import { useCallback, useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { audioUrl, generateLesson, getLesson } from '../api/client'
import AudioPlayer from '../components/AudioPlayer'
import type { Lesson } from '../types'

export default function LessonDetails() {
  const { id = '' } = useParams()
  const [lesson, setLesson] = useState<Lesson | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [status, setStatus] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const load = useCallback(() => {
    return getLesson(id)
      .then(setLesson)
      .catch((e) => setError(e?.response?.data?.detail?.message || 'Failed to load lesson'))
  }, [id])
  useEffect(() => { void load() }, [load])
  const onGenerate = async () => {
    if (!lesson) return
    setLoading(true); setError(null); setStatus('Generating audio...')
    try { await generateLesson(lesson.id, lesson.voice || undefined); setStatus('Audio generated.'); await load() }
    catch (e: any) { setError(e?.response?.data?.detail?.message || 'Generation failed'); setStatus(null) }
    finally { setLoading(false) }
  }
  if (!lesson) return <div className="text-[var(--muted)]">Loading lesson...</div>
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold">{lesson.title}</h1>
          <p className="text-[var(--muted)]">{lesson.language.toUpperCase()} · {lesson.voice || 'default voice'} · {lesson.status}</p>
        </div>
        <button onClick={onGenerate} disabled={loading} className="rounded-full bg-[var(--teal)] px-5 py-3 text-sm font-medium text-white disabled:opacity-60">{loading ? 'Generating...' : 'Regenerate Audio'}</button>
      </div>
      {error && <div className="rounded-xl bg-red-50 p-3 text-sm text-red-700">{error}</div>}
      {status && <div className="rounded-xl bg-[var(--teal-soft)] p-3 text-sm text-[var(--teal)]">{status}</div>}
      {lesson.audio_url && <AudioPlayer src={audioUrl(lesson)!} title="Generated audio" />}
      <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-6">
        <h2 className="font-semibold">Lesson content</h2>
        <p className="mt-4 whitespace-pre-wrap text-[var(--muted)]">{lesson.content}</p>
      </div>
      <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-6 text-sm text-[var(--muted)]">
        <div>Duration: {lesson.audio_duration_seconds ? `${lesson.audio_duration_seconds.toFixed(1)}s` : '—'}</div>
        <div>Size: {lesson.audio_size_bytes ? `${(lesson.audio_size_bytes / 1024).toFixed(1)} KB` : '—'}</div>
        {lesson.error_message && <div className="text-red-700">Error: {lesson.error_message}</div>}
      </div>
    </div>
  )
}
