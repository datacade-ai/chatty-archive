from datetime import datetime
from src.common.models.external_integration import Integration
from src.agent.base.prompts import get_kwargs
from src.settings import settings
from src.common.models.external_integration import IntegrationType
import logfire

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

def get_system_prompt(app_name: str, app_id: str,app_type:str,metadata:dict={}):
    try:
        model_kwargs = get_kwargs("Tool Agent", label=settings.ENVIRONMENT)
    except Exception as e:
        logfire.log(f"Error getting system prompt for {app_name}: {e}")
        logfire.log(settings.ENVIRONMENT)
        raise Exception(f"Error getting system prompt for {app_name}: {e}")
    
    system_prompt = model_kwargs.get("system_prompt")

    if app_type == IntegrationType.EXTERNAL.value:
        guidelines = get_kwargs(app_name,label=settings.ENVIRONMENT,input_variables={"tool_list":metadata.get("available_tools")})
    else:
        integration = Integration.get_app_integration_by_id(app_id)
        guidelines = integration.description

    formatted_prompt = system_prompt.format(
        date_time=datetime.now().strftime("%Y-%m-%d %H:%M"),
        guidelines=guidelines,
        metadata=metadata
    )

    return {
        "system_prompt": formatted_prompt,
        "model": model_kwargs.get("model")
    }
