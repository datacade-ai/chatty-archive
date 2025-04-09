from uuid import uuid4
import json
from pydantic_ai.messages import ModelMessagesTypeAdapter
from src.models.message_history import MessagesHistory
from src.agent.agent import AgentDependencies, main_agent
from src.agent.utils import parse
from beanie.operators import Set
from src.agent.models.conversation import Conversation
from src.common.models.organization import Organization

async def conversation(
        input: Conversation
    ):

    if not input.organization_id and not input.thread_id:
        raise ValueError("Organization ID or thread_id is required")

    initial_state = {}

    if not input.thread_id:
        print("input.organization_id->",input)
        organization: Organization | None = Organization.find_one_by(id=input.organization_id)
        
        if not organization:
            raise ValueError("Organization not found")
        if len(input.knowledge_bases) == 0:
            raise ValueError("Knowledge bases are required")
        
        initial_state["thread_id"] = str(uuid4())
        initial_state["messages"] = []
        initial_state["latest_user_message"] = input.latest_user_message
        initial_state["organization_id"] = input.organization_id
        initial_state["organization_name"] = organization.name
        initial_state["knowledge_bases"] = input.knowledge_bases
    
    else:
        historic_state = await MessagesHistory.find_one(MessagesHistory.thread_id == input.thread_id)
        
        if not historic_state:
            raise ValueError("Thread not found")
        
        initial_state["thread_id"] = historic_state.thread_id
        initial_state["messages"] = ModelMessagesTypeAdapter.validate_python(historic_state.messages)
        initial_state["latest_user_message"] = input.latest_user_message
        initial_state["organization_id"] = historic_state.organization_id
        initial_state["organization_name"] = historic_state.organization_name
        initial_state["knowledge_bases"] = historic_state.knowledge_bases

    deps = AgentDependencies(
        organization_id=initial_state["organization_id"],
        organization_name=initial_state["organization_name"],
        knowledge_bases=initial_state["knowledge_bases"],
        agent_id=input.agent_id,
        thread_id=initial_state["thread_id"]
    )

    response = await main_agent.run(
        initial_state["latest_user_message"], 
        deps=deps,
        message_history=initial_state["messages"]
    )
    messages = json.loads(response.all_messages_json())
    print(messages)
    await create_or_update_thread(
        initial_state["latest_user_message"],
        initial_state["organization_id"],
        initial_state["organization_name"],
        messages,
        initial_state["thread_id"],
        initial_state["knowledge_bases"]
    )
    
    return {
        "messages": parse(response.all_messages()),
        "thread_id": initial_state["thread_id"]
    }

async def create_or_update_thread(
        latest_user_message,
        organization_id,
        organization_name,
        messages,
        thread_id,
        knowledge_bases
    ):
    await MessagesHistory.find_one(MessagesHistory.thread_id == thread_id).upsert(
        Set({
            "latest_user_message": latest_user_message,
            "messages": messages
        }),
        on_insert=MessagesHistory(
            thread_id=thread_id,
            latest_user_message=latest_user_message,
            messages=messages,
            organization_id=organization_id,
            organization_name=organization_name,
            knowledge_bases=knowledge_bases
        )
    )
    