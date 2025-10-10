from src.common.model import SupabaseModel
from fastapi_cache.decorator import cache
from src.common.cache_helper import generic_key_builder, CustomCoder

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
    json_data: dict


    @classmethod
    @cache(expire=300,coder=CustomCoder,key_builder=generic_key_builder)
    async def get_by_id(cls, id: str):
        """Retrieve an agent by ID"""
        return cls.find_one_by(id=id)