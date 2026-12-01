# Vachik Classroom

AI-powered learning audio platform that converts study materials into spoken lessons using Swecha's Vachik Text-to-Speech (TTS) models.

## What it does

- Create lessons from pasted text or uploaded TXT/PDF documents.
- Select a Vachik-supported language and voice.
- Generate lesson audio through a dedicated Vachik TTS service layer.
- Play, seek, replay, download, and manage generated lesson audio.
- Store lesson metadata in SQLite and audio files in local storage.

## Vachik model research

Official collection: https://huggingface.co/collections/viswamaicoe/vachik-tts

Recommended model for this app: **`viswamaicoe/vachik-bhava-indic-82M`** (multilingual Bhava model, 7 Indian languages + Indian English, 21 voices, 42 MB, CC-BY-SA-4.0).

See [docs/vachik-model-research.md](docs/vachik-model-research.md) for full research findings.

### Important integration note

The Bhava model card documents a `vachik` Python runtime:

```bash
pip install "vachik[bhava]"
```

```python
import vachik
tts = vachik.from_pretrained("viswamaicoe/vachik-bhava-indic-82M")
audio = tts("text", voice="syspin_te_f")
vachik.save_wav("out.wav", audio, tts.sample_rate)
```

As of 2026-11-30, the `vachik` package was not discoverable on PyPI/GitHub/Swecha GitLab during research. This repository implements a real `VachikProvider` that uses the documented API when the runtime is installed, and a deterministic `MockTTSProvider` for local development/tests. Mock mode is explicitly labeled and never represented as Vachik inference.

## Tech stack

- **Backend**: Python, FastAPI, Pydantic, SQLAlchemy, SQLite, Pytest, HTTPX
- **Frontend**: React, TypeScript, Vite, Tailwind CSS, React Router, Axios, Vitest, React Testing Library, Playwright
- **TTS**: Vachik provider abstraction (`vachik` real provider + `mock` deterministic provider)

## Repository structure

```text
backend/
  app/
    api/routes/        # health, languages, lessons, documents
    core/              # config, exceptions
    database/          # SQLAlchemy engine/session/base
    models/            # Lesson model
    schemas/           # Pydantic request/response schemas
    services/
      tts/             # base, vachik, mock, factory
      audio_storage.py
      document_parser.py
      lesson_service.py
    main.py
  tests/
frontend/
  src/
    api/               # API client
    components/        # Layout, AudioPlayer
    pages/             # Dashboard, CreateLesson, LessonLibrary, LessonDetails
  e2e/                 # Playwright smoke tests
docs/
```

## Setup

### Prerequisites

- Python 3.11+ (developed/tested with 3.13)
- Node.js 20+ and npm
- Optional for real Vachik inference: install official Vachik runtime when available, model cache/download access, and `espeak-ng` for English text paths as documented by the model.

### Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# For deterministic local mode:
# TTS_PROVIDER=mock
uvicorn app.main:app --reload --port 8000
```

API: http://localhost:8000  
Health: http://localhost:8000/api/health

### Frontend

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

App: http://localhost:5173

## Environment variables

See `backend/.env.example` and `frontend/.env.example`.

| Variable | Default | Description |
|---|---|---|
| `TTS_PROVIDER` | `vachik` | `vachik` or `mock` |
| `VACHIK_MODEL_ID` | `viswamaicoe/vachik-bhava-indic-82M` | Hugging Face model ID |
| `VACHIK_CACHE_DIR` | empty | Optional model cache dir |
| `VACHIK_DEVICE` | `cpu` | Device hint for runtime |
| `HF_TOKEN` | empty | Optional HF token for gated/private models |
| `DATABASE_URL` | `sqlite:///./data/vachik_classroom.db` | SQLite DB URL |
| `MAX_TEXT_LENGTH` | `5000` | Max lesson/document chars |
| `MAX_UPLOAD_SIZE_MB` | `10` | Upload size limit |
| `VITE_API_BASE_URL` | `http://localhost:8000/api` | Frontend API base |

## API endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/health` | Health, model availability, and loading status |
| GET | `/api/languages` | Supported languages and voices |
| GET | `/api/voices` | Flat voice/style list |
| POST | `/api/tts/generate` | Generate audio from text/language/voice |
| GET | `/api/tts/audio/{audio_id}` | Stream/download generated TTS audio |
| GET | `/api/lessons` | List lessons (`q`, `language` filters) |
| POST | `/api/lessons` | Create lesson |
| GET | `/api/lessons/{lesson_id}` | Get lesson |
| DELETE | `/api/lessons/{lesson_id}` | Delete lesson and audio |
| POST | `/api/lessons/{lesson_id}/generate` | Generate audio for a lesson |
| POST | `/api/documents/extract` | Extract text from TXT/PDF |
| GET | `/api/lessons/{lesson_id}/audio` | Stream/play lesson audio |
| GET | `/api/lessons/{lesson_id}/download` | Download lesson audio |

## Testing

### Backend

```bash
cd backend
TTS_PROVIDER=mock ../backend/.venv/bin/pytest -q
# or after activating venv:
TTS_PROVIDER=mock pytest -q
```

Lint:

```bash
cd backend
../backend/.venv/bin/ruff check app tests
```

### Frontend

```bash
cd frontend
npm run lint
npm run typecheck
npm test
npm run build
```

### Playwright E2E

```bash
cd frontend
npx playwright install chromium
npm run test:e2e
```

E2E uses mock TTS provider via Playwright `webServer` configuration.

### Real Vachik smoke test (separate)

When the official `vachik` runtime and model are available:

```bash
cd backend
TTS_PROVIDER=vachik VACHIK_MODEL_ID=viswamaicoe/vachik-bhava-indic-82M \
  .venv/bin/pytest -q tests/test_real_vachik_smoke.py

# Direct inference script (writes WAV only locally; never commit generated audio)
.venv/bin/python scripts/test_vachik_inference.py
```

## Real inference status (current)

- **Working now (real Vachik Spanda ONNX)**: `viswamaicoe/vachik-spanda-telugu-callcentre-5M` integrated via direct ONNX Runtime (`backend/app/services/tts/spanda.py`), using official model files downloaded to `backend/models/vachik-spanda-telugu-callcentre-5M/` (gitignored). Produces real 16kHz mono WAV audio on CPU.
  - Set `TTS_PROVIDER=vachik-spanda` and `VACHIK_MODEL_ID=viswamaicoe/vachik-spanda-telugu-callcentre-5M`.
  - **Telugu only, single voice** (`synth_te_ccF`). This model accepts Telugu script; it **cannot read English notes** or translate English to Telugu speech. English/Latin/digit input is rejected with a clear validation error.
- **Bhava (blocked)**: `viswamaicoe/vachik-bhava-indic-82M` downloaded locally, but official `vachik` runtime is not publicly available and checkpoint is custom `vachik-bhava-packed-v1` (stock Kokoro incompatible). Provider is ready for when official runtime is published.
- **Mock**: `TTS_PROVIDER=mock` gives deterministic audio for tests/dev; never reported as real Vachik output.

(See `docs/testing.md` for gating details; real-model test should be skipped unless explicitly enabled.)

## Live demo

1. Start backend with `TTS_PROVIDER=mock` for deterministic demo, or `TTS_PROVIDER=vachik` when runtime/model are available.
2. Start frontend.
3. Open dashboard, create a lesson, generate speech, play audio.
4. Upload TXT/PDF, review extracted text, generate.
5. Open library, search, play, download, delete.

## License/attribution notes

Vachik Bhava model is CC-BY-SA-4.0; follow model card attribution requirements when using real model outputs. This repository does not bundle model weights.
