# Tailor — AI Resume Customizer

Tailor is a full-stack tool that rewrites a resume for a specific job description without inventing experience. Paste a JD, upload a PDF or DOCX, review the tailored resume and a transparent change summary, then download it as PDF, DOCX, or TXT.

The editing is intentionally conservative: the LLM may reorder, rephrase, and emphasize existing facts, but it must not add employers, dates, degrees, certifications, metrics, skills, or achievements.

![Tailor home screen](docs/screenshots/home.jpg)

## Live demo

- **Frontend:** <https://frontend-mocha-rho-89.vercel.app>
- **Backend API:** <https://llm-resume-customizer.onrender.com>
- **API docs:** <https://llm-resume-customizer.onrender.com/docs>
- **Health:** <https://llm-resume-customizer.onrender.com/health>

The free-tier backend can cold-start after inactivity, so the first request may take 30–60 seconds.

## AI tools used

| Purpose | Tool |
| --- | --- |
| Runtime LLM gateway | **Any OpenAI-compatible** `/chat/completions` API (OpenRouter is the current default) |
| Resume model | `LLM_MODEL`, default `google/gemma-4-31b-it:free` — any compatible model can be used |
| Prompting | Custom system/user prompt in `app/services/prompts.py` |
| Output validation | Pydantic schema validation + one JSON-repair retry |
| Development assistance | OpenCode coding agent for implementation, review, and test runs |

No LangChain, no agent framework, and no private credentials are included in the repository. The application is a direct API integration; the resume logic and prompts are implemented in this codebase.

Provider keys are supplied only through environment variables (`LLM_API_KEY` and optional `LLM_FALLBACK_API_KEY`). Do not commit `.env` or `.env.local`; only the placeholder `.env.example` files belong in git.

## Tech stack

| Layer | Technology |
| --- | --- |
| Frontend | Next.js 15 (App Router), TypeScript (strict), Tailwind CSS |
| Backend | Python 3.11+, FastAPI, Uvicorn, Pydantic v2 |
| Resume parsing | `pdfplumber` (PDF), `python-docx` (DOCX) |
| File generation | `reportlab` (PDF), `python-docx` (DOCX), plain text |
| LLM | Any OpenAI-compatible chat completions API; OpenRouter is the current default |
| Model | `LLM_MODEL`, default `google/gemma-4-31b-it:free` (open-weight) |
| Provider fallback | Optional second OpenAI-compatible API via `LLM_FALLBACK_*` |
| Config | `pydantic-settings` + `.env` |
| Hosting | Vercel (frontend) + Render (backend) |

No database, no authentication, no extra services, no state or UI libraries.

## Features

### Core

- Job description validation (minimum 100 characters, live count).
- PDF/DOCX upload with click or drag-and-drop, filename/size display, removal, and replacement.
- Client-side and server-side validation: type, 5 MB limit, real PDF/DOCX signature, minimum extracted text.
- Text extraction from PDF and DOCX, including DOCX tables.
- LLM tailoring with a strong truth-preserving system prompt.
- Structured result: summary, skills, experience, education, projects, certifications.
- Match score (0–100) with a stated rubric.
- Matched skills, suggested missing keywords, and a change summary.
- Download as PDF, DOCX, or TXT.
- Friendly error messages for invalid files, parsing failures, LLM failures, and network issues.

### Bonuses implemented

- Animated circular match-score visual with a qualitative label.
- Word-level diff view (custom TypeScript LCS implementation, no extra library) for the summary and experience bullets, with similarity-based bullet pairing.
- Section-wise customization: choose Summary, Skills, and/or Experience. Unselected sections are copied verbatim by the prompt.

### Deliberately out of scope

Cover letter generation, authentication, persistence/history, multiple saved versions, streaming, and ATS scoring beyond the match-score rubric.

## Architecture

```mermaid
flowchart LR
    U[User] -->|browser| F["Next.js App Router<br/>Vercel"]
    F -->|"multipart: JD + PDF/DOCX"| B["FastAPI<br/>Render"]
    B --> P["parser.py<br/>pdfplumber / python-docx"]
    B --> L["llm_service.py<br/>OpenAI-compatible client"]
    L -->|"JD + resume + JSON schema"| G["Configured LLM API<br/>LLM_BASE_URL / LLM_MODEL"]
    G -->|"validated JSON"| L
    B --> E["exporter.py<br/>reportlab / python-docx / txt"]
    E -->|"PDF / DOCX / TXT attachment"| F
```

```
Browser
  └─ Next.js (UI, validation, diff)
       ├─ POST /api/customize ──► FastAPI ──► parser ──► LLM API ──► Pydantic validation
       └─ POST /api/export ─────► FastAPI ──► exporter ──► file download
```

The provider is isolated in `backend/app/services/llm_service.py` and talks to any OpenAI-compatible `/chat/completions` API. Change `LLM_BASE_URL`, `LLM_API_KEY`, and `LLM_MODEL` to switch providers or models; no provider-specific code change is needed. Add a second API with `LLM_FALLBACK_*` for automatic failover.

## Repository layout

```
.
├── backend/
│   ├── app/
│   │   ├── main.py               # FastAPI app, CORS, health, error handlers
│   │   ├── config.py             # env-backed settings
│   │   ├── schemas.py            # Pydantic request/response models
│   │   ├── routers/resume.py     # /api/customize and /api/export
│   │   └── services/
│   │       ├── parser.py         # PDF/DOCX text extraction + validation
│   │       ├── llm_service.py    # generic OpenAI-compatible call, retry, error mapping
│   │       ├── prompts.py        # system/user/repair prompts
│   │       └── exporter.py       # PDF/DOCX/TXT generation
│   ├── tests/                    # pytest: parser, LLM repair, API, exporter
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── app/                      # App Router page, layout, global styles
│   ├── components/               # small, single-purpose UI components
│   ├── lib/                      # API client, types, diff, formatting
│   ├── package.json
│   └── .env.example
├── docs/screenshots/
├── render.yaml
├── .gitignore
└── README.md
```

## How the LLM step works

The system prompt (`backend/app/services/prompts.py`) is the core of the product:

1. **Truth rules first.** No fabricated employers, titles, dates, degrees, certifications, metrics, tools, responsibilities, or skills. Numbers and names are preserved exactly.
2. **Scope control.** The prompt receives the selected sections. Unselected sections must be copied verbatim; education, projects, certifications, and contact details are always preserved.
3. **Targeted rewriting.** The summary is rewritten to 3–4 sentences for the role and seniority. Skills that match the JD move first. Experience bullets are reordered and rephrased with strong action verbs while keeping quantified results.
4. **Honest gap analysis.** `missing_keywords` are suggestions only and are explicitly not inserted into the resume.
5. **Consistent score.** `match_score` uses a stated 45/35/20 rubric: keyword coverage, experience relevance, skills overlap.
6. **Strict output contract.** The configured OpenAI-compatible endpoint is called with temperature `0.3` and a prompt that requests only the schema JSON. Output is validated with Pydantic, and Markdown fences/prose are stripped before parsing.
7. **Provider fallback.** Set `LLM_FALLBACK_BASE_URL`, `LLM_FALLBACK_API_KEY`, and `LLM_FALLBACK_MODEL` to add a second OpenAI-compatible API. A failed primary call continues on the fallback with the same prompt and schema.
8. **Section scoping is enforced.** The model extracts the source summary, skills and experience. After validation, any unselected section is overwritten with that source data — the UI promise does not rely on prompt compliance alone.
9. **One repair retry.** If JSON parsing or schema validation fails, the bad response is sent back with a repair instruction once. A second failure moves to the next provider, then returns a friendly HTTP 502.
10. **Input caps.** The JD is capped at 12,000 characters and the resume at 16,000; the response includes `truncated` and human-readable `warnings`.
11. **Safe errors.** Rate limits, timeouts, auth failures, bad requests, and connection failures are mapped to clear HTTP errors. Raw provider errors and stack traces never reach the client.

## API

Base URL locally: `http://localhost:8000`. Interactive docs: `http://localhost:8000/docs`.

### `GET /health`

```json
{ "status": "ok" }
```

### `POST /api/customize`

`multipart/form-data`:

| Field | Type | Rules |
| --- | --- | --- |
| `job_description` | string | Required, at least 100 characters |
| `resume` | file | Required, PDF or DOCX, max 5 MB, at least 100 extracted characters |
| `sections` | string | Optional, comma-separated subset of `summary,skills,experience`; defaults to all |

Response `200`:

```json
{
  "customized_resume": {
    "name": "Jordan Blake",
    "contact": "jordan@example.com | 555-0100",
    "summary": "Senior backend engineer...",
    "skills": ["Python", "FastAPI"],
    "experience": [
      {
        "title": "Senior Backend Engineer",
        "company": "Northstar Payments",
        "dates": "2022 - Present",
        "bullets": ["Led the redesign of the FastAPI payments API..."]
      }
    ],
    "education": [
      { "degree": "BSc Computer Science", "institution": "UC Davis", "dates": "2019" }
    ],
    "projects": [{ "name": "OpenLedger", "bullets": ["Built an open-source ledger..."] }],
    "certifications": ["AWS Certified Developer - Associate"]
  },
  "matched_skills": ["Python", "FastAPI", "PostgreSQL"],
  "missing_keywords": ["Kubernetes", "PCI compliance"],
  "changes_summary": ["Repositioned the summary around payments reliability."],
  "match_score": 86,
  "original_summary": "Backend engineer with six years of experience...",
  "original_skills": ["Python", "FastAPI", "PostgreSQL"],
  "original_experience": [
    {
      "title": "Senior Backend Engineer",
      "company": "Northstar Payments",
      "dates": "2022 - Present",
      "bullets": ["Led the redesign of the payments API..."]
    }
  ],
  "truncated": false,
  "warnings": [],
  "sections": ["summary", "skills", "experience"]
}
```

`original_*`, `truncated`, `warnings`, and `sections` are metadata generated after the LLM call. The `original_*` fields power the diff view and guarantee that unselected sections are copied verbatim.

Curl example:

```bash
curl -X POST http://localhost:8000/api/customize \
  -F "job_description=$(cat job-description.txt)" \
  -F "resume=@resume.pdf" \
  -F "sections=summary,skills,experience"
```

### `POST /api/export`

JSON body:

```json
{
  "customized_resume": { "...the object from /api/customize..." },
  "format": "pdf"
}
```

`format` is `pdf`, `docx`, or `txt`. The response is a file attachment with a `Content-Disposition` filename such as `Jordan_Blake_Resume.pdf`. CORS exposes this header to the frontend.

### Error handling

| Status | Meaning |
| --- | --- |
| `400` | Invalid section, short JD, invalid/corrupt file signature |
| `413` | File exceeds 5 MB |
| `415` | Unsupported file type |
| `422` | Unreadable/scanned/too-short resume; invalid request body |
| `429` | LLM provider rate limit |
| `502` | Unreadable LLM output after repair, provider failure |
| `503` | Missing/invalid AI credentials, unavailable model, invalid provider |
| `504` | LLM timeout |
| `500` | Unexpected server error (generic message only) |

## Local setup

### Prerequisites

- Python 3.11+
- Node.js 20+ and npm
- An API key for any OpenAI-compatible provider (for example a free OpenRouter key from <https://openrouter.ai/keys>)

### Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env
# Open .env and set LLM_API_KEY (and the base URL/model you want)

uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Health check: <http://localhost:8000/health>. API docs: <http://localhost:8000/docs>.

### Frontend

In a second terminal:

```bash
cd frontend
npm install
cp .env.example .env.local
# NEXT_PUBLIC_API_URL should be http://localhost:8000

npm run dev
```

Open <http://localhost:3000>.

If port 3000 is already in use, Next.js will start on 3001. Add `http://localhost:3001` to `ALLOWED_ORIGINS` in `backend/.env` and restart the backend. `NEXT_PUBLIC_API_URL` is read at build time, so restart/redeploy the frontend after changing it.

### Environment variables

Backend (`backend/.env`):

```dotenv
LLM_BASE_URL=https://openrouter.ai/api/v1
LLM_API_KEY=your_api_key_here
LLM_MODEL=google/gemma-4-31b-it:free
LLM_EXTRA_HEADERS=
LLM_FALLBACK_BASE_URL=
LLM_FALLBACK_API_KEY=
LLM_FALLBACK_MODEL=
LLM_FALLBACK_EXTRA_HEADERS=
ALLOWED_ORIGINS=http://localhost:3000,http://localhost:3001
```

Frontend (`frontend/.env.local`):

```dotenv
NEXT_PUBLIC_API_URL=http://localhost:8000
```

Never commit `.env` or `.env.local`. Only commit the `.env.example` files.

### Provider setup notes

The backend does not depend on a specific vendor. It only requires an OpenAI-compatible `POST /chat/completions` endpoint.

| Provider | `LLM_BASE_URL` | Example `LLM_MODEL` |
| --- | --- | --- |
| OpenRouter | `https://openrouter.ai/api/v1` | `google/gemma-4-31b-it:free` |
| Cerebras | `https://api.cerebras.ai/v1` | `gpt-oss-120b` |
| Hugging Face router | `https://router.huggingface.co/v1` | a current chat model |
| Together AI | `https://api.together.xyz/v1` | a current chat model |

To switch providers, change `LLM_BASE_URL`, `LLM_API_KEY`, and `LLM_MODEL`; no source code changes are required.

To add a second free API as a fallback, set all three `LLM_FALLBACK_*` values:

```dotenv
LLM_FALLBACK_BASE_URL=https://api.cerebras.ai/v1
LLM_FALLBACK_API_KEY=your_second_key
LLM_FALLBACK_MODEL=gpt-oss-120b
```

- Optional provider-specific headers (for example OpenRouter attribution) can be supplied as JSON in `LLM_EXTRA_HEADERS`.
- Free models are rate-limited and can return HTTP 429. The app surfaces a readable retry message instead of leaking the provider error.
- The backend strips PDF font artifacts such as `(cid:127)` during resume parsing.
- No API key is required to run the frontend, tests, or the `/health` endpoint. A valid key is required only for `/api/customize`.

## Tests and checks

```bash
cd backend
source .venv/bin/activate
pytest -q
```

Covers parser validation (valid PDF/DOCX, unsupported types, scanned PDFs, short/corrupt files), JSON extraction and the single repair retry, truncation reporting, score clamping, API validation, and all three exporters.

```bash
cd frontend
npm run typecheck
npm run build
```

Both should finish without errors. The production build is also the quickest way to catch Tailwind or App Router mistakes.

## Deployment

### Backend on Render

Option A — Blueprint (recommended):

1. Push the repository to GitHub.
2. In Render, choose **New → Blueprint** and select the repo. `render.yaml` configures a Python web service with root directory `backend`.
3. Set the secret env vars:
   - `LLM_API_KEY` — your provider key.
   - `ALLOWED_ORIGINS` — the deployed frontend origin, e.g. `https://tailor-resume.vercel.app` (comma-separated, no trailing slash).

`render.yaml` also sets `LLM_BASE_URL=https://openrouter.ai/api/v1` and the default model. Change `LLM_BASE_URL`, `LLM_MODEL`, and `LLM_API_KEY` to use a different OpenAI-compatible provider.

### Render troubleshooting

- **“No open ports detected”** means the Start Command is binding to `127.0.0.1` only. It must be exactly:
  ```bash
  uvicorn app.main:app --host 0.0.0.0 --port $PORT
  ```
- **`get_logger()` TypeError in FastAPI telemetry** comes from a stale/older `opentelemetry-api` in the build environment. The backend disables FastAPI native telemetry and `requirements.txt` pins `opentelemetry-api==1.45.3`. Redeploy with **Clear build cache & deploy** if Render kept an older package.
- Set **Health Check Path** to `/health`; both `GET` and `HEAD` return `200`.
- If Render reports Python `3.14`, set `PYTHON_VERSION=3.12.8` in the service environment and redeploy. The Blueprint already does this.
4. Deploy and confirm `https://<service>.onrender.com/health` returns `{"status":"ok"}`.

Option B — manual web service:

- Root directory: `backend`
- Build command: `pip install --upgrade pip && pip install -r requirements.txt`
- Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Health check path: `/health`
- Python version: 3.11+ (3.12 recommended)

### Frontend on Vercel

1. Import the repository into Vercel.
2. Set **Root Directory** to `frontend`.
3. Framework preset: Next.js (build `npm run build`).
4. Add environment variable:
   - `NEXT_PUBLIC_API_URL` = `https://<your-render-service>.onrender.com` (no trailing slash).
5. Deploy.
6. Copy the Vercel URL back into Render's `ALLOWED_ORIGINS` and redeploy the backend if needed.

`NEXT_PUBLIC_*` values are embedded at build time. Changing the backend URL requires a frontend redeploy.

## Screenshots

| Home | Tailored result |
| --- | --- |
| ![Home](docs/screenshots/home.jpg) | ![Result](docs/screenshots/results.jpg) |

| Match score and suggestions | Word-level diff |
| --- | --- |
| ![Score](docs/screenshots/score.jpg) | ![Diff](docs/screenshots/diff.jpg) |

## Other notes

- **Secrets:** no real keys are committed. `.env` and `.env.local` are ignored; `.env.example` contains placeholders only.
- **No persistence:** resumes and generated results live only for the request; there is no database or account system.
- **Free-tier quotas:** free models can be rate-limited; configure a second provider via `LLM_FALLBACK_*` if needed.
- **Privacy:** uploaded resume text is sent to the configured LLM provider for processing; do not upload documents you are not comfortable sending to that provider.
- **Source parsing:** scanned/image-only PDFs are unsupported, and PDF-specific artifacts such as `(cid:127)` are cleaned during parsing.
- **Exports:** PDF, DOCX, and TXT files use a clean regenerated layout, not the original resume template.

## Known limitations and trade-offs

- **Scanned/image-only PDFs are unsupported.** There is no OCR. The API returns a clear message asking for a text-based PDF or DOCX.
- **Exports are regenerated, not pixel-perfect copies.** The tailored content is laid out in a clean, consistent template. Complex original designs, columns, icons, and fonts are not preserved.
- **No persistence or accounts.** Resume text lives in memory for the request and is not stored. The parsed text is sent to the configured LLM provider for processing, so that provider's data policy applies.
- **LLM guardrails are strong but not a guarantee.** The prompt forbids fabrication and the UI shows a diff, but the candidate must review every claim before sending.
- **Input caps.** JD 12,000 chars; resume 16,000 chars. Longer inputs are truncated and the response includes a warning.
- **Free-tier realities.** Render free instances cold-start after inactivity (the first request can take 30–60s), and free models have their own daily limits and can return HTTP 429. Add a second free provider via `LLM_FALLBACK_*` so the fallback path can take over.
- **One result at a time.** Re-tailoring replaces the current result; there is no saved history or version comparison.
- **Diff is word-level, not semantic.** It is intentionally a small custom implementation. Heavily rewritten prose can look busy even when the meaning is preserved.
- **No streaming.** The endpoint returns one validated JSON object after the LLM finishes; this keeps validation and the repair retry simple.
- **English-centric prompt.** The app works best with English resumes and JDs.
- **No rate limiting at the app layer.** Public deployments rely on the configured provider's quota; add a gateway or rate limiter if the URL is widely shared.
- **Free model IDs change.** `google/gemma-4-31b-it:free` is the current default. If it is retired or rate-limited, set `LLM_MODEL` to another current model from your provider. A second provider can be added via `LLM_FALLBACK_*`.
- **No cover letter, ATS score, or multiple versions.** These were explicitly left out to keep the core flow clean.

## Pre-submission checklist

- [ ] Repository is public and contains `backend/` and `frontend/`.
- [ ] `backend/.env.example` and `frontend/.env.example` are committed; no real keys are in git history.
- [ ] Backend tests pass (`pytest -q`).
- [ ] Frontend typecheck and production build pass.
- [ ] Live Render `/health` returns `{"status":"ok"}`.
- [ ] Vercel URL loads and can complete a real customization with a real provider key.
- [ ] Any API key that was shared or exposed has been rotated/restricted.
- [ ] `ALLOWED_ORIGINS` exactly matches the Vercel origin; no CORS errors in the browser console.
- [ ] PDF, DOCX, and TXT downloads all open correctly.
- [ ] README screenshots and deployment steps are current.
- [ ] A scanned PDF shows the friendly unsupported message.
