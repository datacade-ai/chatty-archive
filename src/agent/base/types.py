from pydantic import BaseModel, Field
from typing import Optional, List
from dataclasses import dataclass, field
from src.common.models.agents import Agent as AgentModel
from pydantic_ai.usage import Usage
from src.common.models.composio_integration_tool import ComposioIntegrationTool
from src.common.models.custom_integration_tool import CustomIntegrationTool
from src.agent.base.prompts import get_kwargs
from src.settings import settings
from jinja2 import Template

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
    composio_integration_tool: Optional[List[ComposioIntegrationTool]] = []
    custom_integration_tool: Optional[List[CustomIntegrationTool]] = []

    def __str__(self):
        kwargs = get_kwargs("actions", label=settings.ENVIRONMENT)
        template = Template(kwargs.get("system_prompt"),trim_blocks=True,lstrip_blocks=True)
        prompt_injection = template.render(
            name=self.name,
            app_type=self.app_type,
            app_id=self.app_id,
            description=self.description,
            composio_integration_tool=self.composio_integration_tool,
            custom_integration_tool=self.custom_integration_tool
        )
        
        return prompt_injection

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