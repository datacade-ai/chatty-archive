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

async def execute_main_agent(input:Conversation):
    query = await get_media_input(input.latest_user_message)
    is_structured_output = input.latest_user_message[0].channel in [ Channel.WIDGET,Channel.PLAYGROUND ]
    
    input.metadata["is_structured_output"] = is_structured_output

    factory = await MainAgentFactory.create_from_agent_id(
        agent_id=input.agent_id,
        thread_id=input.thread_id,
        deps_type=AgentDependencies,
        message_summary_trigger=40,
        retries=3,
        is_structured_output=is_structured_output
    )

    agent = factory.agent
    history = await agent.get_complete_history()

    integrations = await Integration.get_active_integrations_by_entity_id(input.agent_id)
    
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
        available_actions_string = AvailableActions(actions=available_actions)
    else:
        available_actions_string = AvailableActions(actions=[])

    deps = AgentDependencies(
        agent_id=input.agent_id,
        thread_id=input.thread_id,
        past_conversation_summary=history.past_conversation_summary if history else "No past history",
        metadata=input.metadata,
        available_actions=available_actions_string,
        available_apps=available_actions,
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