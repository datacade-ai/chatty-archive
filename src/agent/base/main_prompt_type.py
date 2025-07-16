from typing import List
from pydantic import BaseModel

class ToneItem(BaseModel):
    heading: str
    definition: str

class Language(BaseModel):
    understand: List[str]
    respond: List[str]

class ConfigRoot(BaseModel):
    identity: str
    objective: str
    tone: ToneItem
    emoji: str
    language: Language
    response: List[str]
    complex: List[str]
    resolution: List[str]
    metadata: dict