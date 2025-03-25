from pydantic import BaseModel
from typing import Optional,List

class Conversation(BaseModel):
    latest_user_message: str
    thread_id: Optional[str] = None
    agent_id: Optional[str] = None
    organization_id: Optional[str] = None
    knowledge_bases: List[str]= None


