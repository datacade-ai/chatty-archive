from src.common.model import SupabaseModel
from enum import Enum
from typing import Optional


class Statuses(str,Enum):
    AI:str = "AI"
    HUMAN:str = "human"

    def __str__(self):
        return self.value

class Conversations(SupabaseModel):
    __table__ = "conversations"
    id:str
    created_at:str
    updated_at:str
    agent_id:str
    thread_id:str
    status:Statuses
    organization_id:str
    summary:Optional[str] = None
    channel:str
    is_closed:bool

    class Config:
        use_enum_values = True
