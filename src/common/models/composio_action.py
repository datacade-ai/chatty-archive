from src.common.model import SupabaseModel
from typing import List

class ComposioAction(SupabaseModel):
    __table__ = 'composio_action'
    id:int
    action_name:str
    tools_needed:List[str]
    description:str
