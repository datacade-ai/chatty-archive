from src.agent.multi_modal_agent.agent import main_agent, AgentDependencies
from src.models.message_history import MessagesHistory
from typing import List,Optional
from beanie.operators import Set
import json
from src.agent.utils import parse
from pydantic_ai.messages import ModelMessagesTypeAdapter

class BuildAgent:
    def __init__(
            self, 
            agent_id: str,
            knowledge_bases: List[str],
            state:Optional[MessagesHistory]=None,
            thread_id:str=None,
        ):
        self.agent_id = agent_id
        self.thread_id = thread_id
        self.knowledge_bases = knowledge_bases

        if state:
            messages = ModelMessagesTypeAdapter.validate_python(state.messages)
            self.messages = messages
        else:
            self.messages = []

        self.agent = main_agent
    
    @classmethod
    async def create_agent(
            cls,
            agent_id: str,
            knowledge_bases: List[str],
            thread_id:str=None,
        ):

        state = await MessagesHistory.find_one(MessagesHistory.thread_id == thread_id)
        
        return cls(agent_id, knowledge_bases, state, thread_id)

    async def create_or_update_thread(
            latest_user_message,
            messages,
            thread_id,
        ):
        await MessagesHistory.find_one(MessagesHistory.thread_id == thread_id).upsert(
            Set({
                "latest_user_message": latest_user_message,
                "messages": messages
            }),
            on_insert=MessagesHistory(
                thread_id=thread_id,
                latest_user_message=latest_user_message,
                messages=messages,
            )
        )
    
    async def run(self,latest_user_message):
        agent_deps = AgentDependencies(
            knowledge_bases=self.knowledge_bases,
            agent_id=self.agent_id,
            thread_id=self.thread_id
        )
        response = await self.agent.run(
            latest_user_message, 
            deps=agent_deps,
            message_history=self.messages
        )

        messages = json.loads(response.all_messages_json())

        await self.create_or_update_thread(
            latest_user_message,
            messages,
            self.thread_id
        )
    
        return {
            "messages": parse(response.all_messages()),
            "thread_id": self.thread_id
        }
