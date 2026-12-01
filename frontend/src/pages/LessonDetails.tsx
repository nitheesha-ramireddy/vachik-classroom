import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { audioUrl, generateLesson, getGenerationProgress, getLesson } from '../api/client'
import AudioPlayer from '../components/AudioPlayer'
import type { GenerationProgress, Lesson } from '../types'

export default function LessonDetails() {
  const { id = '' } = useParams()
  const [lesson, setLesson] = useState<Lesson | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [status, setStatus] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [progress, setProgress] = useState<GenerationProgress | null>(null)

  const load = useCallback(() => {
    return getLesson(id)
      .then((data) => {
        setLesson(data)
        setError(null)
      })
      .catch((e) => setError(e?.response?.data?.detail?.message || 'Failed to load lesson'))
  }, [id])

  useEffect(() => {
    void load()
  }, [load])

  const onGenerate = async () => {
    if (!lesson) return
    setLoading(true)
    setError(null)
    setProgress(null)
    setStatus('Preparing lesson...')
    let poll: ReturnType<typeof setInterval> | null = null
    try {
      poll = setInterval(async () => {
        try {
          const p = await getGenerationProgress(lesson.id)
          setProgress(p)
          if (p.message) setStatus(p.message)
        } catch {
          // ignore transient polling errors
        }
      }, 700)
      await generateLesson(lesson.id, lesson.voice || undefined)
      if (poll) clearInterval(poll)
      setProgress({ lesson_id: lesson.id, status: 'complete', current_chunk: 1, total_chunks: 1, percent: 100, message: 'Audio generation complete.' })
      setStatus('Audio generated.')
      await load()
    } catch (e: any) {
      if (poll) clearInterval(poll)
      setError(e?.response?.data?.detail?.message || e?.response?.data?.detail || 'Generation failed')
      setStatus(null)
    } finally {
      if (poll) clearInterval(poll)
      setLoading(false)
    }
  }

  if (!lesson && !error) {
    return <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-6 text-sm text-[var(--muted)]">Loading lesson...</div>
  }

  if (!lesson) {
    return (
      <div className="space-y-4">
        <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700" role="alert">{error}</div>
        <Link to="/library" className="text-sm text-[var(--teal)] hover:underline">Back to library</Link>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">{lesson.title}</h1>
            {lesson.is_sample && (
              <span className="rounded-full bg-[var(--teal-soft)] px-2.5 py-0.5 text-xs font-medium text-[var(--teal)]">Sample</span>
            )}
          </div>
          <p className="mt-1 text-sm text-[var(--muted)]">
            {lesson.language.toUpperCase()} · {lesson.voice || 'Default voice'} · {lesson.status}
          </p>
        </div>
        <button
          onClick={onGenerate}
          disabled={loading}
          className="inline-flex shrink-0 items-center justify-center rounded-full bg-[var(--teal)] px-5 py-3 text-sm font-medium text-white hover:opacity-95 disabled:cursor-not-allowed disabled:opacity-60"
        >
          {loading ? 'Generating...' : 'Regenerate Audio'}
        </button>
      </div>

      {error && <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700" role="alert">{error}</div>}
      {(status || progress) && !error && (
        <div className="rounded-xl bg-[var(--teal-soft)] p-4 text-sm text-[var(--teal)]" role="status" aria-live="polite">
          <div className="font-medium">{status || progress?.message || 'Processing...'}</div>
          {progress && progress.total_chunks > 0 && (
            <div className="mt-2 space-y-1">
              <div className="flex flex-wrap justify-between gap-2 text-xs text-[var(--teal)]/90">
                <span>Chunk {progress.current_chunk} of {progress.total_chunks}</span>
                <span>{progress.percent}% complete</span>
              </div>
              <div className="h-2 w-full overflow-hidden rounded-full bg-white/70">
                <div
                  className="h-full rounded-full bg-[var(--teal)] transition-all"
                  style={{ width: `${Math.max(0, Math.min(100, progress.percent))}%` }}
                />
              </div>
            </div>
          )}
        </div>
      )}

      {lesson.audio_url ? (
        <AudioPlayer src={audioUrl(lesson)!} title="Generated audio" />
      ) : (
        <div className="rounded-2xl border border-dashed border-[var(--border)] bg-[var(--surface)] p-6 text-sm text-[var(--muted)]">
          No audio generated yet. Use <span className="font-medium text-[var(--text)]">Regenerate Audio</span> to create audio for this lesson.
        </div>
      )}

      <div className="grid gap-6 xl:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        <section className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5 sm:p-6">
          <h2 className="font-semibold">Lesson content</h2>
          <p className="mt-4 whitespace-pre-wrap text-sm leading-relaxed text-[var(--muted)] sm:text-base">
            {lesson.content}
          </p>
        </section>

        <section className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5 text-sm sm:p-6">
          <h2 className="font-semibold text-[var(--text)]">Audio details</h2>
          <dl className="mt-4 space-y-3 text-[var(--muted)]">
            <div className="flex justify-between gap-4"><dt>Status</dt><dd className="font-medium text-[var(--text)]">{lesson.status}</dd></div>
            <div className="flex justify-between gap-4"><dt>Duration</dt><dd>{lesson.audio_duration_seconds ? `${lesson.audio_duration_seconds.toFixed(1)}s` : '—'}</dd></div>
            <div className="flex justify-between gap-4"><dt>Size</dt><dd>{lesson.audio_size_bytes ? `${(lesson.audio_size_bytes / 1024).toFixed(1)} KB` : '—'}</dd></div>
            <div className="flex justify-between gap-4"><dt>Language</dt><dd>{lesson.language.toUpperCase()}</dd></div>
          </dl>
          {lesson.error_message && (
            <div className="mt-4 rounded-xl border border-red-200 bg-red-50 p-3 text-red-700">
              {lesson.error_message}
            </div>
          )}
        </section>
      </div>
    </div>
  )
}
