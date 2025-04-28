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
from src.common.models.composio_integration import Integration
from src.agent.multi_modal_agent.agent import Action

async def check_thread_exists(state: MultiModalAgentState):
    if not state.get("thread_id"):
        return {"thread_id": str(uuid4()),"messages":[]}
    else:
        messages_history = await MessagesHistory.find_one(MessagesHistory.thread_id == state.get("thread_id"))
        
        if not messages_history:
            raise ValueError("Thread not found")
        
        return {
            "thread_id": state.get("thread_id"),
            "messages":ModelMessagesTypeAdapter.validate_python(messages_history.messages),
            "past_conversation_summary": messages_history.past_conversation_summary if messages_history.past_conversation_summary is not None else None
        }

async def memory_extraction_node(state: MultiModalAgentState):
    memory_manager:MemoryManager = await MemoryManager.create(state.get("thread_id"))
    await memory_manager.extract_and_save_memories(state.get("latest_user_message"))
    return {}

async def memory_injection_node(state: MultiModalAgentState):
    memory_manager:MemoryManager = await MemoryManager.create(state.get("thread_id"))

    if state.get("messages"):
        # Get relevant memories based on recent conversation
        recent_context = "\n".join([m.get("content") for m in parse(state["messages"][-3:])])
        recent_context += "\n\n" + state.get("latest_user_message")
        memories = await memory_manager.retrieve_memories(recent_context)
        # Format memories for the character card
        memory_context = memory_manager.format_memories_for_prompt(memories)
        return {"memory_context": memory_context}
    else:
        return {"memory_context": ""}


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
        sources=[]
    )

    agent = await main_agent.run(
        user_prompt=state.get("latest_user_message"),
        deps=deps,
        message_history=state.get("messages")
    )
 
    return {
        "sources": deps.sources,
        "messages": agent.all_messages()
    }
    
def audio_node(state: MultiModalAgentState):
    print("Audio node")
    return {}

def image_node(state: MultiModalAgentState):
    print("Image node")
    return {}

async def summarize_conversation_node(state: MultiModalAgentState):\

    agent = Agent(
        model="groq:llama-3.3-70b-versatile",
        system_prompt=SUMMARIZE_PROMPT
    )

    conversation = "\n".join([f"{m.get('role')}: {m.get('content')}" for m in parse(state["messages"])])
    result = await agent.run(f"Summarize this conversation:\n{conversation}")

    return {
        "past_conversation_summary": result.data,
        "messages": state["messages"][:1] + state["messages"][-3:]
    }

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
