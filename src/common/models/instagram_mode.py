from src.common.model import SupabaseModel

class InstagramAccountModel(SupabaseModel):
    __table__ = 'instagram_accounts'
    access_token: str
    instagram_user_id: str

    @classmethod
    def get_instagram_account_by_instagram_user_id(cls, instagram_user_id: str):
        instagram_account = cls.find_one_by(instagram_user_id=instagram_user_id)
        return instagram_account
