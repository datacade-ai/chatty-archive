import os
import aiohttp
from src.settings import settings

class NangoRestService:

    @staticmethod
    async def get_connection_info(connection_id: str, provider_config_key: str) -> dict:

        url = f"{settings.NANGO_API_URL}/connection/{connection_id}"
        headers = {
            "Authorization": f"Bearer {settings.NANGO_BEARER_TOKEN}"
        }
        params = {
            "provider_config_key": provider_config_key
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=headers, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    return data
                else:
                    response_text = await response.text()
                    raise Exception(f"Request failed with status {response.status}: {response_text}")
    
    @staticmethod
    async def get_connection_session_token( agent_id:str,organization_id:str, allowed_integration:str):

        url = f"{settings.NANGO_API_URL}/connect/sessions"
        headers = {
            "Authorization": f"Bearer {settings.NANGO_BEARER_TOKEN}",
            "Content-Type": "application/json"
        }
        data = {
            "end_user": {
                "id": agent_id
            },
            "organization": {
                "id": organization_id
            },
            "allowed_integrations": [ allowed_integration ]
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.post(url, headers=headers, json=data) as response:
                if response.status == 201:
                    result = await response.json()
                    return result
                else:
                    response_text = await response.text()
                    raise Exception(f"Request failed with status {response.status}: {response_text}")

    @staticmethod
    async def remove_connection(connection_id: str, provider_config_key: str) -> dict:

        url = f"{settings.NANGO_API_URL}/connection/{connection_id}"

        headers = {
            "Authorization": f"Bearer {settings.NANGO_BEARER_TOKEN}"
        }

        params = {
            "provider_config_key": provider_config_key
        }

        async with aiohttp.ClientSession() as session:
            async with session.delete(url, headers=headers, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    return data
                else:
                    response_text = await response.text()
                    raise Exception(f"Request failed with status {response.status}: {response_text}")