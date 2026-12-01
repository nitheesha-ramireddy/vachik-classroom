# Testing

## Backend (Pytest)

```bash
cd backend
source .venv/bin/activate
TTS_PROVIDER=mock pytest -q
.venv/bin/ruff check app tests
.venv/bin/mypy app --ignore-missing-imports --no-site-packages
```

Covers health, languages, voices, lessons CRUD, validation, document extraction, lesson generation, TTS generate/audio endpoints, and audio download. Real Vachik smoke is skipped unless explicitly enabled.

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

Skipped by default because it requires the official `vachik` runtime and model access.

```bash
cd backend
VACHIK_INTEGRATION=real TTS_PROVIDER=vachik pytest -q tests/test_real_vachik_smoke.py

# Direct script (reports BLOCKED clearly if runtime unavailable)
.venv/bin/python scripts/test_vachik_inference.py
```

Current status: **blocked** - official `vachik` runtime is not publicly installable; model is downloaded locally but checkpoint format (`vachik-bhava-packed-v1`) requires the official runtime.
