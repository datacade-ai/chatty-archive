from src.common.model import SupabaseModel
class Agent(SupabaseModel):
    __table__ = "agents"
    id: str
    created_at: str
    main_prompt: str
    # settings: Optional[dict] = None