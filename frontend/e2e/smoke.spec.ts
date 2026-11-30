import { expect, test } from '@playwright/test'

test('dashboard loads and navigates to create lesson', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByText('Turn study materials into spoken lessons')).toBeVisible()
  await page.getByRole('link', { name: 'Create New Lesson' }).click()
  await expect(page.getByRole('heading', { name: 'Create a lesson' })).toBeVisible()
})

test('create lesson, generate audio, play', async ({ page }) => {
  await page.goto('/create')
  await page.getByLabel('Lesson title').fill('E2E Lesson')
  await page.getByLabel('Lesson content').fill('This is a test lesson for audio generation.')
  await page.getByRole('button', { name: 'Generate Speech' }).click()
  await expect(page.getByText('Generated audio')).toBeVisible({ timeout: 15000 })
  await expect(page.locator('audio')).toHaveAttribute('src', /\/api\/lessons\/.*\/audio/)
})
