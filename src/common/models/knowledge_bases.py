from src.common.model import SupabaseModel
import logfire
from pydantic import BaseModel
from typing import Optional

class KnowledgeBaseCreate(BaseModel):
    organization_id: str
    user_id: str
    name: str
    status: str
    agent_id: str

class KnowledgeBases(SupabaseModel):
    __table__ = 'knowledge_bases'
    id: Optional[str] = None
    organization_id: str
    user_id: str
    name: str
    status: str
    agent_id: str

    @classmethod
    def save_knowledge_base(cls, knowledge_base_data: KnowledgeBaseCreate):
        logfire.info(f"Creating new knowledge base: {knowledge_base_data.name}")

        knowledge_base = cls(
            organization_id=knowledge_base_data.organization_id,
            user_id=knowledge_base_data.user_id,
            name=knowledge_base_data.name,
            status=knowledge_base_data.status,
            agent_id=knowledge_base_data.agent_id
        )

        save_dict = {
            "organization_id": knowledge_base.organization_id,
            "user_id": knowledge_base.user_id,
            "name": knowledge_base.name,
            "status": knowledge_base.status,
            "agent_id": knowledge_base.agent_id
        }

        knowledge_base.save_fields(save_dict)
        return knowledge_base
    
    @classmethod
    def mark_knowledge_base_completed(cls, agent_id: str, name: str):
        logfire.info(f"Marking knowledge base as completed: {name}")
        
        knowledge_base = cls.find_one_by(agent_id=agent_id, name=name)
        if not knowledge_base:
            raise ValueError(f"Knowledge base with id {name} not found")

        knowledge_base.status = "completed"
        knowledge_base.save()
        
        return knowledge_base
        
        
        
