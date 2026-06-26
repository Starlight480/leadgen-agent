# LeadGen Agent Server

FastAPI server running Scribe + Dev agents for LeadGen OS.

## Agents

- **Scribe** — Profiles businesses from lead data using LLM (MiMo 2.5)
- **Dev** — Generates website specifications from business profiles

## Setup

```bash
pip install -r requirements.txt
export SUPABASE_URL=https://your-project.supabase.co
export SUPABASE_SERVICE_ROLE_KEY=your-key
export OPENROUTER_API_KEY=your-key
uvicorn main:app --reload
```

## Endpoints

- `GET /health` — Health check
- `POST /agents/scribe/run/{lead_id}` — Profile a business
- `POST /agents/dev/build/{lead_id}` — Generate website spec
- `GET /pipeline/events` — Recent pipeline events
- `GET /leads/{lead_id}` — Get lead with profile and spec

## Deploy

Push to GitHub, connect to Railway, set env vars.
