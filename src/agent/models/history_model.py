from beanie import Document

from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel

class Message(BaseModel):
    role: str
    content: str
    name: Optional[str] = None
    function_call: Optional[Dict[str, Any]] = None
    tool_calls: Optional[List[Dict[str, Any]]] = None

class ChatHistory(Document):
    conversation_id: str
    messages: List[Message]
    metadata: Dict[str, Any] = {}
    created_at: datetime = datetime.utcnow()
    updated_at: datetime = datetime.utcnow()

    class Settings:
        name = "chat_histories"
