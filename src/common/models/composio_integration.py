from src.common.model import SupabaseModel
from typing import Optional
import logfire
from enum import Enum

class IntegrationType(Enum):
    CUSTOM = "custom"
    COMPOSIO = "composio"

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
    def save_integration(cls, agent_id: str, apps: str, organization_id: str, user_id: str, type:IntegrationType = IntegrationType.COMPOSIO ):
        """Insert or update a Shopify store record in the database"""
        store = cls(
            agent_id=agent_id,
            apps=apps,
            type=type.value,
            organization_id=organization_id,
            user_id=user_id
        )

        print("Store: ", store)

        store.save_fields(
            {
                "agent_id": store.agent_id,
                "apps": store.apps,
                "type": store.type,
                "organization_id": store.organization_id,
                "user_id": store.user_id
            }
        )

        return store

    @classmethod
    def get_integrations_by_entity_id(cls, entity_id: str):
        """Retrieve a store record by entity ID"""
        logfire.info(f"Retrieving store by entity ID: {entity_id}")
        return cls.find_by(agent_id=entity_id)