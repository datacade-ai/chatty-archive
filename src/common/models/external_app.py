from src.common.model import SupabaseModel

class ExternalApp(SupabaseModel):
    __table__ = "external_app"
    id: int
    app_id: str
    app_name: str

    @classmethod
    def get_app_by_id(cls, app_name: str):
        return cls.find_one_by(app_name=app_name)
