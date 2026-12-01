# Vachik Classroom

AI-powered learning audio platform that converts study materials into spoken lessons using Swecha's Vachik Text-to-Speech (TTS) models.

## What it does

- Create lessons from pasted text or uploaded TXT, DOCX, PDF, or PPTX documents.
- Select a Vachik-supported language and voice.
- Generate lesson audio through a dedicated Vachik TTS service layer.
- Play, seek, replay, download, and manage generated lesson audio.
- Store lesson metadata in SQLite and audio files in local storage.

## Vachik model research

Official collection: https://huggingface.co/collections/viswamaicoe/vachik-tts

**Recommended / integrated models for this app:**

- **English**: `viswamaicoe/vachik-spanda-english-5M` (Apache-2.0) — 16 kHz mono WAV, single voice `synth_en_kk`; integrated via direct ONNX Runtime.
- **Telugu**: `viswamaicoe/vachik-spanda-telugu-callcentre-5M` (CC-BY-4.0) — 16 kHz mono WAV, single voice `synth_te_ccF`; integrated via direct ONNX Runtime.

**Researched / future:** `viswamaicoe/vachik-bhava-indic-82M` (multilingual Bhava, CC-BY-SA-4.0) was evaluated, but real inference is currently blocked by the unavailable official `vachik` runtime and custom checkpoint format.

See [docs/vachik-model-research.md](docs/vachik-model-research.md) for full research findings.

## Tech stack

- **Backend**: Python, FastAPI, Pydantic, SQLAlchemy, SQLite, Pytest, HTTPX
- **Frontend**: React, TypeScript, Vite, Tailwind CSS, React Router, Axios, Vitest, React Testing Library, Playwright
- **TTS**: Vachik provider abstraction (real Spanda ONNX providers for English/Telugu + mock deterministic provider for tests/dev)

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
| `MAX_TEXT_LENGTH` | `20000` | Max lesson text characters |
| `MAX_EXTRACTED_TEXT_LENGTH` | `50000` | Max extracted document characters |
| `MAX_UPLOAD_TXT_BYTES` | `102400` | Max TXT upload size (100 KB) |
| `MAX_UPLOAD_DOCX_BYTES` | `5242880` | Max DOCX upload size (5 MB) |
| `MAX_UPLOAD_PDF_BYTES` | `10485760` | Max PDF upload size (10 MB) |
| `MAX_UPLOAD_PPTX_BYTES` | `10485760` | Max PPTX upload size (10 MB) |
| `TTS_MAX_CHUNK_CHARS` | `1200` | Max chars per TTS chunk for long-text safeguards |
| `TTS_MAX_CHUNKS` | `40` | Max TTS chunks per generation request |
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
| POST | `/api/documents/extract` | Extract text from TXT/DOCX/PDF/PPTX |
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

## License/attribution notes

Vachik Bhava model is CC-BY-SA-4.0; follow model card attribution requirements when using real model outputs. This repository does not bundle model weights.
