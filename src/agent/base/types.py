from pydantic import BaseModel, Field
from typing import Optional, List
from dataclasses import dataclass, field
from src.common.models.agents import Agent as AgentModel
from pydantic_ai.usage import Usage

class ToolCall(BaseModel):
    name: str
    app:str = "RevSmith"
    request: Optional[str] = None
    response: Optional[str] = None
    metadata: Optional[dict] = Field(default_factory=dict)

class Action(BaseModel):
    name: str
    app_type: str
    app_id:int = None
    description: Optional[str] = None
    user_guidelines: Optional[str] = None

    def __str__(self):
        return f"""
Tool set Name: {self.name}
App Type: {self.app_type}
App ID: {self.app_id}
Description: {self.description}
        """

@dataclass
class AgentDependencies:
    agent_id: str
    past_conversation_summary: Optional[str] = None
    memory_context: Optional[str] = None
    available_actions: Optional[List[Action]] = None
    thread_id: Optional[str] = None
    sources:List = None
    agent: AgentModel = None
    metadata: dict = field(default_factory=dict)
    tools_used: List[ToolCall] = field(default_factory=list)

class AgentResponse(BaseModel):
    agent_id: str
    thread_id: str
    messages: List[dict]
    tools_used: List[ToolCall]
    past_conversation_summary:str
    metadata:dict
    usage:Usage
    sources:List[str]


class AvailableActions(BaseModel):
    actions: List[Action]
    def __str__(self):
        actions_str = ""
        for action in self.actions:
            actions_str += str(action) + "\n"
        return actions_str