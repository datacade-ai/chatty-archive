from langgraph.graph import StateGraph, START, END
from src.models.tool_history import ToolHistory
from beanie.operators import Set
from src.agent.tool_agent.utils import get_system_prompt
from src.agent.tool_agent.tool_agent_builder import ToolAgentBuilder
from src.common.models.composio_integration import IntegrationType
from src.agent.multi_modal_agent.prompts import TASK_PROMPTS
from typing import TypedDict, List, Any
from pydantic_ai.messages import ModelMessagesTypeAdapter 
from src.settings import settings
from src.agent.multi_modal_agent.models import ToolCall

class AgentDependencies(TypedDict):
    thread_id: str
    entity_id: str
    task: str
    app_name: str
    app_type: str
    app_id: int
    messages: List[Any] = []
    metadata: dict = {}
    tools:List[ToolCall] = []

async def check_thread_exists(state: AgentDependencies):
    messages_history = await ToolHistory.find_one(ToolHistory.thread_id == state.get("thread_id"))
    app_type = state.get("app_type")

    if app_type == IntegrationType.COMPOSIO.value:
        tool_agent_builder = await ToolAgentBuilder.create_for_composio_integrations(
            state.get("entity_id"), 
            state.get("task"), 
            state.get("app_name")
        )
    else:
        tool_agent_builder = await ToolAgentBuilder.create_for_custom_integrations(
            state.get("app_id"),
            state.get("metadata")
        )

    prompt = get_system_prompt(state.get("app_name"), TAREDACTED(state.get("app_name")))
    agent = tool_agent_builder.get_agent_with_tools(
        model=settings.TOOL_CALLING_MODEL,
        system_prompt=prompt
    )

    agent_response = await agent.run(
        state.get("task"),
        message_history=ModelMessagesTypeAdapter.validate_python(messages_history.messages) if messages_history else None
    )

    tool_with_no_response:List[ToolCall] = []
    tools:List[ToolCall] = []

    latest_messages = agent_response.new_messages()

    for x in latest_messages:
        if x.kind == 'response':
            for part in x.parts:
                print(state.get("app_name"))
                if part.part_kind == 'tool-call':
                    tool_with_no_response.append(ToolCall(
                        name=part.tool_name,
                        request=part.args,
                        app=state.get("app_name"),
                        metadata={"tool_call_id":part.tool_call_id}
                    ))
        elif x.kind == 'request':
            for part in x.parts:
                if part.part_kind == 'tool-return':
                    tool = next((t for t in tool_with_no_response if t.metadata.get("tool_call_id") == part.tool_call_id), None)
                    if tool:
                        tool.response = part.content.result
                        tool_with_no_response.remove(tool)
                        tools.append(tool)

    return {
        "messages": ModelMessagesTypeAdapter.dump_python(agent_response.all_messages()),
        "tools": tools
    }

async def save_thread_node(state: AgentDependencies):    
    data = {
        "messages": state.get("messages")
    }

    await ToolHistory.find_one(ToolHistory.thread_id == state.get("thread_id")).upsert(
        Set(data),
            on_insert=ToolHistory(
                thread_id=state.get("thread_id"),
                messages=state.get("messages")
            )
        )
    return {}

def get_graph():
    g = StateGraph(AgentDependencies)
    
    g.add_node("check_thread_exists", check_thread_exists)
    g.add_node("save_thread", save_thread_node)

    g.add_edge(START, "check_thread_exists")
    g.add_edge("check_thread_exists", "save_thread")
    g.add_edge("save_thread", END)
    
    return g

graph = get_graph().compile()