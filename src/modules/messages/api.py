from fastapi import APIRouter, Depends
from src.modules.messages.model import Message
from pydantic import BaseModel
from src.modules.messages.repository import MessageRepository, get_message_repository

router = APIRouter()

class MessageCreate(BaseModel):
    text: str
    channel: str

@router.post("/messages", response_model=Message)
def create_message(
    message_data: MessageCreate, 
    message_repository: MessageRepository = Depends(get_message_repository)
):
    """Create a new message"""
    message = Message(
        text=message_data.text, 
        channel=message_data.channel
    )
    
    message_repository.create_message(message)
    
    return message

@router.get("/messages", response_model=list[Message])
def get_messages(
    message_repository: MessageRepository = Depends(get_message_repository)
):
    """Get all messages"""

    result: list[Message] = message_repository.get_all_messages()
    return result
    
 