import os
from typing import List, Dict
import httpx
from bs4 import BeautifulSoup

def _clean_text(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.extract()
    text = soup.get_text(separator="\n")
    lines = [line.strip() for line in text.splitlines()]
    return "\n".join([l for l in lines if l])

async def fetch_url(url: str) -> str:
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(url, follow_redirects=True)
        r.raise_for_status()
        return _clean_text(r.text)

async def tavily_search(query: str, num_results: int = 5) -> List[Dict]:
    key = os.getenv("TAVILY_API_KEY")
    if not key:
        raise RuntimeError("TAVILY_API_KEY not set. Create a free key at tavily and add to your .env")
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.post(
            "https://api.tavily.com/search",
            json={"api_key": key, "query": query, "max_results": num_results, "include_domains": [], "include_raw_content": False},
        )
        resp.raise_for_status()
        data = resp.json()
        return data.get("results", [])

async def basic_research(company_name: str, website: str | None) -> dict:
    query = f"{company_name} {website or ''}".strip()
    results = await tavily_search(query, num_results=5)
    sources = []
    texts = []
    for r in results[:3]:
        url = r.get("url")
        if not url:
            continue
        try:
            txt = await fetch_url(url)
        except Exception:
            continue
        sources.append(url)
        texts.append(txt[:4000])
    combined = "\n\n---\n\n".join(texts)[:8000]
    return {"combined": combined, "sources": sources}
