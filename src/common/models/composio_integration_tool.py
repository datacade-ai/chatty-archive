from src.common.model import SupabaseModel
from src.common.models.composio_action import ComposioAction

class ComposioIntegrationTool(SupabaseModel):
    __table__ = 'composio_integration_tool'
    id:int
    action_id:int
    composio_action: ComposioAction
