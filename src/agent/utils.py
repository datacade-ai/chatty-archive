from typing import List
import aiohttp
from pydantic_ai.messages import ModelMessage
from src.models.message_history import MessagesHistory
from src.common.models.conversations import Conversations
from pydantic_ai import Agent
from src.agent.base.prompts import SUMMARIZE_PROMPT, RAG_RESPONSE_PROMPT
from pydantic_ai.messages import ModelMessagesTypeAdapter

def parse(messages_history: List[ModelMessage]) -> dict:
    clean_messages = []
    for message in messages_history:
        for part in message.parts:
            if part.part_kind in ("system-prompt", "tool-call", "tool-return"):
                continue
            
            if isinstance(part.content, str):
                clean_messages.append({
                    "content":part.content,
                    "role":parse_kind(part.part_kind)
                })
            elif isinstance(part.content, list):
                data = {
                            "role":parse_kind(part.part_kind)
                    }
                for item in part.content:
                    if hasattr(item,"media_type"):
                        data["has_media"] = True
                    else:
                        data["content"] = ""

                clean_messages.append(data)
    return clean_messages

def parse_kind(kind:str):
    if kind == "user-prompt":
        return "user"
    if kind == "text":
        return "ai"

async def summarize_and_save_thread(conversation_id:str):
    try:
        messages_history = await MessagesHistory.find_one(MessagesHistory.thread_id == conversation_id)
        conversation = Conversations.find_one_by(id=conversation_id)
        
        assert messages_history is not None, "AI has no memory of this conversation"
        assert conversation is not None, "Conversation not found"

        parsed_messages = parse(
            ModelMessagesTypeAdapter.validate_python(messages_history.messages)
        )

        agent = Agent(
            model="groq:llama-3.3-70b-versatile",
            system_prompt=SUMMARIZE_PROMPT
        )

        conversation_string = "\n".join([f"{m.get('role')}: {m.get('content')}" for m in parsed_messages])
        result = await agent.run(f"Summarize this conversation:\n{conversation_string}")
    except Exception as _:
        return {"summary":"summary" }
    
    return {"summary":result.data}


async def get_response_from_chunks(contexts: List[str],user_query:str) -> str:
    agent = Agent(
        model="google-gla:gemini-2.REDACTED",
        system_prompt=RAG_RESPONSE_PROMPT
    )

    user_prompt_template = """Here is some additional context:
    <context>
    {contexts}
    </context>

    Please provide an answer to this user query:
    <query>
    {user_query}
    </query>

    The response should be specific and use statistics or numbers when possible."""

    user_prompt = user_prompt_template.format(contexts="\n".join(contexts), user_query=user_query)

    result = await agent.run(user_prompt)
    
    return result.data


async def get_connection_info(
    connection_id: str, 
    provider_config_key: str, 
) -> dict:

    url = f"https://example.invalid{connection_id}"
    headers = {
        "Authorization": f"Bearer {os.getenv('NANGO_BEARER_TOKEN')}"
    }
    params = {
        "provider_config_key": provider_config_key
    }
    
    async with aiohttp.ClientSession() as session:
        async with session.get(url, headers=headers, params=params) as response:
            if response.status == 200:
                data = await response.json()
                print("data->",data)
                return data
            else:
                response_text = await response.text()
                raise Exception(f"Request failed with status {response.status}: {response_text}")