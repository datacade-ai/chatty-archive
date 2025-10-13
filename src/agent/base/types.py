from pydantic import BaseModel, Field, HttpUrl
from typing import Optional, List
from dataclasses import dataclass, field
from src.common.models.agents import Agent as AgentModel
from pydantic_ai.usage import Usage
from src.common.models.custom_integration_tool import CustomIntegrationTool
from src.agent.base.prompts import get_kwargs
from src.settings import settings
from jinja2 import Template
from src.common.models.external_integration_tool import ExternalIntegrationTool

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
    external_integration_tool: Optional[List[ExternalIntegrationTool]] = []
    custom_integration_tool: Optional[List[CustomIntegrationTool]] = []

    def __str__(self):
        kwargs = get_kwargs("actions", label=settings.ENVIRONMENT)
        template = Template(kwargs.get("system_prompt"),trim_blocks=True,lstrip_blocks=True)
        prompt_injection = template.render(
            name=self.name,
            app_type=self.app_type,
            app_id=self.app_id,
            description=self.description,
            external_integration_tool=self.external_integration_tool,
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
    available_apps: Optional[List[Action]] = None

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

class Row(BaseModel):
    name: Optional[str] = Field(None, description="Name of the item, e.g. product name or form label")
    image_url: Optional[str] = Field(None,description="The image url for the product")
    price: Optional[str] = Field(None, description="Price or cost")
    short_description: Optional[str] = Field(
        None, 
        description="Write a short, human-readable phrase (5-8 words) summarizing the product using the description and options returned by the tool agent. Do not repeat the brand name, as it is already included in the product title.",
        examples=["Sizes 8-9, black/blue/gray", "S-XL, white/blue/black/green", "Brand new, size M, color black"]
    )

    product_url: str = Field(description="The url of the product page")


class TableView(BaseModel):
    """
    The ONLY allowed channel for the final structured response. 
    This tool must always be used to end the conversation when structured output mode is active. 
    All responses (TEXT, TABLE, FORM) must be encoded inside the rows array as objects. 
    Never output markdown tables, JSON blobs, or free text outside this tool.
    """
    rows: List[Row] = Field(default_factory=list,description="""
    "description": "The final structured response rows. Each row is an object representing one unit of output. 
    Use this for ALL structured responses, not markdown tables. 
    For TABLE outputs: each row = one item with multiple attributes."
    """)

class ValidResponse(BaseModel):
    is_valid: bool = Field(description="True if the response is valid, False otherwise")
    instructions: Optional[str] = Field(description="Instruct the AI on how to fix the response and retry")