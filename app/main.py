# app/main.py
import os
import logging
from urllib.parse import quote
from typing import Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from dotenv import load_dotenv

from .memory import init_db, add_run, get_run, list_runs
from .agent_graph import run_agent

load_dotenv()

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s %(name)s - %(message)s",
)

# -----------------------------------------------------------------------------
# FastAPI app (must be defined BEFORE any @app.route decorators)
# -----------------------------------------------------------------------------
app = FastAPI(title="QuantumWisdom Agent v0")

@app.on_event("startup")
def _startup():
    init_db()

@app.get("/healthz")
def healthz():
    return {"status": "ok"}

# -----------------------------------------------------------------------------
# Webhook: accepts either simple JSON or Tally-style nested payloads
# -----------------------------------------------------------------------------
@app.post("/webhooks/tally")
async def tally_webhook(request: Request):
    """
    Accepts:
      1) Simple JSON  {"company_name": "...", "website": "...", "offer": "..."}
      2) Tally-like nested payloads (fields/answers/form_response shapes)
    """
    try:
        raw = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON")

    def pull_field(possible_names):
        # 1) Root-level
        for name in possible_names:
            v = raw.get(name)
            if isinstance(v, str) and v.strip():
                return v.strip()

        # 2) Common nesting: raw["data"][name]
        data = raw.get("data", {})
        if isinstance(data, dict):
            for name in possible_names:
                v = data.get(name)
                if isinstance(v, str) and v.strip():
                    return v.strip()

            # 3) Arrays of field objects (various Tally formats)
            candidates = (
                data.get("fields")
                or data.get("answers")
                or data.get("response")
                or (data.get("form_response", {}) or {}).get("answers")
                or []
            )
            if isinstance(candidates, list):
                def norm(s: str) -> str:
                    return s.replace(" ", "").replace("_", "").lower()
                wanted = [norm(n) for n in possible_names]
                for item in candidates:
                    label = (
                        item.get("key") or item.get("label") or item.get("name")
                        or item.get("title") or item.get("id") or ""
                    )
                    nlabel = norm(str(label))
                    if nlabel in wanted or any(w in nlabel for w in wanted):
                        for vk in ("value", "answer", "text", "response"):
                            val = item.get(vk)
                            if isinstance(val, str) and val.strip():
                                return val.strip()
        return None

    company_name = pull_field(["company_name", "company", "companyname"])
    website = pull_field(["website", "url", "site"])
    offer = pull_field(["offer", "service", "pitch"]) or "AI lead triage"

    if not company_name:
        raise HTTPException(status_code=400, detail="Missing company name in payload")

    try:
        result = await run_agent(company_name=company_name, website=website, offer=offer)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Agent error: {e}")

    run_id = add_run(
        company_name=company_name,
        website=website,
        offer=offer,
        subject=result.get("subject", ""),
        body_markdown=result.get("body_markdown", ""),
        sources=result.get("sources", []),
        cost=result.get("cost", {}),
    )
    return {"ok": True, "run_id": run_id}

# -----------------------------------------------------------------------------
# Simple browser UI
# -----------------------------------------------------------------------------
@app.get("/app", response_class=HTMLResponse)
def app_form():
    return HTMLResponse("""
    <html><head><title>QuantumWisdom Agent — App</title></head>
    <body style="font-family: ui-sans-serif; max-width: 860px; margin: 24px auto; padding: 0 12px;">
      <h2>Lead-Gen Outreach Draft</h2>
      <form method="POST" action="/app/run" style="display:grid; gap:10px; max-width:600px;">
        <label>Company Name<br><input name="company_name" required style="width:100%; padding:8px"></label>
        <label>Website (optional)<br><input name="website" style="width:100%; padding:8px" placeholder="https://..."></label>
        <label>Offer<br><input name="offer" value="AI lead triage" style="width:100%; padding:8px"></label>
        <button type="submit" style="padding:10px 12px; border:1px solid #0b57d0; color:#0b57d0; border-radius:10px; background:#fff; cursor:pointer;">Generate</button>
      </form>
      <p style="margin-top:14px; color:#666">Or see recent runs on the <a href="/">home</a> page.</p>
    </body></html>
    """)

@app.post("/app/run", response_class=HTMLResponse)
async def app_run(request: Request):
    form = await request.form()
    company = (form.get("company_name") or "").strip()
    website = (form.get("website") or "").strip() or None
    offer = (form.get("offer") or "AI lead triage").strip()
    if not company:
        return HTMLResponse("<p>Company name is required.</p>", status_code=400)

    # Run the agent
    try:
        result = await run_agent(company_name=company, website=website, offer=offer)
    except Exception as e:
        return HTMLResponse(f"<p>Error: {e}</p>", status_code=500)

    run_id = add_run(
        company_name=company,
        website=website,
        offer=offer,
        subject=result.get("subject") or "",
        body_markdown=result.get("body_markdown") or "",
        sources=result.get("sources") or [],
        cost=result.get("cost") or {},
    )

    subject = result.get("subject") or ""
    body = result.get("body_markdown") or ""
    mailto = f"mailto:?subject={quote(subject)}&body={quote(body)}"

    def esc(s: str) -> str:
        import html; return html.escape(s or "")
    srcs = result.get("sources") or []
    src_html = "".join([f"<li><a href='{esc(u)}' target='_blank'>{esc(u)}</a></li>" for u in srcs])

    # NOTE: This is an f-string. All JavaScript braces are doubled {{ ... }} to render literal braces.
    return HTMLResponse(f"""
    <html><head><title>Result — {esc(company)}</title></head>
    <body style="font-family: ui-sans-serif; max-width: 860px; margin: 24px auto; padding: 0 12px;">
      <a href="/app" style="text-decoration:none">&larr; New draft</a>
      <h2 style="margin:10px 0 0">{esc(company)}</h2>
      <div style="margin:6px 0 14px; color:#666">{esc(offer)}</div>

      <div><em>Subject:</em> {esc(subject)}</div>

      <pre id="msg" style="white-space:pre-wrap; background:#fafafa; padding:10px; border-radius:8px; border:1px solid #eee; max-height:420px; overflow:auto;">{esc(body)}</pre>

      <div style="display:flex; gap:8px; margin-top:8px;">
        <button onclick="copyFrom('msg')" style="padding:8px 10px; border:1px solid #ccc; border-radius:8px; background:#fff; cursor:pointer;">Copy email</button>
        <a href="{mailto}" style="padding:8px 10px; border:1px solid #0b57d0; border-radius:8px; color:#0b57d0; text-decoration:none;">Open mail draft</a>
        <a href="/runs/{run_id}" style="padding:8px 10px; border:1px solid #ddd; border-radius:8px; text-decoration:none; color:#333;">View JSON</a>
      </div>

      <div style="margin-top:12px">
        <em>Sources:</em>
        <ul style="margin:6px 0 0 18px">{src_html}</ul>
      </div>

      <script>
      async function copyFrom(id){{ 
        const el = document.getElementById(id);
        if(!el){{ alert('Message not found'); return; }}
        const text = el.innerText;
        try {{ 
          await navigator.clipboard.writeText(text); 
          alert('Copied to clipboard'); 
        }} catch(e) {{ 
          const s = window.getSelection(); 
          const r = document.createRange();
          r.selectNodeContents(el); 
          s.removeAllRanges(); 
          s.addRange(r);
          document.execCommand('copy'); 
          s.removeAllRanges(); 
          alert('Copied'); 
        }}
      }}
      </script>
    </body></html>
    """)

# -----------------------------------------------------------------------------
# Data views
# -----------------------------------------------------------------------------
@app.get("/runs/{run_id}")
def get_run_route(run_id: int):
    row = get_run(run_id)
    if not row:
        raise HTTPException(status_code=404, detail="Run not found")
    return row

@app.get("/runs")
def list_runs_route(limit: int = 20):
    return list_runs(limit=limit)

@app.get("/", response_class=HTMLResponse)
def index():
    rows = list_runs(limit=20)
    def esc(s: str) -> str:
        import html
        return html.escape(s or "")
    html = ["<html><head><title>QuantumWisdom Agent</title></head><body style='font-family: ui-sans-serif;'>",
            "<h2>Recent Runs</h2>"]
    if not rows:
        html.append("<p>No runs yet. POST to <code>/webhooks/tally</code> to create one.</p>")
    else:
        for r in rows:
            html.append("<div style='padding:12px;border:1px solid #ddd;border-radius:12px;margin:8px 0;'>")
            html.append(f"<div><strong>{esc(r['company_name'])}</strong> — {esc(r.get('offer') or '')}</div>")
            html.append("<div style='margin-top:6px;'>")
            if r.get("subject"):
                html.append(f"<div><em>Subject:</em> {esc(r['subject'])}</div>")
            if r.get("body_markdown"):
                html.append("<details><summary>Message</summary>")
                html.append(f"<pre style='white-space:pre-wrap'>{esc(r['body_markdown'])}</pre>")
                html.append("</details>")
            srcs = r.get("sources") or []
            if srcs:
                html.append("<div style='margin-top:6px'><em>Sources:</em><ul>")
                for u in srcs:
                    html.append(f"<li><a href='{esc(u)}' target='_blank'>{esc(u)}</a></li>")
                html.append("</ul></div>")
            html.append("</div></div>")
    html.append("</body></html>")
    return HTMLResponse("".join(html))