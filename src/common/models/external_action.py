from src.common.model import SupabaseModel
from typing import List

class ExternalAction(SupabaseModel):
    __table__ = 'external_action'
    id:int
    action_name:str
    tools_needed:List[str]
    description:str
