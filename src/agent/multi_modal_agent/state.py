from typing import TypedDict,List
from pydantic_ai.messages import ModelMessage

class MultiModalAgentState(TypedDict):
    agent_id: str
    knowledge_bases: list[str]
    thread_id: str
    messages:List[ModelMessage]
    latest_user_message:str
    tool_response:List[ModelMessage]
    memory_context:str
    workflow:str
    past_conversation_summary:str
