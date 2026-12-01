export type LessonStatus = 'draft' | 'generating' | 'ready' | 'failed'

export interface Lesson {
  id: string
  title: string
  content: string
  language: string
  voice: string | null
  status: LessonStatus
  audio_url: string | null
  download_url: string | null
  audio_duration_seconds: number | null
  audio_size_bytes: number | null
  error_message: string | null
  is_sample: boolean
  created_at: string
  updated_at: string
}

export interface LessonListResponse {
  items: Lesson[]
  total: number
}

export interface LanguageInfo {
  code: string
  name: string
  voices: string[]
}

export interface UploadLimit {
  ext: string
  max_bytes: number
  label: string
}

export interface ContentLimits {
  max_text_length: number
  max_extracted_text_length: number
  upload_limits: UploadLimit[]
}

export interface LanguagesResponse {
  items: LanguageInfo[]
  default_model_id: string
  provider: string
  provider_available: boolean
  provider_message: string | null
  limits?: ContentLimits
}

export interface GenerationResponse {
  lesson_id: string
  status: string
  message: string
  audio_url: string | null
  download_url: string | null
  duration_seconds: number | null
  language: string | null
  voice: string | null
}

export interface GenerationProgress {
  lesson_id: string
  status: 'idle' | 'preparing' | 'generating' | 'complete' | 'failed'
  current_chunk: number
  total_chunks: number
  percent: number
  message: string
  updated_at?: string
}
