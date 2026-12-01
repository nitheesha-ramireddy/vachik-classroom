import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, test, vi } from 'vitest'
import CreateLesson from './CreateLesson'

const mockExtract = vi.fn()
const mockCreate = vi.fn()
const mockGenerate = vi.fn()

vi.mock('../api/client', () => ({
  getLanguages: vi.fn().mockResolvedValue({
    items: [
      { code: 'en', name: 'English', voices: ['synth_en_kk'] },
      { code: 'te', name: 'Telugu', voices: ['synth_te_ccF'] },
    ],
    default_model_id: 'm',
    provider: 'mock',
    provider_available: true,
    provider_message: null,
  }),
  extractDocument: (...args: unknown[]) => mockExtract(...args),
  createLesson: (...args: unknown[]) => mockCreate(...args),
  generateLesson: (...args: unknown[]) => mockGenerate(...args),
}))

vi.mock('react-router-dom', async () => {
  const actual = await vi.importActual<typeof import('react-router-dom')>('react-router-dom')
  return { ...actual, useNavigate: () => vi.fn() }
})

describe('CreateLesson upload', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  test('shows upload dropzone and selected file state', async () => {
    mockExtract.mockResolvedValue({
      filename: 'lesson.txt',
      text: 'Hello world',
      raw_text: 'Hello world',
      character_count: 11,
    })

    render(<MemoryRouter><CreateLesson /></MemoryRouter>)
    expect(await screen.findByRole('heading', { name: /Create a lesson/i })).toBeInTheDocument()
    expect(screen.getByText(/Browse files/i)).toBeInTheDocument()
    expect(screen.getByText(/TXT, DOCX, PDF, PPTX/i)).toBeInTheDocument()

    const input = document.getElementById('file-upload') as HTMLInputElement
    const file = new File(['Hello world'], 'lesson.txt', { type: 'text/plain' })
    fireEvent.change(input, { target: { files: [file] } })

    await waitFor(() => expect(mockExtract).toHaveBeenCalled())
    expect(await screen.findByText('lesson.txt')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Remove/i })).toBeInTheDocument()
    expect(screen.getByLabelText(/Lesson content/i)).toHaveValue('Hello world')

    fireEvent.click(screen.getByRole('button', { name: /Remove/i }))
    expect(screen.queryByText('lesson.txt')).not.toBeInTheDocument()
  })

  test('supports drag and drop upload', async () => {
    mockExtract.mockResolvedValue({
      filename: 'drop.txt',
      text: 'Dropped',
      raw_text: 'Dropped',
      character_count: 7,
    })

    render(<MemoryRouter><CreateLesson /></MemoryRouter>)
    const dropzone = await screen.findByLabelText(/Upload document dropzone/i)
    const file = new File(['Dropped'], 'drop.txt', { type: 'text/plain' })
    fireEvent.drop(dropzone, { dataTransfer: { files: [file] } })

    await waitFor(() => expect(mockExtract).toHaveBeenCalled())
    expect(await screen.findByText('drop.txt')).toBeInTheDocument()
  })
})
