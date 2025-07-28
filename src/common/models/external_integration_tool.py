from src.common.model import SupabaseModel
from src.common.models.external_action import ExternalAction

class ExternalIntegrationTool(SupabaseModel):
    __table__ = 'external_integration_tool'
    id:int
    action_id:int
    external_action: ExternalAction
