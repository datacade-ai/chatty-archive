from src.common.model import SupabaseModel
from src.common.models.external_action import ExternalAction
from typing import Optional

class ExternalIntegrationTool(SupabaseModel):
    __table__ = 'external_integration_tool'
    id:int
    action_id:int
    external_action: ExternalAction
    metadata: Optional[dict] = None
