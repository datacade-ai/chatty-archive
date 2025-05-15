from typing import List
from pydantic_ai.messages import ModelMessage
from src.models.message_history import MessagesHistory
from src.common.models.conversations import Conversations
from pydantic_ai import Agent
from src.agent.multi_modal_agent.prompts import SUMMARIZE_PROMPT
from pydantic_ai.messages import ModelMessagesTypeAdapter

def parse(messages_history: List[ModelMessage]) -> dict:
    clean_messages = []
    for message in messages_history:
        for part in message.parts:
            if part.part_kind in ("system-prompt", "tool-call", "tool-return"):
                continue
            clean_messages.append({
                "content":part.content,
                "role":parse_kind(part.part_kind)
            })
    return clean_messages

def parse_kind(kind:str):
    if kind == "user-prompt":
        return "user"
    if kind == "text":
        return "ai"

async def summarize_and_save_thread(thread_id:str):
    messages_history = await MessagesHistory.find_one(MessagesHistory.thread_id == thread_id)
    conversation = Conversations.find_one_by(thread_id=thread_id)
    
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
    
    conversation.summary = result.data
    conversation.save()