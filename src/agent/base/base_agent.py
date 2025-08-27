from pydantic_ai import (Agent as PydanticAgent )
from src.common.redis_client import redis_client
from pydantic_ai.messages import ModelMessage, ModelMessagesTypeAdapter
from typing import List, Union
from src.models.message_history import MessagesHistory
from src.agent.utils import parse
from src.agent.base.prompts import SUMMARIZE_PROMPT
from beanie.operators import Set
from src.settings import settings
from beanie import Document

class Agent(PydanticAgent):
    def __init__(self, *args, **kwargs):
        self.thread_id = kwargs.pop("thread_id", None)
        self.message_summary_trigger = kwargs.pop("message_summary_trigger", settings.TOTAL_MESSAGES_SUMMARY_TRIGGER)
        self.history:MessagesHistory = None
        self.history_model:Document = kwargs.pop("history_model", MessagesHistory)
        self.summarize = kwargs.pop("summarize", True)
        self.response = None
        
        super().__init__(*args, **kwargs)

    async def run(self, *args, **kwargs):
        if self.thread_id and kwargs.get("message_history") is None:
          kwargs["message_history"] = kwargs.get("message_history") or await self.fetch_message_history()

        self.response = await super().run(*args, **kwargs)
        
        return self.response

    async def fetch_message_history(self) -> Union[List[ModelMessage],None]:
        history = await self.get_complete_history()
        
        if history:
            self.history = history
            return ModelMessagesTypeAdapter.validate_python(history.messages)
        else:
            return []
    
    async def get_complete_history(self) -> MessagesHistory:
        if self.history:
            return self.history
        else:
            cached_history = await redis_client.get(f"history:{self.thread_id}")

            if cached_history:
                self.history = MessagesHistory(**cached_history,thread_id=self.thread_id)
                return self.history

            messages_history = await self.history_model.find_one(self.history_model.thread_id == self.thread_id)

            if messages_history:
                self.history = messages_history
                await redis_client.add(f"history:{self.thread_id}", messages_history.model_dump())
                return messages_history
            else:
                return None

    async def summarize_conversation(self,messages:List[ModelMessage]):
        
        if len(messages) <= self.message_summary_trigger or not self.summarize:
            return {
                "past_conversation_summary": "",
                "messages": messages
            }

        agent = PydanticAgent(
            model="groq:llama-3.3-70b-versatile",
            system_prompt=SUMMARIZE_PROMPT
        )

        conversation = "\n".join([f"{m.get('role')}: {m.get('content')}" for m in parse(messages)])
        result = await agent.run(f"Summarize this conversation:\n{conversation}")
        return {
            "past_conversation_summary": result.output,
            "messages": messages[:1] + messages[-30:]
        }
    
    async def purge_memory(self):
        await self.history_model.find_one(self.history_model.thread_id == self.thread_id).delete()
    
    async def save_longterm_memory(self,messages:List[ModelMessage]|List[dict]):
        summary = await self.summarize_conversation(messages)

        if isinstance(messages, list) and messages and not isinstance(messages[0], dict):
            messages = ModelMessagesTypeAdapter.dump_python(summary.get("messages"))
        
        data = {
                "messages": messages,
        }

        if summary.get("past_conversation_summary") is not None and summary.get("past_conversation_summary") != "":
            data["past_conversation_summary"] = summary.get("past_conversation_summary")

        await self.history_model.find_one(self.history_model.thread_id == self.thread_id).upsert(
            Set(data),
                on_insert=self.history_model(
                    thread_id=self.thread_id,   
                    messages=messages,
                )
            )
        
        await redis_client.add(f"history:{self.thread_id}", data)
        return {}