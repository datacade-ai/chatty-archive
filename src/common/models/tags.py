from src.common.model import SupabaseModel
from typing import List

class Tags(SupabaseModel):
    __table__ = "tags"
    
    tag_name:str
    subtags:List[str]
    agent_id:str