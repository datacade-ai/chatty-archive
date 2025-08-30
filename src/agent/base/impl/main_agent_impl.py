
from src.modules.transcription.transcription import get_media_input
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

async def execute_main_agent(input:Conversation):
    query = await get_media_input(input.latest_user_message)

    factory = MainAgentFactory.create_from_agent_id(
        agent_id=input.agent_id,
        thread_id=input.thread_id,
        deps_type=AgentDependencies,
        message_summary_trigger=40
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

    for i in range(3):
        try:
            response = await agent.run(query,deps=deps)
            cleaned_response,cleaned = await clean_response(parse(response.all_messages())[-1:])
            break
        except EmptyResponseError as _:
            logfire.info("Gemini agent returned an empty response, retrying...")

    if not cleaned:
        await agent.save_longterm_memory(response.all_messages())
    else:
        messages = response.all_messages()
        messages[-1] = ModelResponse(
            parts=[TextPart(
                content=cleaned_response[0].get("content")
            )],
            model_name='gemini-2.5-flash'
        )
        await agent.save_longterm_memory(messages)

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

async def clean_response(response):
    cleaned = False
    if response[0].get("content").strip().startswith("THOUGHT"):
        cleaner_agent = Agent(
            model='groq:openai/gpt-oss-20b',
            system_prompt=clean_response_prompt
        )
        cleaned_agent_response = await cleaner_agent.run(response[0].get("content"))

        cleaned_response = [
            {
                "role":response[0].get("role"),
                "content":cleaned_agent_response.output
            }
        ]
        cleaned = True
    elif response[0].get("content").strip() == "":
        raise EmptyResponseError()
    else:
        cleaned_response = response
    
    return cleaned_response,cleaned
