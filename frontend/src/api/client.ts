import axios from 'axios'
import type { GenerationProgress, GenerationResponse, LanguageInfo, LanguagesResponse, Lesson, LessonListResponse } from '../types'

const baseURL = import.meta.env.VITE_API_BASE_URL || '/api'

export const api = axios.create({ baseURL })

export async function getHealth() {
  const { data } = await api.get('/health')
  return data
}

export async function getLanguages(): Promise<LanguagesResponse> {
  const { data } = await api.get<LanguagesResponse>('/languages')
  return data
}

export async function listLessons(params?: { q?: string; language?: string }): Promise<LessonListResponse> {
  const { data } = await api.get<LessonListResponse>('/lessons', { params })
  return data
}

export async function getLesson(id: string): Promise<Lesson> {
  const { data } = await api.get<Lesson>(`/lessons/${id}`)
  return data
}

export async function createLesson(payload: { title: string; content: string; language: string; voice?: string }) {
  const { data } = await api.post<Lesson>('/lessons', payload)
  return data
}

export async function deleteLesson(id: string) {
  await api.delete(`/lessons/${id}`)
}

export async function generateLesson(id: string, voice?: string): Promise<GenerationResponse> {
  const { data } = await api.post<GenerationResponse>(`/lessons/${id}/generate`, { voice })
  return data
}

export async function getGenerationProgress(id: string): Promise<GenerationProgress> {
  const { data } = await api.get<GenerationProgress>(`/lessons/${id}/generation-progress`)
  return data
}

export async function extractDocument(
  file: File,
): Promise<{
  filename: string
  text: string
  raw_text?: string
  character_count: number
  over_limit?: boolean
  limit?: number
  message?: string
}> {
  const form = new FormData()
  form.append('file', file)
  const { data } = await api.post('/documents/extract', form)
  return data
}

export function audioUrl(lesson: Lesson): string | undefined {
  if (!lesson.audio_url) return undefined
  if (lesson.audio_url.startsWith('http')) return lesson.audio_url
  return `${baseURL.replace(/\/api$/, '')}${lesson.audio_url}`
}

export function downloadUrl(lesson: Lesson): string | undefined {
  if (!lesson.download_url) return undefined
  if (lesson.download_url.startsWith('http')) return lesson.download_url
  return `${baseURL.replace(/\/api$/, '')}${lesson.download_url}`
}

export type { LanguageInfo }
