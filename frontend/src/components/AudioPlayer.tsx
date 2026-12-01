import { useEffect, useRef, useState } from 'react'

export default function AudioPlayer({ src, title }: { src: string; title?: string }) {
  const ref = useRef<HTMLAudioElement | null>(null)
  const [playing, setPlaying] = useState(false)
  const [time, setTime] = useState(0)
  const [duration, setDuration] = useState(0)
  const [volume, setVolume] = useState(1)

  useEffect(() => {
    const audio = ref.current
    if (!audio) return
    const onTime = () => setTime(audio.currentTime)
    const onMeta = () => setDuration(audio.duration || 0)
    const onEnd = () => setPlaying(false)
    audio.addEventListener('timeupdate', onTime)
    audio.addEventListener('loadedmetadata', onMeta)
    audio.addEventListener('ended', onEnd)
    return () => {
      audio.removeEventListener('timeupdate', onTime)
      audio.removeEventListener('loadedmetadata', onMeta)
      audio.removeEventListener('ended', onEnd)
    }
  }, [src])

  const toggle = async () => {
    const audio = ref.current
    if (!audio) return
    if (playing) { audio.pause(); setPlaying(false) }
    else { await audio.play(); setPlaying(true) }
  }

  const fmt = (s: number) => {
    if (!Number.isFinite(s)) return '0:00'
    const m = Math.floor(s / 60)
    const sec = Math.floor(s % 60).toString().padStart(2, '0')
    return `${m}:${sec}`
  }

  return (
    <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface-muted)]/30 p-4 sm:p-5">
      {title && <div className="mb-3 text-sm font-medium text-[var(--text)]">{title}</div>}
      <audio ref={ref} src={src} preload="metadata" />
      <div className="flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-center">
        <div className="flex items-center gap-2">
          <button
            onClick={toggle}
            className="inline-flex items-center justify-center rounded-full bg-[var(--teal)] px-4 py-2 text-sm font-medium text-white hover:opacity-95"
          >
            {playing ? 'Pause' : 'Play'}
          </button>
          <button
            onClick={() => {
              if (ref.current) {
                ref.current.currentTime = 0
                setTime(0)
              }
            }}
            className="rounded-full border border-[var(--border)] px-4 py-2 text-sm hover:bg-[var(--surface)]"
          >
            Replay
          </button>
        </div>

        <div className="flex min-w-0 flex-1 items-center gap-3">
          <div className="w-24 shrink-0 text-sm tabular-nums text-[var(--muted)]">
            {fmt(time)} / {fmt(duration)}
          </div>
          <input
            aria-label="Seek"
            type="range"
            min={0}
            max={duration || 0}
            step={0.1}
            value={time}
            onChange={(e) => {
              const v = Number(e.target.value)
              if (ref.current) ref.current.currentTime = v
              setTime(v)
            }}
            className="h-2 min-w-0 flex-1 cursor-pointer accent-[var(--teal)]"
          />
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <label className="flex items-center gap-2 text-sm text-[var(--muted)]">
            <span>Vol</span>
            <input
              aria-label="Volume"
              type="range"
              min={0}
              max={1}
              step={0.05}
              value={volume}
              onChange={(e) => {
                const v = Number(e.target.value)
                setVolume(v)
                if (ref.current) ref.current.volume = v
              }}
              className="w-24 cursor-pointer accent-[var(--teal)]"
            />
          </label>
          <a
            href={src}
            download
            className="rounded-full border border-[var(--border)] px-4 py-2 text-sm hover:bg-[var(--surface)]"
          >
            Download
          </a>
        </div>
      </div>
    </div>
  )
}
