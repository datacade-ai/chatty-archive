from src.common.models.conversations import Conversations
from aiohttp import ClientSession
from src.settings import settings
import logfire

async def get_conversation_ids_to_close():
    async with ClientSession() as session:
        async with session.post(
            f"{settings.NEXT_PUBLIC_URL}/api/conversation/internal/close-conversation-cron",
            headers={
                "api-key": settings.NEXT_API_KEY,
                "Content-Type": "application/json"
            }
        ) as response:
            print(await response.json())
