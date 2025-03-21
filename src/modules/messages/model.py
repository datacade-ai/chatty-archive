from typing import Optional
from datetime import datetime
from sqlmodel import Field, SQLModel

class Message(SQLModel, table=True):
    __tablename__ = "messages"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=datetime.now)
    text: str
    channel: str 

