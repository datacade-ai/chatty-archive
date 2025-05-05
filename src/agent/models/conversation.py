from pydantic import BaseModel
from typing import Optional

class Conversation(BaseModel):
    latest_user_message: str
    thread_id: Optional[str] = None
    agent_id: Optional[str] = None
    metadata: Optional[dict] = None

