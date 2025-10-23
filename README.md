# QuantumWisdom Lead-Gen Agent (v0)

A tiny but legit research + outreach agent. It takes a company name (and optional website),
researches it, drafts a personalized email/DM, and logs the run.

## Quick start (summary)
1) Create a Python 3.11+ venv
2) `pip install -r requirements.txt`
3) Copy `.env.example` to `.env` and add your keys
4) Run the server: `uvicorn app.main:app --reload`
5) Health check: http://127.0.0.1:8000/healthz

## Endpoints
- `GET /` — minimal UI showing recent runs (once created)
- `GET /healthz` — liveness probe
- `POST /webhooks/tally` — accepts JSON payloads like:
  ```json
  {"company_name": "Acme Plumbing Toronto", "website": null, "offer": "AI lead triage"}
  ```
  Triggers the agent and stores a run.

- `GET /runs/{run_id}` — returns the stored output
- `GET /runs` — recent runs list

## Notes
- The agent uses:
  - Tavily Search (recommended) for web results — set `TAVILY_API_KEY`
  - OpenAI for summarization/drafting — set `OPENAI_API_KEY`
- Keep usage ethical: public pages only, respect robots.txt, no automated sending.

## Deploy (optional, later)
- Render/Fly: add env vars; start command: `uvicorn app.main:app --host 0.0.0.0 --port 8000`
