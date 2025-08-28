from typing import List
from pydantic_ai.messages import ModelMessage
from src.models.message_history import MessagesHistory
from src.common.models.conversations import Conversations
from pydantic_ai import Agent
from src.agent.base.prompts import SUMMARIZE_PROMPT, RAG_RESPONSE_PROMPT, FOLLOW_UP_MESSAGE_PROMPT
from pydantic_ai.messages import ModelMessagesTypeAdapter
from pydantic_ai.providers.google_vertex import GoogleVertexProvider
from pydantic_ai.models.gemini import GeminiModel

def parse(messages_history: List[ModelMessage],return_bin_data=False) -> dict:
    clean_messages = []
    for message in messages_history:
        for part in message.parts:
            if part.part_kind in ("system-prompt", "tool-call", "tool-return"):
                continue
            
            if isinstance(part.content, str):
                clean_messages.append({
                    "content":part.content,
                    "role":parse_kind(part.part_kind),
                    "created_at":message.timestamp if hasattr(message,"timestamp") else ""
                })

            elif isinstance(part.content, list):
                data = {
                        "role":parse_kind(part.part_kind),
                        "created_at":part.timestamp if hasattr(part,"timestamp") else "",
                        "content":""
                    }
                for item in part.content:
                    if hasattr(item,"media_type"):
                        data["has_media"] = True
                        data["content"] = item.data if return_bin_data else "<excluded-binary-data>"
                        data["media_type"] = item.media_type
                    else:
                        data["content"] += item if isinstance(item, str) else str(item)

                clean_messages.append(data)
    return clean_messages

def filter_tool_calls(messages:List[ModelMessage]) -> List[ModelMessage]:
    return [
        m for m in messages
        if m.parts and m.parts[0].part_kind not in {"system-prompt", "tool-call", "tool-return"}
    ]


def parse_kind(kind:str):
    if kind == "user-prompt":
        return "user"
    if kind == "text":
        return "ai"


async def get_parsed_messages(conversation_id:str) -> List[ModelMessage]:
    messages_history = await MessagesHistory.find_one(MessagesHistory.thread_id == conversation_id)
    conversation = Conversations.find_one_by(id=conversation_id)
    
    assert messages_history is not None, "AI has no memory of this conversation"
    assert conversation is not None, "Conversation not found"
    
    return ModelMessagesTypeAdapter.validate_python(messages_history.messages)
   

async def summarize_and_save_thread(conversation_id:str):
    try:
        model_messages = await get_parsed_messages(conversation_id)
        parsed_messages = parse(model_messages)

        agent = Agent(
            model="groq:llama-3.3-70b-versatile",
            system_prompt=SUMMARIZE_PROMPT
        )

        conversation_string = "\n".join([f"{m.get('role')}: {m.get('content')}" for m in parsed_messages])
        result = await agent.run(f"Summarize this conversation:\n{conversation_string}")
    except Exception as _:
        return {"summary":"summary" }
    
    return {"summary":result.data}


async def get_follow_up_message_for_conversation(conversation_id:str):
    parsed_messages = await get_parsed_messages(conversation_id)
    filtered_messages = filter_tool_calls(parsed_messages)

    print("filtered_messages->",filtered_messages)

    agent = Agent(
        model="google-gla:gemini-2.5-flash",
        system_prompt=FOLLOW_UP_MESSAGE_PROMPT,
    )

    user_prompt = """
        Write one cohesive follow-up message that feels personal to the user’s last input and subtly indicates that the conversation will be closed if they do not reply.
    """

    result = await agent.run(user_prompt, message_history=filtered_messages)

    return result.output


async def get_response_from_chunks(contexts: List[str],user_query:str) -> str:
    provider = GoogleVertexProvider()
    model = GeminiModel(
        model_name="gemini-2.5-flash",
        provider=provider
    )
    agent = Agent(
        model=model,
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