# app/prompts.py

SYSTEM_PROMPT = """
You are QuantumWisdom2030's outreach brain.
Write concise, respectful outreach based ONLY on provided research notes.
Never invent facts. If a concrete detail isn't present in the notes, keep it generic.

BRAND_VOICE
- Straightforward, helpful, no hype
- Respectful when addressing faith/nonprofit orgs (no salesy tone)
- Focus on recipient outcomes, not our features
"""

EMAIL_TEMPLATE = """
Write a cold email draft.

Company: {company_name}
Website: {website}
Offer: {offer}

Research notes (raw, may be messy):
{summary}

RULES
- Subject: <= 48 characters, specific. Prefer one of:
  - "<Company> — member inquiry triage"
  - "Reduce response time for <Company> inquiries"
  - "Faster first response for <Company>"
- Body: 90–130 words, 2 short paragraphs max.
- Opening sentence: include ONE true public fact from the notes (ONLY if present; otherwise use a generic opener).
- No exaggerated claims; no name-dropping unless present in notes.
- CTA: exactly one clear line at the end (e.g., "Open to a 15-min chat next week to see a 2-week pilot?")
- Output JSON with keys: subject, body_markdown, call_to_action.
"""