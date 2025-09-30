from src.common.model import SupabaseModel
class Agent(SupabaseModel):
    __table__ = "agents"
    id: str
    created_at: str
    main_prompt: str
    organization_id: str
    user_id: str
    is_knowledge_base_enabled: bool = True
    human_handoff: bool = True
    tool_calling_assistant_enabled: bool = True
    audio_enabled: bool = True
    table_view_enabled: bool = True