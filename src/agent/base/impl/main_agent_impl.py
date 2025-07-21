
from src.modules.transcription.transcription import get_media_input
from src.agent.base.factories.main_agent_factory import MainAgentFactory
from src.agent.base.types import AgentDependencies
from src.common.models.composio_integration import Integration
from src.agent.base.types import Action, AgentResponse, AvailableActions
from src.agent.models.conversation import Conversation
from src.agent.utils import parse

async def execute_main_agent(input:Conversation):
    query = await get_media_input(input.latest_user_message)
    
    factory = MainAgentFactory.create_from_agent_id(
        agent_id=input.agent_id,
        thread_id=input.thread_id,
        deps_type=AgentDependencies,
        message_summary_trigger=200
    )

    agent = factory.agent
    history = await agent.get_complete_history()

    integrations = Integration.get_active_integrations_by_entity_id(input.agent_id)
    
    #TODO: use the composio_integration_tool and custom_integration_tool to buil the appropriate prompt for the agent
 
    if integrations:
        available_actions = [ 
            Action(
                name=integration.apps, 
                app_type=integration.type, 
                app_id=integration.id, 
                description=integration.description,
                composio_integration_tool=integration.composio_integration_tool,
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

    return AgentResponse(
        agent_id=input.agent_id,
        thread_id=input.thread_id,
        messages=parse(response.all_messages())[-1:],
        tools_used=deps.tools_used,
        past_conversation_summary=history.past_conversation_summary if history and history.past_conversation_summary else "No past history",
        metadata=input.metadata,
        usage=response.usage(),
        sources=deps.sources
    )