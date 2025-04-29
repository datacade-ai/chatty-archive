from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, START, END, MessagesState
from composio_langchain import ComposioToolSet
from langchain_core.messages import ToolMessage
from datetime import datetime
from composio.client.enums.action import Action
import logfire
from src.agent.multi_modal_agent.prompts import TASK_PROMPTS
from src.models.tool_history import ToolHistory
from beanie.operators import Set
from langchain_core.messages import HumanMessage, SystemMessage
from aiohttp import ClientSession
from src.common.models.composio_integration import IntegrationType
from src.common.models.custom_integration_tool import CustomIntegrationTool
from typing import Optional
from pydantic import BaseModel

class AppDependencies(BaseModel):
    app_name: str
    app_type: str
    app_id: int
    app_user_guidelines: Optional[str] = None

class AgentDependencies(MessagesState):
    agent_id: str
    app_dependencies: AppDependencies
    memory_context: str
    past_conversation_summary: str
    task: str
    thread_id: str
    tool_metadata: Optional[dict] = None

async def check_thread_exists(state: AgentDependencies):
    messages_history = await ToolHistory.find_one(ToolHistory.thread_id == state.get("thread_id"))
    app = state.get("app_dependencies")
    app_name = app.app_name
    app_user_guidelines = app.app_user_guidelines
    
    if not messages_history:
        system_prompt = get_system_prompt(app_name, app_user_guidelines)
        system_message = SystemMessage(content=system_prompt)
        return { "messages": [system_message] }

    return {
        "messages": messages_history.messages,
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

def format_tool_parameters(tools: list):
    formatted_tools = []
    tool_metadata = {}
    is_array_wrapped = False

    for tool in tools:
        parameters = tool.parameters

        if parameters.get("type") == "array":
            parameters = {
                "type": "object",
                "properties": {
                    "items": {
                        "type": "array",
                        "items": parameters.get("items", {})
                    }
                }
            }

        if not parameters:
            parameters = {"type": "object", "properties": {}}

        formatted_tool = {
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description,
                "parameters": parameters
            }
        }

        if hasattr(tool, 'metadata') and tool.metadata:
            is_array_wrapped = tool.metadata.get("arrayWrap", False)
            
        tool_metadata[tool.name] = {
            "api": tool.api,
            "headers": tool.headers,
            "request_type": tool.request_type,
            "isArrayWrapped": parameters.get("type") == "array" or is_array_wrapped
        }

        formatted_tools.append(formatted_tool)

    return formatted_tools, tool_metadata

def get_system_prompt(app_name: str, app_user_guidelines: str):
    system_prompt = """
    Date and Time today is {date_time}

    As a tool execution assistant, you will be tasked with executing specific tools based on the tasks assigned to you. 
    It is essential to adhere strictly to the guidelines provided for each tool, without deviation.
    The tools you execute are on behalf of your employer, and you have been granted access to internal tools for the purpose of completing tasks as requested.
    If the tool is executed successfully , do not unncessarily call it again
    
    # Guidelines:
    {guidelines}
    """

    guidelines = TAREDACTED(app_name, "")    
    if app_user_guidelines:
        guidelines += f"\n{app_user_guidelines}"

    formatted_prompt = system_prompt.format(
        date_time=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        guidelines=guidelines        
    )

    return formatted_prompt

def build_agent(entity_id: str, task: str, app_name: str, app_type: str, app_id: int):
    tool_metadata = {}
    
    if app_type == IntegrationType.COMPOSIO.value:
        composio_toolset = ComposioToolSet()
        actions = composio_toolset.find_actions_by_use_case(app_name, use_case=task)
        tools = composio_toolset.get_tools(actions=actions, entity_id=entity_id)
    else:
        tools = CustomIntegrationTool.get_tools_by_custom_integration_id(app_id)
        tools, tool_metadata = format_tool_parameters(tools)
    
    llm = ChatOpenAI(
        model="o4-mini"
    )


    llm_with_tools = llm.bind_tools(tools)

    return llm_with_tools, tool_metadata

def call_agent(state: AgentDependencies):    
    messages = state.get("messages")
    app = state.get("app_dependencies")
    app_name = app.app_name
    app_type = app.app_type
    app_id = app.app_id

    llm_with_tools, tool_metadata = build_agent(state.get("agent_id"), state.get("task"), app_name, app_type, app_id)
    human_message = HumanMessage(content=state.get("task"))

    messages.append(human_message)
    response = llm_with_tools.invoke(messages)
    messages.append(response)

    return { "messages": messages, "tool_metadata": tool_metadata }

async def execute_tools(state:AgentDependencies):
    messages = state.get("messages")
    last_message = messages[-1]
    tool_calls = getattr(last_message, 'tool_calls', [])
    app = state.get("app_dependencies")
    app_type = app.app_type

    if len(tool_calls) == 0:
        return {"messages": [last_message]}

    for tool_call in tool_calls:

        if app_type == IntegrationType.COMPOSIO.value:
            tool_message = execute_composio_specific_task(tool_call, state.get("agent_id"))
            messages.append(tool_message)

        elif app_type == IntegrationType.CUSTOM.value:
            tool_message = await execute_curl_tool(tool_call, state.get("tool_metadata"))
            messages.append(tool_message)
        else:
            logfire.error(f"Invalid app type: { app_type }")
    
    return { "messages": state.get("messages") }

def is_tool_called(state: AgentDependencies):    
    last_response = state.get("messages")[-1]

    if len(last_response.tool_calls) > 0:
        return "tool"
    return "save_thread"

def execute_composio_specific_task(tool_call, entity_id):
    composio_toolset = ComposioToolSet()

    tool_name = tool_call.get('name')
    action_enum = getattr(Action, tool_name)
    parameters = tool_call.get('args', {})

    result = composio_toolset.execute_action(
        action=action_enum,
        params=parameters,
        entity_id=entity_id
    )

    tool_message = ToolMessage(result, tool_call_id=tool_call["id"])
    return tool_message

async def execute_curl_tool(tool_call, tool_metadata):
    tool = tool_metadata.get(tool_call.get('name'))
    args = tool_call.get('args', {})
    request_type = tool.get('request_type')
    url = tool.get('api')
    headers = tool.get('headers')

    if tool.get("isArrayWrapped") and "items" in args:
        args = args["items"]

    async with ClientSession() as session:
        if request_type.lower() in ['get', 'delete']:
            data = {
                "params": args
            }
        else:
            data = {
                "json": args
            }
        async with session.request(request_type, url, headers=headers, **data) as response:
            response_text = await response.text()
            tool_message = ToolMessage(response_text, tool_call_id=tool_call["id"])
            return tool_message

def get_graph():
    g = StateGraph(AgentDependencies)
    g.add_node("check_thread_exists", check_thread_exists)
    g.add_node("call_agent", call_agent)
    g.add_node("execute_tools", execute_tools)
    g.add_node("save_thread", save_thread_node)

    g.add_edge(START, "check_thread_exists")
    g.add_edge("check_thread_exists", "call_agent")
    g.add_conditional_edges(
        "call_agent",
        is_tool_called,
        {
            "tool": "execute_tools",
            "save_thread": "save_thread"
        }
    )
    g.add_edge("execute_tools", "call_agent")
    g.add_edge("save_thread", END)
    return g

graph = get_graph().compile()