from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, START, END, MessagesState
from composio_langchain import ComposioToolSet
from langchain_core.messages import ToolMessage
from langchain_community.chat_message_histories import MongoDBChatMessageHistory
from variables import MONGO_CONNECTION_STRING
from datetime import datetime
from composio.client.enums.action import Action
import logfire


class AgentDependencies(MessagesState):
    agent_id: str
    organization_id: str
    app: str
    memory_context: str
    past_conversation_summary: str
    task: str
    thread_id: str

def get_thread_history(thread_id: str):
    return MongoDBChatMessageHistory(
        connection_string=MONGO_CONNECTION_STRING,
        session_id=thread_id,
        database_name="chat_history",
        collection_name="message_store"
    )

def build_agent(entity_id: str, task: str, app: str):
    composio_toolset = ComposioToolSet()
    
    actions = composio_toolset.find_actions_by_use_case(app, use_case=task)
    tools = composio_toolset.get_tools(actions=actions, entity_id=entity_id)
    
    llm = ChatOpenAI(
        model="gpt-4.1-mini"
    )

    llm_with_tools = llm.bind_tools(tools)
    
    system_prompt = """
    Date and Time today is {date_time}

    You are helpful tool execution assistant. You will be given a task based on which you will have to execute a particulaar tool. 
    You can either execute the tool or ask for more information. 

    Some genral guidelines about why you would ask for more information depends on the context of the task. 
    For example, if the task is to create a new contact, you would ask for more information about the contact details. 
    If the task is to update a contact, you would ask for more information about the contact details. 
    If the task is about sending an email, you would ask for more information about the recepient and the content. 
    
    You may ask for more information mltiple times if required.
    
    Current task: {task}
    """
    
    formatted_prompt = system_prompt.format(
        task=task,
        date_time=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    )
    
    return llm_with_tools, formatted_prompt

def call_agent(state: AgentDependencies):    
    history = get_thread_history(state.get("thread_id"))
    messages = history.messages
    task = state.get("task")
    app = state.get("app")

    llm_with_tools, system_prompt = build_agent(state.get("agent_id"), task, app)
    
    message_history = [
        {"role": "system", "content": system_prompt},
        *messages
    ]
    
    response = llm_with_tools.invoke(message_history)
    history.add_message(response)

    return { "messages": [response] }

def execute_tools(state:AgentDependencies):
    history = get_thread_history(state.get("thread_id"))
    last_message = history.messages[-1]
    tool_calls = getattr(last_message, 'tool_calls', [])

    if len(tool_calls) == 0:
        return {"messages": [last_message]}

    composio_toolset = ComposioToolSet()

    for tool_call in tool_calls:
        tool_name = tool_call.get('name')
        action_enum = getattr(Action, tool_name)
        parameters = tool_call.get('args', {})
        try:
            result = composio_toolset.execute_action(
                action=action_enum,
                params=parameters,
                entity_id=state.get("agent_id")
            )

            tool_message = ToolMessage(result, tool_call_id=tool_call["id"])
            history.add_message(tool_message)
            
        except Exception as e:
            error_message = f"Error executing action {action_enum}: {str(e)}"
            logfire.error(error_message)
    
    return { "messages": state.get("messages") }

def is_tool_called(state: AgentDependencies):    
    last_response = state.get("messages")[-1]

    if len(last_response.tool_calls) > 0:
        return "tool"
    return "end"

def get_graph():
    g = StateGraph(AgentDependencies)
    g.add_node("call_agent", call_agent)
    g.add_node("execute_tools", execute_tools)

    g.add_edge(START, "call_agent")
    g.add_conditional_edges(
        "call_agent",
        is_tool_called,
        {
            "tool": "execute_tools",
            "end": END
        }
    )
    g.add_edge("execute_tools", "call_agent")
    return g

graph = get_graph().compile()