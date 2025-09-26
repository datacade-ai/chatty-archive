from src.modules.transcription.transcription import get_media_input, Channel
from src.agent.base.factories.main_agent_factory import MainAgentFactory
from src.agent.base.types import AgentDependencies
from src.common.models.external_integration import Integration
from src.agent.base.types import Action, AgentResponse, AvailableActions
from src.agent.models.conversation import Conversation
from src.agent.utils import parse
from src.agent.base.impl.exceptions import EmptyResponseError
import logfire
from tasks import save_longterm_memory
from pydantic_ai.messages import ModelMessagesTypeAdapter
from pydantic import BaseModel, Field, HttpUrl
from typing import List, Optional

class Button(BaseModel):
    name: str = Field(description="The text of the button")
    url: HttpUrl = Field(description="The url of the product page")

class Row(BaseModel):
    name: Optional[str] = Field(None, description="Name of the item, e.g. product name or form label")
    image_url: Optional[HttpUrl] = Field(None,description="The image url for the product")
    brand: Optional[str] = Field(None, description="Brand associated with the item")
    price: Optional[str] = Field(None, description="Price or cost")
    colors: Optional[List[str]] = Field(None, description="Available colors")
    sizes: Optional[List[str]] = Field(None, description="Available sizes")
    stock: Optional[str] = Field(None, description="Stock status or availability")
    button: Optional[Button] = Field(None, description="Button the user can click to go to the product page populated with the product URL")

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
    text_response: Optional[str] = Field(None, description="Used for TEXT outputs where only free text is needed")
    form: Optional[dict] = Field(None, description="Used for FORM outputs, containing field-value pairs")

async def execute_main_agent(input:Conversation):
    query = await get_media_input(input.latest_user_message)
    is_structured_output = input.latest_user_message[0].channel in [ Channel.WIDGET,Channel.PLAYGROUND ]
    
    input.metadata["is_structured_output"] = is_structured_output

    factory = MainAgentFactory.create_from_agent_id(
        agent_id=input.agent_id,
        thread_id=input.thread_id,
        deps_type=AgentDependencies,
        message_summary_trigger=40,
        output_type=TableView if is_structured_output else str,
        retries=3
    )

    agent = factory.agent
    history = await agent.get_complete_history()
    integrations = Integration.get_active_integrations_by_entity_id(input.agent_id)
    
    if integrations:
        available_actions = [ 
            Action(
                name=integration.apps, 
                app_type=integration.type, 
                app_id=integration.id, 
                description=integration.description,
                external_integration_tool=integration.external_integration_tool,
                custom_integration_tool=integration.custom_integration_tool
                ) for integration in integrations 
            ]
        available_actions = AvailableActions(actions=available_actions)
    else:
        available_actions = []

    deps = AgentDependencies(
        agent_id=input.agent_id,
        thread_id=input.thread_id,
        past_conversation_summary=history.past_conversation_summary if history else "No past history",
        metadata=input.metadata,
        available_actions=available_actions,
        agent=factory.agent_model,
        tools_used=[],
        memory_context="",
        sources=[]
    )
    response = None

    for i in range(3):
        response = await agent.run(query,deps=deps,message_history=response.all_messages() if response else None)
        try:
            parsed_last_message = parse(response.all_messages())[-1:]

            break
        except EmptyResponseError as _:
            query = "You gave an empty response. Please give a proper response. Do not apoligize or repeat just continue the conversation."
            logfire.info("Gemini agent returned an empty response, retrying...")

    messages = response.all_messages()

    serialized_messages = ModelMessagesTypeAdapter.dump_python(messages)
    save_longterm_memory.delay(agent.model_name,input.thread_id,serialized_messages,agent.message_summary_trigger,agent.summarize)

    return AgentResponse(
        agent_id=input.agent_id,
        thread_id=input.thread_id,
        messages=parsed_last_message,
        tools_used=deps.tools_used,
        past_conversation_summary=history.past_conversation_summary if history and history.past_conversation_summary else "No past history",
        metadata=input.metadata,
        usage=response.usage(),
        sources=deps.sources
    )