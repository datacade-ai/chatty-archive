from typing import List, Optional
from sqlmodel import select
from src.modules.messages.model import Message
from src.sql_db.database import get_session
from functools import lru_cache


class MessageRepository:
    """Repository for Message-related database operations"""

    def create_message(self, text: str, channel: str) -> Message:
        """Create a new message"""
        message = Message(text=text, channel=channel)
        session = get_session()

        session.add(message)
        session.commit()
        session.refresh(message)

        return message
    
    def get_all_messages(self, skip: int = 0, limit: int = 100, channel: Optional[str] = None) -> List[Message]:
        """Get all messages with optional filtering and pagination"""
        session = get_session()
        query = select(Message) 
              
        result: List[Message] = session.exec(query)
        return result

@lru_cache(maxsize=1)
def get_message_repository():
    """Get singleton instance of MessageRepository"""
    return MessageRepository()
