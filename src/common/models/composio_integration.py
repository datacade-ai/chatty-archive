from src.common.model import SupabaseModel
from typing import Optional
import logfire
from enum import Enum
from pydantic import BaseModel

class IntegrationType(Enum):
    CUSTOM = "custom"
    COMPOSIO = "composio"

class IntegrationCreate(BaseModel):
    agent_id: str
    apps: str
    organization_id: str
    user_id: str
    description: str
    type: IntegrationType = IntegrationType.COMPOSIO

class Integration(SupabaseModel):
    __table__ = 'integration'
    id: Optional[int] = None
    agent_id: str
    apps: str  
    type: str
    description: Optional[str] = None
    organization_id: str
    user_id: str

    @classmethod
    def save_integration(cls, integration_data: IntegrationCreate):
        """Insert or update an integration record in the database"""
        
        print("integration_data", integration_data)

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
    def get_integrations_by_entity_id(cls, entity_id: str):
        """Retrieve a store record by entity ID"""
        logfire.info(f"Retrieving store by entity ID: {entity_id}")
        return cls.find_by(agent_id=entity_id)