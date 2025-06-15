from src.common.model import SupabaseModel

class WhatsappBusinessAccountModel(SupabaseModel):
    __table__ = 'whatsapp_business_accounts'
    access_token: str
    phone_number_id: str

    @classmethod
    def get_whatsapp_business_account_by_phone_number_id(cls, phone_number_id: str):
        whatsapp_business_account = cls.find_one_by(phone_number_id=phone_number_id)
        return whatsapp_business_account
