from src.common.model import SupabaseModel
from typing import Optional
class Agent(SupabaseModel):
    __table__ = "agents"
    id: str
    created_at: str
    special_instructions: str
    welcome_message: str
    main_prompt: str
    # settings: Optional[dict] = None