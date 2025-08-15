from pydantic_ai import (
    Agent as PydanticAgent
    )
from pydantic_ai.messages import ModelMessage, ModelMessagesTypeAdapter
from typing import List, Union
from src.models.message_history import MessagesHistory
from src.agent.utils import parse
from src.agent.base.prompts import SUMMARIZE_PROMPT
from beanie.operators import Set
from src.settings import settings
from beanie import Document
from pydantic_ai.messages import ModelRequest
from pydantic_ai import BinaryContent

class Agent(PydanticAgent):
    def __init__(self, *args, **kwargs):
        self.thread_id = kwargs.pop("thread_id", None)
        self.message_summary_trigger = kwargs.pop("message_summary_trigger", settings.TOTAL_MESSAGES_SUMMARY_TRIGGER)
        self.history:MessagesHistory = None
        self.history_model:Document = kwargs.pop("history_model", MessagesHistory)
        self.summarize = kwargs.pop("summarize", True)
        
        super().__init__(*args, **kwargs)

    async def run(self, *args, **kwargs):
        if self.thread_id:
          kwargs["message_history"] = kwargs.get("message_history") or await self.fetch_message_history()
        
        print("===========Message history===========",len(kwargs.get("message_history",[])))
        for message in kwargs.get("message_history",[]):
            if isinstance(message,ModelRequest):
                for x in message.parts:
                    print("=========Part=========",type(x))
                    print("=========Content=========",type(x.content))
                    if isinstance(x.content,list):
                        for y in x.content:
                            if isinstance(y,BinaryContent):
                                print("=========Binary content=========",len(y.data))
        response = await super().run(*args, **kwargs)

        if self.thread_id:
            await self.save_longterm_memory(response.all_messages())
        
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
            messages_history = await self.history_model.find_one(self.history_model.thread_id == self.thread_id)
            if messages_history:
                self.history = messages_history
                return messages_history
            else:
                return None

    async def summarize_conversation(self,messages:List[ModelMessage]):
        agent = PydanticAgent(
            model="groq:llama-3.3-70b-versatile",
            system_prompt=SUMMARIZE_PROMPT
        )

        if len(messages) > self.message_summary_trigger and self.summarize:
            conversation = "\n".join([f"{m.get('role')}: {m.get('content')}" for m in parse(messages)])
            result = await agent.run(f"Summarize this conversation:\n{conversation}")
            return {
                "past_conversation_summary": result.output,
                "messages": messages[:1] + messages[-30:]
            }
        else:
            return {
                "past_conversation_summary": "",
                "messages": messages
            }
    
    async def purge_memory(self):
        await self.history_model.find_one(self.history_model.thread_id == self.thread_id).delete()
    
    async def save_longterm_memory(self,messages:List[ModelMessage]):
        summary = await self.summarize_conversation(messages)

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
        return {}