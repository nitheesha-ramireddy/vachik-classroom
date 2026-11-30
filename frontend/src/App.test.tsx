import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { expect, test, vi } from 'vitest'
import App from './App'

vi.mock('./api/client', () => ({
  listLessons: vi.fn().mockResolvedValue({ items: [], total: 0 }),
  getLanguages: vi.fn().mockResolvedValue({ items: [{ code: 'en', name: 'Indian English', voices: ['en_ta_f'] }], default_model_id: 'm', provider: 'mock', provider_available: true, provider_message: null }),
  getLesson: vi.fn(),
  createLesson: vi.fn(),
  generateLesson: vi.fn(),
  extractDocument: vi.fn(),
  deleteLesson: vi.fn(),
  audioUrl: vi.fn(),
  downloadUrl: vi.fn(),
}))

test('renders dashboard', async () => {
  render(<MemoryRouter initialEntries={['/']}><App /></MemoryRouter>)
  expect(await screen.findByText(/Turn study materials into spoken lessons/i)).toBeInTheDocument()
})

test('renders create lesson page', async () => {
  render(<MemoryRouter initialEntries={['/create']}><App /></MemoryRouter>)
  expect(await screen.findByRole('heading', { name: /Create a lesson/i })).toBeInTheDocument()
})
