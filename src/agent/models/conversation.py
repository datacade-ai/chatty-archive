from pydantic import BaseModel
from typing import Optional
class Conversation(BaseModel):
    latest_user_message: str
    organization_id: int
    organization_name: str
    thread_id: Optional[str] = None


