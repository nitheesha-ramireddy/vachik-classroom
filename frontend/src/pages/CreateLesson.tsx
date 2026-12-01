import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { createLesson, extractDocument, generateLesson, getGenerationProgress, getLanguages } from '../api/client'
import type { GenerationProgress, LanguagesResponse } from '../types'

const SAMPLES = [
  {
    title: 'The Solar System',
    language: 'en',
    content:
      'The Sun is at the center of our solar system. Eight planets revolve around it, including Mercury, Venus, Earth, Mars, Jupiter, Saturn, Uranus, and Neptune. Each planet follows its own orbit around the Sun.',
  },
  {
    title: 'నీటి చక్రం',
    language: 'te',
    content:
      'నీటి చక్రం అంటే నీరు ఆవిరిగా మారి, మేఘాలుగా ఏర్పడి, వర్షంగా తిరిగి భూమికి చేరే ప్రక్రియ. సూర్యరశ్మి వల్ల నీరు ఆవిరి అవుతుంది. ఈ ప్రక్రియ ప్రకృతిలో నీటి సమతుల్యతను కాపాడుతుంది.',
  },
]

const DEFAULT_MAX_TEXT = 20000
const DEFAULT_MAX_EXTRACTED = 50000
const DEFAULT_UPLOAD_LIMITS: Record<string, number> = {
  '.txt': 100 * 1024,
  '.docx': 5 * 1024 * 1024,
  '.pdf': 10 * 1024 * 1024,
  '.pptx': 10 * 1024 * 1024,
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

function extOf(name: string): string {
  const i = name.lastIndexOf('.')
  return i >= 0 ? name.slice(i).toLowerCase() : ''
}

function preflightLanguageIssue(text: string, language: string): string | null {
  const t = text.trim()
  if (!t) return null
  if (language === 'te') {
    if (/[A-Za-z]/.test(t)) {
      return 'Telugu speech is selected, but the content contains English/Latin letters. Vachik Spanda Telugu supports Telugu script only and does not translate. Provide Telugu text, or switch to English.'
    }
  }
  return null
}

function contentInfo(text: string, language: string): string | null {
  const t = text.trim()
  if (!t) return null
  if (/[0-9]/.test(t) && (language === 'en' || language === 'te')) {
    return 'Numbers detected: they will be converted to words automatically for speech.'
  }
  return null
}

export default function CreateLesson() {
  const nav = useNavigate()
  const fileInputRef = useRef<HTMLInputElement | null>(null)
  const [langs, setLangs] = useState<LanguagesResponse | null>(null)
  const [title, setTitle] = useState('')
  const [content, setContent] = useState('')
  const [language, setLanguage] = useState('')
  const [voice, setVoice] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [status, setStatus] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [extracting, setExtracting] = useState(false)
  const [progress, setProgress] = useState<GenerationProgress | null>(null)
  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [rawExtractedText, setRawExtractedText] = useState<string | null>(null)
  const [showOriginal, setShowOriginal] = useState(false)
  const [dragActive, setDragActive] = useState(false)
  const [extractionWarning, setExtractionWarning] = useState<string | null>(null)

  useEffect(() => {
    getLanguages()
      .then((data) => {
        setLangs(data)
        if (data.items.length > 0) setLanguage((prev) => prev || data.items[0].code)
      })
      .catch((e) => setError(e?.response?.data?.detail?.message || 'Failed to load languages'))
  }, [])

  const selectedLang = langs?.items.find((l) => l.code === language)
  const effectiveVoice =
    selectedLang && selectedLang.voices.includes(voice) ? voice : selectedLang?.voices[0] || ''
  const supportedCodes = (langs?.items || []).map((l) => l.code)
  const maxTextLength = langs?.limits?.max_text_length ?? DEFAULT_MAX_TEXT
  const maxExtractedLength = langs?.limits?.max_extracted_text_length ?? DEFAULT_MAX_EXTRACTED
  const uploadLimits: Record<string, number> = { ...DEFAULT_UPLOAD_LIMITS }
  for (const u of langs?.limits?.upload_limits ?? []) uploadLimits[u.ext.toLowerCase()] = u.max_bytes
  const contentIssue = preflightLanguageIssue(content, language)
  const contentLength = content.length
  const remainingChars = maxTextLength - contentLength
  const overTextLimit = contentLength > maxTextLength
  const contentNote = !contentIssue && !overTextLimit ? contentInfo(content, language) : null

  const onUpload = async (file: File | null) => {
    if (!file) return
    setError(null)
    setExtractionWarning(null)
    const ext = extOf(file.name)
    const allowed = Object.keys(uploadLimits)
    if (!allowed.includes(ext)) {
      setError(`Unsupported file type "${ext || 'unknown'}". Supported formats: TXT, DOCX, PDF, PPTX.`)
      if (fileInputRef.current) fileInputRef.current.value = ''
      return
    }
    const maxBytes = uploadLimits[ext]
    if (file.size > maxBytes) {
      setError(
        `${ext.replace('.', '').toUpperCase()} file is too large (${formatBytes(file.size)}). Maximum allowed is ${formatBytes(maxBytes)}.`,
      )
      if (fileInputRef.current) fileInputRef.current.value = ''
      return
    }
    if (file.size === 0) {
      setError('The selected file is empty. Please choose a file with content.')
      if (fileInputRef.current) fileInputRef.current.value = ''
      return
    }

    setStatus('Extracting document...')
    setExtracting(true)
    setSelectedFile(file)
    try {
      const res = await extractDocument(file)
      setContent(res.text)
      setRawExtractedText(res.raw_text || null)
      setShowOriginal(false)
      if (!title) setTitle(res.filename.replace(/\.[^.]+$/, ''))
      if (res.over_limit) {
        const msg =
          res.message ||
          `Extracted text is too long (${res.character_count} characters). Maximum allowed is ${res.limit ?? maxExtractedLength}. Please shorten or edit the content.`
        setExtractionWarning(msg)
        setStatus(`Extracted ${res.character_count} characters from ${res.filename}. Please shorten before generating.`)
      } else {
        setStatus(
          `Extracted ${res.character_count} characters from ${res.filename}. Review and edit before generating.`,
        )
      }
    } catch (e: any) {
      setError(e?.response?.data?.detail?.message || e?.response?.data?.detail || 'Document extraction failed')
      setStatus(null)
      setSelectedFile(null)
      setRawExtractedText(null)
    } finally {
      setExtracting(false)
      if (fileInputRef.current) fileInputRef.current.value = ''
    }
  }

  const onDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault()
    e.stopPropagation()
    setDragActive(false)
    const file = e.dataTransfer.files?.[0]
    if (file) void onUpload(file)
  }

  const clearSelectedFile = () => {
    setSelectedFile(null)
    setRawExtractedText(null)
    setShowOriginal(false)
    setExtractionWarning(null)
    if (fileInputRef.current) fileInputRef.current.value = ''
  }

  const onGenerate = async () => {
    setError(null)
    setProgress(null)
    if (!title.trim()) return setError('Lesson title is required.')
    if (!content.trim()) return setError('Lesson content cannot be empty.')
    if (contentLength > maxTextLength) {
      return setError(
        `Lesson content is too long (${contentLength.toLocaleString()} characters). Maximum allowed is ${maxTextLength.toLocaleString()}.`,
      )
    }
    if (!language) return setError('Please select a language.')
    if (contentIssue) return setError(contentIssue)
    setLoading(true)
    setStatus('Creating lesson...')
    let poll: ReturnType<typeof setInterval> | null = null
    try {
      const lesson = await createLesson({
        title: title.trim(),
        content: content.trim(),
        language,
        voice: effectiveVoice || undefined,
      })
      setStatus('Preparing lesson...')
      poll = setInterval(async () => {
        try {
          const p = await getGenerationProgress(lesson.id)
          setProgress(p)
          if (p.message) setStatus(p.message)
        } catch {
          // ignore transient polling errors
        }
      }, 700)
      await generateLesson(lesson.id, effectiveVoice || undefined)
      if (poll) clearInterval(poll)
      setProgress({ lesson_id: lesson.id, status: 'complete', current_chunk: 1, total_chunks: 1, percent: 100, message: 'Audio generation complete.' })
      nav(`/lessons/${lesson.id}`)
    } catch (e: any) {
      if (poll) clearInterval(poll)
      setError(e?.response?.data?.detail?.message || e?.response?.data?.detail || 'Generation failed')
      setStatus(null)
    } finally {
      if (poll) clearInterval(poll)
      setLoading(false)
    }
  }

  return (
    <div className="space-y-6">
      <div className="max-w-3xl">
        <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">Create a lesson</h1>
        <p className="mt-1 text-sm text-[var(--muted)] sm:text-base">
          Add your lesson text, review it, choose a language, and generate audio.
        </p>
      </div>

      {langs && !langs.provider_available && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800" role="status">
          Audio generation is currently unavailable: {langs.provider_message || 'Check TTS configuration.'}
        </div>
      )}

      <div className="grid gap-6 xl:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        <div className="space-y-6">
          <section className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5 sm:p-6">
            <div className="grid gap-5">
              <div>
                <label htmlFor="title" className="mb-1.5 block text-sm font-medium">Lesson title</label>
                <input
                  id="title"
                  className="w-full rounded-xl border border-[var(--border)] bg-white px-4 py-3 text-sm outline-none focus:border-[var(--teal)] focus:ring-2 focus:ring-[var(--teal-soft)]"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="e.g. The Solar System / నీటి చక్రం"
                  maxLength={200}
                />
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label htmlFor="language" className="mb-1.5 block text-sm font-medium">Language</label>
                  <select
                    id="language"
                    className="w-full rounded-xl border border-[var(--border)] bg-white px-4 py-3 text-sm outline-none focus:border-[var(--teal)] focus:ring-2 focus:ring-[var(--teal-soft)]"
                    value={language}
                    onChange={(e) => { setLanguage(e.target.value); setVoice('') }}
                  >
                    {langs?.items.map((l) => (
                      <option key={l.code} value={l.code}>{l.name}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label htmlFor="voice" className="mb-1.5 block text-sm font-medium">Voice</label>
                  <select
                    id="voice"
                    className="w-full rounded-xl border border-[var(--border)] bg-white px-4 py-3 text-sm outline-none focus:border-[var(--teal)] focus:ring-2 focus:ring-[var(--teal-soft)]"
                    value={effectiveVoice}
                    onChange={(e) => setVoice(e.target.value)}
                  >
                    {selectedLang?.voices.map((v) => (
                      <option key={v} value={v}>{v}</option>
                    ))}
                  </select>
                </div>
              </div>

              <div>
                <span className="mb-1.5 block text-sm font-medium">Upload document</span>
                <div
                  role="button"
                  tabIndex={0}
                  aria-label="Upload document dropzone. Press Enter or Space to browse files."
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' || e.key === ' ') {
                      e.preventDefault()
                      fileInputRef.current?.click()
                    }
                  }}
                  onDragEnter={(e) => { e.preventDefault(); e.stopPropagation(); setDragActive(true) }}
                  onDragOver={(e) => { e.preventDefault(); e.stopPropagation(); setDragActive(true) }}
                  onDragLeave={(e) => { e.preventDefault(); e.stopPropagation(); setDragActive(false) }}
                  onDrop={onDrop}
                  className={`rounded-2xl border-2 border-dashed p-6 text-center transition ${
                    dragActive
                      ? 'border-[var(--teal)] bg-[var(--teal-soft)]'
                      : 'border-[var(--border)] bg-[var(--surface-muted)]/40 hover:border-[var(--teal)] hover:bg-[var(--teal-soft)]/30'
                  }`}
                >
                  <input
                    ref={fileInputRef}
                    id="file-upload"
                    type="file"
                    accept=".txt,.pdf,.docx,.pptx,text/plain,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document,application/vnd.openxmlformats-officedocument.presentationml.presentation"
                    className="sr-only"
                    onChange={(e) => onUpload(e.target.files?.[0] || null)}
                  />
                  <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-white text-[var(--teal)] shadow-sm" aria-hidden="true">
                    <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                      <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
                      <path d="M17 8l-5-5-5 5" />
                      <path d="M12 3v12" />
                    </svg>
                  </div>
                  <p className="text-sm font-medium text-[var(--text)]">
                    Drag and drop a file here, or
                  </p>
                  <div className="mt-3 flex flex-wrap items-center justify-center gap-3">
                    <label
                      htmlFor="file-upload"
                      className="inline-flex cursor-pointer items-center justify-center rounded-full bg-[var(--teal)] px-4 py-2 text-sm font-medium text-white hover:opacity-95"
                    >
                      Browse files
                    </label>
                    <span className="text-xs text-[var(--muted)]">TXT, DOCX, PDF, PPTX</span>
                  </div>
                  <p className="mt-3 text-xs text-[var(--muted)]">
                    Max sizes: TXT {formatBytes(uploadLimits['.txt'])} · DOCX {formatBytes(uploadLimits['.docx'])} · PDF {formatBytes(uploadLimits['.pdf'])} · PPTX {formatBytes(uploadLimits['.pptx'])}
                  </p>
                </div>

                {selectedFile && (
                  <div className="mt-3 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--border)] bg-white px-4 py-3 text-sm">
                    <div className="min-w-0">
                      <div className="truncate font-medium text-[var(--text)]">{selectedFile.name}</div>
                      <div className="text-xs text-[var(--muted)]">{formatBytes(selectedFile.size)}</div>
                    </div>
                    <div className="flex gap-2">
                      <label
                        htmlFor="file-upload"
                        className="cursor-pointer rounded-full border border-[var(--border)] px-3 py-1.5 text-xs font-medium hover:bg-[var(--surface-muted)]"
                      >
                        Replace
                      </label>
                      <button
                        type="button"
                        onClick={clearSelectedFile}
                        className="rounded-full border border-red-200 px-3 py-1.5 text-xs font-medium text-red-700 hover:bg-red-50"
                      >
                        Remove
                      </button>
                    </div>
                  </div>
                )}
                {extracting && <p className="mt-2 text-xs text-[var(--muted)]">Extracting document...</p>}
              </div>

              <div>
                <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2">
                  <label htmlFor="content" className="block text-sm font-medium">Lesson content</label>
                  {rawExtractedText && (
                    <button
                      type="button"
                      onClick={() => setShowOriginal((v) => !v)}
                      className="text-xs font-medium text-[var(--teal)] hover:underline"
                    >
                      {showOriginal ? 'Hide original extracted text' : 'Show original extracted text'}
                    </button>
                  )}
                </div>
                <textarea
                  id="content"
                  className="min-h-56 w-full rounded-xl border border-[var(--border)] bg-white px-4 py-3 text-sm leading-relaxed outline-none focus:border-[var(--teal)] focus:ring-2 focus:ring-[var(--teal-soft)]"
                  value={content}
                  onChange={(e) => setContent(e.target.value)}
                  placeholder="Paste or review lesson content here..."
                />
                <div className="mt-1.5 flex flex-wrap items-center justify-between gap-2 text-xs">
                  <span className={overTextLimit ? 'font-medium text-red-700' : 'text-[var(--muted)]'}>
                    {contentLength.toLocaleString()} / {maxTextLength.toLocaleString()} characters
                    {overTextLimit
                      ? ` (${Math.abs(remainingChars).toLocaleString()} over limit)`
                      : ` (${remainingChars.toLocaleString()} remaining)`}
                  </span>
                  <span className="text-[var(--muted)]">Review and edit before generating audio.</span>
                </div>
                {overTextLimit && (
                  <p className="mt-2 text-sm text-red-700" role="alert">
                    Content exceeds the {maxTextLength.toLocaleString()} character limit. Please shorten it before generating audio.
                  </p>
                )}
                {showOriginal && rawExtractedText && (
                  <div className="mt-3 rounded-xl border border-[var(--border)] bg-[var(--surface-muted)]/50 p-4">
                    <div className="mb-2 text-xs font-medium text-[var(--text)]">Original extracted text</div>
                    <pre className="max-h-56 overflow-auto whitespace-pre-wrap text-xs leading-relaxed text-[var(--muted)]">{rawExtractedText}</pre>
                  </div>
                )}
              </div>

              {contentIssue && (
                <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-800" role="status">
                  {contentIssue}
                </div>
              )}
              {contentNote && (
                <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-muted)]/50 p-3 text-sm text-[var(--muted)]" role="status">
                  {contentNote}
                </div>
              )}
              {extractionWarning && (
                <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-800" role="status">
                  {extractionWarning}
                </div>
              )}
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
                  {loading && !(progress && progress.total_chunks > 0) && (
                    <div className="mt-2 text-xs text-[var(--teal)]/80">Please wait, this may take a moment for longer lessons.</div>
                  )}
                </div>
              )}

              <div className="flex flex-wrap gap-3">
                <button
                  disabled={loading || extracting}
                  onClick={onGenerate}
                  className="inline-flex items-center justify-center rounded-full bg-[var(--teal)] px-5 py-3 text-sm font-medium text-white hover:opacity-95 disabled:cursor-not-allowed disabled:opacity-60"
                >
                  {loading ? 'Generating...' : 'Generate Speech'}
                </button>
                <button
                  type="button"
                  onClick={() => { setTitle(''); setContent(''); setError(null); setStatus(null); clearSelectedFile() }}
                  className="inline-flex items-center justify-center rounded-full border border-[var(--border)] px-5 py-3 text-sm font-medium text-[var(--text)] hover:bg-[var(--surface-muted)]"
                >
                  Clear form
                </button>
              </div>
            </div>
          </section>
        </div>

        <aside className="space-y-6">
          <section className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5 sm:p-6">
            <h2 className="font-semibold">Sample lessons</h2>
            <p className="mt-1 text-sm text-[var(--muted)]">Use a sample to quickly test the flow.</p>
            <div className="mt-4 space-y-3">
              {SAMPLES.filter((s) => supportedCodes.length === 0 || supportedCodes.includes(s.language)).map((s) => (
                <button
                  key={s.title}
                  onClick={() => {
                    setTitle(s.title)
                    setContent(s.content)
                    setLanguage(s.language)
                    setVoice('')
                    setError(null)
                    setStatus('Sample loaded. Review and generate when ready.')
                  }}
                  className="block w-full rounded-xl border border-[var(--border)] p-4 text-left transition hover:bg-[var(--surface-muted)]"
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="font-medium">{s.title}</div>
                    <span className="rounded-full bg-[var(--teal-soft)] px-2 py-0.5 text-xs text-[var(--teal)]">{s.language.toUpperCase()}</span>
                  </div>
                </button>
              ))}
            </div>
          </section>

          <section className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5 text-sm text-[var(--muted)] sm:p-6">
            <h2 className="font-semibold text-[var(--text)]">Before generating</h2>
            <ul className="mt-3 list-disc space-y-2 pl-5">
              <li>Review extracted content for formatting artifacts.</li>
              <li>Use the selected language for the lesson text.</li>
              <li>Numbers are automatically converted to words for speech.</li>
            </ul>
          </section>
        </aside>
      </div>
    </div>
  )
}
