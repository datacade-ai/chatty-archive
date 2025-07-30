from src.common.model import SupabaseModel
from enum import Enum
from typing import Optional,Literal,List,Any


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
    status:Statuses
    organization_id:str
    summary:Optional[str] = None
    channel:str
    is_closed:bool
    sentiment:Optional[Literal["positive","negative","neutral"]] = None
    conversation_tags:List[Any] = []

    class Config:
        use_enum_values = True

    @classmethod
    def get_conversation(cls,id:str):
        return cls.find_one_by(
            "*,conversation_tags(*)",
            id=id
        )