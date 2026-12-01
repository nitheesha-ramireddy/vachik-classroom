import { expect, test } from '@playwright/test'

test('1. dashboard loads and navigates to create lesson', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByText('Turn study materials into spoken lessons')).toBeVisible()
  await page.getByText('About & credits').click()
  await expect(page.getByText('CC-BY-4.0').first()).toBeVisible()
  await page.getByRole('link', { name: 'Create New Lesson' }).click()
  await expect(page.getByRole('heading', { name: 'Create a lesson' })).toBeVisible()
})

test('2. create English lesson, generate audio, and play', async ({ page }) => {
  await page.goto('/create')
  await page.getByLabel('Lesson title').fill('E2E English Lesson')
  await page.getByLabel('Language').selectOption('en')
  await page.getByLabel('Lesson content').fill('The Earth revolves around the Sun and completes one orbit in one year.')
  await page.getByRole('button', { name: 'Generate Speech' }).click()
  await expect(page.getByText('Generated audio')).toBeVisible({ timeout: 15000 })
  await expect(page.locator('audio')).toHaveAttribute('src', /\/api\/lessons\/.*\/audio/)
  await expect(page.getByRole('button', { name: 'Play', exact: true })).toBeVisible()
})

test('3. create Telugu lesson, generate audio, and play', async ({ page }) => {
  await page.goto('/create')
  await page.getByLabel('Lesson title').fill('E2E Telugu Lesson')
  await page.getByLabel('Language').selectOption('te')
  await page.getByLabel('Lesson content').fill('నీటి చక్రం అంటే నీరు ఆవిరిగా మారి మేఘాలుగా ఏర్పడుతుంది.')
  await page.getByRole('button', { name: 'Generate Speech' }).click()
  await expect(page.getByText('Generated audio')).toBeVisible({ timeout: 15000 })
  await expect(page.locator('audio')).toHaveAttribute('src', /\/api\/lessons\/.*\/audio/)
})

test('4. generated lesson appears in library and can be opened', async ({ page }) => {
  await page.goto('/create')
  await page.getByLabel('Lesson title').fill('Library E2E Lesson')
  await page.getByLabel('Lesson content').fill('కంప్యూటర్ అనేది సమాచారం ప్రాసెస్ చేసే పరికరం.')
  await page.getByRole('button', { name: 'Generate Speech' }).click()
  await expect(page.getByText('Generated audio')).toBeVisible({ timeout: 15000 })

  await page.getByRole('link', { name: 'Lesson Library' }).click()
  await expect(page.getByRole('heading', { name: 'Lesson library' })).toBeVisible()
  await page.getByPlaceholder('Search by title').fill('Library E2E')
  await page.getByRole('button', { name: 'Search' }).click()
  await expect(page.getByRole('link', { name: 'Library E2E Lesson' }).first()).toBeVisible()
  await page.getByRole('link', { name: 'Library E2E Lesson' }).first().click()
  await expect(page.getByRole('heading', { name: 'Library E2E Lesson' })).toBeVisible()
})

test('5. library search and delete lesson', async ({ page }) => {
  await page.goto('/create')
  await page.getByLabel('Lesson title').fill('Delete Me Lesson')
  await page.getByLabel('Lesson content').fill('ఇది తొలగించాల్సిన పాఠం.')
  await page.getByRole('button', { name: 'Generate Speech' }).click()
  await expect(page.getByText('Generated audio')).toBeVisible({ timeout: 15000 })

  await page.goto('/library')
  await page.getByPlaceholder('Search by title').fill('Delete Me')
  await page.getByRole('button', { name: 'Search' }).click()
  await expect(page.getByRole('link', { name: 'Delete Me Lesson' })).toBeVisible()
  page.on('dialog', (d) => d.accept())
  await page.getByRole('button', { name: 'Delete' }).first().click()
  await expect(page.getByRole('link', { name: 'Delete Me Lesson' })).toHaveCount(0)
})

test('6. lesson details regenerate and download link', async ({ page }) => {
  await page.goto('/create')
  await page.getByLabel('Lesson title').fill('Regenerate Lesson')
  await page.getByLabel('Lesson content').fill('భిన్నం అనేది పూర్తి భాగంలో కొంత భాగాన్ని చూపిస్తుంది.')
  await page.getByRole('button', { name: 'Generate Speech' }).click()
  await expect(page.getByText('Generated audio')).toBeVisible({ timeout: 15000 })
  const download = page.getByRole('link', { name: 'Download' }).first()
  await expect(download).toBeVisible()
  await expect(download).toHaveAttribute('href', /\/api\/lessons\/.*\/audio/)
  await page.getByRole('button', { name: 'Regenerate Audio' }).click()
  await expect(page.getByText('Audio generated.')).toBeVisible({ timeout: 15000 })
})

test('7. validation errors for empty input', async ({ page }) => {
  await page.goto('/create')
  await page.getByRole('button', { name: 'Generate Speech' }).click()
  await expect(page.getByText('Lesson title is required.')).toBeVisible()
  await page.getByLabel('Lesson title').fill('Title only')
  await page.getByRole('button', { name: 'Generate Speech' }).click()
  await expect(page.getByText('Lesson content cannot be empty.')).toBeVisible()
})
