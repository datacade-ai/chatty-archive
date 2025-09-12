from pydantic_ai import (Agent as PydanticAgent )
from src.common.redis_client import redis_client
from pydantic_ai.messages import ModelMessage, ModelMessagesTypeAdapter
from typing import List, Union
from src.models.message_history import MessagesHistory
from src.settings import settings
from beanie import Document
from tasks import save_longterm_memory,app
import logfire
import pickle

class Agent(PydanticAgent):
    def __init__(self, *args, **kwargs):
        self.thread_id = kwargs.pop("thread_id", None)
        self.message_summary_trigger = kwargs.pop("message_summary_trigger", settings.TOTAL_MESSAGES_SUMMARY_TRIGGER)
        self.history:MessagesHistory = None
        self.history_model:Document = kwargs.pop("history_model", MessagesHistory)
        self.summarize = kwargs.pop("summarize", True)
        self.response = None
        self.model_name = self.history_model.get_collection_name()
        self.job_id = None
        
        super().__init__(*args, **kwargs)

    async def run(self, *args, **kwargs):
        if self.thread_id and kwargs.get("message_history") is None:
          kwargs["message_history"] = kwargs.get("message_history") or await self.fetch_message_history()
        response = await super().run(*args, **kwargs)
        if self.thread_id:
            serialized_messages = ModelMessagesTypeAdapter.dump_python(response.all_messages())
            res = save_longterm_memory.delay(self.model_name,self.thread_id,serialized_messages,self.message_summary_trigger,self.summarize)
            self.job_id = res.id
        return response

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
            try:
                cached_history = await redis_client.get(f"history:{self.model_name}:{self.thread_id}")
                if cached_history:
                    cached_history = pickle.loads(cached_history)
                    self.history = MessagesHistory(**cached_history,thread_id=self.thread_id)
                    return self.history

            except Exception as e:
                logfire.error(f"Error getting complete history from redis: {e}")

            messages_history = await self.history_model.find_one(self.history_model.thread_id == self.thread_id)

            if messages_history:
                self.history = messages_history
                return messages_history
            else:
                return None
    
    async def purge_memory(self):
        if self.job_id:
            app.control.revoke(self.job_id,terminate=True,signal="SIGTERM")
        await self.history_model.find_one(self.history_model.thread_id == self.thread_id).delete()
        await redis_client.delete(f"history:{self.model_name}:{self.thread_id}")

