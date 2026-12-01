import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { createLesson, extractDocument, generateLesson, getLanguages } from '../api/client'
import type { LanguagesResponse } from '../types'

const SAMPLES = [
  {
    title: 'The Solar System',
    language: 'en',
    content:
      'The Sun is at the center of the solar system. Eight planets revolve around it, including Earth. Each planet has its own path, called an orbit.',
  },
  {
    title: 'Photosynthesis',
    language: 'en',
    content:
      'Photosynthesis is the process by which green plants use sunlight, carbon dioxide, and water to make food. This process also produces oxygen for us to breathe.',
  },
  {
    title: 'నీటి చక్రం',
    language: 'te',
    content:
      'నీటి చక్రం అంటే నీరు ఆవిరిగా మారి, మేఘాలుగా ఏర్పడి, వర్షంగా తిరిగి భూమికి చేరే ప్రక్రియ. సూర్యరశ్మి వల్ల నీరు ఆవిరి అవుతుంది.',
  },
  {
    title: 'కిరణజన్య సంయోగక్రియ',
    language: 'te',
    content:
      'ఆకుపచ్చ మొక్కలు సూర్యకాంతి, కార్బన్ డై ఆక్సైడ్ మరియు నీటిని ఉపయోగించి ఆహారాన్ని తయారు చేసే ప్రక్రియను కిరణజన్య సంయోగక్రియ అంటారు.',
  },
]

export default function CreateLesson() {
  const nav = useNavigate()
  const [langs, setLangs] = useState<LanguagesResponse | null>(null)
  const [title, setTitle] = useState('')
  const [content, setContent] = useState('')
  const [language, setLanguage] = useState('')
  const [voice, setVoice] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [status, setStatus] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [fileName, setFileName] = useState<string | null>(null)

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

  const onUpload = async (file: File | null) => {
    if (!file) return
    setError(null)
    setStatus('Extracting document...')
    try {
      const res = await extractDocument(file)
      setContent(res.text)
      setFileName(res.filename)
      if (!title) setTitle(res.filename.replace(/\.[^.]+$/, ''))
      setStatus(
        `Extracted ${res.character_count} characters from ${res.filename}. Review before generating.`,
      )
    } catch (e: any) {
      setError(
        e?.response?.data?.detail?.message ||
          e?.response?.data?.detail ||
          'Document extraction failed',
      )
      setStatus(null)
    }
  }

  const onGenerate = async () => {
    setError(null)
    if (!title.trim()) return setError('Lesson title is required.')
    if (!content.trim()) return setError('Lesson content cannot be empty.')
    if (!language) return setError('Please select a language.')
    setLoading(true)
    setStatus('Creating lesson and generating audio...')
    try {
      const lesson = await createLesson({
        title: title.trim(),
        content: content.trim(),
        language,
        voice: effectiveVoice || undefined,
      })
      await generateLesson(lesson.id, effectiveVoice || undefined)
      nav(`/lessons/${lesson.id}`)
    } catch (e: any) {
      setError(
        e?.response?.data?.detail?.message ||
          e?.response?.data?.detail ||
          'Generation failed',
      )
      setStatus(null)
    } finally {
      setLoading(false)
    }
  }

  const supportedCodes = (langs?.items || []).map((l) => l.code)
  const hasEnglish = supportedCodes.includes('en')
  const hasTelugu = supportedCodes.includes('te')

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Create a lesson</h1>
        <p className="text-[var(--muted)]">
          Paste study content or upload a document, review it, then generate audio with Vachik.
        </p>
      </div>

      {langs && !langs.provider_available && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">
          TTS provider unavailable: {langs.provider_message || 'Check Vachik model configuration.'}{' '}
          You can still create lessons, but generation may fail until the runtime is configured.
        </div>
      )}

      <div className="rounded-xl border border-[var(--border)] bg-[var(--teal-soft)] p-4 text-sm text-[var(--teal)]">
        <strong>Supported languages:</strong>{' '}
        {hasEnglish && hasTelugu
          ? 'English and Telugu. Each language uses its official Vachik Spanda model. The app does not translate between languages.'
          : hasTelugu
            ? 'Telugu only. Vachik Spanda generates Telugu speech from Telugu script; it does not translate English into Telugu.'
            : 'Use a supported language for the selected provider.'}
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-6 lg:col-span-2">
          <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-6 space-y-4">
            <div>
              <label htmlFor="title" className="mb-1 block text-sm font-medium">
                Lesson title
              </label>
              <input
                id="title"
                className="w-full rounded-xl border border-[var(--border)] px-4 py-3"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g. The Solar System / నీటి చక్రం"
              />
            </div>
            <div className="grid gap-4 md:grid-cols-2">
              <div>
                <label htmlFor="language" className="mb-1 block text-sm font-medium">
                  Language
                </label>
                <select
                  id="language"
                  className="w-full rounded-xl border border-[var(--border)] px-4 py-3"
                  value={language}
                  onChange={(e) => {
                    setLanguage(e.target.value)
                    setVoice('')
                  }}
                >
                  {langs?.items.map((l) => (
                    <option key={l.code} value={l.code}>
                      {l.name} ({l.code})
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor="voice" className="mb-1 block text-sm font-medium">
                  Voice
                </label>
                <select
                  id="voice"
                  className="w-full rounded-xl border border-[var(--border)] px-4 py-3"
                  value={effectiveVoice}
                  onChange={(e) => setVoice(e.target.value)}
                >
                  {selectedLang?.voices.map((v) => (
                    <option key={v} value={v}>
                      {v}
                    </option>
                  ))}
                </select>
                <p className="mt-1 text-xs text-[var(--muted)]">
                  Voice options come from the selected model configuration.
                </p>
              </div>
            </div>
            <div>
              <label className="mb-1 block text-sm font-medium">Upload document (TXT/PDF)</label>
              <input
                type="file"
                accept=".txt,.pdf,text/plain,application/pdf"
                onChange={(e) => onUpload(e.target.files?.[0] || null)}
                className="block w-full text-sm"
              />
              {fileName && (
                <p className="mt-1 text-xs text-[var(--muted)]">
                  Extracted from: {fileName}. Review and edit before generating.
                </p>
              )}
            </div>
            <div>
              <label htmlFor="content" className="mb-1 block text-sm font-medium">
                Lesson content
              </label>
              <textarea
                id="content"
                className="min-h-52 w-full rounded-xl border border-[var(--border)] px-4 py-3"
                value={content}
                onChange={(e) => setContent(e.target.value)}
                placeholder="Paste or review educational content in the selected language..."
              />
              <div className="mt-1 text-xs text-[var(--muted)]">{content.length} characters</div>
            </div>
            {error && <div className="rounded-xl bg-red-50 p-3 text-sm text-red-700">{error}</div>}
            {status && (
              <div className="rounded-xl bg-[var(--teal-soft)] p-3 text-sm text-[var(--teal)]">{status}</div>
            )}
            <button
              disabled={loading}
              onClick={onGenerate}
              className="rounded-full bg-[var(--teal)] px-5 py-3 text-sm font-medium text-white disabled:opacity-60"
            >
              {loading ? 'Generating...' : 'Generate Speech'}
            </button>
          </div>
        </div>
        <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-6">
          <h2 className="font-semibold">Sample lessons</h2>
          <p className="mt-1 text-sm text-[var(--muted)]">Use a sample to quickly test the flow.</p>
          <div className="mt-4 space-y-3">
            {SAMPLES.filter((s) => supportedCodes.length === 0 || supportedCodes.includes(s.language)).map(
              (s) => (
                <button
                  key={s.title}
                  onClick={() => {
                    setTitle(s.title)
                    setContent(s.content)
                    setLanguage(s.language)
                    setVoice('')
                  }}
                  className="block w-full rounded-xl border border-[var(--border)] p-4 text-left hover:bg-[var(--surface-muted)]"
                >
                  <div className="font-medium">{s.title}</div>
                  <div className="text-xs text-[var(--muted)]">{s.language.toUpperCase()}</div>
                </button>
              ),
            )}
          </div>
          <div className="mt-6 rounded-xl bg-[var(--surface-muted)] p-4 text-xs text-[var(--muted)]">
            <div className="font-medium text-[var(--text)]">Models</div>
            <div>English: Vachik Spanda English 5M (Apache-2.0)</div>
            <div>Telugu: Vachik Spanda Telugu 5M (CC-BY-4.0)</div>
            <div>16 kHz mono WAV output</div>
          </div>
        </div>
      </div>
    </div>
  )
}
