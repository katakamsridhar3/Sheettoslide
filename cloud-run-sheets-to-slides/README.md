# Sheets-to-Slides Summarization Service

Automate the journey from Google Sheets to presentation-ready Google Slides decks. This Cloud Run–friendly Flask service ingests spreadsheet data, generates AI-assisted summaries via Vertex AI Gemini, and delivers shareable slide decks with traceable data excerpts. Optional BigQuery archival keeps a historical record of every request.

## Features
- Accepts arbitrary Google Sheets via a simple `POST /generate` request
- Normalizes and truncates sheet data for safe LLM consumption
- Produces “Key Insights” summaries using Gemini (`gemini-1.5-pro` by default)
- Creates Google Slides decks (blank or template-based) with title, summary, and data transparency slides
- Optional BigQuery export for downstream analysis (append-only)
- Health check endpoint (`GET /healthz`) for Cloud Run probes

## Architecture Overview
- **Framework:** Flask app served on Cloud Run (Python 3.11)
- **Modules:**
  - `config.py` — environment-driven settings dataclass
  - `auth.py` — ADC + optional impersonation helper
  - `sheets_client.py` — Google Sheets ingestion & LLM-friendly chunking
  - `vertex_client.py` — Gemini prompt construction and summarization
  - `slides_client.py` — Google Slides/Drive deck creation & population
  - `bigquery_client.py` — Optional row archival to BigQuery
  - `main.py` — Flask routes orchestrating the workflow
- **Dependencies:** Managed via `requirements.txt`

## Prerequisites
1. **Google Cloud Project** with the following APIs enabled:
   - Cloud Run
   - Vertex AI
   - Google Sheets API
   - Google Slides API
   - Google Drive API
   - (Optional) BigQuery API
2. **Service Account** with roles:
   - `roles/run.invoker` (for invocation)
   - `roles/aiplatform.user`
   - `roles/drive.file`
   - `roles/presentations.creator`
   - `roles/sheets.reader`
   - (Optional) `roles/bigquery.jobUser` and dataset-level write access
3. (Optional) **Domain-wide delegation** if the service account must access user-owned Sheets/Slides or clone org templates.

## Environment Variables
All configuration is environment-driven. Set these in Cloud Run (or locally) before deployment.

| Variable | Description | Default |
|----------|-------------|---------|
| `PROJECT_ID` | Google Cloud project ID (required for Vertex & BigQuery if not inferred) | — |
| `VERTEX_LOCATION` | Vertex AI region | `us-central1` |
| `VERTEX_MODEL_NAME` | Gemini model to use | `gemini-1.5-pro` |
| `DEFAULT_SHEET_RANGE` | Range to read when request omits one | `A1:AF30` |
| `MAX_SAMPLE_ROWS` | Row cap to prevent token overflow | `40` |
| `CHUNK_CHAR_LIMIT` | Max characters fed to Gemini | `4000` |
| `TITLE_PREFIX` | Prefix for generated deck titles | `Automated Summary` |
| `DEFAULT_SUMMARY_OBJECTIVE` | Fallback summarization goal text | Opinionated default |
| `PRESENTATION_TEMPLATE_ID` | Slides file ID to clone (optional) | — |
| `IMPERSONATED_USER_EMAIL` | User to impersonate for domain-wide delegation (optional) | — |
| `ENABLE_BIGQUERY` | Toggle BigQuery export (`true`/`false`) | `false` |
| `BIGQUERY_DATASET` | Target dataset (required if BQ enabled) | — |
| `BIGQUERY_TABLE` | Target table (required if BQ enabled) | — |
| `LOG_LEVEL` | Logging verbosity (`DEBUG/INFO/WARNING/...`) | `INFO` |

> Sensitive values (service account keys, impersonated emails, template IDs) should live in Secret Manager or environment variables, not source control.

## Local Development
1. **Install dependencies**
   ```bash
   python3.11 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
2. **Authenticate** using Application Default Credentials:
   ```bash
   gcloud auth application-default login
   ```
3. **Export environment variables** (example):
   ```bash
   export PROJECT_ID=your-project
   export LOG_LEVEL=DEBUG
   export DEFAULT_SHEET_RANGE=A1:AF30
   # Optional
   # export PRESENTATION_TEMPLATE_ID=...
   # export ENABLE_BIGQUERY=true
   # export BIGQUERY_DATASET=reporting
   # export BIGQUERY_TABLE=sheet_snapshots
   ```
4. **Run locally**
   ```bash
   FLASK_ENV=development flask --app cloud-run-sheets-to-slides.main:app run --port 8080
   ```
5. **Invoke**
   ```bash
   curl -X POST http://localhost:8080/generate \
     -H "Content-Type: application/json" \
     -d '{
           "sheetId": "your-sheet-id",
           "range": "A1:D40",
           "title": "Weekly Ops Review",
           "goal": "Highlight major risks, blockers, and wins"
         }'
   ```

## Deploy to Cloud Run (Console)
1. Upload this folder (`cloud-run-sheets-to-slides/`) as a Cloud Run service.
2. Select Python 3.11 runtime.
3. Add required environment variables and (optional) secrets.
4. Set authentication to **Require authentication** (recommended) and grant `roles/run.invoker` to callers (service accounts or users).
5. Deploy and use the Cloud Run “Testing” tab or REST client to verify.

### Deploy via gcloud CLI
```bash
gcloud builds submit --tag gcr.io/$PROJECT_ID/sheets-to-slides
gcloud run deploy sheets-to-slides \
  --image gcr.io/$PROJECT_ID/sheets-to-slides \
  --region us-central1 \
  --platform managed \
  --allow-unauthenticated=false \
  --set-env-vars "PROJECT_ID=$PROJECT_ID,LOG_LEVEL=INFO"
```
Add additional `--set-env-vars` for BigQuery, templates, etc.

## API Reference
### `GET /healthz`
Readiness probe. Returns `{"status": "ok"}`.

### `POST /generate`
**Request Body**
```json
{
  "sheetId": "<required Google Sheet ID>",
  "range": "A1:AF30",
  "title": "Weekly Ops Review",
  "goal": "Highlight wins, blockers, and risks"
}
```

**Response (201 Created)**
```json
{
  "presentationUrl": "https://docs.google.com/presentation/d/.../edit",
  "summary": "• Key insight one\n• Key insight two",
  "bigQueryJobId": "<optional job id when BigQuery export succeeds>"
}
```

**Error Codes**
- `400` — missing/invalid input
- `502` — upstream Google API error (Sheets, Slides, Vertex, BigQuery)
- `500` — unexpected server error

## BigQuery Export
When `ENABLE_BIGQUERY=true`, the service appends normalized rows to `PROJECT_ID.BIGQUERY_DATASET.BIGQUERY_TABLE` using JSON autodetect schema. Ensure the target table exists (or let autodetect create it) and the service account has dataset write privileges.

## Observability & Logging
- Structured logging via Python `logging` module; adjust with `LOG_LEVEL`
- Each integration point logs start/failure messages with contextual metadata
- Cloud Run automatically forwards logs to Cloud Logging

## Validation & Testing
- `GET /healthz` for liveness/readiness
- Manual end-to-end invocation recommended post-deployment
- For unit testing, factor mocks around the client classes to avoid live API calls (not included by default)

## Future Enhancements
- Auto-detect meaningful table ranges in Sheets
- Embed charts or auto-generate visuals
- Support multi-sheet or workbook ingestion
- Add notification hooks (Chat, email) after deck creation
- Improve automated testing harness with mocks/samples

---

For questions or contributions, open an issue or PR in your repository. Happy automating!
