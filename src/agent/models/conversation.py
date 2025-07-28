from pydantic import BaseModel, model_validator
from typing import Optional, Dict, Any, List
from src.modules.transcription.enum import MediaType, Channel

class Message(BaseModel):
    text: Optional[str] = None
    channel: Optional[Channel] = None
    message_type: Optional[MediaType] = None
    metadata: Optional[Dict[str, Any]] = None  

    @model_validator(mode="before")
    def check_text_or_media(cls, values):
        channel = values.get('channel')
        message_type = values.get('message_type')
        metadata = values.get('metadata') or {}

        if message_type in [MediaType.AUDIO, MediaType.IMAGE]:
            if not metadata.get('media_id'):
                raise ValueError("Media message requires media_id in metadata.")
    
        if channel == Channel.WHATSAPP:
            if not metadata.get('phone_number_id'):
                raise ValueError("Whatsapp channel requires phone_number_id in metadata.")
                
        if channel == Channel.INSTAGRAM:
            if not metadata.get('instagram_account_id'):
                raise ValueError("Instagram channel requires instagram_account_id in metadata.")
                
        return values

    def is_text(self) -> bool:
        return self.text is not None and self.message_type == MediaType.TEXT

    def is_media(self) -> bool:
        return self.channel is not None and self.message_type is not None and self.metadata is not None and self.metadata.get('media_id') is not None

    def get_media_id(self) -> Optional[str]:
        if self.metadata:
            return self.metadata.get('media_id')
        return None

    def get_phone_number_id(self) -> Optional[str]:
        if self.metadata:
            return self.metadata.get('phone_number_id')
        return None

class Conversation(BaseModel):
    latest_user_message: List[Message]
    thread_id: Optional[str] = None
    agent_id: Optional[str] = None
    metadata: Optional[dict] = {}
