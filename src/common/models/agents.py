from src.common.model import SupabaseModel
class Agent(SupabaseModel):
    __table__ = "agents"
    id: str
    created_at: str
    main_prompt: str
    organization_id: str
    user_id: str

    knowledge_base_enabled: bool = True
    transfer_to_human_enabled: bool = True
    tool_calling_assistant_enabled: bool = True
    audio_enabled: bool = False