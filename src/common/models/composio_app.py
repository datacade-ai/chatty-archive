from src.common.model import SupabaseModel

class ComposioApp(SupabaseModel):
    __table__ = "composio_app"
    id: str
    app_id: str
    app_name: str

    @classmethod
    def get_app_by_id(cls, app_name: str):
        return cls.find_by(app_name=app_name)
