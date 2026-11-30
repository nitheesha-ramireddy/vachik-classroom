# Testing

## Backend (Pytest)

```bash
cd backend
source .venv/bin/activate
TTS_PROVIDER=mock pytest -q
```

Covers health, languages, lessons CRUD, validation, document extraction, generation with mock provider, audio download.

## Frontend (Vitest + RTL)

```bash
cd frontend
npm test
```

## E2E (Playwright)

```bash
cd frontend
npx playwright install chromium
npm run test:e2e
```

Uses `TTS_PROVIDER=mock` via Playwright webServer.

## Real Vachik smoke test

The real test is skipped by default because it requires the official `vachik` runtime and model access.

```bash
cd backend
VACHIK_INTEGRATION=real TTS_PROVIDER=vachik pytest -q tests/test_real_vachik_smoke.py
```

If the `vachik` package or model is unavailable, the test skips/fails with a clear message depending on environment.
