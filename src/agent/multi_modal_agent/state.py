from typing import TypedDict,List,Optional
from pydantic_ai.messages import ModelMessage
from src.common.models.agents import Agent
from pydantic import Field
from src.agent.multi_modal_agent.agent import ToolCall

class MultiModalAgentState(TypedDict):
    agent_id: str
    thread_id: str
    messages:List[ModelMessage]
    latest_user_message:str
    tool_response:List[ModelMessage]
    memory_context:str
    workflow:str
    past_conversation_summary:str
    sources:List[str]
    agent: Agent
    metadata: Optional[dict] = {}
    usage: Optional[dict] = {}
    tools_used: List[ToolCall] = Field(default_factory=list)
