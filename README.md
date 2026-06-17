# Salesforce AI Data Entry Copilot

A local-first, self-hosted web application that turns unstructured inputs (emails, spreadsheets, CSVs, PDFs, images, plain text) into Salesforce records using a locally-run AI model, with **mandatory human review** before anything is written to Salesforce.

**No record is ever created without explicit human approval.**

## Architecture

```
┌─────────────┐     ┌──────────────┐     ┌─────────────┐
│  Next.js    │────▶│   FastAPI    │────▶│ Salesforce  │
│  Frontend   │     │   Backend    │     │  REST API   │
└─────────────┘     └──────┬───────┘     └─────────────┘
                           │
                    ┌──────┴───────┐
                    │    Ollama    │  (local only)
                    │   SQLite     │  (tokens, cache, audit)
                    └──────────────┘
```

- **Frontend**: Next.js, TypeScript, Tailwind, shadcn/ui
- **Backend**: FastAPI (Python) — owns all Salesforce and Ollama interaction
- **AI**: Ollama with structured JSON schema outputs
- **Datastore**: SQLite (encrypted tokens, metadata cache, audit log)

## Prerequisites

### 1. Salesforce Connected App

Create a Connected App (or External Client App) in your Salesforce org:

1. Setup → App Manager → New Connected App
2. Enable OAuth Settings
3. Callback URL: `http://localhost:8000/api/auth/callback`
4. Scopes: `api`, `refresh_token`, `openid`, `id`
5. Enable PKCE (Proof Key for Code Exchange)
6. Note the **Consumer Key** (Client ID) and **Consumer Secret**

### 2. Ollama

Install [Ollama](https://ollama.com) and pull models appropriate for your hardware:

```bash
# Text extraction (adjust quant/size to your RAM/VRAM)
ollama pull qwen2.5:7b-instruct-q4_K_M

# Vision (for scanned PDFs / images)
ollama pull llava:7b
```

**RAM guidance**: 7B Q4 models need ~6–8 GB RAM. 13B+ models need 16 GB+. Vision models add VRAM requirements if using GPU.

Verify: `ollama list` and `curl http://localhost:11434/api/tags`

### 3. Python 3.10+ and Node.js 18+

## Quick Start (Development)

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# Generate encryption key
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"

cp .env.example .env
# Edit .env with SF_CLIENT_ID, SF_CLIENT_SECRET, ENCRYPTION_KEY, SESSION_SECRET

python main.py
```

API runs at `http://localhost:8000`

### Frontend

```bash
cd frontend
cp .env.local.example .env.local
npm install
npm run dev
```

UI runs at `http://localhost:3000`

### Try the UI without Salesforce (dev mock mode)

Set `DEV_MOCK_MODE=true` in `backend/.env` (no Salesforce credentials or Ollama required):

```bash
# backend/.env
DEV_MOCK_MODE=true
```

Then start backend + frontend and click **"Try without Salesforce (dev mock)"** on the home page. You can walk through object selection, upload/paste, review, and simulated insert with mock data.

## Workflow

1. **Log in** with Salesforce OAuth (Authorization Code + PKCE)
2. **Select** a createable object (discovered via REST describe)
3. **Choose** record type if applicable
4. **Upload** or paste source data
5. **Review** AI-extracted fields on the split-screen review page
6. **Edit** any field; fix validation errors and review warnings
7. **Approve** to insert — backend calls Salesforce REST API
8. **Audit** — every attempt is logged with AI output, edits, and result

## Security

| Data | Storage |
|------|---------|
| OAuth tokens | Encrypted at rest (Fernet), server-side only, HTTP-only cookie for session |
| Uploaded files | Encrypted on disk, scoped to session, auto-expire |
| AI inference | Local Ollama only — no external inference |
| Network egress | Salesforce APIs only (plus Ollama on localhost) |

**Production**: Use HTTPS, OS-level secret storage for `ENCRYPTION_KEY`, set `secure=True` on cookies, and run behind a reverse proxy.

## Configuration

| Variable | Description |
|----------|-------------|
| `SF_CLIENT_ID` | Salesforce Connected App consumer key |
| `SF_CLIENT_SECRET` | Salesforce Connected App consumer secret |
| `SF_REDIRECT_URI` | OAuth callback URL |
| `SF_LOGIN_URL` | `https://login.salesforce.com` or sandbox URL |
| `ENCRYPTION_KEY` | Fernet key for token/file encryption |
| `SESSION_SECRET` | Session signing secret |
| `OLLAMA_BASE_URL` | Default `http://localhost:11434` |
| `OLLAMA_TEXT_MODEL` | Text extraction model tag |
| `OLLAMA_VISION_MODEL` | Vision model tag |
| `DATABASE_URL` | SQLite path or Postgres connection string |
| `FILE_RETENTION_HOURS` | Uploaded file TTL (default 24) |
| `FRONTEND_URL` | CORS origin (default `http://localhost:3000`) |

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/auth/login` | Start OAuth flow |
| GET | `/api/auth/callback` | OAuth callback |
| GET | `/api/auth/me` | Current user |
| GET | `/api/objects` | List createable objects |
| GET | `/api/objects/{name}/describe` | Field metadata |
| POST | `/api/workflow/upload` | Upload file + extract |
| POST | `/api/workflow/paste` | Paste text + extract |
| GET | `/api/workflow/attempts/{id}` | Review data |
| POST | `/api/workflow/attempts/{id}/approve` | Insert record |
| GET | `/api/audit` | Audit log list |
| GET | `/api/settings` | Runtime settings |

## Hardened Local Deployment

1. **HTTPS**: Terminate TLS with nginx/Caddy in front of both services
2. **Secrets**: Store `ENCRYPTION_KEY` in macOS Keychain, Linux secret service, or env file with restricted permissions (`chmod 600`)
3. **Process supervision**: Use systemd, launchd, or supervisord
4. **Logging**: Structured JSON logs (configured in `main.py`); never log raw PII by default
5. **Backups**: Backup `./data/copilot.db` and encryption key together

## Acceptance Criteria Checklist

- [x] Salesforce OAuth (Auth Code + PKCE), tokens encrypted server-side
- [x] Createable objects/fields via REST describe (not Metadata API)
- [x] Object + record type selection by user
- [x] Upload email/spreadsheet/PDF/image/text → schema-constrained Ollama extraction
- [x] Deterministic attention flags, duplicate warnings, anomaly warnings
- [x] Editable review screen; approve disabled on validation errors
- [x] Backend insert with Salesforce error surfacing
- [x] Searchable audit log with AI output, edits, and results
- [x] No automatic record creation

## License

MIT
