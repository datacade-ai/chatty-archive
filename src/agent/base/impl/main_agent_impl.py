
from src.modules.transcription.transcription import get_media_input
from src.agent.base.factories.main_agent_factory import MainAgentFactory
from src.agent.base.types import AgentDependencies
from src.common.models.external_integration import Integration
from src.agent.base.types import Action, AgentResponse, AvailableActions
from src.agent.models.conversation import Conversation
from src.agent.utils import parse
import logfire
import time
from pydantic_ai import Agent
from src.agent.base.prompts import clean_response_prompt

async def execute_main_agent(input:Conversation):
    start = time.perf_counter()
    logfire.info("Execution started at {}".format(start))
    query = await get_media_input(input.latest_user_message)
    end = time.perf_counter()
    logfire.info("got media input in {}".format(end-start))
    start = end
    factory = MainAgentFactory.create_from_agent_id(
        agent_id=input.agent_id,
        thread_id=input.thread_id,
        deps_type=AgentDependencies,
        message_summary_trigger=40
    )

    agent = factory.agent
    history = await agent.get_complete_history()
    end = time.perf_counter()
    logfire.info("got history in {}".format(end-start))
    start = end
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

    response = await agent.run(query,deps=deps)
    end = time.perf_counter()
    logfire.info("got response in {}".format(end-start))
    start = end
    
    message_response = parse(response.all_messages())[-1:]

    if message_response[0].get("content").strip().startswith("THOUGHT"):
        cleaner_agent = Agent(
            model='groq:openai/gpt-oss-20b',
            system_prompt=clean_response_prompt
        )
        cleaned_agent_response = await cleaner_agent.run(message_response[0].get("content"))

        cleaned_response = [
            {
                "role":message_response[0].get("role"),
                "content":cleaned_agent_response.output
            }
        ]
    else:
        cleaned_response = message_response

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