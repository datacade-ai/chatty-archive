from typing import List, Optional
from sqlmodel import select, Session
from src.modules.messages.model import Message
from src.sql_db.database import get_session
from functools import lru_cache
from fastapi import Depends

class MessageRepository:
    """Repository for Message-related database operations"""

    def create_message(self, text: str, channel: str, session: Session = Depends(get_session)) -> Message:
        """Create a new message"""
        message = Message(text=text, channel=channel)
        session.add(message)
        session.commit()
        session.refresh(message)

        return message
    
    def get_all_messages(self, skip: int = 0, limit: int = 100, channel: Optional[str] = None, session: Session = Depends(get_session)) -> List[Message]:
        """Get all messages with optional filtering and pagination"""
        query = select(Message)        
        result: List[Message] = session.exec(query).all()
        return result

@lru_cache(maxsize=1)
def get_message_repository():
    """Get singleton instance of MessageRepository"""
    return MessageRepository(get_session)
