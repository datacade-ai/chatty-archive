from redis import cache
from src.common.model import SupabaseModel
from typing import Optional,List,Any
import logfire
from enum import Enum
from pydantic import BaseModel
from src.common.models.external_integration_tool import ExternalIntegrationTool
from src.common.models.custom_integration_tool import CustomIntegrationTool
from fastapi_cache.decorator import cache
from src.common.cache_invalidation import generic_key_builder, CustomCoder

class IntegrationType(Enum):
    CUSTOM = "custom"
    EXTERNAL = "external"

class IntegrationCreate(BaseModel):
    agent_id: str
    apps: str
    organization_id: str
    user_id: str
    description: str
    type: IntegrationType = IntegrationType.EXTERNAL

class Integration(SupabaseModel):
    __table__ = 'integration'
    id: Optional[int] = None
    agent_id: str
    apps: str  
    type: str
    description: Optional[str] = None
    organization_id: str
    user_id: str
    is_active: bool = True
    external_integration_tool: List[ExternalIntegrationTool] = []
    custom_integration_tool: List[CustomIntegrationTool] = []
    oauth_external_id: Optional[str] = None
    metadata: Optional[dict] = None

    @classmethod
    def save_integration(cls, integration_data: IntegrationCreate):
        """Insert or update an integration record in the database"""
        
        store = cls(
            agent_id=integration_data.agent_id,
            apps=integration_data.apps,
            type=integration_data.type.value,
            description=integration_data.description,
            organization_id=integration_data.organization_id,
            user_id=integration_data.user_id
        )
        
        store.save_fields(
            {
                "agent_id": store.agent_id,
                "apps": store.apps,
                "type": store.type,
                "organization_id": store.organization_id,
                "user_id": store.user_id,
                "description": store.description
            }
        )

        return store

    @classmethod
    @cache(expire=300,coder=CustomCoder,key_builder=generic_key_builder)
    async def get_active_integrations_by_entity_id(cls, entity_id: str):
        """Retrieve a store record by entity ID"""
        logfire.info(f"Retrieving store by entity ID: {entity_id}")
        
        data = cls.find_by(
            '*,external_integration_tool(*,external_action!action_id(*)),custom_integration_tool(*)',
            agent_id=entity_id, 
            is_active=True
            )

        return data


    @classmethod
    @cache(expire=300,coder=CustomCoder,key_builder=generic_key_builder)
    def get_app_integration_tools_by_app_name(cls, agent_id: str, app_name: str):
        """Retrieve external integration tools by app name"""
        return cls.find_one_by(
            '*,external_integration_tool(*,external_action!action_id(*))',
            agent_id=agent_id,
            is_active=True,
            apps=app_name
        )


    @classmethod
    @cache(expire=300,coder=CustomCoder,key_builder=generic_key_builder)
    async def get_app_integration_by_id(cls, id: int):
        """Retrieve external integration tools by app name"""
        return cls.find_one_by(
            id=id,
            is_active=True,
        )
