from src.modules.transcription.transcription import get_media_input, Channel
from src.agent.base.factories.main_agent_factory import MainAgentFactory
from src.agent.base.types import AgentDependencies
from src.common.models.external_integration import Integration
from src.agent.base.types import Action, AgentResponse, AvailableActions
from src.agent.models.conversation import Conversation
from src.agent.utils import parse
from pydantic_ai import Agent
from src.agent.base.prompts import clean_response_prompt
from src.agent.base.impl.exceptions import EmptyResponseError
from pydantic_ai.messages import ModelResponse,TextPart
import logfire
from pydantic_ai.models.groq import GroqModel
from pydantic_ai.models.fallback import FallbackModel
from pydantic_ai.exceptions import ModelHTTPError,UnexpectedModelBehavior,UserError
from pydantic_core import ValidationError as CoreValidationError
from tasks import save_longterm_memory
from pydantic_ai.messages import ModelMessagesTypeAdapter
from pydantic_ai.providers.google_vertex import GoogleVertexProvider
from pydantic_ai.models.gemini import GeminiModel
from pydantic import BaseModel, Field
from typing import List, Union

class TableView(BaseModel):
    rows: List[dict] = Field(default_factory=list,description="The rows of the table that you want to display")

async def execute_main_agent(input:Conversation):
    query = await get_media_input(input.latest_user_message)
    is_widget = input.latest_user_message[0].channel in [ Channel.WIDGET,Channel.PLAYGROUND ]

    factory = MainAgentFactory.create_from_agent_id(
        agent_id=input.agent_id,
        thread_id=input.thread_id,
        deps_type=AgentDependencies,
        message_summary_trigger=40,
        output_type=Union[TableView,str] if is_widget else str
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
    cleaned = False
    for i in range(3):
        response = await agent.run(query,deps=deps,message_history=response.all_messages() if response else None)
        try:
            parsed_last_message = parse(response.all_messages())[-1:]

            if not isinstance(parsed_last_message[0].get("content"),str):
                cleaned_response = parsed_last_message
                break
            
            cleaned_response = await clean_response(parsed_last_message)
            cleaned = True
            break
        except EmptyResponseError as _:
            query = "You gave an empty response. Please give a proper response. Do not apoligize or repeat just continue the conversation."
            logfire.info("Gemini agent returned an empty response, retrying...")

    messages = response.all_messages()

    if cleaned:
        print("cleaned_response",cleaned_response)
        messages[-1] = ModelResponse(
            parts=[TextPart(
                content=cleaned_response[0].get("content")
            )],
            model_name='gemini-2.5-flash'
        )

    serialized_messages = ModelMessagesTypeAdapter.dump_python(messages)
    save_longterm_memory.delay(agent.model_name,input.thread_id,serialized_messages,agent.message_summary_trigger,agent.summarize)

    return AgentResponse(
        agent_id=input.agent_id,
        thread_id=input.thread_id,
        messages=cleaned_response,
        tools_used=deps.tools_used,
        past_conversation_summary=history.past_conversation_summary if history and history.past_conversation_summary else "No past history",
        metadata=input.metadata,
        usage=response.usage(),
        sources=deps.sources
    )

def clean_fallabck_models():
    provider = GoogleVertexProvider()
    model_1 = GeminiModel(
        model_name="gemini-2.0-flash",
        provider=provider
    )

    model_2 = GroqModel(
        model_name="openai/gpt-oss-120b",
    )

    return FallbackModel(model_1,model_2,fallback_on=(
        ModelHTTPError,
        UnexpectedModelBehavior,
        UserError,
        CoreValidationError,
        UnexpectedModelBehavior
        )
    )

async def clean_response(response):
    if response[0].get("content").strip() == "":
        raise EmptyResponseError()
    try:
        cleaner_model = clean_fallabck_models()
        cleaner_agent = Agent(
            model=cleaner_model,
            system_prompt=clean_response_prompt
        )
        prompt_cleaning = f"""Here is the outgoing message that you have to inspect:
        
        <outgoing_message>
        {response[0].get("content")}
        </outgoing_message>
        """
        cleaned_agent_response = await cleaner_agent.run(prompt_cleaning)

        cleaned_response = [
            {
                "role":response[0].get("role"),
                "content":cleaned_agent_response.output
            }
        ]
        
        return cleaned_response
    except Exception as e:
        logfire.error(f"Error cleaning response: {e}")
        return response
