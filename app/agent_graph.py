import os
import json
import logging
import asyncio
from typing import Optional

from .tools import basic_research
from .prompts import SYSTEM_PROMPT, EMAIL_TEMPLATE

try:
    from openai import OpenAI
except Exception:
    OpenAI = None

OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

logger = logging.getLogger(__name__)
_LLM_MAX_ATTEMPTS = 3
_LLM_BASE_DELAY = 1.5  # seconds
DEFAULT_CTA = "Open to a 15-min chat next week to see a 2-week pilot?"

async def _llm_json(system: str, user: str) -> dict:
    if OpenAI is None:
        raise RuntimeError("openai package not installed")
    client = OpenAI()
    last_error: Exception | None = None

    for attempt in range(1, _LLM_MAX_ATTEMPTS + 1):
        try:
            resp = client.chat.completions.create(
                model=OPENAI_MODEL,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                response_format={"type": "json_object"},
                temperature=0.4,
            )
            content = resp.choices[0].message.content
            data = json.loads(content)
            usage = getattr(resp, "usage", None)
            cost = {
                "prompt_tokens": getattr(usage, "prompt_tokens", None),
                "completion_tokens": getattr(usage, "completion_tokens", None),
                "total_tokens": getattr(usage, "total_tokens", None),
            }
            data["_cost"] = cost
            return data
        except Exception as err:  # pylint: disable=broad-except
            last_error = err
            logger.warning(
                "LLM JSON attempt %s/%s failed: %s",
                attempt,
                _LLM_MAX_ATTEMPTS,
                err,
            )
            if attempt >= _LLM_MAX_ATTEMPTS:
                break
            await asyncio.sleep(_LLM_BASE_DELAY * (2 ** (attempt - 1)))

    raise RuntimeError("LLM request failed after retries") from last_error


def _extract_output_fields(data: dict) -> tuple[str, str, str]:
    subject = (data.get("subject") or "").strip() or "(no subject)"
    body_markdown = (data.get("body_markdown") or "").strip()
    call_to_action = (data.get("call_to_action") or "").strip() or DEFAULT_CTA

    if call_to_action and call_to_action not in body_markdown:
        body_markdown = f"{body_markdown.rstrip()}\n\n{call_to_action}"
    if not body_markdown.strip():
        body_markdown = call_to_action

    return subject, body_markdown, call_to_action

async def run_agent(company_name: str, website: Optional[str], offer: Optional[str] = "AI lead triage") -> dict:
    logger.info(
        "Starting agent run for '%s' (%s)",
        company_name,
        website or "n/a",
    )
    research = await basic_research(company_name, website)
    sources = research["sources"]
    combined = research["combined"]
    if not combined:
        logger.warning("No research text gathered for '%s'", company_name)
    user_prompt = EMAIL_TEMPLATE.format(
        company_name=company_name,
        website=website or "unknown",
        offer=offer or "consultation",
        summary=combined[:1200],
        signals="\n- ".join([""]),
    )
    data = await _llm_json(SYSTEM_PROMPT, user_prompt)
    subject, body_markdown, cta = _extract_output_fields(data)
    cost = data.get("_cost", {})
    logger.info(
        "Agent run complete for '%s' (%s) with %d sources",
        company_name,
        website or "n/a",
        len(sources),
    )
    return {
        "subject": subject,
        "body_markdown": body_markdown,
        "call_to_action": cta,
        "sources": sources,
        "cost": cost,
    }
