from src.common.model import SupabaseModel

class Organization(SupabaseModel):
    __table__ = "organizations"
    id: str
    name: str

