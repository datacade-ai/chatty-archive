from src.common.models.conversations import Conversations
from aiohttp import ClientSession
from src.settings import settings
import logfire

async def get_conversation_ids_to_close():
    conversations = Conversations.get_conversations_to_close().model_dump()
    print(conversations)
    logfire.info(f"Closing {len(conversations)} conversations")

    for conversation in conversations.get("data"):
        async with ClientSession() as session:
            async with session.post(
                f"{settings.NEXT_PUBLIC_URL}/api/conversation/internal/close-conversation",
                json={
                    "conversationId": conversation.get("conversation_id"),
                    "isClosed": True,
                },
                headers={
                    "api-key": settings.NEXT_API_KEY,
                    "Content-Type": "application/json"
                }
            ) as response:
                print(await response.json())
