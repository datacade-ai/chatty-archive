from src.common.model import SupabaseModel
from typing import List, Optional
import logfire

class ComposioIntegration(SupabaseModel):
    __table__ = 'composio_integration'
    id: Optional[int] = None
    composio_entity_id: str
    apps: List[str]  
    
    @classmethod
    def save_store(cls, agent_id: str, apps: List[str]):
        """Insert or update a Shopify store record in the database"""
        store = cls(
            composio_entity_id=agent_id,
            apps=apps,
        )
        store.save_fields(
            {
                "composio_entity_id": store.composio_entity_id,
                "apps": store.apps
            }
        )
        return store

    @classmethod
    def get_store_by_entity_id(cls, entity_id: str):
        """Retrieve a store record by entity ID"""
        logfire.info(f"Retrieving store by entity ID: {entity_id}")
        return cls.find_one_by(composio_entity_id=entity_id)

    @classmethod
    def update_store(cls, store_id: str, apps: List[str]):
        """Update the store record with new apps"""
        store = cls.get_by_id(store_id)
        if store:
            store.apps = apps
            store.save()
        return store
