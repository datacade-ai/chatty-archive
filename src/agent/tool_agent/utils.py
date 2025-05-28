from datetime import datetime
from langchain_openai import ChatOpenAI
from src.common.models.composio_integration import IntegrationType
from src.agent.multi_modal_agent.prompts import TASK_PROMPTS
from src.common.models.custom_integration_tool import CustomIntegrationTool
from composio_langchain import ComposioToolSet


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
    
    If the tool is executed successfully , do not unncessarily call it again.
    Before calling any tool see if the given task can be completed by past executions. Or a given question can be answered from the past executions.
    Use the past executions where possible to complete/answer the tasks. 
    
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
