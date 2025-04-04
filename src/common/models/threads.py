from src.common.model import SupabaseModel
from enum import Enum
from typing import Optional


class Statuses(str,Enum):
    AI:str = "AI"
    HUMAN:str = "HUMAN"

    def __str__(self):
        return self.value

class Thread(SupabaseModel):
    __table__ = "threads"
    id:int
    created_at:str
    thread_id:str
    status:Statuses
    summary:Optional[str] = None

    class Config:
        use_enum_values = True
