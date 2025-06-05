from src.agent.multi_modal_agent.state import MultiModalAgentState
from src.agent.multi_modal_agent.memories import MemoryManager
from pydantic_ai import Agent
from src.agent.multi_modal_agent.prompts import ROUTER_PROMPT, SUMMARIZE_PROMPT
from src.models.message_history import MessagesHistory
from uuid import uuid4
from pydantic_ai.messages import ModelMessagesTypeAdapter
from src.agent.utils import parse
from src.agent.multi_modal_agent.agent import main_agent, AgentDependencies
from beanie.operators import Set
from src.common.models.agents import Agent as AgentModel
from src.common.models.composio_integration import Integration
from src.agent.multi_modal_agent.agent import Action
import asyncio

async def check_thread_exists(state: MultiModalAgentState):
    agent = AgentModel.find_one_by(id=state.get("agent_id"))
    if not state.get("thread_id"):
        result = {"thread_id": str(uuid4()),"messages":[], "agent": agent}
    else:
        messages_history = await MessagesHistory.find_one(MessagesHistory.thread_id == state.get("thread_id"))
        
        if not messages_history:
            raise ValueError("Thread not found")
        
        result = {
            "thread_id": state.get("thread_id"),
            "messages":ModelMessagesTypeAdapter.validate_python(messages_history.messages),
            "past_conversation_summary": messages_history.past_conversation_summary if messages_history.past_conversation_summary is not None else None,
            "agent": agent
        }

    return result

async def memory_extraction_node(state: MultiModalAgentState):
    memory_manager:MemoryManager = await MemoryManager.create(state.get("thread_id"))
    
    async def extract_memories():
        try:
            await memory_manager.extract_and_save_memories(state.get("latest_user_message"))
        except Exception as e:
            print(e)
    
    asyncio.create_task(extract_memories())
    
    return {}

async def memory_injection_node(state: MultiModalAgentState):
    memory_manager:MemoryManager = await MemoryManager.create(state.get("thread_id"))

    if state.get("messages"):
        recent_context = "\n".join([m.get("content") for m in parse(state["messages"][-3:])])
        recent_context += "\n\n" + state.get("latest_user_message")
        memories = await memory_manager.retrieve_memories(recent_context)
        memory_context = memory_manager.format_memories_for_prompt(memories)
        result = {"memory_context": memory_context}
    else:
        result = {"memory_context": ""}
    return result


async def router_node(state: MultiModalAgentState):
    agent = Agent(
        model="groq:llama-3.3-70b-versatile",
        system_prompt=ROUTER_PROMPT
    )
    conversation = "\n".join([f"{m.get('role')}: {m.get('content')}" for m in parse(state["messages"])])

    result = await agent.run(f"Based on this conversation, determine the appropriate workflow to use:\n{conversation}")
    return {"workflow": result.data}

async def conversation_node(state: MultiModalAgentState):
    integrations = Integration.get_integrations_by_entity_id(state.get("agent_id"))
    if integrations:
        available_actions = [ Action(name=integration.apps, app_type=integration.type, app_id=integration.id, description=integration.description) for integration in integrations ]
    else:
        available_actions = []

    deps = AgentDependencies(
        agent_id=state.get("agent_id"),
        thread_id=state.get("thread_id"),
        memory_context=state.get("memory_context"),
        past_conversation_summary=state.get("past_conversation_summary"),
        available_actions=available_actions,
        agent=state.get("agent"),
        sources=[],
        metadata=state.get("metadata")
    )

    agent = await main_agent.run(
        user_prompt=state.get("latest_user_message"),
        deps=deps,
        message_history=state.get("messages")
    )
    usage = agent.usage()
    print(usage.opentelemetry_attributes())
    result = {
        "sources": deps.sources,
        "messages": agent.all_messages(),
        "usage": usage,
        "tools_used": deps.tools_used
    }
    
    return result
    
def audio_node(state: MultiModalAgentState):
    return {}

def image_node(state: MultiModalAgentState):
    return {}

async def summarize_conversation_node(state: MultiModalAgentState):
    agent = Agent(
        model="groq:llama-3.3-70b-versatile",
        system_prompt=SUMMARIZE_PROMPT
    )

    conversation = "\n".join([f"{m.get('role')}: {m.get('content')}" for m in parse(state["messages"])])
    result = await agent.run(f"Summarize this conversation:\n{conversation}")

    output = {
        "past_conversation_summary": result.data,
        "messages": state["messages"][:1] + state["messages"][-3:]
    }
    return output

async def save_thread_node(state: MultiModalAgentState):
    messages = ModelMessagesTypeAdapter.dump_python(state.get("messages"))
    
    data = {
            "latest_user_message": state.get("latest_user_message"),
            "messages": messages
    }
    
    if state.get("past_conversation_summary") is not None and state.get("past_conversation_summary") != "":
        data["past_conversation_summary"] = state.get("past_conversation_summary")
    
    await MessagesHistory.find_one(MessagesHistory.thread_id == state.get("thread_id")).upsert(
        Set(data),
            on_insert=MessagesHistory(
                thread_id=state.get("thread_id"),
                latest_user_message=state.get("latest_user_message"),
                messages=ModelMessagesTypeAdapter.dump_python(state.get("messages")),
                past_conversation_summary=""
            )
        )
    return {}
