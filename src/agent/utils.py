from typing import List
from pydantic_ai.messages import ModelMessage
from src.models.message_history import MessagesHistory
from pydantic_ai import Agent
from src.agent.base.prompts import SUMMARIZE_PROMPT, RAG_RESPONSE_PROMPT, QUERY_REWRITING_PROMPT
from pydantic_ai.messages import ModelMessagesTypeAdapter
from pydantic_ai.providers.google_vertex import GoogleVertexProvider
from pydantic_ai.models.gemini import GeminiModel
from pydantic_ai.models.openai import OpenAIModel
from pydantic_ai.providers.grok import GrokProvider
from src.settings import settings

def parse(messages_history: List[ModelMessage],return_bin_data=False) -> dict:
    clean_messages = []
    for message in messages_history:
        for part in message.parts:
            if part.part_kind in ("system-prompt", "tool-call", "tool-return") and getattr(part,"tool_name","") != "final_result":
                continue

            if part.part_kind == "tool-call":
                clean_messages.append({
                    "content":part.args,
                    "role":"ai",
                    "created_at":message.timestamp if hasattr(message,"timestamp") else ""
                })
                continue
            elif part.part_kind == "tool-return":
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
        if m.parts and all(part.part_kind not in {"tool-call", "tool-return","retry-prompt"} for part in m.parts)
    ]


def parse_kind(kind:str):
    if kind == "user-prompt":
        return "user"
    if kind == "text":
        return "ai"


async def get_parsed_messages(conversation_id:str) -> List[ModelMessage]:
    messages_history = await MessagesHistory.find_one(MessagesHistory.thread_id == conversation_id)
    
    assert messages_history is not None, "AI has no memory of this conversation"
    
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
    
    return {"summary":result.output}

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
    
    return result.output


async def re_write_query(query:str) -> str:
    model = OpenAIModel(
        'grok-4-fast-reasoning',
        provider=GrokProvider(api_key=settings.GROK_API_KEY),
    )

    agent = Agent(
        model=model,
        system_prompt=QUERY_REWRITING_PROMPT
    )

    result = await agent.run(query)
    
    return result.output