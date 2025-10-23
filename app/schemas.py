from pydantic import BaseModel
from typing import List, Optional

class CompanyBrief(BaseModel):
    name: str
    website: Optional[str] = None
    summary: str
    key_signals: List[str]

class OutreachDraft(BaseModel):
    subject: str
    body_markdown: str
    call_to_action: str
    sources: List[str]
    cost: dict
